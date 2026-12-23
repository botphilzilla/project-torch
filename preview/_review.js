// Lock for the reviewers' build. .github/workflows/review.yml copies this file to functions/_middleware.js for that deploy only.
// The build has its own pages.dev address, and there every page answers 401. It opens only for requests passed on by the password
// page at review.torchcharts.com, which are signed (server/review.js). A signed request is the Team account, so member files open.
import { isReview } from "../server/review.js";
export async function onRequest({ request, env, next }) {
  if (!await isReview(env, request)) return new Response("Private.", { status: 401, headers: { "cache-control": "no-store", "x-robots-tag": "noindex, nofollow" } });
  if (/^\/api\/(checkout|stripe-webhook|webhooks\/|cron\/)/.test(new URL(request.url).pathname)) return new Response('{"error":"not for sale here"}', { status: 404, headers: { "content-type": "application/json", "cache-control": "no-store", "x-torch-review": "1" } });
  const r = await next(), o = new Response(r.body, r);
  o.headers.set("x-torch-review", "1"); o.headers.set("x-robots-tag", "noindex, nofollow");
  // shared caches must not keep a copy that skips the lock
  o.headers.set("cache-control", (r.headers.get("cache-control") || "no-cache").replace(/public|private|s-maxage=\d+/g, "").replace(/^[\s,]+|[\s,]+$/g, "").replace(/(,\s*)+/g, ", ") + ", private");
  return o;
}
