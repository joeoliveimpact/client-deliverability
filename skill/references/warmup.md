# warmup.md — Phase 6: tiering, warmup ramp, and send copy

> **Purpose:** how to turn a raw GHL contact export into ranked warmup tiers, the GHL-specific traps to clear before any send, the ramp schedule, the email-1 copy rules, and the pre-send checklist.
> **When loaded:** Phase 6, after the domain verifies green (Phase 5). No script — GHL export columns vary by account, so Claude applies these rules by hand to whatever columns exist.

---

## 1. Tiering rules (applied by hand to a GHL contact-export CSV)

GHL exports don't have stable columns — map whatever the account gives you (open/click dates, tags, created date, bounce flags) onto these rules. If a signal isn't in the export, skip its points; don't invent them.

### Step 1 — Suppress first (first match wins, before any scoring)

A contact matching any of these is pulled out entirely — tier `SUPPRESSED`, no score:

1. **Invalid email** — empty, or no `@`.
2. **Junk / test address** — case-insensitive substring match on any of: `foo@bar`, `test@email`, `test@test`, `asdf`, `example.com`, `noreply`.
3. **Hard bounce** — any count. *"A hard bounce during warmup costs more reputation than these contacts are worth."*
4. **Unsubscribed / DND** (do-not-disturb).

### Step 2 — Score everyone else (additive, starting from 0)

| Signal | Points |
|---|---|
| **Click** (strongest positive signal) | +50, plus recency bonus up to +30 |
| **Real open** | +30, plus recency bonus up to +25 |
| **MPP-style fake open** (Apple Mail Privacy Protection prefetches images → a fake "open") | flat **+5** discounted, where detectable. Detect: the only open is an MPP open, or last open == last MPP open. Any platform exposing an MPP flag reuses this. |
| **Paying-client tag** | +40 |
| **Booked-call tag** | +25 |
| **Opt-in tag** (lead magnet / group / book) | +10 |
| **Recently added** — created ≤90 days | +45 |
| **Recently added** — created ≤365 days | +20 |
| **Sent but never opened** (sent>0, zero opens/clicks/MPP) | **−10** ("dud address or dead reader") |

**Recency decay:** engagement points earn full value if ≤90 days old, then decay linearly to **0 at 1095 days (3 years)**. This is what makes an old list rankable at all.

**Tag mapping is per-client — do it now, with the client.** GHL tag names are arbitrary. Sit with the client (or their tag list) and identify which tags mean "paying client," "booked a call," and "opt-in." Record the mapping in `CLIENT.md`. Never assume a tag's meaning from its name alone.

### Step 3 — Rank, then cut (NOT threshold)

> Tiering is **rank-based, not threshold-based.** A dormant list's last real activity may be years old, so an absolute window ("opened in the last 90 days") would dump everyone into Tier C. Instead: every contact gets a score, sort **descending by score, tie-break alphabetically by email**, then **slice at fixed tier sizes.**

**Tier sizes scale to the list.** Reference proportions from an executed 282-contact engagement:

| Tier | Proportion | Meaning |
|---|---|---|
| A | ≈ 20% | warm-up first, best signals |
| B | ≈ 35% | second wave |
| C | remainder | last, after A+B prove clean |
| **Day-1 batch** | top **~6%** of the whole list (**10–20 contacts**) | the very first send |

Scale these to the actual list. A 500-contact list → A≈100, B≈175, C≈225, Day-1≈top 30 capped at ~20. **Never let Day-1 exceed 20** regardless of list size — the ramp cap wins.

---

## 2. GHL pre-flight (clear these BEFORE any send)

**Duplicate check FIRST — this is the single highest-risk GHL trap.**

GHL's `allowDuplicateContact` setting lets the same email exist 2–3× in the database (one real batch sampled ~22% duplicates). **A duplicate means that person gets the warmup email 2–3 times → a spam complaint from one of the client's best contacts.** Importing under this setting *adds* more duplicates.

- **Fix = tag ONE record per email.** Pick the record with the most recent activity, or the one with an opportunity attached. **Zero deletions needed** — you're not cleaning the database, you're just making sure only one record per person carries the send tag.

**Mixed warm/cold reality.** GHL contact bases are almost always a mix — cold-DM and scrape imports are endemic (look for tags like `cold`, `coldemail`, `colddms`). Therefore:

