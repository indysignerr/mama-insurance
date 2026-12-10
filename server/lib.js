/* Shared by the Pages Functions in /functions. Storage: one D1 database, bound as DB.
   Two tables only:
   - events: one row per day and per step, with a counter. No visitor id, no IP, no cookie.
   - consents: one row per email that asked for the winter reminder. */

const SCHEMA = [
  `CREATE TABLE IF NOT EXISTS events(
     day TEXT NOT NULL, k TEXT NOT NULL, n INTEGER NOT NULL DEFAULT 0,
     PRIMARY KEY(day, k))`,
  `CREATE TABLE IF NOT EXISTS consents(
     token TEXT PRIMARY KEY,
     email TEXT NOT NULL UNIQUE,
     lang TEXT NOT NULL,
     notice_version TEXT NOT NULL,
     reminder_text TEXT NOT NULL,
     reminder_at TEXT NOT NULL,
     marketing INTEGER NOT NULL DEFAULT 0,
     marketing_text TEXT,
     marketing_at TEXT,
     mail_sent_at TEXT,
     confirmed_at TEXT)`,
];

let ready = null;
/* Returns the database once its tables exist, or null when no database is bound. */
export async function db(env) {
  if (!env.DB) return null;
  if (!ready) {
    ready = env.DB.batch(SCHEMA.map((q) => env.DB.prepare(q))).catch((e) => {
      ready = null;
      throw e;
    });
  }
  await ready;
  return env.DB;
}

export const PROBLEMS = ["muffa", "lavatrice", "caldaia", "lavandino", "perdita", "soffitto"];

/* Every step the page may count. Anything else is refused. */
export const EVENTS = new Set([
  "arrive", "ad_arrival", "share_arrival",
  "problem", "tour_problem", "tour_quote",
  "safe", "emergency", "diag", "diy_ok", "cause_found", "pro",
  "who_pays", "verdict", "message", "solved", "activated",
  "msg_copied", "msg_sent", "photos", "report_copied", "end",
  "score_start", "score_done",
  "share_score", "share_tool",
  "consent_reminder", "consent_marketing", "consent_confirmed", "unsubscribed",
  "quote_click", "video", "map", "privacy_open",
  ...PROBLEMS.map((p) => "p_" + p),
  ...PROBLEMS.map((p) => "ad_" + p),
]);

export const today = () => new Date().toISOString().slice(0, 10);

export async function count(d, k, n = 1) {
  await d
    .prepare("INSERT INTO events(day,k,n) VALUES(?1,?2,?3) ON CONFLICT(day,k) DO UPDATE SET n=n+?3")
    .bind(today(), k, n)
    .run();
}

export const PENDING_DAYS = 30;
/* Addresses that were never confirmed are deleted after 30 days. Runs at each sign-up and each dashboard view. */
export function purge(d) {
  return d
    .prepare("DELETE FROM consents WHERE confirmed_at IS NULL AND reminder_at < ?1")
    .bind(new Date(Date.now() - PENDING_DAYS * 864e5).toISOString())
    .run();
}

export const json = (body, status = 200, extra = {}) =>
  new Response(JSON.stringify(body), {
    status,
    headers: { "content-type": "application/json; charset=utf-8", "cache-control": "no-store", ...extra },
  });

export const esc = (s) =>
  String(s).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));

/* A small page in the Mama look, for the links people open from an email. */
export function page(lang, title, bodyHtml, status = 200) {
  const home = lang === "en" ? "Back to the tool" : "Torna allo strumento";
  return new Response(
    `<!doctype html><html lang="${lang}"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><meta name="robots" content="noindex">
<title>${esc(title)} · Mama Aiuto Casa</title><link rel="icon" href="/favicon.ico">
<style>body{margin:0;min-height:100vh;display:grid;place-items:center;background:#D73E17;font:17px/1.55 system-ui,sans-serif;color:#000}
main{background:#fff;border-radius:28px;padding:32px 28px;margin:20px;max-width:30em}
h1{font-size:28px;line-height:1.1;margin:0 0 12px;color:#212121}p{margin:0 0 14px}
a.b,button{display:inline-flex;align-items:center;justify-content:center;min-height:52px;padding:12px 28px;border-radius:999px;border:0;background:#D73E17;color:#fff;font:700 16px system-ui,sans-serif;text-decoration:none;cursor:pointer}
a{color:#A82E0F}a:focus-visible,button:focus-visible{outline:3px solid #D73E17;outline-offset:3px}small{color:#6B6B6B}</style></head>
<body><main><h1>${esc(title)}</h1>${bodyHtml}<p style="margin-top:22px"><a href="/#${lang}">${home}</a></p></main></body></html>`,
    { status, headers: { "content-type": "text/html; charset=utf-8", "cache-control": "no-store" } }
  );
}

/* ---- email (Brevo). Off until BREVO_API_KEY and MAIL_FROM are set as secrets. ---- */
export const mailOn = (env) => !!(env.BREVO_API_KEY && env.MAIL_FROM);

async function brevo(env, method, path, body) {
  const r = await fetch((env.BREVO_URL || "https://api.brevo.com/v3") + path, {
    method,
    headers: { "api-key": env.BREVO_API_KEY, "content-type": "application/json", accept: "application/json" },
    body: body ? JSON.stringify(body) : undefined,
  });
  return r.ok;
}

export function sendMail(env, to, subject, html) {
  return brevo(env, "POST", "/smtp/email", {
    sender: { name: "Mama Aiuto Casa", email: env.MAIL_FROM },
    to: [{ email: to }],
    subject,
    htmlContent: html,
  });
}

/* Called once the address is confirmed: only then does it enter the mailing list. */
export function listAdd(env, row) {
  const id = Number(env.BREVO_LIST_ID);
  if (!mailOn(env) || !id) return Promise.resolve(false);
  return brevo(env, "POST", "/contacts", { email: row.email, listIds: [id], updateEnabled: true });
}

export function listRemove(env, email) {
  if (!mailOn(env)) return Promise.resolve(false);
  return brevo(env, "DELETE", "/contacts/" + encodeURIComponent(email));
}
