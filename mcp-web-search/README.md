# MCP Web Search

Self-hosted web search, page rendering and paper research, exposed to AI agents over MCP. No API keys, no authentication, nothing leaves the machine except the searches themselves.

| Service       | Host port | MCP endpoint                   | Purpose                                    |
|---------------|-----------|--------------------------------|--------------------------------------------|
| `searxng`     | `8888`    | —                              | Metasearch engine, UI and JSON API         |
| `mcp-searxng` | `8899`    | `http://127.0.0.1:8899/mcp`    | General web search                         |
| `arxiv-mcp`   | `8900`    | `http://127.0.0.1:8900/mcp/`   | arXiv paper research (19 tools)            |
| `fetcher-mcp` | `8901`    | `http://127.0.0.1:8901/mcp`    | Pages rendered in headless Chromium        |

Pages none of these can read (pagination, forms, rows without links, job lists from applicant tracking systems) are handled by `web-renderer` from [agent-web-renderer](https://github.com/Santuzius/agent-web-renderer), a host-side MCP server rather than a container.

All four bind to `127.0.0.1` on the host. Nothing is reachable from the network.

## Why this exists

Built-in web search of agents is limited: Claude Code's `WebSearch` is US-only and returns aggregators for regional queries and ignores `site:`, and Zed's built-in `search_web` is Zed Pro only, so a self-hosted model gets no web access at all without a stack like this. SearXNG queries several engines at once and reaches publisher pages (ScienceDirect, IEEE Xplore, Springer) that a single engine often misses.

`web_url_read` from mcp-searxng fetches plain HTTP and runs no JavaScript, so job portals, booking systems and other pages that load their content by script come back empty. fetcher-mcp renders them in Chromium first.

The arXiv server closes a capability gap that general web search cannot: field-scoped queries such as `cat:cs.LG AND au:"Hinton"`, LaTeX retrieval by section, and citation-graph traversal.

## Usage

Needs Docker with Compose: Docker Engine on Linux, [Docker Desktop](https://docs.docker.com/desktop/) on Windows and macOS (on Windows with the WSL 2 backend). Commands run in this folder, on Windows in PowerShell:

```bash
cp .env.example .env     # optional: choose where data is kept (MCP_DATA_DIR)
docker compose up -d     # start; the containers restart with Docker from then on
docker compose down      # stop
```

The `arxiv-mcp` image is not published on Docker Hub, so Compose builds it from the upstream git URL on first run. That takes a few minutes; afterwards it is cached.

Verify:

```bash
curl "http://127.0.0.1:8888/search?q=test&format=json"
curl http://127.0.0.1:8899/health
docker logs arxiv-mcp | tail -3
docker logs fetcher-mcp | tail -3
```

## Tools

`mcp-searxng` exposes `searxng_web_search`, `searxng_search_suggestions`, `searxng_instance_info` and `web_url_read`.

`arxiv-mcp` exposes 19 tools, grouped roughly as: search and retrieval (`search_papers`, `semantic_search`, `download_paper`, `list_papers`, `read_paper`, `get_abstract`, `search_paper_text`), LaTeX access (`get_paper_latex`, `list_paper_latex_sections`, `get_paper_latex_section`, `get_paper_outline`, `read_paper_section`), citations (`citation_graph`, `export_citations`), and standing alerts (`watch_topic`, `check_alerts`, `list_watches`, `unwatch_topic`), plus `reindex`.

`fetcher-mcp` exposes `fetch_url`, `fetch_urls` and `browser_install` (not needed, the image ships its browser). Extraction is Readability, which keeps single articles and job ads well but drops items from list pages; `extractContent: false` returns the whole page instead. `maxLength` is unlimited by default, so always set it.

## When fetcher-mcp is not enough

fetcher-mcp misses "Mehr laden" buttons, pagination, iframes, forms and the list items Readability throws away. `web-renderer` from agent-web-renderer (MCP tools `render_page`, `render_pages`, `find_careers`, `ats_jobs`, and the same on the command line) covers those. It replaced the `render-page.py` script that used to live here.

## Wiring

**Zed**, in `~/.config/zed/settings.json`:

```json
"context_servers": {
  "searxng": { "url": "http://127.0.0.1:8899/mcp" },
  "arxiv": { "url": "http://127.0.0.1:8900/mcp/" },
  "fetcher": { "url": "http://127.0.0.1:8901/mcp" }
}
```

Profiles with `"enable_all_context_servers": true` pick these up automatically. Profiles that set it to `false` need an explicit per-profile `context_servers` entry or they will never see the tools.

**Claude Code** threads inside Zed receive Zed's `context_servers`, so they get all of these. Both search tools are useful there: Claude's built-in web search is US-only and returns aggregators for German regional queries, where SearXNG with `language: de` finds the municipality's own page.

For the `claude` CLI and the Claude Code extensions, register them once per user:

```bash
claude mcp add --scope user --transport http searxng http://127.0.0.1:8899/mcp
claude mcp add --scope user --transport http arxiv http://127.0.0.1:8900/mcp/
claude mcp add --scope user --transport http fetcher http://127.0.0.1:8901/mcp
```

## Gotchas, all of which cost time to find

**`json` must be in `search.formats`.** Upstream SearXNG ships `html` only, and the JSON API returns HTTP 403 without it. That is why `settings.yml` is tracked here and mounted read-only rather than letting the image generate its own.

**Both MCP servers need an explicit `0.0.0.0` bind.** `MCP_HTTP_HOST` for mcp-searxng, `HOST` for arxiv-mcp. Both default to `127.0.0.1`, which is the *container's* loopback, so Docker's port mapping can never reach them and every request dies with `connection reset`. The host side stays pinned to `127.0.0.1` by the `ports:` entries, so this does not widen exposure.

**The arXiv endpoint needs a trailing slash.** `http://127.0.0.1:8900/mcp` returns a 307 redirect; `/mcp/` works. Not every MCP client follows the redirect.

**`ALLOWED_HOSTS` must list the Host header clients actually send.** arxiv-mcp has DNS-rebinding protection and rejects anything unlisted.

**fetcher-mcp needs `shm_size`.** Chromium renders through `/dev/shm`, and Docker's 64 MB default makes it crash on heavier pages.

**mcp-searxng's own limits count every client as one.** Its rate and concurrency limits are per client IP, and every request reaches the container from the Docker bridge address. With the defaults (20 session starts per minute, 8 requests in flight) six parallel agents got "Too many requests" (-32029) and "Server busy" (-32000) on searches and on `web_url_read` alike. The `MCP_RATE_*`, `MCP_HTTP_STATELESS_*` and `MCP_TOOL_*` variables in `docker-compose.yml` raise them; the real limit is the search engines behind SearXNG.

**Upstream enables too few engines.** Only Brave, DuckDuckGo, Google CSE and Wikipedia search the general web by default (`settings.yml` swaps DuckDuckGo for `duckduckgo web`, which is not blocked) (Startpage was dropped upstream by image 2026.10.11; Wikipedia and Wikidata only find encyclopedia entries), and parallel agents got them all suspended within minutes (CAPTCHA, "too many requests"), so every search came back empty for an hour. Enabling more engines in `settings.yml` fixed that but cluttered manual searches in the browser, so SearXNG keeps the upstream set and `mcp-searxng-patches/fallback.mjs` adds the extra engines only for agents and only when needed (see below). `settings.yml` shortens the CAPTCHA suspension to 10 minutes. Check which engines currently answer with `curl -s 'http://127.0.0.1:8888/search?q=test&format=json' | jq .unresponsive_engines`. Yandex is deliberately kept off and must never be enabled.

## Fallback engines and the "engines blocked" error

`mcp-searxng-patches/fallback.mjs` is preloaded into mcp-searxng via `NODE_OPTIONS=--import` and wraps its request to SearXNG's JSON API:

- **Fallback engines.** If SearXNG's own engines return fewer than `SEARXNG_FALLBACK_MIN_RESULTS` (5) hits, the query is repeated with `SEARXNG_FALLBACK_ENGINES` (DuckDuckGo, Yahoo, Mojeek, Yep, Presearch) and the results are appended. Disabled engines can still be queried by name, so the web UI stays on the upstream set. Searches with an explicit `engines` or a non-general `categories` are left alone.
- **`site:` queries** also try `SEARXNG_FALLBACK_SITE_ENGINES` (Yahoo, which honours `site:`), and every result outside the named site is dropped, since Mojeek, Yep and others may ignore the operator.
- **Blocked engines.** SearXNG answers HTTP 200 with an empty list when its engines are blocked; the reasons are only in `unresponsive_engines`, which mcp-searxng never shows, so agents used to rephrase instead of waiting. Now an empty result with blocked engines becomes an error naming them and the minutes until SearXNG retries them.

It fails open: if mcp-searxng's internals change, a warning goes to the container log and the server runs unpatched. Fallback results are only as relevant as those engines make them; nonsense queries get Yep's loose matches instead of nothing.

## When arXiv itself is the problem

arXiv's export API is periodically degraded: `https://export.arxiv.org/api/query` answers `Rate exceeded.` (HTTP 429) on every cache miss, or accepts the connection and never replies, while `arxiv.org` web pages and RSS stay perfectly healthy. It is not per-IP — it reproduces from unrelated public addresses — and it is not the User-Agent. Cached queries keep returning instantly from Fastly, which makes it look intermittent.

Confirm it in one command, from anywhere:

```bash
curl -s -o /dev/null -w '%{http_code} %{time_total}s\n' "https://export.arxiv.org/api/query?search_query=all%3Aelectron&start=9999&max_results=1"
```

A high `start` offset forces a cache miss. `200` means the API is fine and the problem is local; `429` or a timeout means wait it out. Nothing in this stack can work around it — every discovery tool (`search_papers`, `get_abstract`, `download_paper`, `export_citations`) goes through that one endpoint. `semantic_search` only searches papers already downloaded, so it is no help for finding new ones. `citation_graph` uses Semantic Scholar and keeps working.

### The patch

`arxiv-patches/sitecustomize.py` is mounted into the container's `site-packages`, where CPython's `site` module imports it automatically before the server starts. It does two unrelated jobs: enforcing arXiv's rate limit, and failing fast when arXiv is degraded.

#### Enforcing the terms of use

[arXiv's API terms](https://info.arxiv.org/help/api/tou.html) ask for "no more than one request every three seconds, and ... a single connection at a time". Upstream has an `ArxivRateLimiter(min_interval=3.0)`, but it gates whole *operations*, and three paths slip past it:

- retries inside `_rate_limited_get` happen *after* the gate has been entered, and the jittered backoff starts at `2.0 * (0.5 + random())` — so a retry can re-send barely a second after the request it is retrying
- `download._fetch_html_content` calls `httpx.get("https://arxiv.org/html/...")` directly, with no gate at all
- `resources/papers.py` drives the `arxiv` package ungated, once per paper in a loop; that package keeps its own 3 s clock, but it is a *separate* clock, so a search over httpx followed by a metadata lookup over requests can still land inside the window

The patch gates the HTTP transports instead — `httpx.Client._send_single_request`, `httpx.AsyncClient._send_single_request` and `requests.Session.send` — against one shared clock, for any host that is `arxiv.org` or a subdomain of it. That makes the limit structural: no code path, present or future, reaches arXiv without passing through it. Semantic Scholar is untouched, since the TOU is arXiv's alone. `_send_single_request` is the per-hop funnel rather than `send`, so redirects are counted individually.

Callers *reserve* the next free slot rather than sleeping a computed delay, so simultaneous requests queue up 3 s apart instead of all waiting 3 s and then firing together. Five concurrent requests measure as 0.16, 3.05, 6.06, 9.05, 12.04 s. The lock is held only long enough to claim a slot, never across the request, so a slow download cannot wedge the gate.

That covers the spacing half of the TOU. The "single connection at a time" half still comes from upstream's operation-level lock, which is held across each search and download; serialising at the transport layer too would mean holding a lock across streamed response bodies, which is how downloads deadlock.

`ARXIV_MIN_INTERVAL` sets the interval. There is no reason to lower it.

One cosmetic consequence: upstream's log line `arXiv 429; retrying in 2.4s` now reports only its own backoff, not the real wait. The gate tops that up to 3 s before the request actually leaves, so the number in the log is a lower bound.

#### Failing fast

Upstream reacts badly to a degraded API. It retries 429/503 five times with exponential backoff, gives each attempt a 30 s HTTP timeout plus one extra 30 s retry on timeout, and then reports the timeout rather than the rate limiting that actually happened. An agent blocks for roughly two minutes and is told `arXiv request timed out after retry` — which reads as a transient glitch worth retrying, so it tries again.

Three changes:

- the retry budget is trimmed to `ARXIV_MAX_RETRIES` attempts with backoff capped at `ARXIV_MAX_BACKOFF_SECONDS`
- plain-numeric httpx timeouts are capped at `ARXIV_HTTP_TIMEOUT`, which covers the query paths but leaves PDF streaming's composed `httpx.Timeout` alone
- repeated timeouts are re-raised as upstream's own `ArxivRateLimitError`, so they come back as the soft `{"status": "rate_limited", "retry_after_seconds": ...}` payload with `isError: false` instead of a bare tool error

A search against a degraded arXiv now costs about 8 s end to end, down from roughly two minutes, and returns a status an agent can act on. Nothing changes when arXiv is healthy: a successful request never enters the retry loop.

Both halves are best-effort throughout. Every step is wrapped so that a renamed constant or a restructured module leaves the server running unpatched rather than broken, and the mount path is version-pinned to `python3.11` — if upstream moves to a newer interpreter the file is simply never imported.

## Notes

- Never install the arXiv server with `npx` or npm. An unrelated npm package squats the name. It is PyPI and `uv` only, which building from the Dockerfile sidesteps entirely.
- A free Semantic Scholar API key improves `citation_graph` reliability but is not required; unauthenticated requests work until quota exhaustion. `semantic_search` needs the upstream `[pro]` extra.
- Some engines (DuckDuckGo, Brave, Qwant, Google) CAPTCHA or rate-limit this instance, especially under parallel agents. It degrades gracefully: the engines that answer are used, and `fallback.mjs` adds others when too few do.
- `limiter` is disabled in `settings.yml`. It exists to stop public instances being scraped and would only throttle our own agent.
- Data lives in `searxng-config/` and `arxiv-mcp-papers/` under `MCP_DATA_DIR` (default `./data`, set in `.env`).
