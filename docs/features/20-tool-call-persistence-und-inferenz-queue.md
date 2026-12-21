# Tool-Call-Persistenz, Kontext und Inferenz-Queue

Status: Spezifikation finalisiert; Implementierungsfreigabe und Abnahme offen

## Ziel und Geltungsbereich

Avalon speichert ausgewählte Web-Tool-Ergebnisse dauerhaft und stellt sie im Chat-Kontext zeitlich abgestuft bereit. Detailinhalte bleiben gezielt abrufbar. Die Verarbeitung großer Ergebnisse hält den aktiven Kontext begrenzt; Summary und Lead werden nach der Antwort an den Client erzeugt.

Das Vorhaben umfasst zunächst ausschließlich `web.httpx_fetch`, `web.ai_fetch`, `web.serp_search` und `web.ai_search`. Andere Tools werden nicht durch diese Regeln erfasst. Eine lokale Queue koordiniert Text-LLM-Hauptaufrufe und ihre nachgelagerten Inferenzen. Audio wird separat betrachtet.

Diese Spezifikation beschreibt den im Refinement zuletzt vereinbarten Stand; frühere, davon abweichende Gesprächsstände gelten nicht.

## Begriffe

- **Main-Call:** ein Chat-Turn, ein direkter Text-LLM-Aufruf oder eine interne geplante Chat-Aufgabe.
- **Alpha-Turn:** der Chat-Turn, in dem das Tool-Ergebnis erzeugt oder aus dem Cache zurückgegeben wird. Folge-Turns sind darauf folgende Chat-Turns desselben Threads, nicht einzelne Modellaufrufe im Tool-Loop.
- **Detailinhalt:** der vollständige für ein einzelnes Ergebnis gespeicherte Tool-Inhalt. Bei `web.ai_fetch` ist das die vollständige von Tavily zurückgelieferte Ausgabe, nicht notwendigerweise die vollständige Webseite.
- **Summary:** eine aus Chunks des Detailinhalts erzeugte strukturierte Verdichtung.
- **Lead:** eine kompakte Verdichtung der Summary mit höchstens 100 Wörtern.
- **Deferred Operation:** eine während oder nach dem Main-Call registrierte nachgelagerte Aufgabe, die vor dem nächsten Main-Call verarbeitet wird.

## Lokale Inferenz-Queue

### Reihenfolge und Zuständigkeit

Die Queue serialisiert Main-Calls, einschließlich interner geplanter Chat-Aufgaben. Geplante Aufgaben warten wie andere Main-Calls, bis laufende Deferred Operations abgeschlossen sind. Die Queue umfasst auch die LLM-Inferenzen für Content-Summary, Lead, bestehende Chat-Kompression und automatische Titelgenerierung. Sie ist lokal; eine externe Message-Queue ist nicht vorgesehen.

1. Ein Main-Call wird eingereiht und erhält zur Ausführung seinen Modell- und Think-Kontext.
2. Der Chat-Main-Call führt seinen vollständigen Tool-Loop aus. Ein Tool-Aufruf kann Deferred Operations registrieren, führt die Summary-Inferenz aber nicht innerhalb des MCP-Aufrufs aus.
3. Der Main-Call beendet seine Haupt-Inferenz und liefert dem Client das Ergebnis; bei Chat-Streaming bedeutet dies insbesondere die Fertigmeldung der Antwort.
4. Die registrierten Deferred Operations werden unmittelbar danach in Registrierungsreihenfolge (FIFO) abgeschlossen.
5. Erst danach startet der nächste wartende Main-Call. Das Zusammenstellen seines Chat-Kontexts muss die abgeschlossenen Ergebnisse berücksichtigen.

Eine während des Tool-Calls registrierte Content-Summary steht vor der später registrierten Chat-Kompression. Bei mehreren erfolgreichen, nicht gecachten Ergebnissen wird jedes Ergebnis separat registriert. Die bestehende Startreihenfolge von Chat-Kompression und Titelgenerierung wird sequenziell umgesetzt: erst Kompression, dann Titelgenerierung. Bestehende fallspezifische Regeln für deren Fehlerbehandlung bleiben erhalten.

Sub-Inferenzen gehören zur Verarbeitungseinheit des auslösenden Main-Calls. Sie dürfen sich nicht als unabhängige Main-Calls hinter diesen einreihen und von ihm abgewartet werden: Das würde einen Deadlock verursachen. Summary und Lead verwenden Modell und Think-Modus des auslösenden Requests; die bestehenden Einstellungen von Chat-Kompression und Titelgenerierung bleiben erhalten. Die aktuellen Request-Verträge erlauben bei Chat und direktem LLM-Aufruf die Modellauswahl; ein explizit ausgewähltes Modell ist an die jeweilige Runtime gebunden.

