/* GET /confirm?t=<token>  the link in the confirmation email (second step of the double opt-in). */
import { db, count, page, listAdd } from "../server/lib.js";

export async function onRequest({ request, env }) {
  const u = new URL(request.url);
  const tk = u.searchParams.get("t") || "";
  const d = /^[0-9a-f]{64}$/.test(tk) ? await db(env) : null;
  const row = d ? await d.prepare("SELECT * FROM consents WHERE token=?1").bind(tk).first() : null;
  if (!row)
    return page("it", "Link non valido", `<p>Questo link non è più valido. Puoi chiedere di nuovo il promemoria dallo strumento.</p>
<p><small>This link is no longer valid. You can ask for the reminder again from the tool.</small></p>`, 404);
  if (!row.confirmed_at) {
    await d.prepare("UPDATE consents SET confirmed_at=?1 WHERE token=?2").bind(new Date().toISOString(), tk).run();
    await count(d, "consent_confirmed");
    await listAdd(env, row).catch(() => false);
  }
  const x = `/unsubscribe?t=${tk}`;
  return row.lang === "en"
    ? page("en", "Reminder on", `<p>Your address is confirmed. We'll write in October with three checks: boiler, windows, drains.</p>
<p><small>${row.marketing ? "You also said yes to tips and offers from Mama. " : ""}Changed your mind? <a href="${x}">Delete my email</a>.</small></p>`)
    : page("it", "Promemoria attivo", `<p>Il tuo indirizzo è confermato. Ti scriviamo a ottobre con tre controlli: caldaia, finestre, scarichi.</p>
<p><small>${row.marketing ? "Hai detto sì anche a consigli e offerte di Mama. " : ""}Hai cambiato idea? <a href="${x}">Cancella la mia email</a>.</small></p>`);
}
