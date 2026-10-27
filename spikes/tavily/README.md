# Tavily Search & Extract Spike

Isolierter Live-Spike für Tavily News Search und unabhängige Volltext-Extracts.
Er verändert keine produktiven Avalon-Komponenten und schreibt keine Daten.

## Vorbereitung

Das offiziell freigegebene SDK wird nur in der lokalen virtuellen Umgebung
installiert, nicht in `pyproject.toml`:

```bash
./.venv/bin/pip install tavily-python
```

## Ausführen

```bash
TAVILY_API_KEY='...' ./.venv/bin/python spikes/tavily/tavily_news_extract_spike.py
```

Das Skript führt genau zwei Tavily-News-Suchen aus und extrahiert je Szenario
bis zu drei Ergebnis-URLs. Bei leerem oder fehlgeschlagenem Basic-Extract wird
für dieselbe URL einmal `advanced` versucht. Es druckt die Originalfelder,
fehlende Werte explizit, eine Auswertung und – falls Tavily sie liefert – die
Nutzungsdaten. Der API-Key erscheint weder in der Ausgabe noch im Code.
