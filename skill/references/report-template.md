# report-template.md — Phase 7: client-facing deliverable

> **Purpose:** the skeleton for the report handed to the client at the end of the engagement. Plain-English-first; it doubles as the artifact the client shows *their* stakeholders, so the win has to be legible to a non-technical reader.
> **When loaded:** Phase 7, after verification passes. Save the filled report to `output/clients/<domain>/<Domain> Deliverability - Client Report - MM.DD.YY.md`.

<!--
GUIDANCE TO CLAUDE — read before filling:
- Fill EVERY <placeholder>. A leftover <placeholder> in a client-facing doc is a credibility hit.
- Keep jargon glossed: first use of any technical term gets a one-line plain-English gloss.
- This report is the artifact the client forwards to their boss / partner / their own clients. Make the win obvious to someone who has never heard of SPF.
- Screenshots: cropped authentication shots ONLY (the PASS/PASS/PASS lines). NEVER include a shot showing contact data, list names, or email addresses. Those stay in the client folder, never in the report.
- Date format MM.DD.YY everywhere.
-->

---

# `<Domain>` — Deliverability Report
**Prepared for `<client name>` · `<MM.DD.YY>`**

## What was broken

In plain English: `<1–2 sentences — e.g. "Your email couldn't prove it was really you, so Gmail and Outlook were sending it to spam.">`

Here's what we found when we checked your domain's email settings (its "DNS records" — the internet's address book entries that vouch for your mail):

| Record | Status | Value |
|---|---|---|
| MX | `<✅/⚠️/❌>` `<plain note>` | `<value>` |
| SPF | `<✅/⚠️/❌>` `<plain note>` | `<value>` |
| DKIM | `<✅/⚠️/❌>` `<plain note>` | `<value>` |
| DMARC | `<✅/⚠️/❌>` `<plain note>` | `<value>` |

*Legend: ✅ working · ⚠️ weak or incomplete · ❌ missing or broken.*

**Diagnosis:** `<one short paragraph translating the table — what the ❌/⚠️ rows meant for the client's inbox placement.>`

## What we changed

We **added** the records below. We did **not** change or delete anything that was already there, except where noted.

| Record | Before | After |
|---|---|---|
| SPF | `<before>` | `<after>` |
| DKIM | `<before / none>` | `<after — authenticated>` |
| DMARC | `<before>` | `<after>` |
| `<other>` | `<before>` | `<after>` |

**Rollback:** your undo sheet was delivered separately — every record can be reversed in minutes. Nothing pre-existing was modified unless it's listed above.

## Proof it works

- **mail-tester.com score:** `<X>/10` (10 = perfect; anything 9+ means inboxes trust your mail).
- **Gmail "Show original" check:** SPF **PASS** · DKIM **PASS** · DMARC **PASS** — and your test email landed in the **Primary** inbox, not spam or Promotions.
- Screenshots below (authentication lines only — no contact data):
  `<cropped screenshot: Gmail Show-original PASS/PASS/PASS>`

*(Plain English: those three PASS lines are Gmail confirming your mail is genuinely from you and hasn't been tampered with. That's what gets you out of the spam folder.)*

## Your warmup schedule

We don't blast your whole list on day one. We start small and scale up over about two weeks so the mailboxes learn to trust your new sending domain gradually.

| Day | Who | Approx. count |
|---|---|---|
| 1 | your most engaged contacts | `<10–20>` |
| 2–3 | next tier | `<~20/day>` |
| 4 | pause — read replies | 0 |
| 5–8 | wider list | `<ramp up>` |
| ~2 weeks | full list | full |

**Why ramping matters:** a brand-new sending domain has no reputation yet, so sending to everyone at once looks like spam to Gmail. Starting small and growing steadily builds trust the way a real person's inbox would.

## What happens next

- **DMARC upgrade path.** Right now your DMARC is set to `p=none` — "monitor only" — which watches without affecting delivery. After **2–4 weeks of clean reports**, we step it up to `p=quarantine` (suspicious mail goes to spam), and later, once that's stable for 30+ days, optionally `p=reject`. We never jump straight to the strict setting — that's how legitimate mail gets blocked. This is a natural follow-on to keep tightening your protection.
- **Monitoring.** We recommend a free DMARC report dashboard so you can see who's sending as your domain. `<name the tool you set up, or note it's a follow-up>`

## Care and feeding

A few things to keep your inbox placement healthy:

- **Don't add another SPF record** without merging it into the existing one — a domain may only have one SPF record, and a second one breaks both.
- **Don't blast cold or purchased lists** from the new domain — cold contacts complain, and complaints undo everything we just built.
- **Watch your replies.** Replies are the strongest signal that your mail is wanted; a mailbox you actually read keeps deliverability strong.

---

*`<agency branding placeholder — default plain: "Prepared by <your name / agency>.">`*
