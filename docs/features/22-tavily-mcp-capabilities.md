# Tavily-MCP-Capabilities

Status: Entwurf; Implementierung und Abnahme offen

## Umfang und Vertrag

Zwei neue MCP-Capabilities ergänzen die bestehenden Web- und News-Capabilities:

- `tavily.search(query, topic="general", time_range=None, max_results=10, country=None, include_domains=None, exclude_domains=None)`: `topic` ist `general` oder `news`; `time_range` ist `day`, `week`, `month`, `year` oder `None`. `include_domains` und `exclude_domains` sind optionale Listen von Domains und werden an Tavily übergeben.
- `tavily.extract(urls, query=None)`: `urls` ist eine Liste von URLs.

Die Eingabeparameter werden entsprechend ihrer Bedeutung an die Tavily-API übergeben. Ohne Query liefert die Extraktion den vollständigen extrahierten Inhalt; mit Query liefert sie wie bisher bis zu drei relevante Ausschnitte pro URL.

Schlägt die Extraktion einzelner URLs fehl oder fehlen angeforderte URLs im Ergebnis, schlägt der gesamte Aufruf fehl – entsprechend `TavilyWebService.get_content`.

## Integration

- Beide Capabilities verwenden die bestehende Permission `web.search`.
- Persistenz, Cache und Ergebnisdarstellung entsprechen `web.ai_search` beziehungsweise `web.ai_fetch`, einschließlich der bestehenden Ergebnisbegrenzung und des Abrufs persistierter Details. Sie verwenden die neuen Capability-Namen. Alle ergebnisrelevanten Parameter fließen in den jeweiligen Cache-Schlüssel ein.
- Die bestehenden Capabilities `web.ai_search`, `web.ai_fetch` und `news.*` sowie ihre Aufrufer bleiben unverändert. Die Entfernung dieser Pfade, ihre Migration und die Zusammenführung von `news.search` in `web.search` erfolgen in einem separaten Change.

## Akzeptanz

- MCP-Toolliste und Schemas enthalten die neuen Namen, Parameter, zulässigen Werte und Standardwerte.
- Tests prüfen die Zuordnung zu `web.search`, die Parameterübergabe an Tavily, die Extraktion mit und ohne Query sowie das Fehlerverhalten bei fehlgeschlagenen oder fehlenden URLs.
- Tests prüfen Persistenz, Cache und Ergebnisdarstellung unter den neuen Namen einschließlich der Unterscheidung ergebnisrelevanter Parameter. Die bestehenden Pfade funktionieren weiterhin.