Direkte MCP-Aufrufe außerhalb eines Chat-Turns werden unmittelbar in die Queue eingereiht und ausgeführt, sobald sie an der Reihe sind. MCP-Aufrufe innerhalb eines laufenden Main-Calls bleiben Teil seiner Verarbeitungseinheit; ihre Deferred Operations werden dort registriert, damit kein Main-Call auf einen hinter ihm eingereihten Sub-Call wartet.

Die Invocation-ID wird über die Aufrufgrenzen mitgeführt. Ein MCP-Aufruf wird dem laufenden Main-Call nur zugeordnet, wenn seine Invocation-ID mit der des Main-Calls übereinstimmt; andernfalls ist er eigenständig. Workflow-Prozesse erhalten die Invocation-ID in ihrem Ausführungskontext und geben sie im Header `X-Avalon-Invocation-ID` an den Backend-Client weiter. Dies gilt auch für LLM- und MCP-Aufrufe aus dem Workflow, damit insbesondere ein wartender nicht interaktiver Workflow keinen Deadlock mit seinem Main-Call erzeugt.

Die ID wird von der Queue für jeden eigenständigen Main-Call vergeben und bleibt über seine gesamte Lebensdauer gültig. Der interne MCP-Client reicht sie sowohl im HTTP-Header als auch im bestehenden MCP-Ausführungskontext weiter. Ein nach Ende des Main-Calls eintreffender Aufruf wird erneut als eigenständige Arbeit behandelt.

Trennt ein Client die Verbindung, während sein Main-Call wartet, wird der wartende Call entfernt. Ein laufender Chat-Turn wird bei Verbindungsabbruch abgebrochen. Bereits gespeicherte Ergebnisse und registrierte Deferred Operations dürfen entweder fertiggestellt oder abgebrochen werden; die einfachere Umsetzung ist zu wählen.

Es gibt keine allgemeine, einheitliche Fehlerbehandlung für alle Deferred Operations. Für die neuen Summary- und Lead-Aufgaben gelten die unten festgelegten Regeln.

## Persistenz und Identität

### Speicherung

Tool-Ergebnisse werden dauerhaft unter `~/.avalon/storage/tool_calls/` gespeichert. Vorgesehen ist eine Tabelle `tool_call_results` mit interner ID, externer ID, Tool, Erstellungszeit, Länge und Datei-Referenzen. Die konkrete Ausgestaltung des Datenbankschemas, der Search-Treffer-Identität zwischen Suchläufen desselben Tools und der Thread-Zuordnung liegt bei der Implementierung und erfüllt die hier beschriebenen Verträge.

Externe IDs kennzeichnen den Ergebnistyp beziehungsweise das Tool, beispielsweise `serp_123`, `ai_src_124`, `httpx_125` und `ai_ft_126`. Die interne Datenbank-ID und die externe ID sind getrennte Felder. Ein Search-Eintrag besitzt eine eigene ID und verweist auf die IDs seiner Einzeltreffer.

Für `web.httpx_fetch` wird die ursprüngliche HTML-Seite als `.html` gespeichert und der extrahierte Markdown-Inhalt als `.md` daneben abgelegt. Für Text und bereits als Markdown vorliegende Inhalte sind `.txt` beziehungsweise `.md` vorgesehen. Die Markdown-Datei enthält den vollständigen gespeicherten Detailinhalt, bevor ein Inhalt für den Kontext begrenzt wird. PDF, DOCX und ODT sind nicht Bestandteil dieses Vorhabens.

Summary und Lead werden als separate Markdown-Dateien neben dem Originalinhalt gespeichert: `<file-name> - summary.md` und `<file-name> - lead.md`.

Die ursprüngliche URL bleibt unverändert gespeichert. Für Fetch-Ergebnisse wird vorerst kein Titel gespeichert; URL, Lead und Summary stehen zur Verfügung. Ein Search-Titel wird aus den Suchkriterien gebildet, zum Beispiel `Search results for ai development`.

Ein Search-Eintrag enthält Tool, Suchkriterien, Zeitstempel und Referenzen auf seine Treffer. Einzeltreffer enthalten insbesondere URL und Titel. Rank und Snippet gehören zur jeweiligen Zuordnung von Suche und Treffer, weil sie sich zwischen Suchen unterscheiden können. Für jeden Treffer von `web.ai_search` werden Summary und Lead seines Snippets separat erzeugt.

