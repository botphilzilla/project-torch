# Memberships: how to switch them on

Everything below is built on `feat/tiers-and-onesheets` and switched off. The live site shows no prices until step 6.

| Tier | Price | Stripe setting names |
|---|---|---|
| Torchbearer | $4.99 a month, $49 a year | `STRIPE_PRICE_FAN_M`, `STRIPE_PRICE_FAN_Y` |
| Pro | $14.99 a month, $149 a year | `STRIPE_PRICE_PRO_M`, `STRIPE_PRICE_PRO_Y` |
| Team (5 seats) | $49 a month, $490 a year | `STRIPE_PRICE_TEAM_M`, `STRIPE_PRICE_TEAM_Y` |

## Steps

1. **YouTube.** Get the quota application approved and a written OK for paid exports and one-sheets.
2. **Stripe.** Make three products with the six prices above. Turn on the customer billing page.
   - TORCH uses **Managed Payments** ("Let us handle it", Philip, Dec 22 2026). It is on by default; `STRIPE_MANAGED` = `0` turns it off. Give each product a category marked "Eligible for Managed Payments". In the sandbox: Website Information Services, personal use for Torchbearer and business use for Pro and Team.
   - Stripe adds sales tax on top of the price unless "Include tax in prices" is on in its Tax settings.
   - Buyers see "Sold through Link" on receipts and `LINK.COM*` on statements. Stripe can refund within 60 days, and may do so if a support question goes unanswered for 48 hours, so keep the support email current.
   - Stripe reviews each account for eligibility, and only subscriptions bought after it is switched on are covered.
3. **Supabase.** Paste `supabase/memberships.sql` into the SQL editor and run it (only adds tables). On launch day also run `supabase/member_votes.sql`, which makes a member's vote count twice in community totals.
4. **Cloudflare Pages > Settings > Variables, Production.** Add as secrets: `STRIPE_SECRET_KEY`, `STRIPE_WEBHOOK_SECRET`, `MEMBER_COOKIE_SECRET` (any 40+ random characters) and the six price ids. `SUPABASE_SECRET_KEY` is already there. Redeploy.
5. **Stripe webhook.** Address `https://torchcharts.com/api/stripe-webhook`, events `checkout.session.completed`, `customer.subscription.created`, `customer.subscription.updated`, `customer.subscription.deleted`, `customer.subscription.paused`, `customer.subscription.resumed`, `invoice.paid`, `invoice.payment_failed`, `charge.refunded`, `charge.dispute.created`. If Cloudflare Access still guards the site, let `/api/stripe-webhook` and `/api/sheet/*` through it, or Stripe and the people you send one-sheets to get a login page.
6. **Go live.** Set `SALE: true` in `site/v2/shell.js`. Test with Stripe test keys first.

Also before charging: put Cloudflare Access on `*.torchcharts.pages.dev`, and make the GitHub repo private. The repo is public today, so the data the Pro files are built from can be downloaded there no matter what the site locks.

## Try it first with test payments

Everything here uses a Stripe sandbox and the preview, so no real card is charged.

Already done in the TORCH sandbox (Dec 22 2026): three products, six prices, the billing page (cancel at period end, switch between the six prices) and the webhook to `https://v2-preview.torchcharts.pages.dev/api/stripe-webhook`. The sandbox price ids are in `server/stripe.js` and are used only with a test key. What is left:

1. In Supabase, run `supabase/memberships.sql`, and add `https://v2-preview.torchcharts.pages.dev/**` under Authentication > URL Configuration > Redirect URLs.
2. In Cloudflare Pages > torchcharts > Settings > Variables, choose **Preview** (not Production) and add as secrets: `STRIPE_SECRET_KEY`, `STRIPE_WEBHOOK_SECRET`, `MEMBER_COOKIE_SECRET` and `SUPABASE_SECRET_KEY`. Then rebuild the preview.
3. On the preview, sign in to My TORCH, open `#pro`, pick a plan and pay with card 4242 4242 4242 4242, any later date, any code.

Test memberships land in the same database as real ones. Before going live, empty the `memberships` table.

## The live Stripe key

Make a secret key with only these permissions: Checkout Sessions write, Customer portal write, Subscriptions read, Invoices read, Charges read, PaymentIntents read. Test the same set in the sandbox first. Never put a key in the repo or in chat.

