# MCP Capability `recall_memory`

Status: Entwurf zur Freigabe

## Ziel und Umfang

Das LLM kann bei Bedarf früheren Gesprächskontext aus der bestehenden Avalon-Chat-Datenbank abrufen. Die Capability durchsucht ausschließlich Avalon-Chats; andere Quellen und zusätzliche Vektordatenbanken sind nicht Bestandteil dieses CR. Grundlage sind SQLite FTS5, BM25 und die bereits vorhandenen Chat-Summaries.

## MCP-Tool und Auslösung

Das Tool heißt `recall_memory` und besitzt folgende Parameter:

| Parameter | Typ | Verhalten |
| --- | --- | --- |
| `query` | String, erforderlich | Zwei bis vier prägnante Suchbegriffe statt eines vollständigen Fragesatzes. Die Begriffe werden mit AND verknüpft. |
| `days_back` | Integer, optional | Standard `100`; `0` bedeutet heute, `-1` Suche ab `2000-01-01`. Werte kleiner als `-1` sind ungültig. |
| `limit_chats` | Integer, optional | Maximale Anzahl zurückgegebener Chats; Standard `5`, Werte unter `1` sind ungültig. Es gibt keine feste Obergrenze. |

Ungültige Parametertypen und ungültige Werte führen zu einem Tool-Fehler. Die Vorgabe von zwei bis vier Keywords dient der zuverlässigen Verwendung durch das LLM.

Die Tool-Description weist das LLM an, `recall_memory` aufzurufen, wenn sich der Nutzer auf frühere Gespräche, Entscheidungen, eigene Hardware oder Projekte, Konfigurationen oder persönliche Präferenzen bezieht, die nicht im aktuellen Chat-Kontext stehen. Bei allgemeinen Wissensfragen und Smalltalk soll das Tool nicht aufgerufen werden. Diese Trigger-Steuerung gehört in die Tool-Description, nicht in einen umfangreichen System-Prompt-Block.

## Suchraum und Datenbasis

- Die aktuelle Chat-Session ist aus allen Suchergebnissen ausgeschlossen.
- Gesucht wird ausschließlich in Chats, deren zugeordneter Agent dem Agenten des aufrufenden Chats entspricht. Die Agentenzuordnung einzelner historischer Nachrichten ist für diesen Filter irrelevant.
- Durchsucht werden zwei Ebenen: Titel und gespeicherte Summary eines Chats als gemeinsames Suchdokument sowie User-Agent-Nachrichtentupel.
- Der bestehende FTS-Index wird um die Suche über Titel und Summary ergänzt. Eine hierfür notwendige Migration einschließlich Indexbefüllung und laufender Aktualisierung ist Bestandteil dieses CR. Nachrichten werden über die vorhandene SQLite-Infrastruktur berücksichtigt.
- Eine fehlende oder leere Summary schließt einen Chat nicht aus. Titel- und Nachrichtentreffer bleiben möglich; im Ergebnis ist die Summary leer.
- Der Zeitraumfilter verwendet für Titel und Summary `chat.updated_at`, für Nachrichtentupel `message.created_at` der Agent-Nachricht. `days_back=0` umfasst den aktuellen Tag; `-1` begrenzt den Suchzeitraum auf Daten ab dem 01.01.2000.

## Nachrichtentupel und Suchsemantik

Die Tupelbildung erfolgt ausgehend von jeder Agent-Nachricht in chronologischer Nachrichtenfolge:

1. Steht unmittelbar davor eine User-Nachricht, bilden beide zusammen ein Tupel.
2. Andernfalls besteht das Tupel ausschließlich aus der Agent-Nachricht.

User-Nachrichten ohne unmittelbar folgende Agent-Nachricht bilden keine eigenen Such-Tupel. Alle Suchbegriffe müssen innerhalb desselben Tupels vorkommen; sie dürfen auf dessen beide Nachrichten verteilt sein. Für Titel und Summary gilt entsprechend: Alle Suchbegriffe müssen im gemeinsamen Titel-Summary-Tupel vorkommen und dürfen auf Titel und Summary verteilt sein.

## Ranking und Auswahl

