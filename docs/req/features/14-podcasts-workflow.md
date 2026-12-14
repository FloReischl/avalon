# Podcasts-Workflow

Status: Entwurf; Implementierung und Abnahme offen

## Ziel und Ablauf

Der Workflow `src/avalon/workflows/podcasts.py` erstellt für Ingrid pro konfiguriertem Thema eine eigenständige Podcast-Episode. `daily-news` dient als Vorlage für Suche, Artikelauswahl und Inhaltsabruf: Pro Thema wird ein Artikel anhand von Titel und Suchergebnis-Snippet ausgewählt und anschließend zusammengefasst. Eine Prüfung auf mehrfach ausgewählte Artikel findet nicht statt.

Jede Episode besteht aus einer individuellen Begrüßung und der Artikelzusammenfassung. Die Begrüßung nennt den Namen des Assistenten, das aktuelle Datum, das Thema und den ausgewählten deutschen Artikeltitel. Die konfigurierte Wortzahl bezieht sich allein auf die Zusammenfassung. Pro Episode wird eine eigene Chat-Nachricht mit Begrüßung, Zusammenfassung und Quellenlink ausgegeben.

Das Audio wird mit der Stimme `gabriele` unter `~/Music/Avalon/Podcasts/<iso-date> - <cleaned article title>.mp3` gespeichert. Der Titel wird nur so weit bereinigt, wie es für einen unter Linux gültigen Dateinamen nötig ist. Vorhandene Dateien gleichen Namens werden durch das bestehende Verhalten von `create_audio` überschrieben. Eine separate Textdatei wird nicht erstellt.

Der Ablauf ist geradlinig auf den Erfolgsfall ausgelegt. Fehler brechen den Workflow unmittelbar ab; es wird kein eigenes Error-Handling ergänzt.

## Konfiguration

Die Workflow-Konfiguration wird aus `~/.avalon/workflows/podcasts.yaml` geladen. Suchanfragen, Wortzahlen und Prompts stammen aus dieser Datei. Die Platzhalter werden zur Laufzeit eingesetzt; `{datetime}` enthält den aktuellen ISO-Zeitstempel. Die Artikel werden im Auswahlprompt nach `<articles>` eingefügt und mit `</articles>` abgeschlossen.

```yaml
topics:
  - label: Royals
    search_query: Royals Königshaus Adel Aktuell Bunte Gala
    get_content_query: Royals Königshaus Adel News
    word_count: 150
  - label: Promis
    search_query: Promis Stars VIPs Aktuell Bunte Gala
    get_content_query: Promis Stars VIPs News
    word_count: 150
selection_prompt: |-
  # Schlagzeile zum Thema {label}

  ## Aufgabenbeschreibung

  Wähle aus den unten aufgeführten Artikeln den unterhaltsamsten und relevantesten für ein tägliches Society- und Promi-Briefing (im Stil von Bunte oder Gala) aus. Bevorzuge echte Neuigkeiten über Royals, Stars, Beziehungen oder Events und meide inhaltsleeres Clickbait oder reine TV-Programmhinweise. Antworte mit der URL sowie dem deutschen Titel des ausgewählten Artikels.

  Antworte ausschließlich mit einem gültigen JSON-Objekt, im Format `{{"title": "titel_des_artikels_auf_deutsch", "url": "die_exakte_url_des_artikels"}}`.

  ## Artikel

  <articles>
creator_prompt: |-
  Fasse folgenden Artikel auf Deutsch in ca. {word_count} Wörtern zusammen.
  Schreibe vorleseoptimiert, unterhaltsam und charmant im Stil eines hochwertigen
  Society-Magazins wie Bunte oder Gala – aber ohne reißerische Übertreibungen
  und ohne Regieanweisungen.
  ---
intro_prompt: |-
  Es ist {datetime}.

  Erstelle eine herzliche, vorleseoptimierte Begrüßung für Ingrid zu einer
  Episode ihres persönlichen Promi- und Royal-Podcasts. Erwähne deinen Namen
  und das aktuelle Datum. Kündige das Thema {label} und den Titel „{title}“ an.
  Nach der Begrüßung folgt genau eine Meldung.

  Gib ausschließlich den gesprochenen Text aus, ohne Regieanweisungen.
```

## Berechtigung und Prüfung

Der bestehende permanente Workflow-Scope des Agenten Hedy (`podcast`) wird um `podcasts` ergänzt; `create-podcast-list` bleibt enthalten.

Die Prüfung stellt sicher, dass pro Thema eine Episode mit den konfigurierten Prompts und Suchanfragen entsteht, die Chat-Nachricht den Quellenlink enthält und das Audio mit `gabriele` am vereinbarten Ort gespeichert wird. HITL-Ausführung und Abnahme liegen bei Flo.
