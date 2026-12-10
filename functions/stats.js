/* GET /stats  the counters behind the team dashboard (#squadra on the page).
   Totals only. If the secret STATS_KEY is set, the same value must come as ?key=. */
import { db, json, purge } from "../server/lib.js";

export async function onRequest({ request, env }) {
  if (request.method !== "GET") return new Response(null, { status: 405, headers: { allow: "GET" } });
  if (env.STATS_KEY && new URL(request.url).searchParams.get("key") !== env.STATS_KEY)
    return json({ error: "key" }, 401);
  const d = await db(env);
  if (!d) return json({ error: "no database" }, 503);
  await purge(d);
  const since = new Date(Date.now() - 6 * 864e5).toISOString().slice(0, 10);
  const [all, week, first] = await d.batch([
    d.prepare("SELECT k, SUM(n) AS n FROM events GROUP BY k"),
    d.prepare("SELECT k, SUM(n) AS n FROM events WHERE day >= ?1 GROUP BY k").bind(since),
    d.prepare("SELECT MIN(day) AS day FROM events"),
  ]);
  const obj = (r) => Object.fromEntries(r.results.map((x) => [x.k, x.n]));
  return json({ all: obj(all), week: obj(week), since: first.results[0]?.day || null, weekSince: since });
}
