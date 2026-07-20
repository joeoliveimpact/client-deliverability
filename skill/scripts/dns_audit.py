#!/usr/bin/env python3
"""
dns_audit.py — Read-only DNS deliverability audit for a client sending domain.

Stdlib only. Performs DNS lookups over DNS-over-HTTPS (DoH) JSON APIs, scores the
domain's email-authentication posture (SPF / DKIM / DMARC / infrastructure), and
writes two artifacts:

  1. "<Domain> DNS Audit - Report - <label>.md"     — scored markdown report
  2. "<Domain> DNS Snapshot - Data - <label>.json"  — raw record snapshot (rollback)

It NEVER changes anything — it only reads DNS and writes those two local files.

Usage:
    python dns_audit.py <domain> [--subdomain mail] [--selectors extra1,extra2]
                        [--outdir DIR] [--label MM.DD.YY]

Defaults: subdomain=mail, outdir=cwd, label=today (MM.DD.YY).

--------------------------------------------------------------------------------
SCORING RUBRIC (deterministic, 0-10 composite; four categories x max points)
--------------------------------------------------------------------------------
  SPF            (max 3):  base 3.
                          - no v=spf1 TXT at root -> 0
                          - >1 v=spf1 record (PermError)  -> 0
                          - >10 DNS lookups (PermError)   -> cap at 1
                          - any dead (NXDOMAIN) include    -> -1 each (floor 0)
                          - +all posture                   -> 0
                          - ?all posture                   -> -1
  DKIM           (max 3):  3 if any selector found at root OR subdomain;
                          1 if none found (unproven, not proof of absence);
  DMARC          (max 2):  2 if present with p=quarantine|reject;
                          1 if present p=none;
                          0 if NXDOMAIN (missing).
  INFRASTRUCTURE (max 2):  base 2.
                          - root has NO MX (no mailbox)    -> -1
                          - NS registrar Unknown           -> -0.5
                          (floored at 0)
  Composite = round(sum, 1), clamped 0..10.
--------------------------------------------------------------------------------
"""

import argparse
import json
import re
import sys
import urllib.request
import urllib.error
import urllib.parse
from datetime import date, datetime, timezone
from pathlib import Path

# ----------------------------------------------------------------------------
# Console symbol handling (Windows cp1252 consoles choke on emoji)
# ----------------------------------------------------------------------------
try:
    sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[attr-defined]
except Exception:
    pass

# Files ALWAYS keep emoji. Console may fall back to ASCII.
SYM = {"ok": "✅", "warn": "⚠️", "fail": "❌"}          # emoji
SYM_ASCII = {"ok": "[OK]", "warn": "[WARN]", "fail": "[FAIL]"}

# ----------------------------------------------------------------------------
# DoH resolvers
# ----------------------------------------------------------------------------
GOOGLE_DOH = "https://dns.google/resolve"
CLOUDFLARE_DOH = "https://cloudflare-dns.com/dns-query"
DOH_TIMEOUT = 8  # seconds

# DNS record type numbers -> names (for snapshot readability)
RTYPE_NUM = {"A": 1, "NS": 2, "CNAME": 5, "MX": 15, "TXT": 16, "AAAA": 28}

# ----------------------------------------------------------------------------
# Registrar / NS-host detection map
# ----------------------------------------------------------------------------
NS_MAP = [
    ("domaincontrol.com", "GoDaddy"),
    ("cloudflare.com", "Cloudflare"),
    ("registrar-servers.com", "Namecheap"),
    ("wixdns", "Wix"),
    ("squarespacedns", "Squarespace"),
    ("awsdns", "AWS Route53"),
    ("googledomains", "Google"),
    ("google.com", "Google"),
]

# DKIM selectors swept (Universal platform constants — safe in skill files)
DKIM_SELECTORS = [
    "google", "mailo", "smtp", "mg", "mta", "k1", "k2", "k3", "s1", "s2", "s3",
    "acdkim1", "acdkim2", "selector1", "selector2", "everlytickey1", "everlytickey2",
    "protonmail", "protonmail2", "protonmail3", "default", "dkim", "zendesk1",
    "zendesk2", "ctct1", "ctct2", "hs1", "hs2", "mandrill", "krs", "mxvault",
    "pm", "zmail", "api", "litesrv",
]

# ----------------------------------------------------------------------------
# Low-level DoH query with retry + fallback resolver
# ----------------------------------------------------------------------------
def _doh_request(base_url, name, rtype, accept_header=None):
    """Single DoH GET. Returns parsed JSON dict or raises."""
    url = f"{base_url}?name={urllib.parse.quote(name)}&type={rtype}"
    req = urllib.request.Request(url)
    req.add_header("User-Agent", "dns-audit/1.0")
    if accept_header:
        req.add_header("Accept", accept_header)
    with urllib.request.urlopen(req, timeout=DOH_TIMEOUT) as resp:
        return json.loads(resp.read().decode("utf-8"))


