/* /unsubscribe?t=<token>  GET shows one button, POST deletes the row.
   Two steps on purpose: mail scanners open every link, and must not delete anything by doing so. */
import { db, count, page, listRemove } from "../server/lib.js";

export async function onRequest({ request, env }) {
  const u = new URL(request.url);
  const tk = u.searchParams.get("t") || "";
  const d = /^[0-9a-f]{64}$/.test(tk) ? await db(env) : null;
  const row = d ? await d.prepare("SELECT email, lang FROM consents WHERE token=?1").bind(tk).first() : null;
  if (!row)
    return page("it", "Nessun dato", `<p>Non abbiamo nessuna email legata a questo link: è già stata cancellata.</p>
<p><small>We hold no email for this link: it has already been deleted.</small></p>`, request.method === "POST" ? 200 : 404);
  const en = row.lang === "en";
  if (request.method === "POST") {
    await d.prepare("DELETE FROM consents WHERE token=?1").bind(tk).run();
    await count(d, "unsubscribed");
    await listRemove(env, row.email).catch(() => false);
    return en
      ? page("en", "Deleted", "<p>Your email and your consents are deleted. You won't hear from us again.</p>")
      : page("it", "Cancellato", "<p>La tua email e i tuoi consensi sono cancellati. Non ti scriveremo più.</p>");
  }
  return en
    ? page("en", "Delete my email?", `<p>We'll delete your address and the consents you gave. No reminder, no other email.</p>
<form method="post"><button type="submit">Yes, delete it</button></form>`)
    : page("it", "Cancello la tua email?", `<p>Cancelliamo il tuo indirizzo e i consensi che hai dato. Niente promemoria, nessun'altra email.</p>
<form method="post"><button type="submit">Sì, cancella</button></form>`);
}
