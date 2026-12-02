import type { APIRoute } from "astro";
import { search } from "../../lib/data";

export const GET: APIRoute = async ({ url }) => {
  const query = (url.searchParams.get("q") ?? "").trim().slice(0, 100);
  const results = query.length >= 2 ? (await search(query)).slice(0, 8) : [];
  return Response.json(
    results.map(({ name, detail, kind, href }) => ({ name, detail: detail || kind, href })),
    { headers: { "Cache-Control": "public, max-age=300, s-maxage=3600" } },
  );
};