- Titel-Summary-Tupel und Nachrichtentupel werden unabhängig voneinander mit FTS5/BM25 nach Relevanz bewertet. Pro Chat bestimmt auf jeder Ebene der beste jeweilige Treffer seine Position im entsprechenden Ranking.
- Die beiden Chat-Rankings werden mit Reciprocal Rank Fusion zusammengeführt. Ein Chat, der nur auf einer Ebene vorkommt, erhält nur deren Beitrag; eine fehlende Summary ist kein Ausschlussgrund.
- Auf den zusammengeführten Score wirkt ein leichter Zeit-Boost anhand von `chat.updated_at`: `score = rrf_score × (1 + 0,1 × 2^(-alter_in_tagen / 180))`. Damit beträgt der Boost unmittelbar nach Aktualisierung höchstens 10 % und nach 180 Tagen 5 %.
- Die Chats werden nach dem resultierenden Score sortiert; höchstens `limit_chats` werden zurückgegeben. Pro Chat werden höchstens drei passende Nachrichtentupel anhand ihrer Relevanz ausgewählt. Ein Chat kann allein aufgrund seines Titel-Summary-Treffers ohne Nachrichtentreffer im Ergebnis erscheinen.

## MCP-Ergebnis und Kontextbudget

Das Ergebnis enthält pro gefundenem Chat dessen `session_id`, Datum im Format `YYYY-MM-DD`, Titel und gespeicherte Summary sowie bis zu drei passende Nachrichtentupel. Jeder Trefferblock trägt sichtbar ein Datum im Format `YYYY-MM-DD`, damit das LLM die zeitliche Einordnung vornehmen kann. Bei einem Tupel werden die User- und die Agent-Nachricht zurückgegeben; steht die Agent-Nachricht allein, wird nur sie zurückgegeben.

Für jede zurückgegebene Nachricht enthält das Ergebnis:

- bis zu 1.500 Zeichen unmittelbar vorhergehenden Gesprächskontext;
- bis zu 3.000 Zeichen der Nachricht selbst.

Vorlauf und Nachrichteninhalt werden an geeigneten Absatz- oder Satzgrenzen gekürzt. Sätze werden nicht weiter aufgeteilt und gelten definitionsgemäß als kurz genug; es gibt keinen weiteren Split. Für Codeblöcke ist aktuell keine Sonderbehandlung vorgesehen. Die Grenzen gelten je Nachricht, nicht für das gesamte Tupel.

Das Tool-Ergebnis enthält eine kurze Leitplanke zur historischen Einordnung: Aktueller Chat-Kontext hat Vorrang vor früheren Treffern; bei widersprüchlichen Recall-Treffern hat der neuere Stand Vorrang. Das LLM soll widersprüchliche historische Stände und ihren zeitlichen Verlauf transparent benennen.

## Lebenszyklus und Protokollierung

Das vollständige MCP-Suchergebnis steht dem LLM im laufenden Turn für die Antwortsynthese zur Verfügung. Der Roh-Payload des Suchergebnisses wird nicht persistiert.

- `INFO`: Aufruf von `recall_memory` einschließlich Suchparametern.
- `DEBUG`: IDs und Titel der gefundenen Chats sowie IDs der zurückgegebenen Nachrichten.

## Akzeptanz und Prüfung

- Tool-Signatur, Standardwerte, Wertebereiche, Typfehler und Trigger-Description prüfen.
- Migration, Befüllung und Aktualisierung des FTS-Indexes für Titel und Summary prüfen.
- Ausschluss des aktuellen Chats, Agentenfilter und Zeitraumfilter auf den jeweils vorgesehenen Zeitstempeln prüfen.
- AND-Suche über beide Tupelarten und die Bildung von Nachrichtenpaaren einschließlich alleinstehender Agent-Nachrichten prüfen; alleinstehende User-Nachrichten werden ignoriert.
- BM25-Rankings, Zusammenführung per RRF, Zeit-Boost, Chat-Limit und maximal drei Nachrichtentreffer pro Chat prüfen.
- Summary-only-Treffer, fehlende Summary, Tupel-Ausgabe, Datumsangaben und Kürzung pro Nachricht prüfen.
- Historische Leitplanke, ephemere Behandlung des Suchergebnisses sowie INFO- und DEBUG-Protokollierung prüfen.
- Die abschließende Abnahme erfolgt durch Flo.