Search und Fetch sind unabhängige Ergebnisse: Dieselbe URL erzeugt keine gemeinsame ID und keine technische Verknüpfung zwischen ihnen. Auch die vier Tool-Caches sind voneinander getrennt.

### Cache

Der Cache gilt chatübergreifend; ein wiederverwendetes Ergebnis wird dem jeweiligen Thread zugeordnet. Ein Cache-Hit erfordert dasselbe Tool und die Übereinstimmung aller ergebnisrelevanten Kriterien.

- **Search:** Gültigkeit zwölf Stunden. Query und alle weiteren ergebnisrelevanten Parameter müssen passen, etwa `max_results`, `include_domains`, `exclude_domains` oder die Parameter des jeweiligen Tools. Ein Cache-Hit gibt das gespeicherte Ergebnis mit derselben Such-ID zurück. Eine tatsächlich neu ausgeführte Suche erhält eine neue ID.
- **Fetch:** vorerst unbegrenzte Gültigkeit. Tool und normalisierte URL sind Teil des Schlüssels; bei `web.ai_fetch` zusätzlich die Query und gegebenenfalls weitere ergebnisrelevante Kriterien. `web.ai_fetch` kann mehrere URLs pro Call verarbeiten.
- Ein Cache-Hit registriert keine neue Summary- oder Lead-Aufgabe; vorhandene Ergebnisse werden wiederverwendet.

### URL-Vergleichsschlüssel

Für den Vergleich werden ausschließlich folgende Query-Parameter entfernt:

```text
gclid, dclid, gbraid, wbraid,
utm_id, utm_source, utm_medium, utm_campaign,
utm_source_platform, utm_term, utm_content
```

Alle übrigen Parameter einschließlich Werten und Reihenfolge sowie Schema, Pfad und Fragment bleiben erhalten. Die ursprüngliche URL wird separat unverändert gespeichert. Die Normalisierung verbindet keine Ergebnisse unterschiedlicher Tools.

## Verarbeitung im Alpha-Turn und danach

Die Bereitstellung im Alpha-Turn erfolgt deterministisch in Python. Ein MCP-Call wartet nicht auf eine durch ein LLM erzeugte Summary oder einen Lead.

| Tool | Alpha-Turn | Folge-Turns | Späterer Thread-Kontext |
| --- | --- | --- | --- |
| `web.httpx_fetch`, `web.ai_fetch` | Detailinhalt, begrenzt | Detailinhalt für zwei weitere Turns, begrenzt | ab dem dritten Folge-Turn: ID und Lead |
| `web.serp_search` | vollständiges Suchergebnis | vollständig für zwei weitere Turns | ab dem dritten Folge-Turn: ursprüngliche Query und Result-IDs |
| `web.ai_search` | vollständiges Suchergebnis | ab dem ersten Folge-Turn: Treffer-IDs und jeweilige Leads | Treffer-IDs und jeweilige Leads |

Die Fetch-Begrenzung beträgt initial 10.000 Zeichen und ist konfigurierbar. Bei `web.ai_fetch` gilt sie je zurückgegebener URL. Der vollständige Detailinhalt wird vor der Begrenzung gespeichert. Der Kontext enthält einen kurzen Hinweis, dass Details über `fetch_tool_call_result` abgerufen werden können.

Der vorhandene komprimierte Chat-Kontext muss mit den neuen Regeln zusammenspielen: Der Kontext darf nicht zusätzlich unbegrenzt vollständige Ergebnisse enthalten. Thread-Zuordnung und Altersstufe müssen auch bei einem Cache-Hit im neuen Thread korrekt sein. Es gibt keine bestehenden persistierten Daten, die für diese Umstellung migriert werden müssen.

Die Tool-Ergebnisse werden im Kontext unter `<tool_call_results>` mit toolspezifischen Elementen dargestellt. Welche Elemente enthalten sind, richtet sich nach Tool und Alter gemäß der Tabelle; die folgende Darstellung illustriert die Struktur und legt keine zusätzlichen Inhalte für eine Altersstufe fest:

```xml
<tool_call_results>
  <web_search>
    <id>serp_id</id>
    <lead>...</lead>
    <summary>...</summary>
  </web_search>
  <httpx_fetch>
    <url>http://temp.uri</url>
    <content>...</content>
    <summary>...</summary>
  </httpx_fetch>
</tool_call_results>
```

## Chunking, Summary und Lead

