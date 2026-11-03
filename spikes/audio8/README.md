# Audio8 TTS Voice-Cloning-Spike

Ausführen mit einer CUDA-GPU:

```bash
python -m pip install -r requirements.txt
python run.py
```

Audio8 wurde mit Transformers 4.57.3 geprüft. Transformers 5 ist nicht
kompatibel mit dem Remote-Processor des Modells.

Der Spike lädt `Edge0/Audio8-TTS-Realistic-0.6b` mit `trust_remote_code=True`.
Er verarbeitet `reference1.wav` einmal, kodiert sie mit `model.encode_audio()` und
speichert zusammen mit dem wortgetreuen Transkript die wiederverwendbaren
`reference_codes` in `reference1.pt`. Jede Synthese lädt dieses Profil erneut und
übergibt ausschließlich `reference_codes`, `reference_text` und den Beispieltext
an den Processor; sie liest die Referenz-WAV nicht erneut.

Die Audios entstehen als `output1.wav`, `output2.wav` und `output3.wav` und sind
für die manuelle Hörbewertung vorgesehen.