## The free Pro trial
A first membership on Pro starts with 7 free days, card first, then the normal price. Checkout gives it only to someone with no row in `memberships`, so an ended membership never gets a second one. The number is `TRIAL` in `functions/api/checkout.js` and in `site/v2/shell.js`: change both.
Card networks require a reminder before a trial turns into a charge. Before going live, switch on trial reminder emails in Stripe: Settings, Billing, Subscriptions and emails. Stripe does not send them in a sandbox.

## Refunds and disputes

A full refund or a dispute closes access until the next paid period. It does not cancel the subscription, so cancel it in Stripe too if the person is leaving. A part refund changes nothing.

## What guards the paid data

The page only decides what to draw. The files themselves are guarded on Cloudflare by `functions/_middleware.js`:

- `site/d/…` free cut, open to everyone.
- `site/d/m1/…` Torchbearer: #101 to #250 of the TORCH 1000, Top 50 Radar and Countdown, Birthday Week.
- `site/d/m2/…` Pro and Team: full Radar, Countdown, Insights, Scripture Map, one-sheet details, full "why it moved".

`/api/entitle` checks the person's Supabase sign-in, looks up their tier and sets a signed 2-hour pass (`torch_m`), renewed while the member is on the site. No pass, a changed pass or a missing secret answers 401, a pass for a lower plan 403. The preview swaps that file for its passphrase lock, so every tier can be tried there. A membership that ends stops opening files within 2 hours.

## Email

Pictures: artist photos (YouTube, Deezer), whole YouTube thumbnails and Deezer covers load from their public addresses; the logo travels inside each mail (`server/logo.js`), so nothing on the site has to be opened up. Every name and number is text, so the mails also read with pictures off.

Three mails, all dark, all with "Manage emails" and a one-click unsubscribe (`server/mail.js`). See each at `/api/mail-preview?kind=alerts`, `briefing` or `pulse` on the preview.

| Mail | Who | When |
|---|---|---|
| Alerts | Pro and Team members with a rule in the Workspace | after the nightly update, only if something matched |
| Weekly Fan Briefing | Torchbearer and up who switched it on at `#perks` | Friday |
| Weekly Industry Pulse Digest | Pro and Team who switched it on in Workspace > Alerts | Friday |

`POST /api/cron/send-alerts` (header `x-cron-secret`) writes to 8 people per call and says if there are more. `scripts/alerts.mjs` calls it until everyone is done; `update.yml` runs that after each deploy once `CRON_SECRET` is saved. `mail_log` remembers who got what, so nobody gets the same mail twice; a refused mail is tried again up to 3 times. Look without sending: `CRON_SECRET=… node scripts/alerts.mjs --dry`.

Resend's free plan sends 100 a day and 3,000 a month. Past about 100 mail-taking members, Fridays need the paid plan. Turn click tracking off in Resend so unsubscribe links stay as they are.

## Still a placeholder

- PDF digest: the setting is saved, no PDF is sent yet.
- Archive Drop: the member code and the 24-hour-early collection need to exist in Shopify, then go into `DROP` in `site/v2/archive.js`.
- One-sheet link opens are counted from the day the live `/api/sheet` links work. Preview links carry the text inside the link and count nothing.

## Team API, live one-sheets and embeds

**The Team API and the white-label embeds are switched off** (Philip, December 22, 2026), because YouTube's rules don't allow an API built on their data. `V2.TEAM_API` in `site/v2/shell.js` and `TEAM.api` in `server/team.js` are both `false`: no plan wording, no Workspace sections, `/api/v1/*` and `/embed/team/*` answer 404, and no key or website can be added. The code, tables and tests stay. Live one-sheet links (`/p/...`) and the free public embed cards (`/embed/`) are not part of this. Everything below about keys and embeds applies only once both switches are `true`.

**Hold until YouTube says yes in writing.** The Team API and the paid embeds give signals built from YouTube data to paying customers. They send ranks, scores and multiples only, never view counts, but don't sell them before that answer arrives.

1. Paste `supabase/migrations/2026_12_memberships_and_team_api.sql` into the Supabase SQL editor, after `supabase/memberships.sql`. It only adds; it can be run twice.
2. If Cloudflare Access is on for the site, let these through without a sign-in: `/p/*`, `/embed/*`, `/api/v1/*` (and `/api/sheet`, `/api/stripe-webhook`). Each checks its own Team, key or website.
3. Nothing else to set: `/api/v1`, `/p` and `/embed/team` use the same `SUPABASE_SECRET_KEY`.