def dns_query(name, rtype):
    """
    Resolve <name> <rtype> via Google DoH (retry once), then Cloudflare DoH
    (retry once). Returns a normalized dict:
        {"status": int|None, "answers": [str,...], "raw": <resolver json|None>,
         "resolver": "google"|"cloudflare"|None, "error": str|None}
    status is the DNS RCODE (0=NOERROR, 3=NXDOMAIN). status None + error set
    means every resolver attempt failed (lookup failure, NOT NODATA/NXDOMAIN).
    """
    attempts = [
        ("google", GOOGLE_DOH, None),
        ("google", GOOGLE_DOH, None),
        ("cloudflare", CLOUDFLARE_DOH, "application/dns-json"),
        ("cloudflare", CLOUDFLARE_DOH, "application/dns-json"),
    ]
    last_err = None
    for resolver, base, accept in attempts:
        try:
            data = _doh_request(base, name, rtype, accept)
        except Exception as e:  # noqa: BLE001 - any network/parse failure -> next attempt
            last_err = str(e)
            continue
        status = data.get("Status")
        answers = []
        for ans in data.get("Answer", []) or []:
            # Only keep answers matching the requested type where relevant; but
            # DoH may return CNAME chains — keep the record data verbatim.
            answers.append(ans.get("data", "").strip())
        return {
            "status": status,
            "answers": answers,
            "raw": data,
            "resolver": resolver,
            "error": None,
        }
    return {"status": None, "answers": [], "raw": None, "resolver": None, "error": last_err}


# ----------------------------------------------------------------------------
# Snapshot accumulator — every raw record we retrieve is logged here
# ----------------------------------------------------------------------------
class Snapshot:
    def __init__(self, domain):
        self.domain = domain
        self.records = []
        self.resolvers_used = set()

    def log(self, name, rtype, result):
        if result.get("resolver"):
            self.resolvers_used.add(result["resolver"])
        self.records.append({
            "query_name": name,
            "query_type": rtype,
            "status": result.get("status"),
            "resolver": result.get("resolver"),
            "answers": result.get("answers", []),
            "raw_answer": (result.get("raw") or {}).get("Answer", []),
            "error": result.get("error"),
            "timestamp": datetime.now(timezone.utc).isoformat(),
        })


def query_and_log(snap, name, rtype):
    r = dns_query(name, rtype)
    snap.log(name, rtype, r)
    return r


# ----------------------------------------------------------------------------
# Helpers to classify a lookup outcome
# ----------------------------------------------------------------------------
def outcome(result):
    """Return one of: 'ok' (Status 0 + answers), 'nodata' (Status 0, no answers),
    'nxdomain' (Status 3), 'fail' (lookup failed)."""
    st = result.get("status")
    if st is None:
        return "fail"
    if st == 3:
        return "nxdomain"
    if st == 0:
        return "ok" if result.get("answers") else "nodata"
    return "fail"


def strip_txt_quotes(s):
    """DoH returns TXT data with surrounding quotes and may split long strings
    into multiple quoted chunks. Join them and strip quotes."""
    s = s.strip()
    if '"' in s:
        parts = re.findall(r'"((?:[^"\\]|\\.)*)"', s)
        if parts:
            return "".join(parts)
    return s.strip('"')


# ----------------------------------------------------------------------------
# SPF evaluation (recursive lookup counting)
# ----------------------------------------------------------------------------
SPF_LOOKUP_MECHS = ("include:", "a", "mx", "ptr", "exists:", "redirect=")


def get_spf_records(zone, snap):
    """Return list of TXT strings at <zone> that start with v=spf1."""
    r = query_and_log(snap, zone, "TXT")
    txts = [strip_txt_quotes(a) for a in r.get("answers", [])]
    spf = [t for t in txts if t.lower().startswith("v=spf1")]
    return spf, r


