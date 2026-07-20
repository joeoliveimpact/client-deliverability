# intake.md — Phase 0: intake, audit, and per-client state

> **Purpose:** everything needed to open a new client engagement — the questions to ask, the plain-English scope note to send, the `CLIENT.md` state file that anchors every future session, and the Phase 0 procedure.
> **When loaded:** at the very start of a new client engagement, and again at the top of every resumed session (read `CLIENT.md` first).

---

## 1. Intake question checklist

Ask these conversationally — this is a conversation, not a form. Record every answer in `CLIENT.md` under `## Facts`. Where an answer looks incomplete or risky, the **flag** column tells you what to watch for.

| Ask about | Why it matters / what to flag |
|---|---|
| **Client name + domain** | The domain is the subject of the whole engagement. Confirm exact spelling. |
| **Who owns the registrar login** (the account where DNS records live) — and is delegate access possible? | Determines engagement mode. Delegate access (client adds you as a user) = smoothest. If not, you drive via screen-share or an instruction doc. |
| **GHL URL as the client sees it** — is it whitelabelled? (GHL = GoHighLevel, the platform sending the mail. Whitelabel = the agency rebrands the login screen, so it may not say "GoHighLevel" anywhere.) Do they pay HighLevel directly, or another agency? | You need the exact login URL and branded name. If another agency owns the GHL account, that agency may need to make changes — flag as a dependency. |
| **Current From address they send with** | **FLAG hard if @gmail.com / @yahoo.com / any free mailbox:** you cannot pass DMARC alignment (the check that the visible From domain matches the authenticated domain) on a domain the client does not control. Moving the From address onto their own domain is part of this engagement — and warn them: recipients who recognize the old Gmail address may not recognize the new one at first (a temporary recognition dip). |
| **Does a mailbox exist on the domain?** (Do they actually receive mail at `@domain`?) | If nobody reads replies at the domain, warmup email 1 (which asks for replies) has nowhere to land. Decide the path: use an existing mailbox, create one, or route replies to a monitored address. |
| **What ELSE sends email as `@domain`?** (website contact forms, invoicing tools, booking/calendar tools, an old ESP) | **Treat the answer as incomplete on purpose.** Clients forget half their senders. The audit's DKIM/SPF sweep is ground truth — this question just primes it. |
| **List: size, source(s), age, last campaign date** | Drives tier sizing and warmup ramp. An old list needs the rank-then-cut approach (see `warmup.md`). |
| **Known duplicates? Cold-scraped contacts in GHL?** | Duplicates cause the same person to get warmup mail 2–3× → spam complaints from the best contacts. Cold-scraped contacts are the highest complaint risk. Both handled in `warmup.md`. |
| **Engagement mode (A / B / C)** | **A** = delegate access (you drive the registrar browser). **B** = Zoom / client drives (your browser pane is blind — you verify from client screenshots). **C** = async instruction doc the client follows on their own time. |
| **Preferred sending subdomain?** | Default `mail.` (e.g. `mail.<domain>`). `send.` also common. Never send from the root domain — it protects the root's reputation. |

---

## 2. Plain-English scope note (send to client before any work)

Fill the placeholders, send it in whatever channel the client uses, and **save a copy in the client folder** — this is the paper trail, not legal advice.

> **What we're doing to `<domain>`**
>
> We're going to add **`<N>` DNS records** to your domain. DNS records are the internet's address book — these particular ones prove to Gmail and Outlook that email from `<domain>` is really you, so it lands in the inbox instead of spam.
>
> - We are **adding** records. We are **not changing or deleting** anything that's already there, unless we list it for you first and you approve it.
> - You'll get an **undo sheet** — a before/after of every record — so any change can be reversed in minutes.
> - **You (or we, only with your written OK) press every "save."** Nothing goes live without your say-so.
>
> Reply "approved" and we'll begin.

*Keep this paragraph as the record that consent was given. Note the date and channel in `CLIENT.md` under `## Approvals log`.*

---

## 3. CLIENT.md template (copy-paste skeleton)

Create this at `output/clients/<domain>/CLIENT.md` at the start of Phase 0. Every field is a placeholder — fill as answers come in. This file is the single source of truth for the engagement.

```markdown
# Client: <name> — <domain>

## Facts
- Registrar / DNS host: <registrar> (nameservers: <ns pattern>)
- GHL URL + whitelabel name: <url> — branded as "<whitelabel name>" / not whitelabelled
- GHL plan tier: <plan>
- Pays HighLevel directly / via <agency>: <answer>
- Engagement mode: A (delegate) / B (Zoom-drive) / C (async doc)
- Mailbox situation + chosen path: <exists? / creating / routing replies to <address>>
- Sending subdomain: mail.<domain>  (default)
- Current From address: <address>  [FLAG if free mailbox]
- Other senders on domain: <forms / invoicing / booking / old ESP — audit confirms>
- List summary: <size> contacts · source(s): <...> · age: <...> · last campaign: <MM.DD.YY>

## Phase status
| # | Phase | Status | Date | Notes |
|---|-------|--------|------|-------|
| 0 | Intake + audit | | | |
| 1 | Record set + approval | | | |
| 2 | GHL dedicated domain | | | |
| 3 | Registrar entry | | | |
| 4 | Propagation wait | | | |
| 5 | Verification | | | |
| 6 | Tiering + warmup | | | |
| 7 | Client report | | | |

## Approvals log
- <MM.DD.YY> — <what was approved> — <channel: email / Slack / Zoom verbal>

## Waiting on
- <blocker, e.g. "client to add delegate access" / "propagation, recheck MM.DD.YY">

## Next action
<single imperative line — the resume anchor. e.g. "Run dns_audit.py and walk client through score.">

## Session log
- <MM.DD.YY> — <what happened this session>
```

**Status values for the phase table:** blank = not started · `WIP` = in progress · `✅` = done · `BLOCKED` = waiting on something (name it in `## Waiting on`).

---

## 4. Resume protocol (how sessions chain together)

- **Every session start:** read `CLIENT.md` *first*, before doing anything else. It tells you where you are.
- **Update it after every substantive step** — don't batch updates to the end.
- **The last act of any session** is to rewrite the `## Next action` line so the next session knows exactly where to pick up.
- **OneDrive caveat — always Read before Edit.** This workspace syncs through OneDrive, which can lag. Reading immediately before editing guarantees you're editing the current version, not a stale local copy.

---

## 5. Phase 0 procedure

1. **Ask the intake questions** (§1), conversationally. Record answers in `CLIENT.md` → `## Facts`.
2. **Create the client folder:** `output/clients/<domain>/` with `CLIENT.md` (from the §3 template) and an empty `screenshots/` subfolder.
3. **Run the audit script:**
   `scripts/dns_audit.py <domain> --subdomain mail --outdir output/clients/<domain>/`
   It produces a scored report + a snapshot JSON of the domain's current DNS. **Save the snapshot** — it's the "before" state for the undo sheet and the client report.
4. **Walk the client through the scored report in plain English.** Translate every ✅/⚠️/❌ row: what it means, why it matters, what happens if it's left broken. Do not dump the raw table on them — narrate it.
5. **Send the scope note (§2)** and log approval before touching any records.

> **Audit sweep caution — bake this into how you read the report:** absence of a DKIM selector across the sweep is strong evidence, but *not proof*. Some email providers (ESPs) use per-account selectors the sweep won't guess. Before you tell a client "you have no DKIM," confirm against their ESP dashboard. A real engagement was misdiagnosed as "no DKIM" when the domain was in fact a fully authenticated sender through an ESP the sweep didn't check.
