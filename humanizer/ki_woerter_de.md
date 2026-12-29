# Deutsche KI-Wörter

Wörter und Wendungen, die nach KI klingen. Das MCP-Tool `humanizer_analyze_german` (oder `./mcp-humanizer check DATEI`) liest die Liste bei jedem Aufruf neu und sucht jede Zeile der Tabelle im Text, ohne Rücksicht auf Groß- und Kleinschreibung und nur am Wortanfang. „verwert“ trifft also auch „verwertet“. Ein Eintrag in Anführungszeichen wie `"etwa"` trifft nur das ganze Wort, also nicht „etwas“. `?` steht für genau einen Buchstaben, `*` für beliebig viele: `"tr?g*"` trifft „trägt“, „tragen“ und „trug“, aber nicht „Vertrag“. Ein Verb im Infinitiv mit `(Verb)` dahinter, etwa `tragen (Verb)`, trifft jede Form mit dieser Grundform: „trägt“, „trug“, „getragen“, aber nicht „Träger“ oder „Vertrag“. Verben mit Vorsilbe brauchen einen eigenen Eintrag (`beitragen (Verb)`), und ein abgetrenntes „trägt … bei“ zählt als „tragen“. Eine Wendung aus mehreren Wörtern muss genau so im Text stehen. Die Spalte „lieber“ ist nur ein Vorschlag und darf leer bleiben. Eine eigene Liste im selben Format ersetzt diese, wenn `HUMANIZER_WORDLIST` auf sie zeigt (siehe README).

| Wort | lieber |
|---|---|
| darüber hinaus | außerdem |
| überdies | außerdem |
| zudem | außerdem, dazu, außer etw., neben etw. |
| gleichwohl | trotzdem |
| letztlich | streichen |
| letztendlich | streichen |
| maßgeblich | stark, wichtig |
| essenziell | nötig, notwendig |
| unerlässlich | nötig, notwendig |
| ganzheitlich | |
| vielschichtig | |
| facettenreich | |
| nahtlos | |
| beleuchten | betrachten, zeigen |
| spielt eine zentrale Rolle | ist wichtig für |
| spielt eine entscheidende Rolle | ist wichtig für |
| es ist wichtig zu beachten | man beachte |
| es sei angemerkt | streichen |
| unterstreichen (Verb) | zeigen; nur im übertragenen Sinn, „unterstrichen“ als Formatierung bleibt stehen |
| verdeutlichen (Verb) | zeigen |
| "verdeutlicht" | zeigen |
| gibt Auskunft | zeigt |
| verwert | nutzen |
| "Abbild" | Ersatz, Modell, Bild, Darstellung |
| steckt in | |
| fasst die | gibt an; bei „fasst die … zusammen“ das „zusammen“ mit streichen |
| tragen (Verb) | gelten, halten, greifen; nur in diesem Sinn (z. B. „das Argument trägt“), sonst stehen lassen (z. B. „trägt … bei“, „Last tragen“, „Rechnung tragen“) |
| "etwa" | ungefähr (vor Zahlen), beispielsweise, zum Beispiel (vor Beispielen) |
| ist gezeigt | gilt, zeigt sich, wurde festgestellt |
| besagen (Verb)| bedeuten, lauten |
| "besagt" | bedeuten, lauten |
| "besagte" | bedeuten, lauten |
| "gleich wie" | unabhängig davon, wie |
| "gleich welch*" | unabhängig davon, welch... |
| "gleich wo" | unabhängig davon, wo |
| "gleich wann" | unabhängig davon, wann |
| ", nicht" | nur beim Kontrast „X, nicht Y“: nicht ... sondern ..., kein(e, -er, -em, -en) ... sondern ..., jedoch, aber, trotzdem; sonst stehen lassen (z. B. „nicht deterministisch“, „nicht mehr“) |
| ", kein*" | nur beim Kontrast „X, kein Y“: nur, statt, sondern; sonst stehen lassen (z. B. „…, keine Rolle spielen“ als eigener Satzteil) |
| ", also" | folgernd: sodass, deshalb, und demzufolge; erklärend („X, also Y“ = das heißt): das heißt, Klammer oder streichen |
| wertig | zahlen (dreiwertig, zweiwertig): streichen |
| ", denn" | weil, da |
| stützen (Verb) | Sonderfall "sich stützen auf": nicht streichen, sondern mit "beruhen auf" und "basieren auf" ungefähr gleichmäßig mischen, je nachdem, was passt: stützen für Belege und Entscheidungen, beruhen für die Grundlage einer Aussage, basieren für das, worauf etwas aufgebaut ist |
| gedeutet | wie in "gedeutet wird ...": interpretiert, erklärt, betrachtet |
| hervorrufen (Verb) | verursacht werden, entstehen durch |
| zurückgehen (Verb) | wie "zurückgehen auf": verursacht werden, entstehen durch |
| "eigens" | selbst, getrennt, auf … abgestimmt oder streichen |
| selbst umgesetzt | im Rahmen dieser Arbeit implementiert |
| "verfährt" | Satz direkt formulieren („So verfährt auch X, das Y tut“: „Auch X tut Y“), vorgehen |