def count_spf_lookups(spf_string, zone, snap, depth=0, seen=None, counter=None,
                      dead_includes=None):
    """
    Recursively count DNS-lookup-consuming mechanisms in an SPF record.
    Returns (total_lookups, dead_includes list). Caps recursion depth at 15.
    """
    if seen is None:
        seen = set()
    if counter is None:
        counter = [0]
    if dead_includes is None:
        dead_includes = []
    if depth > 15:
        return counter[0], dead_includes

    tokens = spf_string.split()
    for tok in tokens:
        low = tok.lower().lstrip("+-~?")
        # mechanisms that cost a DNS lookup
        if low.startswith("include:"):
            counter[0] += 1
            target = tok.split(":", 1)[1].strip()
            if target and target not in seen:
                seen.add(target)
                sub, subr = get_spf_records(target, snap)
                oc = outcome(subr)
                if oc == "nxdomain":
                    dead_includes.append(target)
                elif sub:
                    count_spf_lookups(sub[0], target, snap, depth + 1, seen,
                                      counter, dead_includes)
        elif low.startswith("redirect="):
            counter[0] += 1
            target = tok.split("=", 1)[1].strip()
            if target and target not in seen:
                seen.add(target)
                sub, subr = get_spf_records(target, snap)
                oc = outcome(subr)
                if oc == "nxdomain":
                    dead_includes.append(target)
                elif sub:
                    count_spf_lookups(sub[0], target, snap, depth + 1, seen,
                                      counter, dead_includes)
        elif low.startswith("exists:"):
            counter[0] += 1
        elif low.startswith("a") and (low == "a" or low.startswith("a:") or low.startswith("a/")):
            counter[0] += 1
        elif low.startswith("mx") and (low == "mx" or low.startswith("mx:") or low.startswith("mx/")):
            counter[0] += 1
        elif low.startswith("ptr"):
            counter[0] += 1
    return counter[0], dead_includes


def spf_all_posture(spf_string):
    """Return the 'all' qualifier: '-all','~all','?all','+all', or None."""
    m = re.search(r'([-~?+])all\b', spf_string.lower())
    return (m.group(1) + "all") if m else None


def evaluate_spf(zone, snap):
    """Full SPF evaluation for a zone. Returns a dict of findings."""
    spf, r = get_spf_records(zone, snap)
    find = {
        "zone": zone,
        "present": bool(spf),
        "count": len(spf),
        "records": spf,
        "lookups": None,
        "dead_includes": [],
        "posture": None,
        "permerror": False,
        "notes": [],
    }
    if not spf:
        find["notes"].append("No v=spf1 TXT record found.")
        return find
    if len(spf) > 1:
        find["permerror"] = True
        find["notes"].append(
            "MORE THAN ONE v=spf1 record = hard FAIL (PermError). MERGE RULE: "
            "combine all mechanisms into a SINGLE TXT record; a domain may "
            "publish exactly one SPF record."
        )
    primary = spf[0]
    lookups, dead = count_spf_lookups(primary, zone, snap)
    find["lookups"] = lookups
    find["dead_includes"] = dead
    if lookups > 10:
        find["permerror"] = True
        find["notes"].append(
            f"SPF DNS-lookup count = {lookups} (>10 = PermError). Reduce "
            "includes/mechanisms below 11."
        )
    if dead:
        find["permerror"] = True
        find["notes"].append(
            "Dead include(s) resolving NXDOMAIN (PermError class): "
            + ", ".join(dead)
        )
    find["posture"] = spf_all_posture(primary)
    return find


# ----------------------------------------------------------------------------
# DKIM sweep
# ----------------------------------------------------------------------------
def dkim_sweep(zone, selectors, snap):
    """Check TXT and CNAME at <sel>._domainkey.<zone> for each selector.
    Returns list of found dicts: {selector, type, points_to}."""
    found = []
    for sel in selectors:
        host = f"{sel}._domainkey.{zone}"
        txt = query_and_log(snap, host, "TXT")
        if outcome(txt) == "ok":
            vals = [strip_txt_quotes(a) for a in txt["answers"]]
            joined = " ".join(vals)
            if "v=dkim1" in joined.lower() or "k=" in joined.lower() or "p=" in joined.lower():
                found.append({"selector": sel, "type": "TXT",
                              "points_to": (joined[:60] + "...") if len(joined) > 60 else joined})
                continue
        cname = query_and_log(snap, host, "CNAME")
        if outcome(cname) == "ok":
            found.append({"selector": sel, "type": "CNAME",
                          "points_to": cname["answers"][0] if cname["answers"] else ""})
    return found


# ----------------------------------------------------------------------------
# DMARC
# ----------------------------------------------------------------------------
def parse_dmarc(txt):
    tags = {}
    for part in txt.split(";"):
        part = part.strip()
        if "=" in part:
            k, v = part.split("=", 1)
            tags[k.strip().lower()] = v.strip()
    return tags


def _rua_domains(tag_value):
    """Extract mailto destination domains from a rua/ruf tag value."""
    doms = []
    for uri in tag_value.split(","):
        uri = uri.strip()
        m = re.search(r'mailto:[^@]+@([^!,\s]+)', uri, re.I)
        if m:
            doms.append(m.group(1).lower())
    return doms


