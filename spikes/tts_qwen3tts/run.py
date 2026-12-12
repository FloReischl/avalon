#!/usr/bin/env python3
"""Generate German speech with Qwen3-TTS and the Audio8 reference voices."""

from datetime import datetime
from pathlib import Path

import soundfile as sf
import torch
from faster_qwen3_tts import FasterQwen3TTS


MODEL_ID = "Qwen/Qwen3-TTS-12Hz-0.6B-Base"
MODEL_ID = "Qwen/Qwen3-TTS-12Hz-1.7B-Base"
REFERENCE_DIR = Path(__file__).resolve().parent.parent / "tts_audio8"
OUTPUT_DIR = Path("~/dev/avalon/data/tts/qwen3tts").expanduser()

EXAMPLE_TEXTS = [
    "Guten Morgen. Das ist ein Test der gespeicherten Stimmkonditionierung.",
    "Die Referenzaufnahme wird während dieser Synthese nicht erneut verarbeitet.",
    "Avalon erzeugt für jeden Beispieltext eine eigene Audiodatei.",
    "Ja, genau. Für ein sauberes Fine-Tuning einer eigenen Stimme brauchst du in der Regel mindestens zwanzig Stunden sauberes Audio, besser fünfzig plus. Weniger geht, aber die Qualität leidet dann deutlich.",
]

OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
model = FasterQwen3TTS.from_pretrained(
    MODEL_ID,
    device="cuda:0",
    dtype=torch.bfloat16,
)

for ref_wav in sorted(REFERENCE_DIR.glob("*.wav")):
    if "-output-" in ref_wav.stem or ref_wav.stem.startswith("output"):
        continue

    ref_txt = ref_wav.with_suffix(".txt")
    if not ref_txt.exists():
        print(f"Überspringe {ref_wav.name}: Keine passende .txt-Datei gefunden.")
        continue

    print(f"\nVerarbeite Referenz: {ref_wav.stem}")
    voice_prompt = model.model.create_voice_clone_prompt(
        ref_audio=str(ref_wav),
        ref_text=ref_txt.read_text(encoding="utf-8").strip(),
    )

    for index, text in enumerate(EXAMPLE_TEXTS, start=1):
        start = datetime.now()
        wavs, sample_rate = model.generate_voice_clone(
            text=text,
            language="German",
            voice_clone_prompt=voice_prompt,
        )
        output_path = OUTPUT_DIR / f"{ref_wav.stem}-output-{index}.wav"
        sf.write(output_path, wavs[0], sample_rate)
        print(f"Generiert: {output_path.name}. Dauer: {datetime.now() - start}")
