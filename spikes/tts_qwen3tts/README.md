# Qwen3-TTS Voice-Cloning-Spike

Der Spike verwendet `Qwen/Qwen3-TTS-12Hz-0.6B-Base` vollständig auf der
CUDA-GPU in BF16 und setzt die Ausgabesprache auf Deutsch. Beim ersten Start
werden die Modellgewichte heruntergeladen.

In einer isolierten Python-Umgebung mit CUDA-fähigem PyTorch ausführen:

```bash
python -m pip install -r requirements.txt
python run.py
```

Der Spike liest die Referenz-WAVs und die gleichnamigen TXT-Transkripte aus
`../tts_audio8`. Er bereitet jede Referenz einmal pro Lauf auf und verwendet
sie für alle Beispieltexte. Die erzeugten WAVs liegen zur manuellen Hörprüfung
unter `~/dev/avalon/data/tts/qwen3tts`.