def evaluate_dmarc(record_zone, audited_domain, snap):
    """Evaluate _dmarc.<record_zone>. audited_domain is the domain being audited
    (used for external-destination authorization check)."""
    host = f"_dmarc.{record_zone}"
    r = query_and_log(snap, host, "TXT")
    oc = outcome(r)
    find = {
        "zone": record_zone, "host": host, "present": False, "outcome": oc,
        "record": None, "tags": {}, "ext_auth": [], "notes": [],
    }
    if oc == "nxdomain":
        find["notes"].append("DMARC record MISSING (NXDOMAIN).")
        return find
    if oc in ("nodata", "fail"):
        find["notes"].append(f"No DMARC TXT retrievable ({oc}).")
        return find
    dmarc_txts = [strip_txt_quotes(a) for a in r["answers"]
                  if strip_txt_quotes(a).lower().startswith("v=dmarc1")]
    if not dmarc_txts:
        find["notes"].append("TXT present but no valid v=DMARC1 record.")
        return find
    find["present"] = True
    find["record"] = dmarc_txts[0]
    find["tags"] = parse_dmarc(dmarc_txts[0])
    # External-destination authorization check
    for tag in ("rua", "ruf"):
        if tag in find["tags"]:
            for rd in _rua_domains(find["tags"][tag]):
                if rd != audited_domain.lower():
                    auth_host = f"{audited_domain}._report._dmarc.{rd}"
                    ar = query_and_log(snap, auth_host, "TXT")
                    authorized = False
                    if outcome(ar) == "ok":
                        authorized = any("v=dmarc1" in strip_txt_quotes(a).lower()
                                         for a in ar["answers"])
                    find["ext_auth"].append({
                        "tag": tag, "rua_domain": rd, "auth_host": auth_host,
                        "authorized": authorized,
                    })
                    if not authorized:
                        find["notes"].append(
                            f"External {tag} destination {rd} is NOT authorized "
                            f"(missing {auth_host} v=DMARC1) — reports will be "
                            "silently dropped."
                        )
    return find


# ----------------------------------------------------------------------------
# NS / registrar detection
# ----------------------------------------------------------------------------
def detect_registrar(domain, snap):
    r = query_and_log(snap, domain, "NS")
    ns_hosts = [a.rstrip(".").lower() for a in r.get("answers", [])]
    registrar = "Unknown — check manually"
    for needle, name in NS_MAP:
        if any(needle in ns for ns in ns_hosts):
            registrar = name
            break
    return registrar, ns_hosts


# ----------------------------------------------------------------------------
# MX / mailbox provider inference
# ----------------------------------------------------------------------------
def infer_mailbox(mx_answers):
    joined = " ".join(mx_answers).lower()
    if not mx_answers:
        return "NO MAILBOX — replies have nowhere to land; mailbox decision required"
    if "google.com" in joined or "googlemail.com" in joined:
        return "Google Workspace"
    if "outlook" in joined or "office365" in joined:
        return "Microsoft 365"
    if "mailgun" in joined:
        return "Mailgun/GHL-routed"
    return "Other/custom"


def get_mx(zone, snap):
    r = query_and_log(snap, zone, "MX")
    # MX data looks like "10 mxa.mailgun.org." — keep host portion for inference
    hosts = []
    for a in r.get("answers", []):
        parts = a.split()
        hosts.append(parts[-1].rstrip(".") if parts else a)
    return hosts, outcome(r)


# ----------------------------------------------------------------------------
# A / CNAME + GHL tells
# ----------------------------------------------------------------------------
GHL_IP = "75.2.60.5"
GHL_CNAME_TELLS = ("leadconnectorhq.com", "msgsndr")


def get_a_cname(host, snap):
    a = query_and_log(snap, host, "A")
    c = query_and_log(snap, host, "CNAME")
    a_vals = a.get("answers", []) if outcome(a) == "ok" else []
    c_vals = c.get("answers", []) if outcome(c) == "ok" else []
    return {"a": a_vals, "cname": c_vals, "a_outcome": outcome(a), "cname_outcome": outcome(c)}


def ghl_tells_from(host, rec):
    tells = []
    for ip in rec["a"]:
        if ip.strip() == GHL_IP:
            tells.append(f"`{host}` A={GHL_IP} — GoHighLevel funnel/website hosting tell")
    for cn in rec["cname"]:
        for t in GHL_CNAME_TELLS:
            if t in cn.lower():
                tells.append(f"`{host}` CNAME={cn} — GoHighLevel tell")
    return tells


