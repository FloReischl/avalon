# Semantische Suche für Chats und `recall_memory`

Status: Entwurf zur Freigabe

## Ziel und Umfang

Die User-Chat-Suche und die MCP-Capability `recall_memory` ergänzen ihre bestehende deterministische Suche um eine gemeinsame semantische Suchbasis. Beide Suchpfade laufen unabhängig: Ein Chat kann über einen oder beide Pfade gefunden werden. Die Suchpfade werden nach Relevanz zusammengeführt.

Die bestehende deterministische Suche bleibt hinsichtlich Suchraum, AND-Semantik und Ranking unverändert. Neu ist, dass sie die aus der natürlichsprachlichen Anfrage extrahierten Kern-Suchbegriffe erhält. Für die User-Suche gilt weiterhin die chatweite AND-Semantik über Titel und Nachrichten; für Recall gelten die bestehenden getrennten FTS/BM25-Suchpfade über Titel/Summary und Nachrichtentupel.

Grundlage sind die bestehende SQLite-Infrastruktur einschließlich sqlite-vec und lokale Ollama-Modelle. Ein automatischer Neuaufbau bei einem späteren Wechsel des Embedding-Modells ist nicht Bestandteil dieses CR.

## Konfiguration

In `config.py` werden folgende Einstellungen ergänzt:

| Einstellung | Wert |
| --- | --- |
| `embeddings_model_key` | `avalon_embeddings` |
| `embeddings_model_keep_alive` | `15m` |
| `semantic_search_extraction_model_key` | `avalon_search_extraction_model` |
| `semantic_search_extraction_model_keep_alive` | `15m` |

Die Keys werden über die bestehende Modellkonfiguration aufgelöst; Host, Modellname und `num_ctx` stammen aus dem jeweils zugeordneten Eintrag in `models.yaml`. Flo erweitert seine `models.yaml` selbst: Für Embeddings ist `nomic-embed-text-v2-moe`, für die Suchbegriffextraktion `gemma4:e2b-cpu` vorgesehen. Die Modellkonfigurationen sind unabhängig vom aktiven Chatmodell. Die jeweiligen Keep-alive-Werte werden an Ollama übergeben.

Für die semantische Suche wird ein konfigurierbarer Mindestwert der Cosinus-Ähnlichkeit eingeführt; der anfängliche Wert ist `0.5`. Dieser Startwert ist anhand tatsächlicher Avalon-Anfragen zu überprüfen. Die Dimension der gespeicherten Vektoren muss zum konfigurierten Embedding-Modell und seinen tatsächlichen Ausgaben passen; bisherige Vektoren eines anderen Modells dürfen nicht mit den neuen verglichen werden.

## Suchanfrage und Extraktion

Beide Suchfunktionen akzeptieren eine natürlichsprachliche Anfrage. Das Extraktionsmodell erhält sinngemäß folgenden Prompt:

```text
Extrahiere Kern-Suchbegriffe (für eine deterministische Suche) aus der Anfrage.
- Nur explizit genannte Fakten, nichts erfinden.

Anfrage: {query}
```

Die Antwort wird über die strukturierte JSON-Ausgabe der Ollama-API als einfaches Array von Strings angefordert, beispielsweise `["wert1", "wert2"]`. Die extrahierten Begriffe werden an die bestehende deterministische Suche übergeben. Ein gültiges leeres Array liefert keine deterministischen Treffer; die semantische Suche wird dennoch ausgeführt. Aus der Anfrage wird kein Zeitraum für `days_back` extrahiert.

Die ursprüngliche Anfrage dient als Eingabe für das Abfrage-Embedding. Das Extraktionsmodell und das Embedding-Modell erfüllen getrennte Aufgaben; das Extraktionsmodell erzeugt keine Embedding-Vektoren.

Schlägt die Extraktion fehl, erfolgen zwei Wiederholungsversuche. Schlagen alle drei Versuche fehl, endet die jeweilige Suche mit einem Fehler; der technische Fehlerkontext wird protokolliert. Das gilt für User-Suche und Recall gleichermaßen.

## Gemeinsame semantische Suchbasis

Für beide Suchfunktionen werden folgende Dokumente indexiert:

- Titel und gespeicherte Summary eines Chats als gemeinsames Dokument; eine fehlende oder leere Summary schließt den Titel nicht aus.
- User-Agent-Nachrichtentupel gemäß der bestehenden Recall-Definition, einschließlich alleinstehender Agent-Nachrichten. Eine User-Nachricht ohne unmittelbar folgende Agent-Nachricht bildet kein eigenes Tupel.

Jedes Embedding bleibt seinem Chat und, bei Nachrichtentupeln, den zugehörigen Nachrichten zugeordnet. Suchergebnisse unterhalb der Mindestähnlichkeit werden ausgeschlossen. Der semantische Pfad liefert alle verbleibenden Kandidaten für die nachfolgende Zusammenführung; nicht passende Inhalte werden nicht allein deshalb zurückgegeben, weil sie die nächsten Nachbarn sind.

Die Länge eines zu indexierenden Dokuments wird auf `num_ctx × 2/3 × 3` Zeichen begrenzt, mit `num_ctx` aus der Embedding-Modellkonfiguration. Überschreitet der Inhalt diese Grenze, wird er dort einfach abgeschnitten und mit `...` versehen; eine Aufteilung an Absatz- oder Satzgrenzen findet nicht statt.

## Ranking und Ergebnisgrenzen

Die deterministischen und semantischen Treffer werden jeweils nach Relevanz gerankt. Die gerankten Kandidaten werden per Reciprocal Rank Fusion (RRF) auf Chat-Ebene zusammengeführt. Ein Treffer aus nur einem Pfad genügt. Die Kandidaten werden vor RRF nicht auf die gewünschte Anzahl der Endergebnisse begrenzt; erst nach Zusammenführung und gegebenenfalls anschließender Sortierung wird die Ergebnisgrenze angewendet.

Bei einem Fehler im semantischen Suchpfad wird der technische Fehler protokolliert und dieser Pfad liefert null Treffer. Die deterministische Suche läuft weiter und ihre Treffer werden zurückgegeben. Vor dem ersten Indexierungslauf oder während eines unvollständigen Indexes kann der semantische Pfad nur bereits indexierte Inhalte finden.

## MCP `recall_memory`

- Das Interface lautet `recall_memory(query, days_back, max_results)`. `max_results` ersetzt `limit_chats` vollständig; für Standardwert und Wertebereich gelten die bisherigen Vorgaben von `limit_chats` weiter.
- Die bestehende Tool-Description wird an die natürlichsprachliche Suche angepasst. Aus `query` wird kein `days_back` abgeleitet.
- Agentenfilter, Ausschluss des aktuellen Chats und Zeitraumfilter gelten für **beide** Suchpfade. Die bisherigen Zeitstempel und die Behandlung von `days_back` bleiben unverändert: `chat.updated_at` für Titel/Summary und der Zeitstempel der Agent-Nachricht für Tupel.
- Vier Rankings gehen gleich gewichtet in RRF ein: deterministisch Titel/Summary, deterministisch Nachrichtentupel, semantisch Titel/Summary und semantisch Nachrichtentupel. Jedes Ranking trägt höchstens einmal pro Chat bei; der beste Treffer des Chats bestimmt seine Position im jeweiligen Ranking.
- Nach der Zusammenführung bleibt der bisherige Zeit-Boost erhalten. Die Ausgabe wird auf `max_results` Chats begrenzt.
- Pro Chat werden weiterhin höchstens drei Nachrichtentupel mit dem bestehenden Vorlauf, den bisherigen Kürzungsregeln, Metadaten und Datumsangaben ausgegeben. Semantische Tupeltreffer haben bei der Auswahl Vorrang; deterministische Treffer füllen verbleibende Plätze. Doppelte Tupel erscheinen nur einmal.
- Übriges Ausgabeformat, historische Leitplanke, ephemere Behandlung des Tool-Payloads und bestehende Berechtigungen bleiben unverändert.

## User-Chat-Suche

