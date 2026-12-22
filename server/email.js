// One way to send mail, whichever service TORCH picks: send(env, { to, subject, html, text, tags }).
// EMAIL_PROVIDER = resend | postmark | brevo | log (default: log, which sends nothing). EMAIL_API_KEY is the service's key,
// EMAIL_FROM the sender ("TORCH <alerts@mail.torchcharts.com>"), EMAIL_REPLY_TO where answers go (optional). To add a service, add one function to PROVIDERS.
const addr = s => { const m = String(s).match(/^(.*)<([^>]+)>\s*$/); return m ? { name: m[1].trim(), email: m[2].trim() } : { email: String(s).trim() }; };
const post = async (url, headers, body, again = true) => { const r = await fetch(url, { method: "POST", headers: { "content-type": "application/json", ...headers }, body: JSON.stringify(body) }); if (r.status === 429 && again) { await new Promise(k => setTimeout(k, 1100)); return post(url, headers, body, false); } const j = await r.json().catch(() => ({})); if (!r.ok) throw new Error("mail " + r.status); return { id: j.id || j.messageId || j.MessageID || "" }; };
export const PROVIDERS = {
  resend: (env, m) => post("https://api.resend.com/emails", { authorization: "Bearer " + env.EMAIL_API_KEY, ...(m.key ? { "idempotency-key": m.key } : {}) }, { from: m.from, to: [m.to], subject: m.subject, html: m.html, text: m.text, reply_to: m.reply, headers: m.headers, tags: (m.tags || []).map(t => ({ name: "kind", value: t })), attachments: m.attachments }),
  brevo: (env, m) => post("https://api.brevo.com/v3/smtp/email", { "api-key": env.EMAIL_API_KEY }, { sender: addr(m.from), to: [{ email: m.to }], subject: m.subject, htmlContent: m.html, textContent: m.text, replyTo: m.reply ? addr(m.reply) : undefined, headers: m.headers, tags: m.tags, attachment: (m.attachments || []).filter(a => !a.content_id).map(a => ({ name: a.filename, content: a.content })) }),
  postmark: (env, m) => post("https://api.postmarkapp.com/email", { accept: "application/json", "x-postmark-server-token": env.EMAIL_API_KEY }, { From: m.from, To: m.to, Subject: m.subject, HtmlBody: m.html, TextBody: m.text, ReplyTo: m.reply, Headers: Object.entries(m.headers || {}).map(([Name, Value]) => ({ Name, Value })), Attachments: (m.attachments || []).map(a => ({ Name: a.filename, Content: a.content, ContentType: a.content_type, ContentID: a.content_id && "cid:" + a.content_id })), Tag: (m.tags || [])[0], MessageStream: m.bulk ? "broadcast" : "outbound" }),
  log: async (env, m) => { console.log(`[mail not sent] ${m.subject}`); return { id: "log" }; }
};
export async function send(env, m) {
  const p = PROVIDERS[env.EMAIL_PROVIDER || "log"]; if (!p) throw new Error("unknown EMAIL_PROVIDER");
  if (env.EMAIL_PROVIDER && env.EMAIL_PROVIDER !== "log" && !(env.EMAIL_API_KEY && env.EMAIL_FROM)) throw new Error("EMAIL_API_KEY and EMAIL_FROM are needed");
  if (!/^[^\s@<>]+@[^\s@<>]+\.[^\s@<>]+$/.test(m.to || "")) throw new Error("bad address");
  return p(env, { from: env.EMAIL_FROM || "TORCH <alerts@mail.torchcharts.com>", reply: env.EMAIL_REPLY_TO || undefined, ...m, subject: String(m.subject).replace(/[\r\n]+/g, " ") });
}
