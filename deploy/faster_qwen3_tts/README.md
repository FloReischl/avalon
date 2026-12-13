# Faster Qwen3 TTS

Der Container verwendet das lokale Modell `Qwen/Qwen3-TTS-12Hz-1.7B-Base` auf einer NVIDIA-GPU mit CUDA und BF16. Die Versionen von `faster-qwen3-tts` und `transformers` sind in `requirements.txt` festgelegt.

`POST /synthesize_streaming` liefert WAV-Chunks als Binärstream. Jedem Chunk gehen vier Bytes Länge als vorzeichenlose Big-Endian-Zahl voraus. Eine Länge von null kennzeichnet den erfolgreichen Abschluss. Der Wert `0xffffffff` kennzeichnet einen Fehler und wird von vier Bytes Länge und der UTF-8-Fehlermeldung gefolgt. Vor dem Beginn der Streaming-Antwort werden Synthesefehler als HTTP 500 mit Fehlerdetails gemeldet.

Voraussetzungen sind Docker mit NVIDIA-GPU-Unterstützung, die Modellgewichte als Hugging-Face-Cache unter `/var/lib/models/Qwen3-TTS-12Hz-1.7B-Base` und `tts.faster_qwen3_tts.host` sowie `port` in `~/.avalon/config.yaml`. `refs/main` muss auf den vorhandenen Snapshot zeigen; dessen Dateien und Cache-Blobs müssen vollständig sein. Der Container bindet den Cache schreibgeschützt ein und lädt zur Laufzeit keine Modelle herunter.

```bash
./deploy/build_faster_qwen3_tts_container.sh
```

Das Skript baut das Image, erstellt den Container, wartet bis zu 60 Sekunden auf dessen Bereitschaft und prüft eine Synthese von „Hallo“. Nach erfolgreicher Prüfung stoppt es den Container. Avalon startet ihn bei Bedarf erneut. Die Referenzaufnahmen und Transkripte unter `voices/` werden in das Image kopiert; die Voice-Clone-Prompts werden bei jedem Containerstart vorbereitet und im Speicher gehalten.

Docker BuildKit hält den pip-Cache auf dem Docker-Host für spätere Builds vor. Er ist getrennt vom pip-Cache des Host-Benutzers und muss beim ersten Build befüllt werden.
