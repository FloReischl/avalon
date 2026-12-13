# Faster Qwen3 TTS

Der Container verwendet das lokale Modell `Qwen/Qwen3-TTS-12Hz-1.7B-Base` auf einer NVIDIA-GPU mit CUDA und BF16. Die Versionen von `faster-qwen3-tts` und `transformers` sind in `requirements.txt` festgelegt.

`POST /synthesize_streaming` liefert WAV-Chunks als Binärstream. Jedem Chunk gehen vier Bytes Länge als vorzeichenlose Big-Endian-Zahl voraus. Eine Länge von null kennzeichnet den erfolgreichen Abschluss. Der Wert `0xffffffff` kennzeichnet einen Fehler und wird von vier Bytes Länge und der UTF-8-Fehlermeldung gefolgt. Vor dem Beginn der Streaming-Antwort werden Synthesefehler als HTTP 500 mit Fehlerdetails gemeldet.

Voraussetzungen sind Docker mit NVIDIA-GPU-Unterstützung, die Modellgewichte als Hugging-Face-Cache unter `/var/lib/models/Qwen3-TTS-12Hz-1.7B-Base` und `tts.faster_qwen3_tts.host` sowie `port` in `~/.avalon/config.yaml`. `refs/main` muss auf den vorhandenen Snapshot zeigen; dessen Dateien und Cache-Blobs müssen vollständig sein. Der Container bindet den Cache schreibgeschützt ein und lädt zur Laufzeit keine Modelle herunter.

```bash
./deploy/build_faster_qwen3_tts_container.sh
```

Das Skript baut das Image, erstellt den Container, wartet bis zu 60 Sekunden auf dessen Bereitschaft und prüft eine Synthese von „Hallo“. Nach erfolgreicher Prüfung stoppt es den Container. Ein fehlgeschlagener Syntheseaufruf veranlasst Avalon zu einem Neustart und einem einmaligen Wiederholungsversuch, sofern noch keine Audiodaten ausgegeben wurden. Nach einer bereits begonnenen Ausgabe wird der Container ebenfalls neu gestartet, der Aufruf aber nicht wiederholt. Avalon stoppt den Container beim Beenden nicht. Der Container startet nach einem Host-Neustart nicht automatisch. Die Referenzaufnahmen und Transkripte unter `voices/` werden in das Image kopiert; die Voice-Clone-Prompts werden bei jedem Containerstart vorbereitet und im Speicher gehalten.

Docker BuildKit hält den pip-Cache auf dem Docker-Host für spätere Builds vor. Er ist getrennt vom pip-Cache des Host-Benutzers und muss beim ersten Build befüllt werden.

Der Container überwacht unabhängig von Avalon seine Syntheseaufrufe und beendet sich nach einer Stunde ohne laufende Synthese. Die Frist beginnt nach Abschluss des letzten Aufrufs, auch bei einem Fehler. Nach einem Containerstart ohne Aufruf beginnt sie mit der Bereitschaft.

Die Berechtigung für `flo` und `ingrid` wird durch eine Administratorin oder einen Administrator eingerichtet:

```bash
sudo ./deploy/operations/security/setup-avalon-users.sh
```

Neue Gruppenmitgliedschaften gelten erst nach einer erneuten Anmeldung. Die Regel erlaubt Mitgliedern von `avalon_users` ausschließlich `sudo -n docker restart avalon-faster-qwen3-tts`; allgemeine Docker-Rechte werden nicht vergeben. Der Container muss zuvor durch das Build-Skript angelegt worden sein.
