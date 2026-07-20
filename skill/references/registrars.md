# registrars.md

> **Purpose:** registrar-specific procedures for entering the dedicated-sending-domain records from `dns-records.md` — GoDaddy (battle-tested), Cloudflare, and any generic registrar — plus per-engagement-mode handling and read-back verification. **Load when:** you are about to add or edit DNS records at a client's registrar. The record *set* is registrar-agnostic; only the *host-field convention* and UI path differ.

## Responsibility legend
`[C]` Claude autonomous · `[B]` Claude drives browser (same-origin only, human logged in) · `[H]` human clicks, Claude guides + verifies via screenshot · `[A]` explicit approval gate.

## Iron rules on this page
- Claude **never types credentials**; the client or operator logs in, delegate/member access preferred.
- **Snapshot all existing DNS first** (`dns_audit.py` JSON) before touching anything.
- **Every Save is a human press, behind an approval gate `[A]`.**
- After every save, **read the record list back and diff against the plan before leaving the page.**

---

## GoDaddy (battle-tested)

**Where DNS lives:** `[B]` **My Products → (the domain) → DNS** (opens the DNS Management / records list).

**Add-record flow:** for each record — **Add** → pick Type (TXT / CNAME / MX) → fill **Name** (host) and **Value** → set **Priority = 10** for the two MX records. GoDaddy appends the domain automatically, so you enter the **relative host only**.

**Add-ALL-then-save-once rule:** **add all six records first, then Save once — do not save after each one.** Saving per-record on GoDaddy is slow and error-prone.

> **DKIM host-name-only paste gotcha (verbatim):** copy the **host/name part only** (up to the subdomain), **NOT** the full domain, or verification fails. For record 2 you enter `mailo._domainkey.<subdomain>` — not `mailo._domainkey.<subdomain>.<domain>`.

**Host-field convention:** enter `mail` — **not** `mail.example.com`. GoDaddy adds `.<domain>` for you.

**Delegate Access (no password sharing) — client does this, agency accepts:**
1. Client: **Account Settings → Delegate Access → Invite** → enters the agency's GoDaddy email, grants the appropriate access level.
2. Agency: **accepts the invitation** from their own GoDaddy login.
3. Result: the agency can manage DNS in `[B]` mode without anyone ever sharing a password. This is the preferred setup for Mode A.

---

## Cloudflare

**Where DNS lives:** `[B]` select the domain → **DNS** app (records table).

> **GREY-CLOUD RULE (do not miss this):** every sending-domain record must be **DNS-only (grey cloud)**, never proxied (orange cloud). An orange-cloud/proxied record makes verifiers resolve **Cloudflare's IPs instead of the literal target** (e.g. `mailgun.org`), so the ESP's DNS check fails even though the record "looks right." CNAME record 3 (`email.<subdomain>` → `mailgun.org`) is the usual victim — confirm its cloud icon is **grey**. MX and TXT records are DNS-only by nature, but verify.

**Member invite (no password sharing):** **Manage Account → Members → Invite** → agency email, scoped role. Agency accepts from their own login.

**TTL:** **Auto** is fine on Cloudflare — no need to set it manually.

---

## Generic registrar (any other host)

The six records are **registrar-agnostic** — only the host-field entry style changes. The single most common cross-registrar confusion is **what to type in the host/name field**: some UIs auto-append the domain (enter the relative host), some want the fully-qualified name (FQDN), some use `@` or blank for the root.

**Host-field translation table** (canonical set, illustrative domain `example.com`, subdomain `mail`):

| Record | If the UI **auto-appends** the domain, enter | If the UI wants the **FQDN**, enter |
|--------|----------------------------------------------|-------------------------------------|
| 1 SPF TXT | `mail` | `mail.example.com` |
| 2 DKIM TXT | `mailo._domainkey.mail` | `mailo._domainkey.mail.example.com` |
| 3 tracking CNAME | `email.mail` | `email.mail.example.com` |
| 4 MX (prio 10) | `mail` | `mail.example.com` |
| 5 MX (prio 10) | `mail` | `mail.example.com` |
| 6 DMARC TXT | `_dmarc.mail` | `_dmarc.mail.example.com` |

Root-level records (only if a mailbox path from `dns-records.md` §4 adds them): a root SPF/DMARC uses `@` **or** blank for the auto-append style, or the bare `example.com` for the FQDN style.

**Quick test to tell which style a UI uses:** type a host and look at the preview/confirmation the registrar shows. If it echoes back `mail.example.com` after you typed `mail`, it auto-appends — use the left column. If it shows `mail.example.com.example.com`, you doubled it — switch to typing `mail` and it will be correct, or the UI wants the FQDN and you should use the right column.

**TTL guidance:** default / 1 hour is fine everywhere; do not over-tune TTL.

**TXT quoting:** if the registrar validates "this value looks like a domain" and balks at a TXT paste, **only use quotes if the UI adds them itself** — do not wrap the value in quotes manually unless the registrar's own examples show quotes.

---

## Per-engagement-mode notes

Engagement mode is set at intake (see the skill's intake step):

- **Mode A — delegate/member access.** Claude may drive navigation and pre-fill fields on these **same-origin registrar pages** `[B]`; the **human presses Save** `[H]` `[A]`. Fastest, safest for the agency.
- **Mode B — Zoom / client drives (pane blind).** Claude cannot see or drive the client's screen. Give **read-aloud numbered steps** that work when spoken; the **client screenshots each screen BEFORE saving** so Claude can diff the entries against the plan, then approve the save `[A]`.
- **Mode C — async doc.** This file's steps get **compiled into the generated instruction doc** the client executes alone. Include the host-field translation table and the read-back step in that doc.

---

## Read-back verification (all modes)

After Save, **re-view the records list and diff every entry against the plan before leaving the page**: type, host, value, and priority (10 on both MX). Catching a typo here costs seconds; catching it after a failed GHL Verify costs a propagation cycle.

## 2FA note

Registrar logins commonly trigger **two-factor authentication (2FA)** — a one-time code to the **account owner's** phone. Budget time for this in Modes A/B (the owner must be reachable). **Never screenshot or transcribe a 2FA code.**
