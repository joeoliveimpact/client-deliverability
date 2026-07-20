# ghl-walkthrough.md

> **Purpose:** the step-by-step GHL (GoHighLevel) dedicated-sending-domain setup — the click-path, the iframe constraint, record reconciliation, Verify, and the warmup/plan-gate fallbacks. **Load when:** setting up or troubleshooting a dedicated sending domain inside a client's GHL account.

## Responsibility legend
`[C]` Claude autonomous · `[B]` Claude drives browser (same-origin only, human logged in) · `[H]` human clicks, Claude guides + verifies via screenshot · `[A]` explicit approval gate.

## The iframe constraint — read this first (plain English)

**Claude cannot click inside GHL's Email Services screen.** That screen is a **cross-origin iframe** (a page from another domain — `ghl-isv-app-prod.leadconnectorhq.com` — embedded inside GHL). Browser automation cannot script or click into it, and it won't load on its own (it needs GHL's parent page to authenticate it). **So the human clicks; Claude guides step-by-step and verifies via screenshots — screenshots DO capture the screen's contents,** so visual verification works fine. Treat every GHL Email Services action as `[H]` with Claude reading the screenshot back.

**Known issue (07.20.26): GHL login may fail or loop inside the Claude in-app browser pane** (bot detection + embedded-pane auth limits). Don't debug it — have the client log into GHL in their **own normal Chrome** and run all GHL steps in Mode B (guided clicks + screenshots). The pane was never needed for GHL anyway, per the iframe constraint above.

---

## 1. Click-path to the dedicated-domain screen

**Settings → Email Services → "Dedicated Domain and IP" tab → Add Domain.**

The tab is sometimes labeled **"Dedicated Domain & IP"** — same thing, naming varies slightly by version/whitelabel.

### Whitelabel variance

Many agencies resell GHL under their own branding, so menu names and the URL differ:

| Portal | What you'll see |
|--------|-----------------|
| Plain GHL | URL `app.gohighlevel.com`; menu literally **Email Services** |
| Whitelabeled agency portal | Unknown branding/URL. **Search strategy:** open **Settings**, then look for anything named **Email Services**, **SMTP & Email**, or **Email**. |

**Record what you actually find** — the real URL and menu names for this client — in `CLIENT.md` so the next session skips the hunt.

### The diagnostic tell
If Email Services shows the banner **"Currently you are using a shared sending domain"**, that banner **is** the confirmation the client needs a dedicated domain. Quote it to the client as the reason for the work.

---

## 2. Enter a SUBDOMAIN, never the root

At **Add Domain**, enter a **subdomain**: `mail.<domain>` by default, `send.<domain>` as the fallback if `mail` is taken. **Never enter the bare root** `<domain>` — sending from a subdomain protects the root domain's reputation (if warmup goes wrong, the root's ability to send normal mail is untouched).

---

## 3. Reconcile GHL's generated records against the canonical set

After you submit the subdomain, GHL **displays the DNS records to add**. Human **screenshots them** `[H]`; Claude **reads the values from the screenshot** and reconciles against the canonical set in `dns-records.md`:

- **SPF (record 1), tracking CNAME (record 3), both MX (records 4 & 5)** should be **identical** to the canonical set — they're universal GHL/Mailgun constants.
- **DKIM (record 2)** value is **account-unique** — this is the one you copy verbatim from this screen.
- **ANY other surprise — extra records, different hosts, a different SPF include — STOP and check before touching DNS.** Do not enter records that don't reconcile.

Only once the screenshot reconciles do you proceed to registrar entry (`registrars.md`).

---

## 4. Verify, then wait for Active + SSL

After the records are entered at the registrar and given time to propagate:

- Human clicks **Verify** in GHL `[H]` — goal is **every record green**.
- **Don't hammer Verify on failure.** Some verifications **cache a negative result**, so repeated rapid clicks can keep showing red even after DNS is correct. **Wait between attempts** (give propagation and the cache time).
- Once green, wait for the status to reach **Active + SSL Issued** — **screenshot** it `[H]` as the record of completion.

---

## 5. GHL auto-warmup stages

GHL **throttles new dedicated domains itself** — a fresh domain starts at an early stage (**Stage 1** observed on a brand-new domain). Your sending ramp must **ride within these limits, not fight them** — don't try to blast past GHL's own throttle. (Volume guidance lives in the warmup reference.)

---

## 6. Fallbacks

**Dedicated Domain tab is absent.** This usually means one of:
- The feature is **plan-gated** (the client's GHL plan tier doesn't include it), or
- It's **locked by the whitelabel agency reseller** the client pays.

**Do not hunt for a workaround.** Record in `CLIENT.md`: the **plan tier** and **who they pay** — HighLevel directly, or another agency. Then **STOP** — unlocking this is a client/reseller conversation, not something to engineer around.

## 7. Browser quirk

**Tab indices reindex mid-session** — a tab that was index 2 can become index 3 after another opens/closes. **Verify the tab by its URL before acting**, never by remembered index.

---

## Further reading (GHL help articles, character-exact)

- https://help.gohighlevel.com/support/solutions/articles/48001226115-dedicated-email-sending-domains-overview-setup
- https://help.gohighlevel.com/support/solutions/articles/48001224630-email-authentication-dmarc
- https://help.gohighlevel.com/support/solutions/articles/155000002220-how-to-add-a-domain-and-verify-dns-record
- https://help.gohighlevel.com/support/solutions/articles/155000006793-email-authentication-errors-fix-spf-dkim-and-dmarc-issues
