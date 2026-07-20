# verification.md

> **Purpose:** the end-to-end verification sequence that proves a dedicated sending domain is authenticated and inboxing — DNS re-audit, GHL Verify, mail-tester, and Gmail "Show original" — plus a what-if triage table. **Load when:** confirming a setup is complete, or diagnosing why authentication still fails.

## Responsibility legend
`[C]` Claude autonomous · `[B]` Claude drives browser (same-origin only, human logged in) · `[H]` human clicks, Claude guides + verifies via screenshot · `[A]` explicit approval gate.

---

## The verification sequence (run in order)

### (1) Re-run the DNS audit `[C]`
`python dns_audit.py <domain> --subdomain <sub>`

- **All planned records must resolve AND match the plan verbatim** (host, value, priority). Diff against `dns-records.md` and the rollback sheet.
- **Propagation notes (never promise a time):**
  - **New** records often resolve in **minutes**.
  - **Changed** records honor the **old TTL** — can take up to **24–48h** to fully update.
  - Say "usually minutes for new records, up to a day or two for changed ones" — never a guaranteed clock time.

### (2) GHL Verify `[H]`
- Human clicks **Verify** in GHL; screenshot **every record green**, then screenshot **Active + SSL Issued**.
- Don't hammer Verify on failure (cached negatives — see `ghl-walkthrough.md`).

### (3) mail-tester `[H]` — target **9+/10**
mail-tester.com **blocks automation (HTTP 403)** on its homepage, so the human drives it:
1. Human opens **mail-tester.com** and **copies the fresh test address** it shows.
2. **Use a FRESH address for EVERY test** — the address is single-use, and the **free tier caps daily tests**. **Budget a max of ~2 tests per session** — fix *everything* report #1 flags **before** burning test #2.
3. Human sends a **GHL test email** to that address.
4. Then **either**: paste the **report URL** (Claude attempts to fetch the report *page* — it's often fetchable even when the homepage 403s), **or** paste the **score + flags as text** for Claude to read.
- **Target: 9+/10.** Below that, work the flags before sending to any real recipient.

### (4) Gmail "Show original" `[H]` — the real-world inbox proof
1. Human sends a test to a **real Gmail** address.
2. Open the message → **three-dot menu → Show original** → **screenshot** it.
3. Claude checks the screenshot for:
   - **SPF = PASS**
   - **DKIM = PASS**
   - **DMARC = PASS**
   - **Alignment** — the `header.from` domain **matches the authenticated (DKIM/return-path) domain**. All three can say PASS while alignment still fails; this line is what catches a "From domain mismatch."
   - **Landed in Primary** — not Spam, not Promotions.
- **Outlook** secondary check if a live Outlook address is available (same idea; Outlook's headers view).

---

## What-if triage table

| Symptom | Most likely cause | First action |
|---------|-------------------|--------------|
| **SPF fail** | Wrong host on the SPF record, or a merge/second-`v=spf1` problem | Re-run `dns_audit.py`; check for a duplicate SPF record and correct host (`dns-records.md` §2 merge rule) |
| **DKIM fail** | Host-name-only paste gotcha (full domain pasted instead of host part), or not yet propagated | Re-check record 2 host = `mailo._domainkey.<subdomain>` (no trailing domain); if host is right, wait for propagation |
| **DMARC fail while SPF + DKIM PASS** | **Alignment** issue — the "From" domain doesn't match the authenticated domain | Confirm the send is from the authenticated `<subdomain>.<domain>`, not a different From; fix the From/return-path alignment |
| **mail-tester flags CONTENT** (not auth) | Copy/formatting issue — **separate from authentication** | Fix the email copy (links, spammy words, HTML weight); do not touch DNS for this |

**Key distinction:** authentication problems (SPF/DKIM/DMARC/alignment) are DNS/config fixes. **Content flags are a copy problem** and are handled separately — never chase a content flag by editing DNS.

---

## Per-engagement-mode notes

- **Mode B (Zoom / client drives):** **all screenshots come from the client** — the mail-tester report, the GHL Verify green state, and the Gmail "Show original" view. Claude reads and diffs each; guide the client through exactly where to click.
- **Mode C (async doc):** the client runs this whole sequence from an **emailed checklist** compiled from this file — include the fresh-address rule, the 9+/10 target, and the Gmail SPF/DKIM/DMARC/alignment/Primary checks in that doc.
