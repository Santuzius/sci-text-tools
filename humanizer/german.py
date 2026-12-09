# /// script
# requires-python = ">=3.10"
# dependencies = [
#     "mcp>=1.2,<2",
#     "pydantic>=2",
#     "simplemma",
#     "humanizer-mcp @ git+https://github.com/aousabdo/humanizer-mcp@15234f866010fa6bf20a0492a27a5ea0ddd1dccc",
# ]
# ///
"""German extension of aousabdo/humanizer-mcp: adds the tool humanizer_analyze_german to the upstream server and starts it unchanged.

The upstream word lists are English, so on German text this tool reports what carries in any language (sentence lengths, burstiness, paragraph uniformity), counts colons and semicolons, and searches an editable word list; entries marked (Verb) match every inflected form via simplemma. The list is ki_woerter_de.md beside this file unless HUMANIZER_WORDLIST names another one, as an environment variable or in a .env file beside this file (the environment variable wins). The list is read on every call, so edits apply without a restart. `python3 german.py check FILE...` prints the same report without MCP; without Nix, `uv run --script german.py` installs the dependencies listed in the header above.
"""

import json
import os
import pathlib
import re
import statistics
import sys

import simplemma
from humanizer_mcp import server as h

HIER = pathlib.Path(__file__).resolve().parent
ABKUERZUNGEN = ["z. B.", "d. h.", "u. a.", "o. Ä.", "bzw.", "vgl.", "ggf.", "evtl.", "ca.", "usw.", "etc.", "Abschn.", "Kap.", "Tab.", "Abb.", "Gl.", "Nr.", "S."]


def liste_pfad() -> pathlib.Path:
    """Path of the word list: HUMANIZER_WORDLIST from the environment, else from .env beside this file, else the bundled list. A relative path counts from this file's folder."""
    wert = os.environ.get("HUMANIZER_WORDLIST", "")
    env = HIER / ".env"
    if not wert and env.is_file():
        for zeile in env.read_text(encoding="utf-8").splitlines():
            name, _, rest = zeile.strip().partition("=")
            if name.strip() == "HUMANIZER_WORDLIST":
                wert = rest.strip().strip('"').strip("'")
    if not wert:
        return HIER / "ki_woerter_de.md"
    pfad = pathlib.Path(os.path.expandvars(wert)).expanduser()
    return pfad if pfad.is_absolute() else HIER / pfad


def liste_lesen() -> list[tuple[str, str, re.Pattern, str]]:
    eintraege = []
    for zeile in liste_pfad().read_text(encoding="utf-8").splitlines():
        teile = [t.strip() for t in zeile.strip().strip("|").split("|")]
        if not zeile.startswith("|") or len(teile) < 2 or teile[0] in ("Wort", "") or set(teile[0]) <= set("-:"):
            continue
        if teile[0].endswith(" (Verb)"):
            eintraege.append((teile[0], teile[1], re.compile(r"\w+"), teile[0].removesuffix(" (Verb)").lower()))
            continue
        wort, ganz = teile[0].strip('"'), teile[0].startswith('"') and teile[0].endswith('"')
        anfang = r"(?<!\w)" if wort[:1].isalnum() else ""  # a word boundary only where the entry starts with a letter; ", nicht" follows a word directly
        eintraege.append((wort, teile[1], re.compile(anfang + re.escape(wort).replace(r"\ ", r"\s+").replace(r"\?", r"\w").replace(r"\*", r"\w*") + (r"(?!\w)" if ganz else ""), re.IGNORECASE), ""))
    return eintraege


def latex_entfernen(s: str) -> str:
    s = "\n".join(z for z in s.splitlines() if not z.lstrip().startswith("%"))
    s = re.sub(r"\\begin\{(table|figure|equation|align)\*?\}.*?\\end\{\1\*?\}", "", s, flags=re.S)
    s = re.sub(r"\\(chapter|section|subsection|subsubsection|paragraph)\*?\{[^}]*\}", "\n", s)
    s = re.sub(r"\\label\{[^}]*\}", "", s)
    s = re.sub(r"\\(text|paren)?cite[pt]?(\[[^\]]*\])*\{[^}]*\}", "", s)
    s = re.sub(r"\$[^$]*\$", "X", s)
    s = re.sub(r"\\(ref|eqref|autoref)\{[^}]*\}", "1", s)
    s = re.sub(r"\\(textbf|textit|emph|acs|acl|ac)\{([^}]*)\}", r"\2", s)
    s = re.sub(r"\\(begin|end)\{(itemize|enumerate)\}|\\item", "", s)
    s = s.replace("~", " ").replace("--", "–").replace("\\glqq{}", "„").replace("\\grqq{}", "“")
    s = re.sub(r"[ \t]+", " ", s)
    return re.sub(r"\n\s*\n+", "\n\n", s).strip()