# ============================================================================
# MAIN AUDIT
# ============================================================================
def run_audit(domain, subdomain, extra_selectors, label):
    domain = domain.strip().lower().rstrip(".")
    sub_zone = f"{subdomain}.{domain}"
    snap = Snapshot(domain)
    selectors = DKIM_SELECTORS + [s for s in extra_selectors if s]

    f = {}  # findings dict

    # 1. NS / registrar
    registrar, ns_hosts = detect_registrar(domain, snap)
    f["registrar"] = registrar
    f["ns_hosts"] = ns_hosts
    f["is_cloudflare"] = (registrar == "Cloudflare")

    # Check whether root domain itself resolves (NXDOMAIN handling)
    root_ns_outcome = outcome(snap.records[-1]) if snap.records else "fail"
    f["root_nxdomain"] = (root_ns_outcome == "nxdomain")

    # 2. A/CNAME at root + www
    f["root_ac"] = get_a_cname(domain, snap)
    f["www_ac"] = get_a_cname(f"www.{domain}", snap)
    ghl_tells = []
    ghl_tells += ghl_tells_from(domain, f["root_ac"])
    ghl_tells += ghl_tells_from(f"www.{domain}", f["www_ac"])

    # 3. MX at root + subdomain
    f["root_mx"], f["root_mx_outcome"] = get_mx(domain, snap)
    f["root_mailbox"] = infer_mailbox(f["root_mx"])
    f["sub_mx"], f["sub_mx_outcome"] = get_mx(sub_zone, snap)

    # 4. SPF at root + subdomain
    f["root_spf"] = evaluate_spf(domain, snap)
    f["sub_spf"] = evaluate_spf(sub_zone, snap)

    # 5. DKIM sweep root + subdomain
    f["root_dkim"] = dkim_sweep(domain, selectors, snap)
    f["sub_dkim"] = dkim_sweep(sub_zone, selectors, snap)

    # 6. DMARC at root + subdomain
    f["root_dmarc"] = evaluate_dmarc(domain, domain, snap)
    f["sub_dmarc"] = evaluate_dmarc(sub_zone, domain, snap)

    # 7. Tracking CNAME at email.<sub>.<domain>
    track_host = f"email.{sub_zone}"
    tr = query_and_log(snap, track_host, "CNAME")
    f["tracking_cname"] = {"host": track_host, "outcome": outcome(tr),
                           "value": tr["answers"][0] if tr.get("answers") else None}

    # 8. Subdomain occupancy — any record type at sub_zone
    occ = {}
    for rt in ("A", "AAAA", "CNAME", "MX", "TXT"):
        rr = query_and_log(snap, sub_zone, rt)
        occ[rt] = (outcome(rr) == "ok")
    f["sub_occupied"] = any(occ.values())
    f["sub_occupancy_detail"] = occ

    # GHL tell from subdomain SPF includes too
    for rec in (f["root_spf"], f["sub_spf"]):
        for s in rec["records"]:
            if "leadconnectorhq.com" in s.lower():
                ghl_tells.append(f"`{rec['zone']}` SPF includes leadconnectorhq.com — GoHighLevel sending tell")
    f["ghl_tells"] = list(dict.fromkeys(ghl_tells))  # dedupe, preserve order

    # ---- Scoring ----
    f["scores"] = score(f)
    return f, snap


def score(f):
    # SPF (max 3)
    spf = f["root_spf"]
    spf_pts = 3.0
    if not spf["present"]:
        spf_pts = 0.0
    else:
        if spf["count"] > 1:
            spf_pts = 0.0
        if spf["lookups"] is not None and spf["lookups"] > 10:
            spf_pts = min(spf_pts, 1.0)
        spf_pts -= 1.0 * len(spf["dead_includes"])
        if spf["posture"] == "+all":
            spf_pts = 0.0
        elif spf["posture"] == "?all":
            spf_pts -= 1.0
    spf_pts = max(0.0, min(3.0, spf_pts))

    # DKIM (max 3)
    dkim_found = bool(f["root_dkim"]) or bool(f["sub_dkim"])
    dkim_pts = 3.0 if dkim_found else 1.0

    # DMARC (max 2) — use best of root/sub
    def dmarc_score(d):
        if not d["present"]:
            return 0.0
        p = d["tags"].get("p", "none").lower()
        return 2.0 if p in ("quarantine", "reject") else 1.0
    dmarc_pts = max(dmarc_score(f["root_dmarc"]), dmarc_score(f["sub_dmarc"]))

    # Infrastructure (max 2)
    infra_pts = 2.0
    if not f["root_mx"]:
        infra_pts -= 1.0
    if f["registrar"].startswith("Unknown"):
        infra_pts -= 0.5
    infra_pts = max(0.0, infra_pts)

    composite = round(spf_pts + dkim_pts + dmarc_pts + infra_pts, 1)
    composite = max(0.0, min(10.0, composite))
    return {
        "spf": spf_pts, "dkim": dkim_pts, "dmarc": dmarc_pts,
        "infra": infra_pts, "composite": composite,
    }


