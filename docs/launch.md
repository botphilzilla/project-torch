# Launch day

Everything below is prepared and off. Do it in this order.

1. **Look at the site once more** on the private address, signed in and signed out.
2. **Flip the switch:** set `data/launch.json` to `{"public": true}` on main. The deploy then takes `noindex` and the NDA
   step out of the live copy, writes an open `robots.txt`, and stops logging testers. Setting it back to `false` undoes it.
3. **Check that deploy worked** (still behind Cloudflare Access): `/robots.txt` says `Allow: /`, and the page source has no `noindex`.
4. **Open the door:** Cloudflare Zero Trust > Access controls > Applications: remove the applications on torchcharts.com and www.torchcharts.com.
   Keep Access on `*.torchcharts.pages.dev`, so the previews and the pages.dev copy stay private.
   Remove the "Emails ending in @google.com" rule once YouTube has approved the application.
5. **Database:** run `supabase/launch_hardening.sql` in the Supabase SQL editor (limits form spam, turns off the beta-only functions).
6. **Google:** add torchcharts.com in Search Console (DNS record in Cloudflare), submit `https://torchcharts.com/sitemap.xml`,
   and ask for indexing of the home page, `/charts/hot-100` and `/magazine`. Then import the site into Bing Webmaster Tools.
7. **Test from a phone that was never a tester:** home page, one artist, one song, sign in, one form.

Paid memberships have their own steps (docs/memberships.md on feat/tiers-and-onesheets).