- Beide Pfade durchsuchen den für die bestehende User-Suche verfügbaren Chat-Bestand; der Agentenfilter von Recall wird nicht angewendet.
- Drei Rankings gehen gleich gewichtet in RRF ein: die bestehende deterministische User-Suche, semantisch Titel/Summary und semantisch Nachrichtentupel. Jedes Ranking trägt höchstens einmal pro Chat bei; der beste Treffer des Chats bestimmt seine Position im jeweiligen Ranking.
- Der Server unterstützt weiterhin `relevance` und `newest`. Die Sortierung erfolgt vor der Begrenzung auf höchstens 100 Chats; dadurch können sich die zurückgegebenen Chats je nach Sortierung unterscheiden.
- Bei Treffern beider Pfade hat der deterministische Nachrichtenausschnitt Vorrang. Falls kein deterministischer Nachrichtenausschnitt vorhanden ist, wird der passende semantische Nachrichtenausschnitt angezeigt, auch wenn dieser keinen extrahierten Suchbegriff enthält. Bei einem Tupel wird der Inhalt der chronologisch ersten enthaltenen Nachricht für den Ausschnitt verwendet.

## Indexierung und Lebenszyklus

- Ein System-Task indexiert bestehende und neue Inhalte sowie Änderungen, ähnlich dem bestehenden Summary-Task. Er läuft täglich um 04:00 Uhr in der konfigurierten Zeitzone des Task-Schedulers. Bestehende Chats werden beim ersten Lauf berücksichtigt.
- Spätere Läufe verarbeiten nur fehlende und veraltete Embeddings. Erfolgreich gespeicherte Embeddings bleiben auch bei einem späteren Fehler desselben Laufs erhalten.
- Die Verarbeitung ist pro Nachrichtentupel beziehungsweise pro Titel/Summary-Dokument atomar, nicht pro Chat. Bei Änderungen während der Verarbeitung muss die Änderung für einen späteren Lauf erkennbar bleiben.
- Bei Änderungen an Titel oder Summary bleibt das alte Embedding bis zur erfolgreichen Aktualisierung suchbar. Gelöschte Chats oder Nachrichten sollen ihre zugehörigen Embeddings unmittelbar verlieren.
- Jede Exception bei der Verarbeitung wird mit technischem Fehlerkontext protokolliert und zählt als Fehler. Der Task verarbeitet weitere Einheiten, bricht jedoch beim fünften Fehler vollständig ab. Sobald mindestens ein Fehler aufgetreten ist, endet der Task mit Status `failed`. Es gibt keine automatische Wiederholung des Laufs; der nächste tägliche Lauf berücksichtigt verbleibende fehlende und veraltete Inhalte.

## Agent-Memories und Migration

Agent-Memories verwenden künftig ebenfalls das über `embeddings_model_key` konfigurierte Embedding-Modell. Eine einmalige Datenbankmigration löscht **ausschließlich bestehende Agent-Memories und deren Embeddings**; Chats, Nachrichten und andere Daten bleiben erhalten. Die gelöschten Memories werden nicht neu berechnet.

## Akzeptanz und Prüfung

- Modellauflösung anhand beider Keys, zugehöriger Hosts und `num_ctx` sowie Übergabe der Keep-alive-Werte prüfen.
- Extraktion als JSON-String-Array, leeres Array, AND-Suche, zwei Wiederholungen und Fehler nach dem dritten Fehlversuch für beide Suchfunktionen prüfen.
- Initiale und inkrementelle Indexierung, bestehende Tupelbildung, einfache Zeichenkürzung, Änderungen während der Verarbeitung und Löschen zugehöriger Embeddings prüfen.
- Cosinus-Schwelle, Treffer aus nur einem Pfad und RRF-Zusammenführung vor der Ergebnisbegrenzung prüfen.
- Bei Recall Agenten-, Zeit- und aktuellen Chat-Filter für beide Pfade, die vier gleich gewichteten Rankings, `max_results`, Zeit-Boost und Vorrang semantischer Tupel prüfen.
- Bei der User-Suche die drei gleich gewichteten Rankings, serverseitige Sortierung, Grenze von 100 Chats, unterschiedliche Ergebnisse je Sortierung und Vorrang deterministischer Ausschnitte prüfen.
- Ausfall des semantischen Pfads, technische Fehlerprotokollierung, Task-Status, Abbruch beim fünften Fehler und Fortsetzung im nächsten Lauf prüfen.
- Migration: Nur Agent-Memories und ihre Embeddings werden gelöscht; Chat-Daten bleiben erhalten.
- Die abschließende Abnahme erfolgt durch Flo.

