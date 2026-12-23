# The YouTube reviewer account

YouTube's quota form asks for a login with full access, paid features included, and sample data. Philip, Dec 23 2026:
"turn on the premium features and make sure youtube-review has access to the highest tier". Only this login gets them.
torchcharts.com stays free for everyone, shows no prices and sells nothing.

## How it works

1. `review.torchcharts.com` runs `functions/_middleware.js` from main: one username, and a password saved only as `REVIEW_PASS` in Cloudflare Production.
2. After the right password, each request goes on to a separate build, `review.torchcharts.pages.dev`, signed for five minutes with the server key both sides already have (`server/review.js`).
3. That build answers 401 to anything unsigned (`preview/_review.js`). Checkout, Stripe and the mail job answer 404 there.
4. The page signs in to a sample account by itself: `youtube-review@torchcharts.com`, no mailbox, Team plan. First sign-in adds the sample lists, rules, branding, links and dates. What a reviewer changes stays.
5. If the build is missing, reviewers see a short "one moment" page that tries again. It never falls back to the public site.

The build comes from the branch `review/youtube`, a frozen copy. `.github/workflows/review.yml` rebuilds it daily with main's data.
To change what reviewers see, fast-forward `review/youtube` and push it.

## Turn it off (after YouTube answers)

- Delete `REVIEW_PASS` in Cloudflare Production. The address says closed at once.
- Disable the workflow "YouTube reviewer build" and delete the branch `review/youtube`.
- Remove the user `youtube-review@torchcharts.com` in Supabase > Authentication. Its rows go with it. Ask Philip first.

## Before memberships go on sale

The account has a `memberships` row with `plan = 'review'` and `status = 'trialing'`. It has no Stripe id, holds no founding number and can never be charged. Leave it out of counts, or remove it as above.
If Access is put on `*.torchcharts.pages.dev`, leave out `review.torchcharts.pages.dev`, or reviewers can't get in.
