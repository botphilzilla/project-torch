// The one place TORCH's Functions talk to an AI model. complete() sends a system prompt and a text and gets back data in a fixed shape.
// Settings (Cloudflare Pages > Settings > Variables and Secrets, never in this repo):
//   LLM_API_KEY   secret, required. Without it ready(env) is false and nothing is sent anywhere.
//   LLM_MODEL     optional, default claude-opus-5-6.   LLM_PROVIDER  optional, default anthropic.
// Another provider = one more function in PROVIDERS with the same inputs and output. What was sent or answered is never logged.
const PROVIDERS = {
  async anthropic(env, { system, user, schema, maxTokens }) {
    const r = await fetch("https://api.anthropic.com/v1/messages", {
      method: "POST", signal: AbortSignal.timeout(85000),
      headers: { "content-type": "application/json", "x-api-key": env.LLM_API_KEY, "anthropic-version": "2026-10-21", "anthropic-beta": "server-side-fallback-2026-07-01" },
      body: JSON.stringify({ model: env.LLM_MODEL || "claude-opus-5-6", max_tokens: maxTokens, fallbacks: "default", system, messages: [{ role: "user", content: user }], output_config: { effort: "medium", format: { type: "json_schema", schema } } })
    });
    if (!r.ok) throw new LlmError(r.status === 429 || r.status >= 500 ? "busy" : "setup", r.status);
    const j = await r.json(), text = (j.content || []).filter(b => b.type === "text").pop();
    if (j.stop_reason !== "end_turn" || !text) throw new LlmError(j.stop_reason === "refusal" ? "refused" : "busy", j.stop_reason);
    try { return JSON.parse(text.text); } catch (e) { throw new LlmError("busy", "not json"); }
  }
};
// why: busy = try again, refused = the model would not read it, setup = key or settings
export class LlmError extends Error { constructor(why, detail) { super(`llm ${why} ${detail}`); this.why = why; } }
const pick = env => PROVIDERS[env.LLM_PROVIDER || "anthropic"];
export const ready = env => !!(env.LLM_API_KEY && pick(env));
export async function complete(env, o) {
  if (!ready(env)) throw new LlmError("setup", "no key");
  try { return await pick(env)(env, { maxTokens: 8000, ...o }); } catch (e) { throw e instanceof LlmError ? e : new LlmError("busy", e.name); }
}
