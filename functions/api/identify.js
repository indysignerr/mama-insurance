// POST /api/identify — reconnaît un problème de maison à partir d'une photo.
// Cloudflare Pages Function. Secret requis : ANTHROPIC_API_KEY (Settings → Variables and secrets).
import Anthropic from "@anthropic-ai/sdk";

const PROBLEMS = ["muffa", "lavatrice", "caldaia", "lavandino", "perdita", "soffitto", "altro"];

// Les index des options correspondent EXACTEMENT au tableau `opts` de chaque problème dans public/index.html.
const SYSTEM = `You look at a photo taken by someone with a problem in their home in Italy and decide which of these known problems it shows.

Problems and their diagnosis options (option index in brackets):

muffa — mould or damp on a WALL
  [0] black dots in corners, behind furniture or on the bathroom ceiling (condensation mould)
  [1] a yellow or brown stain that spreads, with a ring (water infiltration)
  [2] white powdery patches low on the wall, paint bubbling or flaking (rising damp, salts)
  [3] looks different from these

lavatrice — washing machine that won't drain
  [0] water sitting in the drum, machine on (pump filter clogged)
  [1] machine dead or showing an error code
  [2] water leaking underneath the machine

caldaia — gas boiler locked out, no hot water or heating
  [0] the pressure gauge needle is below 1 bar
  [1] the gauge is between 1 and 2 bar but a red/lockout light is on
  [2] gauge not visible or unclear

lavandino — blocked sink or drain
  [0] water drains slowly or stands in one sink
  [1] completely blocked

perdita — visible water leak
  [0] from a tap, a flexible hose or under the sink
  [1] hidden leak (e.g. water meter turning)
  [2] water coming out of a wall or the floor

soffitto — water stain, drips or swollen plaster on the CEILING
  [0] another flat is above
  [1] the roof or a terrace is above

altro — none of the above, not a home problem, or the photo is unusable.

Rules:
- A stain on a ceiling caused by water from above is "soffitto". Mould or damp on a wall is "muffa". Black mould dots on a bathroom ceiling are "muffa" option 0.
- Set "option" to the index that best matches what you can actually see. If the photo does not show enough to choose (e.g. what is above a ceiling), set it to -1. For "altro", always -1.
- "confidence": "alta" if clearly visible, "media" if likely, "bassa" if you are guessing.
- "danger": true only if you see an immediate hazard: water on or near sockets or electrics, smoke, flames, scorch marks, a sagging ceiling about to fall.
- "seen_it" and "seen_en": one short plain sentence (max 18 words) describing what you see, in Italian and in English, addressed to the user ("Vediamo…" / "We can see…"). No advice, no diagnosis jargon.`;

const SCHEMA = {
  type: "object",
  properties: {
    problem: { type: "string", enum: PROBLEMS },
    option: { type: "integer" },
    confidence: { type: "string", enum: ["alta", "media", "bassa"] },
    danger: { type: "boolean" },
    seen_it: { type: "string" },
    seen_en: { type: "string" },
  },
  required: ["problem", "option", "confidence", "danger", "seen_it", "seen_en"],
  additionalProperties: false,
};

const OPTION_COUNT = { muffa: 4, lavatrice: 3, caldaia: 3, lavandino: 2, perdita: 3, soffitto: 2, altro: 0 };
const UNKNOWN = { problem: "altro", option: -1, confidence: "bassa", danger: false, seen_it: "", seen_en: "" };
const MAX_B64 = 4_000_000; // ~3 Mo d'image ; le navigateur envoie un JPEG ≤ 1280 px (~300 Ko)

const json = (data, status = 200) =>
  new Response(JSON.stringify(data), {
    status,
    headers: { "Content-Type": "application/json; charset=utf-8", "Cache-Control": "no-store" },
  });

export async function onRequest(context) {
  const { request, env } = context;
  if (request.method !== "POST") return json({ error: "method_not_allowed" }, 405);

  // Même origine uniquement : la page et la fonction sont servies par le même projet Pages.
  const origin = request.headers.get("Origin");
  if (origin && new URL(origin).host !== new URL(request.url).host) return json({ error: "forbidden" }, 403);

  if (Number(request.headers.get("Content-Length") || 0) > MAX_B64 + 1000) return json({ error: "too_large" }, 413);

  let body;
  try {
    body = await request.json();
  } catch {
    return json({ error: "bad_json" }, 400);
  }
  const image = body && body.image;
  if (typeof image !== "string" || image.length < 200 || image.length > MAX_B64 || !/^[A-Za-z0-9+/]+=*$/.test(image)) {
    return json({ error: "bad_image" }, 400);
  }

  const apiKey = env.ANTHROPIC_API_KEY;
  if (!apiKey) return json({ error: "not_configured" }, 503);
  const client = new Anthropic({ apiKey });

  try {
    const response = await client.beta.messages.create({
      model: "claude-opus-5-5",
      max_tokens: 4000,
      // Si le modèle refuse pour une raison de sécurité, l'API relance la même requête sur un modèle de secours.
      betas: ["server-side-fallback-2026-07-01"],
      fallbacks: "default",
      output_config: { effort: "low", format: { type: "json_schema", schema: SCHEMA } },
      system: SYSTEM,
      messages: [
        {
          role: "user",
          content: [
            { type: "image", source: { type: "base64", media_type: "image/jpeg", data: image } },
            { type: "text", text: "Which home problem does this photo show?" },
          ],
        },
      ],
    });

    if (response.stop_reason === "refusal" || response.stop_reason === "max_tokens") return json(UNKNOWN);
    const text = response.content.find((b) => b.type === "text");
    if (!text) return json(UNKNOWN);

    const r = JSON.parse(text.text);
    const problem = PROBLEMS.includes(r.problem) ? r.problem : "altro";
    const option = Number.isInteger(r.option) && r.option >= 0 && r.option < OPTION_COUNT[problem] ? r.option : -1;
    return json({
      problem,
      option,
      confidence: ["alta", "media", "bassa"].includes(r.confidence) ? r.confidence : "bassa",
      danger: r.danger === true,
      seen_it: String(r.seen_it || "").slice(0, 200),
      seen_en: String(r.seen_en || "").slice(0, 200),
    });
  } catch (err) {
    if (err instanceof Anthropic.RateLimitError) return json({ error: "busy" }, 429);
    if (err instanceof Anthropic.BadRequestError) return json({ error: "bad_image" }, 400);
    if (err instanceof Anthropic.APIError) return json({ error: "upstream", status: err.status }, 502);
    if (err instanceof SyntaxError) return json(UNKNOWN);
    return json({ error: "server" }, 500);
  }
}