def saetze(text: str) -> list[str]:
    for a in ABKUERZUNGEN:
        text = text.replace(a, a.replace(".", "<P>"))
    return [s.replace("<P>", ".") for s in h.split_sentences(text)]


def analysieren(roh: str, latex: bool) -> dict:
    text = latex_entfernen(roh) if latex else roh
    s = saetze(text)
    laengen = [h.count_words(x) for x in s]
    b = h.calculate_burstiness(laengen)
    treffer = []
    for nr, zeile in enumerate(roh.splitlines(), 1):
        if latex and zeile.lstrip().startswith("%"):
            continue
        for wort, lieber, muster, grundform in liste_lesen():
            for m in muster.finditer(zeile):
                if grundform and simplemma.lemmatize(m.group(), lang="de").lower() != grundform:
                    continue
                treffer.append({"zeile": nr, "wort": wort, "lieber": lieber, "kontext": zeile[max(0, m.start() - 40):m.end() + 40]})
    return {
        "saetze": len(s),
        "woerter": h.count_words(text),
        "satzlaenge": {"mittel": round(statistics.mean(laengen), 1) if laengen else 0, "median": statistics.median(laengen) if laengen else 0, "max": max(laengen, default=0), "ueber_30": sum(l > 30 for l in laengen)},
        "burstiness": b,
        "burstiness_bewertung": "zu gleichförmig" if b < 0.35 else "knapp" if b < 0.45 else "gut",
        "doppelpunkte": text.count(":"),
        "semikolons": text.count(";"),
        "absaetze": h.check_paragraph_uniformity(text),
        "ki_woerter": treffer,
        "ziele": "Burstiness etwa 0,5 (über 0,45, nicht künstlich hoch), 0 Semikolons, Doppelpunkte nur vor Formeln und Listen, Satzlänge im Mittel etwa 15 Wörter, wenige Sätze über 30 Wörter",
        "liste": str(liste_pfad()),
    }


@h.mcp.tool(
    name="humanizer_analyze_german",
    annotations={"title": "Analyze German Text for AI Tells", "readOnlyHint": True, "destructiveHint": False, "idempotentHint": True, "openWorldHint": False},
)
async def analyze_german(path: str = "", text: str = "", latex: bool | None = None) -> str:
    """Analyze German text, plain or LaTeX, for what makes it read like LLM output.

    Give either `path` (a local file, e.g. a .tex chapter) or `text`. LaTeX is stripped before counting (formulas become X, tables, equations, citations and labels are removed); `latex` defaults to true for .tex files and for text containing LaTeX commands. Returns sentence count and lengths, burstiness, colons, semicolons, paragraph uniformity, and hits from the editable German AI-word list with line number, suggested replacement and context. A hit is a hint, not a ban: a technical term may be right.
    """
    if path:
        roh = pathlib.Path(path).expanduser().read_text(encoding="utf-8")
    elif text:
        roh = text
    else:
        return json.dumps({"fehler": "path oder text angeben"}, ensure_ascii=False)
    if latex is None:
        latex = path.endswith(".tex") or bool(re.search(r"\\(begin|cite|ref|label|section)\b", roh))
    return json.dumps(analysieren(roh, latex), ensure_ascii=False, indent=1)


if __name__ == "__main__":
    if sys.argv[1:2] == ["check"]:
        sys.stdout.reconfigure(encoding="utf-8")  # Windows consoles default to a legacy code page
        for datei in sys.argv[2:]:
            print(f"== {datei}")
            print(json.dumps(analysieren(pathlib.Path(datei).read_text(encoding="utf-8"), datei.endswith(".tex")), ensure_ascii=False, indent=1))
    else:
        h.main()
