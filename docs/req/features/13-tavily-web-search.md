# KI-optimierte Websuche und Webextraktion mit Tavily

Status: Entwurf; Implementierung und Abnahme offen

## Ziel und Umfang

Zusätzlich zu den bestehenden Web- und News-Capabilities werden eine KI-optimierte Websuche und eine Webextraktion über Tavily angeboten. Die bestehenden Capabilities `web.serp_search`, `web.httpx_fetch`, `news.ai_search` und `news.ai_fetch` bleiben fachlich und in ihren MCP-Verträgen unverändert.

## MCP-Verträge und Tavily

- `web.ai_search(query, max_results)` verwendet die Tavily Search API mit `topic="general"`. `max_results` entspricht in Bedeutung und Standardwert dem Parameter von `news.ai_search`. `days` ist kein Parameter dieser Capability und wird nicht an Tavily übergeben.
- Das Suchergebnis ist strukturell äquivalent zu `news.ai_search`: eine Liste mit `title`, `url`, `snippet`, `published_date` und `score`. `snippet` stammt aus Tavily `content`. Fehlt `published_date` in einem Ergebnis, ist der Wert `None`.
- `web.ai_fetch(urls, query)` verwendet die Tavily Extract API mit `format="markdown"`. Parameter, Ergebnisstruktur und Verhalten bei fehlgeschlagenen oder unvollständigen Extraktionen entsprechen `news.ai_fetch`. Das Ergebnis ist eine Liste mit `url` und `content`.
- Die Tavily-Aufrufe erfolgen synchron wie bei den bestehenden News-Capabilities. Das News-Verhalten wird nicht geändert.
- Der Avalon-MCP-Client stellt die neuen Capabilities unter `client.mcp.web` bereit. MCP-Toolliste, Schemas und aktuelle MCP-Dokumentation enthalten die neuen Verträge.

## Berechtigung und Freigabe

- Beide neuen Capabilities verwenden die bestehende Permission mit Context `web` und Key `search`.
- Die Verarbeitung für `web/search` unterstützt die Argumente aller vier zugeordneten Web-Capabilities, einschließlich `query` und `urls` der neuen Capabilities. Bestehende Such- und Abrufaufrufe bleiben autorisierbar.
- Der Permission-Dialog zeigt bei einer erforderlichen Freigabe die jeweilige Capability und die beim Aufruf übergebenen Parameter an. Ein gespeichertes `range`-Freigabe-Item enthält Capability-Namen und übergebene Parameter; der spätere Vergleich berücksichtigt beides. Damit gilt eine solche Freigabe nur für einen entsprechenden Aufruf derselben Capability mit diesen Parametern.
- Es gibt aktuell keine genutzten `range`-Freigaben, die migriert werden müssen. Das Format darf angepasst werden. Die übrigen Gültigkeitstypen und Berechtigungsregeln bleiben bestehen.

## Persistierung

Erfolgreiche Ergebnisse von `web.ai_search` werden im Tool Runner ebenso wie die Ergebnisse von `web.serp_search` als technische Nachrichten für den Chat persistiert. Der gespeicherte Tool-Name bezeichnet die jeweils aufgerufene Capability. Fehlerergebnisse werden nicht als erfolgreiche Suchergebnisse persistiert.

## Akzeptanz und Prüfung

- MCP-Toolliste und Schemas enthalten die zusätzlichen Capabilities mit den festgelegten Parametern und Ergebnisfeldern; die bestehenden Verträge bleiben erhalten.
- Tests prüfen die Tavily-Aufrufe einschließlich `topic="general"`, fehlendem `days` und `format="markdown"` sowie die Ergebnisabbildung, insbesondere ein fehlendes `published_date`.
- Tests prüfen die Zuordnung zu `web/search`, die Anzeige der Capability und Parameter im Freigabedialog sowie den `range`-Vergleich für passende und abweichende Capability-Namen und Parameter. Bestehende Web-Capabilities bleiben unter derselben Permission nutzbar.
- Tests prüfen Client-Aufrufe und die Persistierung erfolgreicher Ergebnisse beider Web-Suchen einschließlich des jeweiligen Tool-Namens; Fehlerergebnisse werden nicht persistiert.
- Relevante bestehende Tests für Web- und News-Capabilities bleiben erfolgreich. HITL-Ausführung und Abnahme liegen bei Flo.

## Nicht im Umfang

- Ersatz oder fachlicher Umbau der bestehenden Web- und News-Capabilities.
- Migration bestehender `range`-Freigaben oder ein allgemeiner Umbau des Permission-Modells.
