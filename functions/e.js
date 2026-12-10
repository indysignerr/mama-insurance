/* POST /e  {"k":"<step>"}  adds one to today's counter for that step.
   Nothing about the visitor is read or stored: no cookie, no id, no IP address. */
import { db, count, EVENTS } from "../server/lib.js";

export async function onRequest({ request, env }) {
  if (request.method !== "POST") return new Response(null, { status: 405, headers: { allow: "POST" } });
  let k = "";
  try {
    const text = await request.text();
    if (text.length > 200) return new Response(null, { status: 413 });
    k = String(JSON.parse(text).k || "");
  } catch (e) {
    return new Response(null, { status: 400 });
  }
  if (!EVENTS.has(k)) return new Response(null, { status: 400 });
  const d = await db(env);
  if (!d) return new Response(null, { status: 503 });
  await count(d, k);
  return new Response(null, { status: 204, headers: { "cache-control": "no-store" } });
}
