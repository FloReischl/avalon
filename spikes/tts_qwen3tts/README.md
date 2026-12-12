# Qwen3-TTS Voice-Cloning-Spike

## Install

deactivate
python3 -m venv .venv-faster
source .venv-faster/bin/activate
python -m pip install -r requirements.txt
python -m pip check


## Details

Der Spike verwendet `faster-qwen3-tts` mit CUDA Graphs und dem Modell
`Qwen/Qwen3-TTS-12Hz-0.6B-Base` auf der CUDA-GPU in BF16. Die Ausgabesprache
ist Deutsch. Beim ersten Start werden die Modellgewichte heruntergeladen.

In einer neuen isolierten Python-Umgebung mit CUDA-fähigem PyTorch ausführen.
Das bisher verwendete `qwen-tts` darf nicht in derselben Umgebung wie die
von `faster-qwen3-tts` benötigte Variante `qwen-tts-hf` installiert sein:

```bash
python -m pip install -r requirements.txt
python run.py
```

Der Spike liest die Referenz-WAVs und die gleichnamigen TXT-Transkripte aus
`../tts_audio8`. Er bereitet jede Referenz einmal pro Lauf auf und verwendet
sie für alle Beispieltexte. Die erzeugten WAVs liegen zur manuellen Hörprüfung
unter `~/dev/avalon/data/tts/qwen3tts`. Die erste Synthese umfasst die
Initialisierung der CUDA Graphs und kann deshalb länger dauern.
