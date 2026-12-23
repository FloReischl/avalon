# Daily News: Websuche und Artikelabruf

Status: Entwurf; Implementierung und Abnahme offen

## Ziel und Umfang

Der Daily-News-Workflow sucht pro Thema mit einer oder mehreren konfigurierten Suchanfragen und ruft Artikel über die bestehenden Web-Capabilities ab. Die Suche verwendet `web.serp_search`, der Abruf `web.httpx_fetch`. Beide Capabilities bleiben der Permission `web.search` zugeordnet.

## Websuche

- `web.serp_search` und der zugehörige Avalon-MCP-Client erhalten die optionalen Parameter `max_results` und `region` mit den Standardwerten `5` beziehungsweise `"us-en"`. Die Werte werden bis an DDGS weitergegeben. Die bestehenden Suchparameter bleiben erhalten.
- Die Suchergebnisse werden anhand von `max_results` begrenzt. Suchanfragen mit unterschiedlichen Werten für `max_results` oder `region` dürfen nicht denselben Cache-Eintrag verwenden.
- Für den Daily-News-Workflow wird `region: null` als Standardregion `"us-en"` behandelt.

## Workflow-Konfiguration

Jedes Topic in `deploy/blueprints/user/workflows/daily-news.yaml` erhält statt `search_query` eine Liste `searches`. Jeder Eintrag enthält `query`, `max_results` und `region`. `get_content_query` entfällt. Die vorhandenen Topics und ihre bisherigen Suchbegriffe bleiben zunächst erhalten; jedes Topic erhält einen Such-Eintrag mit `max_results: 5` und `region: null`. `label` und `word_count` bleiben erhalten.

Beispiel:

```yaml
topics:
  - label: AI
    searches:
      - query: AI Development
        max_results: 5
        region: null
    word_count: 100
```

## Workflow-Verhalten

- `web_news_search` führt alle für das Topic konfigurierten Suchen mit `web.serp_search`, `mode="news"` und `timelimit="d"` aus. Sie aggregiert die Ergebnisse und entfernt Duplikate anhand der URL.
- Liefert die aggregierte Suche keine Ergebnisse, wird das Topic übersprungen.
- `web_news_get_content` ruft den ausgewählten Artikel über `web.httpx_fetch` ab. Bei einer Exception wird der Fehler geloggt und `None` zurückgegeben. Liefert der Abruf `None`, wird das Topic übersprungen.
- Für erfolgreich abgerufene Artikel bleiben Auswahl, Zusammenfassung und Ausgabe des Workflows im bisherigen Umfang bestehen.

## Prüfung

- Tests prüfen Standardwerte und Weitergabe von `max_results` und `region` einschließlich der Unterscheidung im Such-Cache.
- Tests prüfen mehrere Suchanfragen pro Topic, URL-Deduplizierung sowie das Überspringen bei leerem Suchergebnis oder fehlgeschlagenem Abruf.
- Die Konfiguration aller bestehenden Topics entspricht der neuen Struktur und behält die bisherigen Suchbegriffe bei.

## Nicht im Umfang

- Änderungen an `WebContentResponse`, HTTP-Statusbehandlung im Backend oder Erkennung von Paywalls und Blockierungen. Eine mögliche Paywall-Erkennung wird später gesondert betrachtet.
- Änderungen an den News-Capabilities oder am Permission-Modell.