# ============================================================================
# REPORT RENDERING
# ============================================================================
def grade_letter(pts, maxpts):
    ratio = pts / maxpts if maxpts else 0
    if ratio >= 0.9:
        return "A"
    if ratio >= 0.75:
        return "B"
    if ratio >= 0.5:
        return "C"
    if ratio > 0:
        return "D"
    return "F"


def s(sym_key):
    return SYM[sym_key]


def spf_row(spf):
    if not spf["present"]:
        return f"| SPF | {s('fail')} **None found** | No `v=spf1` record at `{spf['zone']}` |"
    posture = spf["posture"] or "no all-mechanism"
    if spf["permerror"]:
        icon = s("fail")
        note = "PermError"
    elif posture == "+all":
        icon = s("fail")
        note = "+all critical"
    elif posture in ("~all", "-all"):
        icon = s("ok")
        note = f"{posture}, {spf['lookups']} lookups"
    else:
        icon = s("warn")
        note = f"{posture}, {spf['lookups']} lookups"
    val = spf["records"][0]
    return f"| SPF | {icon} {note} | `{val}` |"


def dkim_row(found, selectors_checked):
    if found:
        listed = ", ".join(f"`{d['selector']}`→{d['type']}" for d in found)
        return f"| DKIM | {s('ok')} Found | {listed} |"
    return (f"| DKIM | {s('warn')} None in sweep | Checked {len(selectors_checked)} "
            f"selectors — none present (see humility note) |")


def dmarc_row(d):
    if not d["present"]:
        if d["outcome"] == "nxdomain":
            return f"| DMARC | {s('fail')} **Missing (NXDOMAIN)** | `{d['host']}` has no record |"
        return f"| DMARC | {s('fail')} Not resolvable | `{d['host']}` ({d['outcome']}) |"
    p = d["tags"].get("p", "?").lower()
    rua = "rua" in d["tags"]
    if p in ("quarantine", "reject"):
        icon = s("ok")
    elif p == "none" and rua:
        icon = s("warn")
    else:
        icon = s("warn")
    extra = "" if rua else " (no `rua=` reporting)"
    return f"| DMARC | {icon} p={p}{extra} | `{d['record']}` |"


def mx_row(hosts, outcome_str, mailbox):
    if not hosts:
        return f"| MX | {s('fail')} {mailbox} | none |"
    val = ", ".join(f"`{h}`" for h in hosts)
    icon = s("ok") if "NO MAILBOX" not in mailbox else s("fail")
    return f"| MX | {icon} {mailbox} | {val} |"


def plain_english(f):
    """Auto-compose a non-technical paragraph from findings."""
    parts = []
    reg = f["registrar"]
    parts.append(f"Your DNS is managed at {reg}.")
    # Mailbox
    if not f["root_mx"]:
        parts.append("Critically, there is no mailbox set up on this domain — "
                     "if anyone replies to your emails, the reply has nowhere to "
                     "go. You need to decide on a mailbox provider before sending.")
    else:
        parts.append(f"Incoming mail is handled by {f['root_mailbox']}, so replies "
                     "will land somewhere you can read them.")
    # SPF
    rs = f["root_spf"]
    if not rs["present"]:
        parts.append("You have no SPF record, which is the basic 'who is allowed "
                     "to send email as you' rule — without it, mailbox providers "
                     "distrust your mail and it often lands in spam.")
    elif rs["permerror"]:
        parts.append("Your SPF record has a technical error that makes it fail "
                     "entirely — this actively hurts delivery and must be fixed.")
    else:
        parts.append("Your SPF record (the 'who can send as you' rule) is in place "
                     "and valid.")
    # DKIM
    if f["root_dkim"] or f["sub_dkim"]:
        parts.append("We found DKIM signing keys, meaning your mail can be "
                     "cryptographically 'signed' so providers trust it came from you.")
    else:
        parts.append("We did not find DKIM signing keys in our sweep — though some "
                     "email platforms use private keys we can't see, so confirm in "
                     "your sending platform's dashboard before assuming it's missing.")
    # DMARC
    rd = f["root_dmarc"]
    if not rd["present"]:
        parts.append("You have no DMARC record, so you get no protection against "
                     "spoofing and no visibility into who is sending as your domain.")
    else:
        p = rd["tags"].get("p", "none")
        parts.append(f"Your DMARC policy is set to '{p}', which is the monitoring/"
                     "enforcement level for stopping people from impersonating you.")
    return " ".join(parts)


