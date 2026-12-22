# Tool-Call-Persistenz: Integration und Prüfung

## Geprüfter Ablauf

Die Integrationstests in `tests/backend/test_tool_call_full_flow.py` verbinden den echten MCP-Dispatch mit SQLite, Dateisystem, Inferenz-Queue, Tool-Loop und Chat-Kontext. Das Modell und der Web-Zugriff werden kontrolliert ersetzt. Geprüft werden:

- Ein Fetch wird vollständig gespeichert, im auslösenden Turn begrenzt zurückgegeben und nach der Antwort zusammengefasst. Die Summary läuft mit dem Think-Modus des auslösenden Turns vor dem kontrollierten Kompressionsschritt.
- Der Detailinhalt erscheint in den beiden folgenden Turns; ab dem dritten Folge-Turn steht der Lead im Kontext. Über `fetch_tool_call_result` lässt sich der vollständige Inhalt seitenweise lückenlos lesen.
- Ein Cache-Hit in einer neuen Invocation verwendet dieselbe Ergebnis-ID, führt den Web-Zugriff nicht erneut aus und setzt das Alter im Thread-Kontext zurück.
- Bei `web.ai_search` werden die Snippets einzeln zusammengefasst; im nächsten Turn erscheinen ihre jeweiligen Leads.

Ergänzende Backend-Tests decken unter anderem die vier Tool-Varianten, URL-Normalisierung, Cache-Ablauf, Queue-Reihenfolge und Abbruch, Wiederholungen und Fallbacks, Autorisierung, Kompressionsbudget und Turn-Löschung ab.

## Ausgeführte Prüfungen

- `pytest -x -q tests/backend`: **981 bestanden**, 16 Deprecation-Warnungen. Die Suite wurde wegen des bekannten Sandbox-Problems mit Async-HTTP-Tests außerhalb der Sandbox ausgeführt.
- `pytest -x -q tests/backend/test_tool_call_full_flow.py`: **3 bestanden**. Der dritte Test für einen Cache-Hit in einer neuen Invocation wurde nach dem Backend-Gesamtlauf ergänzt und separat ausgeführt.

## Grenzen

Die vollständigen Abläufe wurden nicht gegen ein reales Ollama-Modell, einen externen Webanbieter oder einen echten Netzwerk-MCP-Transport ausgeführt. Die Modellantworten und der Webzugriff waren kontrolliert; MCP wurde im Speicher transportiert. Die HITL-Ausführung und Abnahme mit realen Integrationen bleiben bei Flo.
