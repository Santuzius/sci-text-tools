# sci-text-tools

Tools for the agent skills [sci-text-research](https://github.com/Santuzius/sci-text-research-skill) (finding and reading sources) and [sci-text-writing](https://github.com/Santuzius/sci-text-writing-skill) (writing and reviewing text against its sources). Each skill asks on its first use which of these you want, helps install them and records the choice in your global agent instructions (`~/.claude/CLAUDE.md` for Claude Code), so it does not ask again.

Everything runs locally; the MCP servers bind to `127.0.0.1` only.

## Tools

| Tool | What it is for | Skill | Install |
|---|---|---|---|
| SearXNG MCP (`searxng_web_search`, `web_url_read`) | Second search engine beside the agent's built-in one: reaches publisher pages (ScienceDirect, IEEE Xplore, Springer), honours `site:`, reads static pages and PDFs verbatim | research | [mcp-web-search](mcp-web-search/README.md), Docker |
| arXiv MCP (`download_paper`, `read_paper_section`, `get_paper_latex_section`, `citation_graph`) | Preprints by arXiv ID: full text, LaTeX source by section, references | research | [mcp-web-search](mcp-web-search/README.md), Docker |
| fetcher MCP (`fetch_url`) | Quick read of a single page that loads its content with JavaScript; optional, web-renderer covers more | research | [mcp-web-search](mcp-web-search/README.md), Docker |
| web-renderer (`render_page`) | Pages plain readers cannot: JavaScript, load-more buttons, pagination, iframes, PDFs behind links. On Linux it also passes bot checks through a separate browser; elsewhere the agent reports such pages for you to open yourself | research | [agent-browser-nix](https://github.com/Santuzius/agent-browser-nix#without-nix-windows-macos-other-linux), uv |
| humanizer (`humanizer_analyze_german`) | Style pass: sentence lengths, burstiness, colons, semicolons and an editable list of words that sound generated | writing | [humanizer](humanizer/README.md), uv |
| [Zotero](https://www.zotero.org/download/) | Reference manager: holds the PDFs, exports the project's `.bib` whose `file` fields lead the agent to them, takes new sources so entry and PDF stay in sync, and is where you highlight the passages from the citation table | both | installer from zotero.org |
| [Zotero MCP plugin](https://github.com/cookjohn/zotero-mcp) | Lets the agent search the Zotero library directly, also for sources not yet in the project's `.bib`; optional, the agent can also search the Zotero storage folder | both | `.xpi` from its releases page via Tools → Add-ons; enable the server under Settings (Preferences) → Zotero MCP Plugin; then `claude mcp add --scope user --transport http zotero http://127.0.0.1:23120/mcp` |
| [Obsidian](https://obsidian.md/download) | Reading the citation tables and other Markdown reports the skills write: tables render, and a link shows as its text only | writing | installer from obsidian.md; open the project's `temp/` folder (or the whole project) as a vault |

Prerequisites, depending on the choice:

- **Docker** for the three MCP servers in `mcp-web-search/`: [Docker Desktop](https://docs.docker.com/desktop/) on Windows and macOS, Docker Engine with the Compose plugin on Linux.
- **[uv](https://docs.astral.sh/uv/getting-started/installation/)** and **git** for web-renderer and the humanizer; uv installs Python and the dependencies itself.
  - On Windows, PowerShell's default execution policy blocks the uv installer; run it as the uv documentation shows: `powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"`. Git: [Git for Windows](https://git-scm.com/downloads/win). Open a new terminal afterwards, so both are on the path.

## Companion skills

| Skill | What it is for | Recommended for |
|---|---|---|
| [temp-files-management](https://github.com/Santuzius/temp-files-management-skill) | Where downloaded papers, text extractions and reports such as citation tables go | both |
| [do-not-reinvent-the-wheel](https://github.com/Santuzius/do-not-reinvent-the-wheel-skill) | Check facts about versions, APIs and tools before relying on them; negative claims need evidence | both |
| [common-sense-communication](https://github.com/Santuzius/common-sense-communication-skill) | Short answers, one question at a time, checking your own text without rewriting what is right | both |
| [source-citations](https://github.com/Santuzius/source-citations-skill) | References in code comments, docstrings and notebooks; links in Markdown and Office documents | writing, when the text comes with code |

Install a skill by cloning it into the skills folder under its name (`git clone https://github.com/Santuzius/temp-files-management-skill.git ~/.claude/skills/temp-files-management`; on Windows `$HOME\.claude\skills\…` in PowerShell). A skill loads when its description matches the task. To have it in every session, also import it in `~/.claude/CLAUDE.md`:

```markdown
## Scratch files
@~/.claude/skills/temp-files-management/SKILL.md
```

## Repository layout

| Path | Content |
|---|---|
| `mcp-web-search/` | Docker Compose stack: SearXNG with its MCP server, arXiv MCP, fetcher MCP, and patches for rate limits and fallback engines |
| `humanizer/` | Local humanizer MCP server with a German tool and word list |

## License

MIT, see [LICENSE](LICENSE). The servers started from here keep their own licenses.