Eine separate Chunking-Klasse verwendet `semchunk`. Eingabe ist Markdown, Ausgabe sind Text-Chunks. Der konfigurierte Wert `chunk_tokens`, initial **3.000**, wird an `semchunk` durchgereicht. Als Token-Schätzung dient:

```python
lambda text: max(1, len(text) // 3)
```

Für jeden neu erzeugten erfolgreichen Fetch beziehungsweise jedes Snippet eines neuen `web.ai_search`-Ergebnisses wird die Verarbeitung nach dem Main-Call registriert. Fetch-Cache-Hits und Search-Cache-Hits starten keine erneute Verarbeitung.

Die Summary wird chunkweise erzeugt. Das Modell erhält die bisherige Summary und den aktuellen Chunk und liefert als strukturiertes JSON eine einfache Liste von Strings mit den neuen Stichpunkten, beispielsweise `["neuer Stichpunkt"]`. Die Beiträge sollen neue Informationen redundanzarm ergänzen und werden deterministisch angehängt. Sobald die Summary die konfigurierbare Grenze von initial **10.000 Zeichen** erreicht oder überschreitet, wird sie bei Bedarf anhand der gemeinsamen Backwalk-Regel gekürzt; weitere Chunks werden nicht verarbeitet.

Wenn die Summary höchstens 100 Wörter enthält, wird sie als Lead verwendet. Andernfalls erzeugt das LLM aus der Summary einen Lead mit höchstens 100 Wörtern als strukturiertes JSON: ebenfalls eine einfache Liste von Strings.

### Wiederholungen und Fallbacks

Für Summary-Erzeugung und Lead-Erzeugung gelten jeweils ein erster Versuch und bei Fehlern bis zu zwei Wiederholungen. Die ersten beiden fehlgeschlagenen Versuche werden auf WARNING protokolliert. Schlägt auch der dritte fehl, wird ein technischer ERROR einschließlich vollständigem Stacktrace protokolliert und der jeweilige Fallback verwendet:

- **Summary:** erste 1.000 Wörter des vollständigen Markdown-Detailinhalts, mit Rücksprung zum letzten `.`, `!`, `?` oder Zeilenumbruch nach der gemeinsamen Backwalk-Regel.
- **Lead:** erste 100 Wörter der Summary, ebenfalls mit Backwalk. Wenn die Summary als Fallback erzeugt wurde, dient diese Fassung als Grundlage.

Ein separater persistenter Fehlerstatus ist nicht vorgesehen; Logging reicht. Die Verarbeitung der Deferred Operations beginnt mit einem INFO-Log. Weitere aussagekräftige INFO-, WARNING-, DEBUG- und ERROR-Logs an wichtigen Stellen gehören zur Implementierung.

## Gemeinsame Begrenzung und MCP-Abruf

Eine gemeinsame deterministische Funktion begrenzt Text für den Fetch-Kontext und den MCP-Abruf; dieselbe Backwalk-Regel gilt beim Summary-Abschneiden und bei den Wort-Fallbacks. Vom jeweiligen Limit wird zum letzten Zeilenumbruch oder Satzzeichen `.`, `!`, `?` zurückgegangen. Der Backwalk beträgt höchstens den konfigurierbaren Anteil von initial **20 %** der jeweiligen Grenze. Wird innerhalb dieses Bereichs kein Trennzeichen gefunden, wird hart an der Grenze geschnitten. Für Wort-Fallbacks bezieht sich die Grenze auf die jeweilige Wortgrenze.

Neue MCP-Capability:

```text
fetch_tool_call_result(id, offset_characters=0, max_characters=10000)
```

Die Funktion liest den Inhalt der zugehörigen Markdown-Datei und liefert den angeforderten Text im Feld `content` sowie mindestens `total_length`, `offset_characters`, `returned_characters`, `has_more` und `next_offset`. Die Offsets und Längen beziehen sich auf Zeichen. Der tatsächliche zurückgegebene Ausschnitt und `next_offset` müssen so zusammenpassen, dass das anschließende Lesen ohne Lücke oder Wiederholung möglich ist.

Der Standardwert für `max_characters` und die Begrenzung des Fetch-Detailinhalts im Kontext verwenden denselben konfigurierbaren Wert, initial 10.000 Zeichen. Die Summary-Grenze ist separat konfigurierbar und ebenfalls initial 10.000 Zeichen.

## Bestehender Code und Integrationspunkte

