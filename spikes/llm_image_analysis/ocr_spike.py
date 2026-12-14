import csv
import io
import subprocess
import time
from pathlib import Path


IMAGE = Path(__file__).with_name("sample1.jpg")


def main() -> None:
    start = time.perf_counter()
    result = subprocess.run(
        ["tesseract", str(IMAGE), "stdout", "-l", "deu", "tsv"],
        check=True,
        stdout=subprocess.PIPE,
        text=True,
    )
    elapsed = time.perf_counter() - start

    print(f"OCR-Dauer: {elapsed:.2f} Sekunden")
    words = csv.DictReader(io.StringIO(result.stdout), delimiter="\t")
    print("Erkannter Text:")
    print(" ".join(row["text"] for row in words if row["text"]))
    print("\nTSV mit Struktur, Positionen und Erkennungssicherheit:")
    print(result.stdout)


if __name__ == "__main__":
    main()
