/* POST /subscribe  the winter reminder form.
   Stores the email with each consent: when it was given and the exact sentence that was ticked.
   The address only enters the mailing list after the person clicks the link in the confirmation email. */
import { db, count, json, mailOn, sendMail, today, purge, PENDING_DAYS } from "../server/lib.js";

const EMAIL = /^[^\s@<>"]{1,64}@[^\s@<>"]{1,190}\.[a-z]{2,24}$/i;
const NOTICE = "2026-12-10";
const DAILY_CAP = 250; /* confirmation emails a day, under the free plan of the mail service */
const RESEND_AFTER = 10 * 60 * 1000;

const TXT = {
  it: {
    s: "Conferma il promemoria d'inverno",
    b: (u, x) => `<p>Ciao,</p><p>hai chiesto a Mama Aiuto Casa un promemoria prima dell'inverno. Per attivarlo, conferma il tuo indirizzo:</p>
<p><a href="${u}" style="display:inline-block;background:#D73E17;color:#fff;font-weight:700;padding:14px 26px;border-radius:999px;text-decoration:none">Conferma l'email</a></p>
<p>Se non sei stato tu, non fare niente: senza conferma l'indirizzo viene cancellato dopo ${PENDING_DAYS} giorni. Per cancellarlo subito: <a href="${x}">cancella la mia email</a>.</p>`,
  },
  en: {
    s: "Confirm your winter reminder",
    b: (u, x) => `<p>Hello,</p><p>you asked Mama Aiuto Casa for a reminder before winter. To switch it on, confirm your address:</p>
<p><a href="${u}" style="display:inline-block;background:#D73E17;color:#fff;font-weight:700;padding:14px 26px;border-radius:999px;text-decoration:none">Confirm my email</a></p>
<p>If this wasn't you, do nothing: without confirmation the address is deleted after ${PENDING_DAYS} days. To delete it now: <a href="${x}">delete my email</a>.</p>`,
  },
};

const token = () => (crypto.randomUUID() + crypto.randomUUID()).replace(/-/g, "");
const clip = (s, n) => String(s || "").replace(/<[^>]*>/g, "").trim().slice(0, n);

export async function onRequest({ request, env }) {
  if (request.method !== "POST") return new Response(null, { status: 405, headers: { allow: "POST" } });
  let b;
  try {
    const text = await request.text();
    if (text.length > 2000) return json({ ok: false, error: "size" }, 413);
    b = JSON.parse(text);
  } catch (e) {
    return json({ ok: false, error: "json" }, 400);
  }
  const email = String(b.email || "").trim().toLowerCase();
  const lang = b.lang === "en" ? "en" : "it";
  const reminderText = clip(b.reminderText, 300);
  const marketing = b.marketing === true ? 1 : 0;
  const marketingText = marketing ? clip(b.marketingText, 300) : null;
  /* the reminder box must have been ticked, and we must know what it said */
  if (!EMAIL.test(email) || b.reminder !== true || !reminderText || (marketing && !marketingText))
    return json({ ok: false, error: "input" }, 400);
  if (b.website) return json({ ok: true, mail: false }); /* a field people never see: only robots fill it */

  const d = await db(env);
  if (!d) return json({ ok: false, error: "no database" }, 503);
  const now = new Date().toISOString();

  await purge(d);

  const old = await d.prepare("SELECT * FROM consents WHERE email=?1").bind(email).first();
  let tk;
  let wantsMail = true;
  if (old) {
    tk = old.token;
    /* a second consent given later is recorded with its own date and wording */
    if (marketing && !old.marketing)
      await d
        .prepare("UPDATE consents SET marketing=1, marketing_text=?1, marketing_at=?2 WHERE token=?3")
        .bind(marketingText, now, tk)
        .run().then(() => count(d, "consent_marketing"));
    if (old.confirmed_at) wantsMail = false;
    else if (old.mail_sent_at && Date.now() - Date.parse(old.mail_sent_at) < RESEND_AFTER) wantsMail = false;
  } else {
    tk = token();
    await d
      .prepare(
        `INSERT INTO consents(token,email,lang,notice_version,reminder_text,reminder_at,marketing,marketing_text,marketing_at)
         VALUES(?1,?2,?3,?4,?5,?6,?7,?8,?9)`
      )
      .bind(tk, email, lang, NOTICE, reminderText, now, marketing, marketingText, marketing ? now : null)
      .run();
    await count(d, "consent_reminder");
    if (marketing) await count(d, "consent_marketing");
  }

  let mail = false;
  if (wantsMail && mailOn(env)) {
    const sent = await d
      .prepare("SELECT COUNT(*) AS n FROM consents WHERE mail_sent_at >= ?1")
      .bind(today())
      .first();
    if ((sent?.n || 0) < DAILY_CAP) {
      const o = new URL(request.url).origin;
      const t = TXT[lang];
      mail = await sendMail(env, email, t.s, t.b(`${o}/confirm?t=${tk}`, `${o}/unsubscribe?t=${tk}`)).catch(() => false);
      if (mail) await d.prepare("UPDATE consents SET mail_sent_at=?1 WHERE token=?2").bind(now, tk).run();
    }
  }
  /* The answer never says whether the address was already known. */
  return json({ ok: true, mail: mail || (mailOn(env) && !wantsMail) });
}
