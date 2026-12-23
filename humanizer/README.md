# humanizer

Local MCP server that scores how much a text reads like LLM output and says what to change. It wraps [aousabdo/humanizer-mcp](https://github.com/aousabdo/humanizer-mcp), pinned to the reviewed commit `15234f8` (v0.2.0: standard library plus `mcp` and `pydantic`, no network calls), and adds one tool for German text from `german.py` without changing upstream code. Nothing leaves the machine; the hosted instance of upstream is not used.

## Example result

[PlagAware's AI detection](https://www.plagaware.com/de/ki-detektor) on a German scientific text of about 48,500 words whose style was revised with `humanizer_analyze_german`. Green marks wording untypical of AI-generated text, red marks typical wording:

![PlagAware overview of the whole text: almost entirely green, with a few thin red lines](example-plagaware.png)

## Install and register

Linux, macOS and Windows, with [uv](https://docs.astral.sh/uv/getting-started/installation/) and git installed. Clone this repository to a folder where it stays (for example `~/sci-text-tools`, on Windows `C:\Users\me\sci-text-tools`), not into a project or temporary folder: the registered server runs from there. Then run the check once, so that uv installs Python and the dependencies listed at the top of `german.py` before the first MCP start (Claude Code gives a server about 30 seconds to answer), and register the server:

```sh
git clone https://github.com/Santuzius/sci-text-tools.git ~/sci-text-tools
uv run --script ~/sci-text-tools/humanizer/german.py check ~/sci-text-tools/README.md
claude mcp add --scope user humanizer -- uv run --script <path to this folder>/german.py
```

On Windows write the path with backslashes, for example `C:\Users\me\sci-text-tools\humanizer\german.py`. Later starts take a few seconds.

With Nix, `./mcp-humanizer` does the same with nixpkgs' Python and clones the pinned upstream commit once into `~/.local/share/mcp-humanizer/`:

```sh
claude mcp add --scope user humanizer <path to this folder>/mcp-humanizer
```

Without MCP, `uv run --script german.py check FILE...` (or `./mcp-humanizer check FILE...`) prints the German report for each file.

## Tools

| Tool | Use |
|---|---|
| `humanizer_analyze_german` | German text or a `.tex` file by `path`: LaTeX stripped, sentence lengths, burstiness, colons, semicolons, paragraph uniformity, readability with the hardest sentences, hits from the word list with line numbers |
| `humanizer_analyze_ai_tells` | risk score, reasons, fix list (English) |
| `humanizer_quick_vocab_scan` | word and phrase scan (English) |
| `humanizer_get_rewrite_instructions` | rewrite plan by text type (`academic` etc.) |
| `humanizer_compare_before_after` | metrics of two versions side by side |
| `humanizer_humanize_text` | mechanical rewrite; do not use on German or LaTeX |

## Word list

`ki_woerter_de.md` is a Markdown table `Wort | lieber` with words and phrases that sound generated, and a suggested replacement. Its introduction explains the matching rules (word starts, `"whole words"`, `?` and `*`, `(Verb)` for every inflected form). The list is read on every call, so edits apply without a restart.

To use a list of your own instead, set `HUMANIZER_WORDLIST` to its path, either in the registration (`claude mcp add --scope user humanizer -e HUMANIZER_WORDLIST=<path to list> -- uv run --script <path>/german.py`) or in a `.env` file in this folder; `.env.example` shows the line. The environment variable wins over `.env`. Copy `ki_woerter_de.md` as a start, since the custom list replaces the bundled one.

## Readability

`lesbarkeit` rates every sentence with the first [Wiener Sachtextformel](https://de.wikipedia.org/wiki/Lesbarkeitsindex#Wiener_Sachtextformel), which combines sentence length with the shares of long, polysyllabic and monosyllabic words into a school grade: 4 is very easy, 15 and more very hard. The report gives the median of the text and the ten hardest sentences of at least 20 words, each with its line, its Gunning Fog index (`fog`), its Wiener value (`wiener`) and the median of the Wiener values over it and its two neighbours on each side (`umgebung`). The list is ordered by Gunning Fog, which reacts more to sentence length and so finds sentences worth splitting. The index is `0.4 · (words + percentage of complex words)`, and a word counts as complex from four syllables instead of the original three, because German words are longer. PlagAware also adapts the index to German but does not publish how, so the values differ from its own. PlagAware colours sentences by such a [median over five](https://www.plagaware.com/de/ki-detektor) by default, so a short sentence between hard ones appears red there too.

Both formulas know only lengths. In technical text the long terms dominate the value of a single sentence, so use the list to find sentences to read again, not as a score to push down.

## Limits

The upstream word lists, phrase lists and the contraction check are English; use `humanizer_analyze_german` for German. On German text only the language-free upstream signals carry: sentence-length variation (burstiness), paragraph uniformity and dash count. LaTeX's `--` counts as an em dash there, so strip LaTeX before using the upstream tools. `humanizer_humanize_text` swaps English words and inserts contractions; on German it does nothing useful and on LaTeX it can break markup.
