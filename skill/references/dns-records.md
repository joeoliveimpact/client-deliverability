# dns-records.md

> **Purpose:** the canonical DNS record set for a GHL dedicated sending domain, the SPF merge rules, the mailbox decision tree, the rollback sheet template, and the DMARC ladder. **Load when:** planning or reconciling any DNS change during a deliverability engagement. All values are parameterized — substitute the client's real `<domain>` / `<subdomain>` before entering anything at a registrar.

## Responsibility legend (skill-wide)
`[C]` Claude autonomous · `[B]` Claude drives browser (same-origin only, human already logged in) · `[H]` human clicks, Claude guides + verifies via screenshot · `[A]` explicit approval gate.

## Iron rules (apply to everything in this file)
- Claude **NEVER** types credentials. The client (or the operator) logs in; delegate/member access is preferred over anyone reading a password aloud.
- **Snapshot ALL existing DNS before any change.** The audit script's JSON output *is* the snapshot — run `python dns_audit.py <domain> --subdomain <sub>` and keep the file. Nothing gets changed until that snapshot exists.
- **Every DNS save is pressed by a human, after an explicit approval gate `[A]`.**
- **Never advance DMARC past `p=none` in an initial engagement.**

---

## 1. The canonical dedicated-sending-domain record set

Plain English: GHL sends your email through Mailgun (its email delivery partner). For your own domain to be trusted, you add six small DNS records that tell the world "GHL/Mailgun is allowed to send as me, and here's how to prove it." Five of the six are the **same for every GHL account** (platform constants). Only the DKIM key (record 2) is generated uniquely for the client's account and must be copied off their GHL screen.

Sending subdomain used throughout: `<subdomain>.<domain>` (default `mail.<domain>`; `send.<domain>` is the fallback if `mail` is taken). Host-field values below are shown **as typed at the registrar** (relative host, no trailing domain) — see `registrars.md` for the per-registrar host-field translation.

| # | Type | Host / Name (as entered) | Value | Priority | Origin |
|---|------|--------------------------|-------|----------|--------|
| 1 | TXT | `<subdomain>` | `v=spf1 include:spf.leadconnectorhq.com include:mailgun.org ~all` | — | **Universal** GHL/Mailgun SPF |
| 2 | TXT | `mailo._domainkey.<subdomain>` | **GHL-GENERATED-PER-ACCOUNT — copy the DKIM public key verbatim from the client's GHL dedicated-domain screen.** Not reconstructible. | — | Per-account |
| 3 | CNAME | `email.<subdomain>` | `mailgun.org` | — | **Universal** (tracking CNAME) |
| 4 | MX | `<subdomain>` | `mxa.mailgun.org` | 10 | **Universal** Mailgun MX |
| 5 | MX | `<subdomain>` | `mxb.mailgun.org` | 10 | **Universal** Mailgun MX (both required) |
| 6 | TXT | `_dmarc.<subdomain>` | `v=DMARC1;p=none;` | — | Subdomain DMARC at `p=none` (ladder rule) |

**Both MX records (4 and 5) are required** — they route replies to your sending subdomain back into GHL. Priority 10 on both.

Illustrative (with `example.com`, subdomain `mail`): record 1 host = `mail`, record 2 host = `mailo._domainkey.mail`, record 3 host = `email.mail`, record 6 host = `_dmarc.mail`.

Expected end state after the registrar entry + GHL Verify: domain shows **Active + SSL Issued**, GHL auto-warmup **Stage 1**.

---

## 2. Root-domain SPF patterns and the merge rule

The records above live on the **sending subdomain**. The **root domain's** SPF is separate — you touch it only if the client also sends "real" mailbox mail (Google Workspace, Microsoft 365, etc.) from the root.

**Root SPF patterns (illustrative):**
- Google Workspace root: `v=spf1 include:_spf.google.com ~all`
- Microsoft 365 variant: `v=spf1 include:spf.protection.outlook.com ~all`

**THE MERGE RULE (most dangerous SPF mistake):** a domain may have **exactly one** SPF record. If a sender needs adding, **merge its `include:` into the existing `v=spf1` line — never add a second `v=spf1` TXT record.** Two SPF records = SPF **PermError**, and then *all* mail from that domain fails authentication. Example of a correct merge (Workspace + a second sender): `v=spf1 include:_spf.google.com include:othersender.example.com ~all`.

**Dead-include (NXDOMAIN) cleanup lesson:** an SPF `include:` that points at a hostname which no longer resolves (NXDOMAIN) counts against you and can trigger PermError. When auditing, remove stale includes left behind by a former ESP.
- Illustrative before (broken): `v=spf1 include:_spf.google.com include:dc-xxxx._spfm.example.com ~all` (second include is dead)
- Illustrative after (clean): `v=spf1 include:_spf.google.com ~all`

**10-DNS-lookup limit:** SPF evaluation is capped at 10 DNS lookups; each `include:` (and some mechanisms) consumes lookups. Overrunning the cap = PermError. Keep includes minimal; every merge should be checked against this ceiling.