def render_report(f, snap, domain, subdomain, label):
    Domain_title = domain[:1].upper() + domain[1:]
    sub_zone = f"{subdomain}.{domain}"
    resolvers = ", ".join(sorted(snap.resolvers_used)) or "none (all lookups failed)"
    sc = f["scores"]
    L = []
    L.append(f"# {Domain_title} — DNS Deliverability Audit")
    L.append("")
    L.append(f"- **Domain:** `{domain}`  ·  **Sending subdomain audited:** `{sub_zone}`")
    L.append(f"- **Date:** {label}")
    L.append(f"- **Resolver(s) used:** {resolvers}")
    L.append(f"- **DNS host / registrar (NS):** {f['registrar']}  "
             f"(`{'`, `'.join(f['ns_hosts']) if f['ns_hosts'] else 'none'}`)")
    if f["root_nxdomain"]:
        L.append(f"- {s('fail')} **Root domain does not resolve (NXDOMAIN)** — "
                 "the domain may be unregistered or misconfigured.")
    L.append("")

    # Composite score
    L.append("## Composite Score")
    L.append("")
    L.append(f"### {sc['composite']} / 10")
    L.append("")
    L.append("| Category | Grade | Points |")
    L.append("|---|---|---|")
    L.append(f"| SPF | {grade_letter(sc['spf'],3)} | {sc['spf']} / 3 |")
    L.append(f"| DKIM | {grade_letter(sc['dkim'],3)} | {sc['dkim']} / 3 |")
    L.append(f"| DMARC | {grade_letter(sc['dmarc'],2)} | {sc['dmarc']} / 2 |")
    L.append(f"| Infrastructure | {grade_letter(sc['infra'],2)} | {sc['infra']} / 2 |")
    L.append("")

    # Root zone table
    L.append(f"## Root zone — `{domain}`")
    L.append("")
    L.append("| Record | Status | Value |")
    L.append("|---|---|---|")
    # NS
    L.append(f"| NS | {s('ok') if not f['registrar'].startswith('Unknown') else s('warn')} "
             f"{f['registrar']} | `{'`, `'.join(f['ns_hosts']) if f['ns_hosts'] else 'none'}` |")
    # A/CNAME
    rac = f["root_ac"]
    if rac["a"]:
        L.append(f"| A | {s('ok')} | `{'`, `'.join(rac['a'])}` |")
    elif rac["cname"]:
        L.append(f"| CNAME | {s('ok')} | `{'`, `'.join(rac['cname'])}` |")
    else:
        L.append(f"| A/CNAME | {s('warn')} none | root has no A/CNAME |")
    # MX
    L.append(mx_row(f["root_mx"], f["root_mx_outcome"], f["root_mailbox"]))
    # SPF
    L.append(spf_row(f["root_spf"]))
    # DKIM
    L.append(dkim_row(f["root_dkim"], DKIM_SELECTORS))
    # DMARC
    L.append(dmarc_row(f["root_dmarc"]))
    L.append("")
    for note in f["root_spf"]["notes"]:
        L.append(f"> SPF: {note}")
    for note in f["root_dmarc"]["notes"]:
        L.append(f"> DMARC: {note}")
    L.append("")

    # Subdomain zone table
    L.append(f"## Sending subdomain — `{sub_zone}`")
    L.append("")
    occ = "OCCUPIED" if f["sub_occupied"] else "empty (available)"
    occ_detail = ", ".join(k for k, v in f["sub_occupancy_detail"].items() if v) or "none"
    L.append(f"- **Occupancy:** {occ} (record types present: {occ_detail})")
    L.append("")
    L.append("| Record | Status | Value |")
    L.append("|---|---|---|")
    L.append(mx_row(f["sub_mx"], f["sub_mx_outcome"],
                    infer_mailbox(f["sub_mx"]) if f["sub_mx"] else "none (expected mxa/mxb.mailgun.org post-fix)"))
    L.append(spf_row(f["sub_spf"]))
    L.append(dkim_row(f["sub_dkim"], DKIM_SELECTORS))
    L.append(dmarc_row(f["sub_dmarc"]))
    tc = f["tracking_cname"]
    if tc["value"]:
        L.append(f"| Tracking CNAME | {s('ok')} | `{tc['host']}` → `{tc['value']}` |")
    else:
        L.append(f"| Tracking CNAME | {s('warn')} absent | `{tc['host']}` "
                 f"(expected → mailgun.org post-fix) |")
    L.append("")
    for note in f["sub_spf"]["notes"]:
        L.append(f"> SPF: {note}")
    for note in f["sub_dmarc"]["notes"]:
        L.append(f"> DMARC: {note}")
    L.append("")

    # DKIM humility note (verbatim)
    L.append("### DKIM sweep note")
    L.append("")
    L.append("> Absence across this sweep is strong but not proof — some ESPs use "
             "per-account selectors; check the ESP's own dashboard before declaring "
             "DKIM missing.")
    L.append("")

    # GHL tells
    L.append("## GHL tells")
    L.append("")
    if f["ghl_tells"]:
        for t in f["ghl_tells"]:
            L.append(f"- {s('warn')} {t}")
    else:
        L.append("- None detected.")
    L.append("")

    # Cloudflare grey-cloud warning
    if f["is_cloudflare"]:
        L.append("## Cloudflare grey-cloud warning")
        L.append("")
        L.append(f"> {s('warn')} NS = Cloudflare. All sending-domain records "
                 "(CNAME/verification) must be **DNS-only / grey cloud** — proxied "
                 "(orange-cloud) records break ESP verification.")
        L.append("")

    # Plain English
    L.append("## What this means in plain English")
    L.append("")
    L.append(plain_english(f))
    L.append("")

    # Not checked
    L.append("## Not checked (out of scope for this tool)")
    L.append("")
    L.append("- Domain/IP blacklist (RBL/DNSBL) status")
    L.append("- BIMI records")
    L.append("- MTA-STS / TLS-RPT policies")
    L.append("- DMARC aggregate-report (RUA) contents / actual pass rates")
    L.append("")

    # Verdict
    comp = sc["composite"]
    if comp >= 8:
        verdict = f"{s('ok')} Strong deliverability posture — minor gaps only."
    elif comp >= 5:
        verdict = f"{s('warn')} Partial posture — actionable gaps exist; address flagged items."
    else:
        verdict = f"{s('fail')} Weak/blank-slate posture — foundational auth records missing; high spam-placement risk."
    L.append("## Verdict")
    L.append("")
    L.append(verdict)
    L.append("")
    return "\n".join(L)