- **Sends target the explicit `warmup-tier-*` tag ONLY.** Never a smart list. Never "all contacts."
- **A human confirms the recipient count == the tier CSV count before pressing send.** If the numbers don't match, stop and find the extra recipients.

**Sync sources keep feeding GHL.** Calendly, API integrations, membership tools, IG/ManyChat — these add contacts continuously, so your dedupe work decays. **Re-check the duplicate count near send day,** not just when you first export.

*(Junk tag debris — tags that are raw URLs from broken past syncs — is common. Ignore it for warmup; note it as a hygiene follow-up.)*

---

## 3. Ramp schedule

**10–20 sends/day for the first 3–4 days, then scale gradually. Never blast the full list on day one.** Ride within GHL's own auto-warmup stage limits — the platform throttles a new dedicated domain through stages; stay inside them.

Template ramp (parameterize by list size — these are shapes, not fixed numbers):

| Day | Who | Count (example, ~300 list) |
|---|---|---|
| 1 | top of Tier A | 10–20 |
| 2 | next slice of A | ~20 |
| 3 | rest of A | ~20–25 |
| 4 | pause / read replies + complaints | 0 |
| 5–8 | Tier B in ~25–30/day slices | ramp up |
| ~2 weeks | Tier C / full list, only if A+B stayed clean | full |

If complaints or bounces spike at any step, **hold** — do not advance to the next slice until the signal clears.

---

## 4. Copy rules for warmup email 1

**The killer on a dormant list + brand-new domain is spam complaints, not low opens.** Email 1 does three jobs:

1. **Name the silence honestly** — kills the "who is this?" reflex that produces complaints.
2. **Ask one question that earns a reply** — replies are the single strongest positive signal to Gmail that this mail is wanted.
3. **Give an easy exit that is NOT the spam button** — route the exit to *reply*, not *report spam*.

**No pitch. No links. Not one link.**

### Per-element rationale (portable)

| Element | Purpose |
|---|---|
| Name the gap in line 1 | Kills the "who is this?" reflex that produces complaints |
| **Zero links** | Links are the #1 spam-filter trigger on a cold domain; email 1 earns the right to link later |
| One open-ended question | Replies teach Gmail this is wanted mail |
| "I'll stop cluttering your inbox" | Routes the exit to *reply* instead of *report spam* |
| Short lines, no formatting | Reads as personal mail; heavy-bold HTML reads as marketing |

### Subject-line style

All-lowercase, plain, person-to-person. Ranked archetypes:

1. **casual-gap** — "it's been a minute"
2. **direct-question** — "you still coaching?"
3. **safe-bland** — "checking in, %FIRSTNAME%"
4. **curiosity** — "I owe you an explanation" (mild bait risk — use sparingly)

### Never-contacted-tier rule

**Contacts who opted in but were NEVER sent an email need one extra line explaining HOW they got on the list** — e.g. "you booked a call with me back in `<year>`" or "you grabbed the `<lead magnet>`." They have no memory of the sender; without this line, complaints spike.

### Illustrative example — REWRITE in the client's voice; do NOT send as-is

> **This is a structural example, not a template to ship.** It shows the three jobs in action. Rewrite every line in the client's actual voice with the client's real history. Sending this verbatim defeats the entire "reads as personal mail" purpose.

```
Subject: it's been a minute

Hey %FIRSTNAME%,

Real talk — I went quiet.

Last time you heard from me was over a year ago. That's on me.
[1-2 lines: what the sender has honestly been doing]

I'm starting to send again. But before I do, I wanted to check
in with the people who were actually here.

So: what are you working on right now?

Hit reply and tell me. One line is fine. If you've moved on to
something else, tell me that too — I'll stop cluttering your inbox.

-<sender first name>
```

---

## 5. Pre-send checklist (every box ticked before any real send)

The final send is pressed by a **human** — it's an approval gate `[H][A]`, never Claude.

- [ ] Client edits / approves the copy
- [ ] Sent to mail-tester.com → **9+/10** before any real recipient
- [ ] Unsubscribe link present (GHL appends automatically — **verify it actually renders**)
- [ ] Sent as **plain text**, not the GHL HTML builder
- [ ] Reply-to = a mailbox the client actually watches (replies are the whole point)
- [ ] **Duplicate-contact check done; recipient count matches the tier CSV exactly**
- [ ] Recipient targeting = the `warmup-tier-*` tag only — not a smart list, not "all contacts"
