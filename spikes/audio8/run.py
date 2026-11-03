#!/usr/bin/env python3
"""Create and reuse Audio8 voice profiles for local CUDA synthesis with multiple reference files."""

from pathlib import Path

from datetime import datetime, timedelta
import soundfile as sf
import torch
from transformers import AutoModel, AutoProcessor


MODEL_ID = "Edge0/Audio8-TTS-Realistic-0.6b"
SPIKE_DIR = Path(__file__).resolve().parent
OUTPUT_DIR = Path("~/dev/avalon/data/tts/audio8").expanduser().resolve()

EXAMPLE_TEXTS = [
    "Guten Morgen. Das ist ein Test der gespeicherten Stimmkonditionierung.",
    "Die Referenzaufnahme wird während dieser Synthese nicht erneut verarbeitet.",
    "Avalon erzeugt für jeden Beispieltext eine eigene Audiodatei.",
    "Ich komme hinter dich, spüre die Wärme deines Rückens und lege meine Hände sanft auf deine Schultern. Meine Fingerspitzen streifen leicht über den Stoff deines Hemdes, während ich mich ganz nah an dich schmiege. Ich beuge mich vor, sodass meine Lippen fast deine Haut berühren, und mein Atem streift dein Ohr."
]


processor = AutoProcessor.from_pretrained(MODEL_ID, trust_remote_code=True)
model = AutoModel.from_pretrained(
    MODEL_ID,
    trust_remote_code=True,
    dtype=torch.bfloat16,
).eval().to("cuda")

# Alle WAV-Dateien finden, zu denen eine gleichnamige TXT-Datei existiert
reference_wavs = sorted(SPIKE_DIR.glob("*.wav"))

for ref_wav in reference_wavs:
    # Ignoriere bereits generierte Outputs
    if "-output-" in ref_wav.stem or ref_wav.stem.startswith("output"):
        continue

    print(f"Reference: {ref_wav}")

    ref_txt = ref_wav.with_suffix(".txt")
    if not ref_txt.exists():
        print(f"Überspringe {ref_wav.name}: Keine passende .txt-Datei gefunden.")
        continue

    ref_name = ref_wav.stem
    profile_path = SPIKE_DIR / f"{ref_name}.pt"
    reference_text = ref_txt.read_text(encoding="utf-8").strip()

    print(f"\nVerarbeite Referenz: {ref_name}")

    # Profil erstellen oder laden
    if profile_path.exists():
        print(f"Lade existierendes Profil: {profile_path.name}")
        profile = torch.load(profile_path, weights_only=True)
    else:
        print(f"Erstelle neues Profil: {profile_path.name}")
        reference_inputs = processor(
            text=["Profil wird erstellt."],
            reference_audio=[str(ref_wav)],
            reference_text=[reference_text],
            return_tensors="pt",
        )

        with torch.inference_mode():
            encoded_reference = model.encode_audio(
                reference_inputs["reference_audio_values"].to("cuda"),
                reference_inputs["reference_audio_lengths"].to("cuda"),
            )

        profile = {
            "reference_codes": encoded_reference[0][0].cpu(),
            "reference_text": reference_text,
        }
        torch.save(profile, profile_path)

    # Synthese für jeden Beispieltext durchführen
    for index, text in enumerate(EXAMPLE_TEXTS, start=1):
        start = datetime.now()
        output_filename = OUTPUT_DIR / f"{ref_name}-output-{index}.wav"
        # print(f"Generiere: {output_filename.name}")

        inputs = processor(
            text=[text],
            reference_codes=[profile["reference_codes"]],
            reference_text=[profile["reference_text"]],
            return_tensors="pt",
        )
        inputs = {name: value.to("cuda") for name, value in inputs.items()}

        with torch.inference_mode():
            output = model.generate(
                **inputs,
                max_new_tokens=1024,
                temperature=0.8,
                top_p=0.95,
                top_k=50,
                do_sample=True,
                return_dict_in_generate=True,
            )
            waveforms, waveform_lengths = model.decode_audio(output.codes)

        audio = waveforms[0, : int(waveform_lengths[0])].float().cpu().numpy()
        sf.write(output_filename, audio, model.config.codec_sample_rate)

        duration = datetime.now() - start
        print(f"Generiert: {output_filename.name}. Dauer: {duration}")
