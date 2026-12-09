// Preloaded into mcp-searxng with `node --import` (NODE_OPTIONS in docker-compose.yml). Wraps the server's request to SearXNG's /search JSON API and does two things upstream does not:
//
// 1. Fallback engines. SearXNG itself keeps its upstream engine set, so its web UI stays uncluttered. When those return fewer than SEARXNG_FALLBACK_MIN_RESULTS hits (blocked engines or a niche query), the same query is repeated with SEARXNG_FALLBACK_ENGINES named explicitly (disabled engines can still be queried that way) and the results are merged. `site:` queries add SEARXNG_FALLBACK_SITE_ENGINES (Yahoo honours `site:`, Bing does not) and drop every result outside the named site.
//
// 2. A real error instead of "No results found". SearXNG answers HTTP 200 with an empty list when its engines are blocked and names the reasons only in `unresponsive_engines`, which mcp-searxng never shows. Agents then rephrase the query instead of waiting. If nothing came back and engines were blocked, this throws an error that names them and says how long to wait.
//
// Fails open: if mcp-searxng's internals move, the import fails, a warning is logged and the server runs unpatched.

import { createRequire } from "node:module";

const MIN_RESULTS =Number(process.env.SEARXNG_FALLBACK_MIN_RESULTS ?? 5);
const FALLBACK_ENGINES = process.env.SEARXNG_FALLBACK_ENGINES ?? "duckduckgo,yahoo,mojeek,yep,presearch";
const SITE_ENGINES = process.env.SEARXNG_FALLBACK_SITE_ENGINES ?? "yahoo";

// Minutes until SearXNG retries a suspended engine, from `search.suspended_times` in settings.yml (CAPTCHA) and upstream defaults (the rest). Keep in sync with settings.yml.
const RETRY_MINUTES = [
  [/captcha/i, Number(process.env.SEARXNG_CAPTCHA_SUSPEND_MINUTES ?? 10)],
  [/too many requests|429/i, 3],
  [/access denied|403|402/i, 3],
];
const DEFAULT_RETRY_MINUTES = 3;
const BLOCK_REASON = /captcha|too many requests|access denied|suspended|429|403|402|timeout/i;

function siteOf(query) {
  const match = /(?:^|\s)site:(\S+)/i.exec(query);
  if (!match) return null;
  return match[1].replace(/^https?:\/\//i, "").split("/")[0].replace(/^www\./i, "").toLowerCase();
}

function onSite(url, site) {
  try {
    const host = new URL(url).hostname.toLowerCase();
    return host === site || host.endsWith(`.${site}`);
  } catch {
    return false;
  }
}

function blockedSummary(unresponsive) {
  const blocked = unresponsive.filter(([, reason]) => BLOCK_REASON.test(String(reason)));
  if (blocked.length === 0) return null;
  const minutes = Math.min(...blocked.map(([, reason]) => RETRY_MINUTES.find(([pattern]) => pattern.test(String(reason)))?.[1] ?? DEFAULT_RETRY_MINUTES));
  const list = blocked.map(([engine, reason]) => `${engine}: ${reason}`).join(", ");
  return { list, minutes };
}

function mergeUnresponsive(...lists) {
  const seen = new Map();
  for (const list of lists) for (const [engine, reason] of list ?? []) if (!seen.has(engine)) seen.set(engine, reason);
  return [...seen.entries()];
}

async function install() {
  const proxy = await import("/app/dist/proxy.js");
  const { MCPSearXNGError } = await import("/app/dist/error-handler.js");
  // proxy.js's default is undici's fetch. proxy.fetchSearxng itself would call this wrapper again once it is installed.
  const { fetch: original } = createRequire("/app/dist/proxy.js")("undici");

  async function readJson(input, options) {
    const response = await original(input, options);
    if (!response.ok) return { response };
    const text = await response.text();
    try {
      return { response, data: JSON.parse(text) };
    } catch {
      return { response, text };
    }
  }

  proxy.setSearxngFetchForTesting(async (input, options) => {
    let url;
    try {
      url = new URL(String(input));
    } catch {
      return original(input, options);
    }
    if (!url.pathname.endsWith("/search") || url.searchParams.get("format") !== "json") return original(input, options);

    const first = await readJson(url.toString(), options);
    // Non-JSON or HTTP errors are mcp-searxng's business; hand back an equivalent response.
    if (!first.data) return first.text === undefined ? first.response : new Response(first.text, { status: first.response.status, statusText: first.response.statusText, headers: first.response.headers });

    const data = first.data;
    const query = url.searchParams.get("q") ?? "";
    const site = siteOf(query);
    const categories = url.searchParams.get("categories");
    let results = data.results ?? [];
    let unresponsive = data.unresponsive_engines ?? [];
    if (site) results = results.filter((r) => onSite(r.url, site));

    // Only plain web searches without an explicit engine choice get the fallback.
    const eligible = !url.searchParams.get("engines") && (!categories || categories === "general");
    if (eligible && results.length < MIN_RESULTS) {
      // Deduplicated: an engine may be in both lists.
      const engines = [...new Set([FALLBACK_ENGINES, site ? SITE_ENGINES : ""].join(",").split(",").map((e) => e.trim()).filter(Boolean))].join(",");
      const fallbackUrl = new URL(url);
      fallbackUrl.searchParams.set("engines", engines);
      try {
        const second = await readJson(fallbackUrl.toString(), options);
        if (second.data) {
          let extra = second.data.results ?? [];
          if (site) extra = extra.filter((r) => onSite(r.url, site));
          const seen = new Set(results.map((r) => r.url));
          results = [...results, ...extra.filter((r) => !seen.has(r.url))];
          unresponsive = mergeUnresponsive(unresponsive, second.data.unresponsive_engines);
        }
      } catch {
        // A failed fallback must not cost the primary results.
      }
    }

    if (results.length === 0) {
      const blocked = blockedSummary(unresponsive);
      if (blocked) {
        throw new MCPSearXNGError(`🚫 No results, and some search engines are temporarily blocked (${blocked.list}); the others found nothing. Wait about ${blocked.minutes} minutes and retry the same query unchanged before rephrasing it.`);
      }
    }

    return new Response(JSON.stringify({ ...data, results, number_of_results: results.length, unresponsive_engines: unresponsive }), { status: 200, headers: { "content-type": "application/json" } });
  });
}

try {
  await install();
} catch (error) {
  console.error(`[fallback.mjs] not installed, running unpatched: ${error?.message ?? error}`);
}