| Address | Who can open it | When the Team lapses |
|---|---|---|
| `/api/v1/roster`, `/api/v1/artist/:slug/signals`, `/api/v1/artist/:slug/church`, `/api/v1/one-sheet/:slug` | `Authorization: Bearer torch_live_…`, shortlisted artists only, 60 a minute | 402 |
| `/p/:team/:artist` | anyone with the link | "Live data paused" |
| `/embed/team/:team/roster`, `/embed/team/:team/:artist`, `…/badge.svg` | the Team's saved websites (up to 3) | "Live data paused" |

Keys: at most 2 per Team, shown once, stored only as a SHA-256 hash. `?key=` in an address is not accepted, because addresses end up in logs and browser history. On the preview, a made-up Team called `demo` answers `/p/demo/philwickham`, `/p/demo-paused/x` and `/embed/team/demo/roster`; live it doesn't exist.

## TORCH Labs

Members switch on unreleased features at `#labs`. SQL: `supabase/migrations/2026_12_torch_labs.sql` (adds only, run after `supabase/memberships.sql`).

| Status | Who has it |
|---|---|
| `experimental`, `beta` | paying members of `min_tier` or higher who switched it on (`default_enabled` = starts on) |
| `graduated` | everyone, signed in or not |
| `retired` | nobody |

- Wrap a feature in the page: `if (torchLabs.isEnabled('my_flag')) { ... }`. In an async page, `await torchLabs.ready()` first. Put `${torchLabs.pill('my_flag')}` in its corner for the LABS PREVIEW label. The helper is in `site/v2/shell.js`, not `pro.js`, because `pro.js` is only downloaded on the plans page.
- Wrap a Function: `if (!await flagOn(env, request, 'my_flag')) return json({ error: 'not found' }, 404)` from `server/labs.js`.
- The answer comes from `GET /api/labs/flags`, which reads the membership each time. A canceled member gets false for everything not graduated; their choices come back if they do.
- **Features a plan sells keep their plan check.** `producer_leaderboards` and `scripture_heatmap` read files in `d/m2/`, which Cloudflare opens for Pro and Team only, whatever the flag says. Graduating them takes them out of Labs and gives nothing away.
- Move a feature along at `#labs-admin` (people in `site_admins` only; the SQL file says how to add yourself) or with one `update` in the SQL editor.

## Settings (never in the repo)

Cloudflare Pages > torchcharts > Settings > Variables and secrets. Set each for Preview with Stripe's test values and for Production with the live ones.

| Name | What it is | Needed |
|---|---|---|
| `SUPABASE_SECRET_KEY` | Supabase server key | yes (saved in both) |
| `MEMBER_COOKIE_SECRET` | 40+ random characters, signs the file pass and unsubscribe links | yes |
| `STRIPE_SECRET_KEY` | Stripe key, test for Preview, live for Production | yes |
| `STRIPE_WEBHOOK_SECRET` | signing secret of the webhook made for that address | yes |
| `STRIPE_PRICE_FAN_M`, `_FAN_Y`, `_PRO_M`, `_PRO_Y`, `_TEAM_M`, `_TEAM_Y` | the six live price ids | Production |
| `STRIPE_MANAGED` | `0` turns "Stripe handles tax" off | no |
| `EMAIL_PROVIDER` | `resend` (`postmark` and `brevo` also work) | for mail |
| `EMAIL_API_KEY` | the mail service's key, sending only | for mail |
| `EMAIL_FROM` | `TORCH <alerts@mail.torchcharts.com>` | for mail |
| `EMAIL_REPLY_TO` | where answers go, such as `info@torchcharts.com` | no |
| `MAIL_ADDRESS` | postal address printed in the mails, required by US law for the weekly ones | weekly mails |
| `CRON_SECRET` | 32+ random characters, the same value as a GitHub Actions secret | for mail |

If Cloudflare Access is still on, `/api/webhooks/stripe` (or `/api/stripe-webhook`), `/api/cron/*`, `/api/unsubscribe`, `/brand/*`, `/p/*`, `/embed/*` and `/api/v1/*` need a bypass. Each checks its own signature, secret or key.

SQL, in this order: `supabase/memberships.sql`, `2026_12_memberships_and_team_api.sql`, `2026_12_torch_labs.sql`, `2026_12_billing_and_email.sql`.

## Test with Stripe test mode before going live

