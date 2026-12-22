// The same webhook under a second address, /api/webhooks/stripe. Give Stripe one of the two, not both.
export { onRequestPost } from "../stripe-webhook.js";