- `ToolRunner.stream_response` hält Assistant-Tool-Calls und Tool-Responses derzeit im lokalen Verlauf eines einzelnen Turns und dedupliziert identische Calls innerhalb dieses Loops. Erfolgreiche `web.serp_search`- und `web.ai_search`-Ergebnisse werden bereits gesondert als technische Chat-Nachrichten persistiert. Dies muss mit der neuen Persistenz und Kontextdarstellung abgestimmt werden.
- `ChatService.start_turn` baut den aktiven Kontext derzeit vor der eigentlichen Inferenz auf. Bei wartenden Main-Calls muss der Aufbau nach Abschluss der vorherigen Deferred Operations erfolgen, damit aktuelle Leads und Kompressionsergebnisse berücksichtigt werden.
- Die Chat-Route sendet das SSE-`done`-Event vor `finalize_turn`. `finalize_turn` startet heute die Chat-Kompression als Hintergrund-Task und ruft danach die automatische Titelgenerierung auf; diese Arbeiten können sich überschneiden. Künftig gelten die obigen FIFO-Regeln.
- `OllamaRuntime` zählt aktive Inferenzen für den Modellwechsel, serialisiert sie aber nicht. Modellgebundene Runtimes existieren bereits für beide Main-Call-Arten bei expliziter Modellauswahl.
- `WebContentService` extrahiert HTML bereits mit Trafilatura und kürzt derzeit auf 20.000 Zeichen; der vollständige Originalinhalt und das vollständige Markdown müssen vor der neuen Kontextbegrenzung gespeichert werden.
- `web.ai_fetch` übergibt URL-Liste und Query an Tavily mit `chunks_per_source=3`. Das Ergebnis kann daher queryabhängig und ein Ausschnitt sein.
- Die bestehende Queue des `ScheduledTaskScheduler` ist keine zentrale Inferenz-Queue. Interne geplante Chat-Aufgaben nutzen ebenfalls `ChatService.execute_task` und werden wie Main-Calls in die neue globale Reihenfolge eingeordnet.
- `web.httpx_fetch` und `web.ai_fetch` liefern derzeit keinen Titel in ihren Response-Modellen. Diese Spezifikation verlangt vorerst keinen Fetch-Titel.

## Akzeptanz und Prüfung

- Tests prüfen die FIFO-Reihenfolge mehrerer Main-Calls und Deferred Operations, insbesondere Content-Summary vor Chat-Kompression und Titelgenerierung sowie mehrere Tool-Ergebnisse pro Turn. Kein Main-Call beginnt vor Abschluss der nachgelagerten Aufgaben seines Vorgängers; Sub-Inferenzen verursachen keinen Queue-Deadlock.
- Tests prüfen Chat-Streaming bis `done`, Verarbeitung danach, den Modell- und Think-Kontext des auslösenden Turns sowie Entfernen wartender Requests und Abbruch laufender Chat-Turns bei Verbindungsabbruch.
- Tests prüfen Kontextaufbau nach Queue-Wartezeit, alle vier Regeln der Tabelle einschließlich Turn-Grenzen, chatübergreifende Cache-Hits und das Zusammenspiel mit bestehenden technischen Nachrichten und Chat-Kompression.
- Tests prüfen toolgetrennte Cache-Schlüssel, alle ergebnisrelevanten Such- und Fetch-Kriterien einschließlich `web.ai_fetch`-Query, zwölf Stunden für Suchen, unbegrenzte Fetch-Gültigkeit sowie IDs bei Hits und neuen Suchen.
- Tests prüfen URL-Vergleich und Erhalt nicht genannter Parameter, die ursprüngliche URL, Speicherung von HTML und vollständigem Markdown sowie die separate Behandlung mehrerer `web.ai_fetch`-URLs.
- Tests prüfen Chunking-Konfiguration, deterministisches Anhängen, Abbruch an der Summary-Grenze, JSON-Ergebnisse, 100-Wörter-Lead-Regel, die zwei Wiederholungen, beide Fallbacks und Logs einschließlich Stacktrace.
- Tests prüfen zeichenbasierte Pagination, tatsächliche Offsets, Backwalk bis maximal 20 %, harten Schnitt und die gemeinsame Konfiguration für Kontext und MCP-Abruf.
- Relevante bestehende Tests für Chat, Tool-Loop, MCP, Autorisierung, Chat-Kompression, Modellwahl und direkten LLM-Endpunkt bleiben erfolgreich. Konkrete HITL-Ausführung und Abnahme bleiben Flo vorbehalten.

## Nicht im Umfang

- Purging oder Archivierung.
- PDF, DOCX und ODT.
- `search_tool_call_result(id, query, max_results=5)` und semantische oder Vektorsuche; diese sind für später vorgemerkt.
- Eine Festlegung zur Audio-Inferenz und ihrem separaten Host.