# ============================================================================
# OUTPUT + CLI
# ============================================================================
def safe_print(text):
    """Print report to stdout; on UnicodeEncodeError swap emoji for ASCII."""
    try:
        print(text)
    except UnicodeEncodeError:
        ascii_text = text
        for k in SYM:
            ascii_text = ascii_text.replace(SYM[k], SYM_ASCII[k])
        try:
            print(ascii_text)
        except UnicodeEncodeError:
            print(ascii_text.encode("ascii", "replace").decode("ascii"))


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="Read-only DNS deliverability audit (SPF/DKIM/DMARC/infra).")
    parser.add_argument("domain", help="Domain to audit, e.g. example.com")
    parser.add_argument("--subdomain", default="mail",
                        help="Sending subdomain to audit (default: mail)")
    parser.add_argument("--selectors", default="",
                        help="Extra DKIM selectors, comma-separated")
    parser.add_argument("--outdir", default=".",
                        help="Output directory (default: current dir)")
    parser.add_argument("--label", default=None,
                        help="Date label MM.DD.YY (default: today)")
    args = parser.parse_args(argv)

    label = args.label or date.today().strftime("%m.%d.%y")
    extra = [x.strip() for x in args.selectors.split(",") if x.strip()]
    outdir = Path(args.outdir)
    outdir.mkdir(parents=True, exist_ok=True)

    f, snap = run_audit(args.domain, args.subdomain, extra, label)

    domain = args.domain.strip().lower().rstrip(".")
    Domain_title = domain[:1].upper() + domain[1:]

    report_md = render_report(f, snap, domain, args.subdomain, label)

    report_path = outdir / f"{Domain_title} DNS Audit - Report - {label}.md"
    snap_path = outdir / f"{Domain_title} DNS Snapshot - Data - {label}.json"

    report_path.write_text(report_md, encoding="utf-8")
    snapshot_obj = {
        "domain": domain,
        "subdomain_audited": f"{args.subdomain}.{domain}",
        "label": label,
        "generated_utc": datetime.now(timezone.utc).isoformat(),
        "resolvers_used": sorted(snap.resolvers_used),
        "scores": f["scores"],
        "records": snap.records,
    }
    snap_path.write_text(json.dumps(snapshot_obj, indent=2, ensure_ascii=False),
                         encoding="utf-8")

    safe_print(report_md)
    safe_print(f"\n[written] {report_path}")
    safe_print(f"[written] {snap_path}")
    return 0


if __name__ == "__main__":
    # Report-only tool: never exit non-zero on audit content. Only argparse
    # usage errors (SystemExit from argparse) propagate.
    try:
        sys.exit(main())
    except SystemExit:
        raise
    except Exception as e:  # noqa: BLE001
        safe_print(f"[error] {e}")
        sys.exit(0)
