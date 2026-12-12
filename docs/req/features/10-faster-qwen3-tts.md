# Umstellung auf faster-qwen3-tts

Status: Entwurf zur Freigabe

## Ziel und Umfang

Avalon ersetzt Chatterbox, Kokoro und Audio8 durch einen lokalen GPU-Container mit `faster-qwen3-tts`. Alle bestehenden Voice-Keys bleiben für Aufrufer erhalten. Der bestehende Audio-Service erzeugt weiterhin vollständig synthetisierte Audiodateien; Streaming ist ein späteres Vorhaben und nicht Teil dieser Umstellung.

Die Implementierungen, Factory-Einträge, TTS-spezifischen Konfigurationen, Deployment-Schritte und Abhängigkeiten für Chatterbox, Kokoro und Audio8 werden entfernt. Bestehende allgemeine Audioverarbeitung und anderweitig benötigte Abhängigkeiten bleiben erhalten. Die Repomap beschreibt anschließend die tatsächliche Implementierung.

## Modell und Container

- Das Container-Image liegt unter `deploy/faster_qwen3_tts` und verwendet `faster-qwen3-tts==0.5.4` und `transformers==5.15.1`.
- Es verwendet ausschließlich `Qwen/Qwen3-TTS-12Hz-1.7B-Base` auf CUDA mit BF16. Das vorhandene 0,6B-Modell wird nicht eingebunden.
- Die bereits vorhandenen Modellgewichte werden vom Host unter `/var/lib/models/Qwen3-TTS-12Hz-1.7B-Base` schreibgeschützt in den Container eingebunden und als lokales Modell geladen. Die Einrichtung lädt das Modell nicht erneut herunter.
- Der Container stellt Synthese und Bereitschaftsprüfung für den Avalon-Adapter bereit. Die Bereitschaftsprüfung meldet Erfolg erst, wenn Modell und Voice-Prompts initialisiert sind.
- Avalon erstellt beziehungsweise startet den Container bei Bedarf, wartet bis zu 60 Sekunden auf dessen Bereitschaft und stoppt ihn beim Entladen, entsprechend dem bisherigen Audio8-Lebenszyklus.
- Das Einrichtungs- beziehungsweise Build-Skript erstellt und startet den Container und führt anschließend einmal eine Synthese von `Hallo` aus, entsprechend dem bisherigen Audio8-Skript. Dieser Aufruf erfolgt nicht bei jedem automatischen Start durch Avalon.

## Referenzstimmen und Mappings

Alle WAV- und TXT-Dateien aus `spikes/tts_audio8` werden nach `deploy/faster_qwen3_tts` kopiert und für den Container bereitgestellt. Aus jeder Referenzaufnahme und ihrem gleichnamigen Transkript wird beim Containerstart einmal ein vollständiger Voice-Clone-Prompt erstellt. Alle Prompts werden vor der Bereitschaftsmeldung vorbereitet und während der Containerlaufzeit im RAM gehalten; eine persistente Speicherung der Prompts ist nicht vorgesehen.

Alle bestehenden Voice-Keys verwenden künftig faster-qwen3-tts:

| Voice-Key | Referenzstimme |
| --- | --- |
| `default` | `josie` |
| `fast` | `josie` |
| `podcast` | `josie` |
| `josie` | `josie` |
| `annett` | `annett_moeller` |
| `gabriele` | `gabriele_pietermann` |
| `luise` | `luise_helm` |

Die Synthesesprache ist Deutsch. Fehlende oder nicht verwendbare Referenzen dürfen nicht zu einer erfolgreichen Bereitschaftsmeldung führen.

## Synthese und Fehlerbehandlung

- Der Audio-Service nutzt das Non-Streaming-Interface. Das Ergebnis bleibt ein vollständiges WAV für die bestehende Weiterverarbeitung zu MP3.
- Emojis werden vor der Synthese wie bisher entfernt. Leerer Text wird wie bisher abgelehnt.
- Die bestehende Aufteilung nach Absätzen und natürlichen Grenzen bleibt erhalten; die maximale Abschnittslänge wird von 600 auf **2000 Zeichen** erhöht. Längere Absätze werden weiterhin aufgeteilt. Die Abschnitte werden in Reihenfolge synthetisiert und ihre WAV-Daten zusammengefügt.
- Bei einem fehlgeschlagenen Syntheseaufruf startet Avalon den Container neu und versucht den fehlgeschlagenen Aufruf genau einmal erneut. Erfolgreich verarbeitete Abschnitte werden nicht erneut angefordert.
- Schlägt der Wiederholungsversuch fehl, wird der Fehler mit Traceback protokolliert und unverändert an den Aufrufer weitergegeben. Schlägt der Neustart fehl, wird auch dieser Fehler protokolliert und weitergegeben. Es gibt keine weiteren Wiederholungen.

## Konfiguration und Deployment

In `deploy/blueprints/user/config.yaml` und `deploy/blueprints/user.flo/config.yaml` entfallen die Einträge für Chatterbox, Kokoro und Audio8. Ein neuer Konfigurationsschlüssel für den Qwen-Container übernimmt die bisherigen Host- und Port-Werte. Die Benutzerkonfigurationsmodelle und die Backend-Deployment-Schritte werden entsprechend angepasst.

Nach Anpassung des Flo-Blueprints wird `./scripts/others/config_flo.sh` ausgeführt, um ihn nach `~/.avalon` zu übernehmen. Das Skript kopiert dabei auch die übrigen darin aufgeführten Konfigurationsdateien und Verzeichnisse. Eine gesonderte automatische Migration bestehender Benutzerkonfigurationen ist nicht vorgesehen.

## Akzeptanz und Prüfung

- Alle aufgeführten Voice-Keys lösen die vorgesehenen Referenzen auf; die bisherigen Engines sind nicht mehr auswählbar.
- Der Container lädt das lokale 1,7B-Modell mit CUDA und BF16 und bereitet alle Referenz-Prompts vor seiner Bereitschaft vor. Ein Neustart bereitet sie erneut vor.
- Emojientfernung, Aufteilung bei 2000 Zeichen, Reihenfolge und Zusammenfügen der Audioabschnitte sowie die bestehende MP3-Erzeugung werden geprüft.
- Der Fehlerpfad prüft den Neustart und genau einen erneuten Aufruf sowie Protokollierung und Weitergabe bei erneutem Fehler oder fehlgeschlagenem Neustart.
- Konfiguration, Container-Lebenszyklus, Bereitschaftsfrist und einmaliger `Hallo`-Aufruf werden geprüft. Bestehende Tests werden an den neuen Vertrag angepasst; relevante Tests der entfernten Engines entfallen.
- Der vorhandene HITL-Test über MCP `create_audio` dient der manuellen Prüfung gegen die reale Integration. HITL-Ausführung und abschließende Abnahme erfolgen durch Flo.

## Nicht im Umfang

- Audio-Streaming bis zur Wiedergabe.
- Persistierung der Voice-Clone-Prompts über Containerstarts hinweg.
- Integration des 0,6B-Modells oder automatisches Herunterladen der Modellgewichte.
