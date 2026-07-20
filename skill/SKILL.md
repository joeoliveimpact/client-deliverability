---
name: client-deliverability
description: Per-client GoHighLevel email-deliverability engagement — DNS audit, dedicated sending domain setup, browser-guided registrar work, verification, list tiering + warmup, client-facing report. Use when the operator says "new deliverability client", "audit <domain>", "resume <client/domain>", "deliverability for <client>", or names a client domain with email/DNS/spam problems. Resumable across sessions via output/clients/<domain>/CLIENT.md. Clients run their OWN GHL accounts (no MCP access) — all GHL work is browser-guided.
---

# client-deliverability — per-client engagement orchestrator

## First action, always

1. Identify the client domain from the request.
2. Check `output/clients/<domain>/CLIENT.md` (Read — never assume; OneDrive can lag, always Read before Edit).
   - **Exists** → resume: announce current phase, read "Waiting on" + "Next action", continue from there. Re-ask NOTHING already in Facts.
   - **Missing** → new engagement: load `references/intake.md`, run Phase 0.

## Responsibility legend (used in every reference)

| Tag | Meaning |
|---|---|
| `[C]` | Claude autonomous (read-only analysis, doc generation, DNS queries) |
| `[B]` | Claude drives the in-app browser — same-origin pages only, human already logged in |
| `[H]` | Human clicks — Claude guides step-by-step, verifies via screenshot |
| `[A]` | Explicit approval gate — nothing proceeds without a recorded yes |

## Phase map

| # | Phase | Load | Mode |
|---|---|---|---|
| 0 | Intake + read-only audit (`scripts/dns_audit.py`) | `references/intake.md` | `[C]` |
| 1 | Record set + mailbox decision + rollback sheet → client sign-off | `references/dns-records.md` | `[C][A]` |
| 2 | GHL dedicated sending domain (iframe = human-only) | `references/ghl-walkthrough.md` | `[H]` |
| 3 | Registrar entry (human presses every Save) | `references/registrars.md` | `[B][H][A]` |
| 4 | Propagation wait — designed session boundary | — | write state, end session |
| 5 | Verification (re-audit, GHL Verify, mail-tester, Gmail Show original) | `references/verification.md` | `[C][H]` |
| 6 | List tiering + warmup ramp + copy | `references/warmup.md` | `[C][H][A]` |
| 7 | Client-facing report | `references/report-template.md` | `[C]` |

Run `dns_audit.py` like:
```
python ".claude/skills/client-deliverability/scripts/dns_audit.py" <domain> --subdomain mail --outdir "output/clients/<domain>"
```
(Quote paths — this workspace path contains spaces.)

## Iron rules (non-negotiable, every session)

1. **Claude NEVER types credentials.** The client or operator logs in themselves. Prefer no-password-sharing access: GoDaddy Delegate Access, Cloudflare member invite.
2. **GHL Email Services is a cross-origin iframe** (`ghl-isv-app-prod.leadconnectorhq.com`) — browser automation cannot click inside it. All GHL clicks are `[H]`; screenshots DO capture it, so verify visually.
3. **Every DNS/live-infra change is `[A]`-gated and human-saved.** Approval recorded in CLIENT.md (date + channel) before the save happens.
4. **Snapshot before change.** The audit script's JSON snapshot is the rollback source of truth; the rollback sheet is delivered TO the client with the record plan.
5. **DMARC stays `p=none` during an initial engagement.** Quarantine is a follow-up after 2–4 clean weeks; reject is never proposed.
6. **One SPF record per zone, ever.** Merge includes; never add a second `v=spf1` TXT.
7. **Warmup sends target the explicit `warmup-tier-*` tag only**, after a duplicate check, with human count-confirmation. Never a smart list, never "all contacts".
8. **Screenshots containing contact data stay in `output/clients/<domain>/screenshots/`.** Client report uses cropped auth shots only.
9. **Absence in the DKIM sweep is not proof of absence** — check the ESP's own dashboard before declaring DKIM missing.

## State protocol

- `output/clients/<domain>/CLIENT.md` is the single resume anchor (template in `references/intake.md`).
- Update it after every substantive step. The **last act of every session** is rewriting its "Next action" line (one imperative sentence) and "Waiting on".
- Dated deliverables in the client folder follow `[TOPIC] - [Type] - [MM.DD.YY].ext`.
- Approvals log: what was approved, when, via what channel.

## Engagement modes (chosen at intake, recorded in Facts)

- **A — Delegate access:** everything on the operator's machine; browser pane fully usable on registrar pages.
- **B — Zoom, client drives:** the browser pane is BLIND (it shows the operator's machine, not the client's screen). Click-paths must work read aloud; all verification artifacts are client-supplied screenshots.
- **C — Async:** compile the relevant reference steps into a self-contained instruction doc; verification = `dns_audit.py` + emailed screenshots. Highest error rate — bold the DKIM host gotcha.

## Live-session readiness checklist (run before any client is watching)

- [ ] Browser pane origins pre-approved (registrar, GHL/whitelabel URL, dns.google)
- [ ] `dns_audit.py` re-run same day — audit current, no drift since planning
- [ ] Record-set doc + rollback sheet open and matching the audit
- [ ] Engagement mode confirmed with the client
- [ ] If no mailbox on the domain: mailbox decision is agenda item #1
- [ ] CLIENT.md "Next action" matches what this session is about to do