1. On the preview, sign in to My TORCH and pick each plan, monthly and yearly. Pay with `4242 4242 4242 4242`, any future date, any CVC.
2. In Supabase > `memberships`: the row shows the tier, `active` or `trialing`, and the period end.
3. Pro on a new account starts with 7 free days. The same account gets no second trial.
4. Switch Torchbearer to Pro on the billing page. The tier changes within seconds.
5. Cancel on the billing page. The tier stays until the period ends.
6. For Team: make a key and a live link, then cancel the subscription at once in Stripe's test dashboard. `team_api_keys.paused` and `team_one_sheets.paused` turn true, the API answers 402 and the link says "Live data paused". Buy Team again and both open.
7. Card `4000 0000 0000 0341` saves fine and fails when charged: use it for a trial, then end the trial in the test dashboard.
8. Stripe > Webhooks: every delivery shows 200. Resend one; nothing changes twice.
9. Signed out, open `/d/m2/radar.json` on the live site: 401. As a Torchbearer: 403. As Pro: the file.
10. Switch the preview's Stripe test webhook off (it writes to the same database as the live site). Empty the test rows in `memberships` and `member_badges` (and take out the YouTube reviewer's sample account, `docs/review.md`) so founding numbers start at #001, save the live keys, set `SALE: true` in `site/v2/shell.js`, and buy one real Torchbearer month yourself.

Google Analytics: every buy button sends `begin_checkout` with `plan`, `billing` and `value`. Mark it at Admin > Data display > Key events. Analytics is off on preview addresses, so the first ones show up after launch.

## Checks

`node --test test/members.test.mjs test/team.test.mjs test/labs.test.mjs test/mail.test.mjs` covers the gate, the pass, Stripe's signature, webhook order, checkout, alerts and mail, and for Teams the API, live links, embeds, key limits and dated follows.

## Songwriter Studio (parked for a future update)

Philip parked this on Dec 22 2026 to save money. One switch, `STUDIO` in `site/v2/shell.js`, is `false`: no page, menu entry, plans wording or data, and the endpoints answer 404. Its SQL has not been run and it has no AI key. To bring it back, set `STUDIO: true` and follow the steps below.

Page: `#studio` (torchcharts.com/studio sends there). Files: `site/v2/studio.js` (page), `site/v2/songcheck.js` (worn-out phrases, syllables, vocal range), `functions/api/studio/*` (endpoints), `server/studio.js` and `server/llm.js` (reviewer), `scripts/studio_data.py` (nightly passage list; tones and themes in `data/studio_tones.csv`).

To switch it on:
1. Run `supabase/migrations/2026_12_songwriter_studio.sql` in the Supabase SQL Editor, after `memberships.sql` and `2026_12_memberships_and_team_api.sql`. It only adds.
2. In the Claude Console make a key with a monthly spend limit, and leave data sharing for model improvement off. The page tells members their lyrics are not used for training.
3. In Cloudflare Pages > Settings > Variables and Secrets add the secret `LLM_API_KEY`. Optional: `LLM_MODEL` (default `claude-opus-5-6`), `LLM_PROVIDER` (default `anthropic`). Then redeploy. Without the key the reviewer says it is not switched on and counts nothing.

Limits: Pro 25 reviews a month, Team 100 a month shared by all seats, reset on the 1st Central time. Change them in `studio_quota()` and in the words on the plans page together.

Cost, estimated and not yet measured: about 2,500 tokens in and 2,500 out per review. With Opus 5.6 ($4 in, $20 out per million) that is about 6 cents, so $1.50 for a Pro member who uses all 25 and $6 for a Team that uses all 100. Sonnet 5.6 is about half.

Privacy: a draft is readable by its writer only, or by their Team once the writer moves it to the Team folder. Reviews send the draft, its genre, tempo and passage to the AI, never who wrote it. Nothing about a draft is logged, put in an address or sent to Google Analytics, and no chart, score or Radar job reads these tables. The database owner can still see rows in the Supabase dashboard. Anthropic deletes API text within 30 days unless it is flagged for a safety check or the law requires keeping it: https://privacy.claude.com/en/articles/7996866-how-long-do-you-store-my-organization-s-data

Weekly challenge: rows in `weekly_gap_challenges`, one per Monday. A week with no row uses a passage from the top of the list.

"Churches are teaching" means a church named the passage in a video title or description. There are no sermon transcripts behind it. Co-writers are matched on genre because song credits hold no tempo.

## Free during the beta

Since December 22, 2026 the live site opens Radar, Insights, Compare, Countdown and clean one-sheets to everyone (`V2.BETA` on `main`), at Philip's ask. This branch works differently: it reads the member files, which need a plan. So merge it to `main` only together with switching memberships on, or the free tools would close for everyone with nothing to buy.
