# client-deliverability

A Claude Code skill that walks a GoHighLevel account from "our email goes to spam" to a verified, authenticated dedicated sending domain — then warms it up without torching the sender reputation.

Built from a real, executed engagement: audit → dedicated sending domain → SPF/DKIM/DMARC → verification → list tiering → warmup ramp → client report.

---

## What it actually does

| Phase | What happens | Who does it |
|---|---|---|
| 0 | Intake + read-only DNS audit (scored report + rollback snapshot) | Claude, automatic |
| 1 | Exact record set, mailbox decision, rollback sheet → sign-off | Claude drafts, human approves |
| 2 | Create the dedicated sending domain in GoHighLevel | Human clicks, Claude guides |
| 3 | Enter the records at the registrar | Human saves, Claude verifies |
| 4 | Propagation wait (24–48h) — the engagement pauses here | — |
| 5 | Verify: re-audit, GHL Verify, mail-tester, Gmail "Show original" | Claude + human |
| 6 | Tier the contact list, plan the warmup ramp, draft email 1 | Claude drafts, human sends |
| 7 | Client-facing before/after report | Claude |

Engagements span multiple sessions. State lives in `output/clients/<domain>/CLIENT.md` — say "resume `<domain>`" and it picks up exactly where it stopped.

---

## Install

Clone into your project's skills directory:

```bash
git clone https://github.com/joeoliveimpact/client-deliverability.git
mkdir -p .claude/skills
cp -r client-deliverability/skill .claude/skills/client-deliverability
```

Restart Claude Code. Confirm it loaded by asking: `what skills do you have?`

**Requires:** Claude Code, Python 3.8+ (standard library only — no `pip install`, no dependencies, no API keys).

---

## Use it

Start an engagement:

```
new deliverability client — <name>, <domain>
```

Just want the audit (read-only, safe on any domain you own):

```
audit <domain>
```

Or run the audit directly, no Claude involved:

```bash
python skill/scripts/dns_audit.py yourdomain.com --subdomain mail
```

That writes two files: a scored markdown report (0–10, graded on SPF / DKIM / DMARC / infrastructure) and a JSON snapshot of every DNS record found — which doubles as your rollback reference if anything later goes wrong.

Resume a paused engagement:

```
resume <domain>
```

---

## What the audit checks

- **Registrar detection** from nameservers (GoDaddy, Cloudflare, Namecheap, Route53, Wix, Squarespace, Google)
- **SPF** — multiple-record PermError, recursive 10-lookup limit, dead/NXDOMAIN includes, `~all` vs `+all` posture
- **DKIM** — sweeps ~35 known ESP selectors across root and sending subdomain
- **DMARC** — policy parse plus the external-reporting authorization record most tools miss (without it, your DMARC reports are silently discarded)
- **Infrastructure** — MX and mailbox detection, GoHighLevel hosting tells, sending-subdomain occupancy, Cloudflare proxy warnings

Not checked: blacklists, BIMI, MTA-STS/TLS-RPT, DMARC aggregate report contents.

---

## Safety model

This skill touches production DNS for real businesses. It is built to be boring about it:

- **Claude never types credentials.** The account owner logs in. Delegate access (GoDaddy) and member invites (Cloudflare) are preferred over anyone reading a password out loud.
- **Every DNS change is approval-gated and human-saved.** Claude drafts and verifies; a person presses Save.
- **Snapshot before change.** The audit's JSON capture plus a written rollback sheet go to the client before anything is touched.
- **DMARC never jumps to `p=reject`.** Engagements start and stay at `p=none`; `p=quarantine` is a follow-up after weeks of clean reports.
- **One SPF record per zone.** Includes get merged, never appended as a second record — that mistake breaks all mail from the domain.
- **Warmup sends target an explicit tag only**, after a duplicate check, with human count-confirmation.

---

## Known constraints

- **GoHighLevel's Email Services screen is a cross-origin iframe.** Browser automation cannot click inside it. The human clicks; Claude guides step-by-step and verifies from screenshots.
- **GHL login can fail inside embedded/automated browsers** (bot detection). Log into GHL in a normal Chrome window and work from there.
- **mail-tester.com blocks automated requests.** A human opens it and copies the test address.
- **The dedicated sending domain feature is plan-gated**, and whitelabel resellers can lock it entirely. If the tab isn't there, that's a conversation with whoever sells them GHL — not something to work around.

---

## License

All rights reserved. Published for evaluation and client use. Ask before redistributing or repackaging.