**ESP-selector sweep caveat (audit guidance):** when checking whether DKIM exists, sweep ESP selectors *broadly* (e.g. `default`, `google`, `mailo`, `mg`, `k1`, `k2`, `selector1`, `selector2`, `smtp`, and ESP-specific ones like `acdkim1`/`acdkim2`). **Absence across the sweep is strong evidence but not proof** — some ESPs use per-account selectors and a return-path subdomain. Check the ESP dashboard before declaring "DKIM missing."

---

## 3. Google Workspace DKIM procedure

Use **only** when the client has, or is getting, Google Workspace and wants authenticated mail from the **root** mailbox.

- Selector: `google` · Key size: **2048-bit**
- Path: **Google Admin console → Apps → Google Workspace → Gmail → Authenticate email → Generate new record** (`[H]` in the client's admin; `[B]` if delegate access covers the admin console).
- Google outputs a TXT record with host `google._domainkey` and a Google-generated value (per-account). Add it at the DNS host `[A]` → human saves `[H]`.
- Back in Google Admin, click **Start Authentication**. Status moves to "Authenticating email," then to authenticated once DNS propagates.

---

## 4. Mailbox decision tree (runs whenever the root has NO MX — BLOCKING)

**Trigger:** the audit shows the root `<domain>` has **no MX records**. Resolve this **before entering any DNS**, because it changes which records you add and which "From" address the client can use. Plain English: MX records are what let a domain *receive* email. No MX = no real inbox on that domain yet, so we must decide where replies will land.

### Path ① — RECOMMENDED for GHL-only clients: send from the subdomain
- **What:** send as `<subdomain>.<domain>` (e.g. `mail.example.com`). The Mailgun **MX records (4 & 5) route replies into GHL Conversations.**
- **Cost:** zero.
- **Records:** exactly the canonical 6-record set above. Nothing on the root.
- **Caveat (tell the client):** the "From" address shows the subdomain (`something@mail.example.com`), and the client **must watch GHL Conversations** for replies — replies do not land in a normal inbox.

### Path ② — Google Workspace on the root (~$7/user/mo): real mailbox, best long-term
- **What:** the client gets a real inbox at `@<domain>`; mail can send from the bare root.
- **Records added (delta on top of the canonical set):** root **MX** (Google's `aspmx.l.google.com` set), root **SPF** including `_spf.google.com` (merge per §2), and the **`google` DKIM** TXT from §3.
- **Best long-term** — the client owns a proper mailbox and root-domain authentication.

### Path ③ — Root-"From" via GHL LC-Email reply routing (only if the client insists)
- **What:** the client wants the "From" to read as the bare root **without** buying Workspace. GHL's LC-Email reply routing can carry replies back into GHL.
- **Trade-off:** more moving parts and more that can silently break; only choose when the client refuses both ① and ②. Record deltas depend on the GHL LC-Email configuration shown at setup — reconcile against what GHL displays, do not assume.

> Present ①/②/③ as options with the cost + caveat for each and let the client choose. Do not pick for them (Intent Clarification).

---

## 5. Rollback sheet template (deliver with the record-set doc)

Every engagement hands the client a rollback sheet so any change is reversible. Fill the table with **only the records you ADDED**:

```
ROLLBACK SHEET — <domain> — <MM.DD.YY>

Records ADDED during this engagement:
| # | Type  | Host / Name              | Value                          |
|---|-------|--------------------------|--------------------------------|
| 1 | TXT   | <subdomain>              | v=spf1 include:...             |
| 2 | TXT   | mailo._domainkey.<sub>   | <DKIM key>                     |
| 3 | CNAME | email.<subdomain>        | mailgun.org                    |
| 4 | MX    | <subdomain> (prio 10)    | mxa.mailgun.org                |
| 5 | MX    | <subdomain> (prio 10)    | mxb.mailgun.org                |
| 6 | TXT   | _dmarc.<subdomain>       | v=DMARC1;p=none;               |

To undo: delete these N additions.
Every record that existed BEFORE this engagement is captured in the
snapshot JSON: <snapshot-filename>.json
Nothing pre-existing was modified unless it is explicitly listed above.
```

If §2 required editing an existing root SPF record, that edit **must** be listed here with its exact before-value (from the snapshot JSON) so it can be restored.

---

## 6. DMARC ladder

Plain English: DMARC tells inbox providers what to do with mail that fails your checks. You climb the ladder slowly so you never accidentally block your own legitimate mail.

1. **`p=none`** (monitor only) — where every engagement starts and stays. Record: `v=DMARC1;p=none;` at host `_dmarc.<subdomain>`.
2. After **2–4 weeks of clean reports**, step to **`p=quarantine`**. **Never done inside the initial engagement** — this is a later, separate decision.
3. Only after `p=quarantine` has run clean for **30+ days** does anyone consider `p=reject`. **Never `p=reject` during an engagement.**

**External-rua authorization rule:** if you point DMARC aggregate reports (`rua=`) at a **different** domain than the one being protected, that receiving domain must publish an authorization record — `<clientdomain>._report._dmarc.<rua-domain>` — or the report receiver **silently drops your reports** and you get nothing. Verify this record exists whenever `rua=` crosses domains.

**Free, no-credit-card DMARC dashboards** (candidates for the client to receive reports without cost): **EasyDMARC**, **URIports**. (Note: some dashboards, e.g. Postmark's, require a credit card — prefer the no-CC options for clients.)
