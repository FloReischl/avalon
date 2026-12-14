import subprocess
import time
from pathlib import Path


IMAGE = Path(__file__).with_name("sample1.jpg")


def main() -> None:
    start = time.perf_counter()
    result = subprocess.run(
        ["tesseract", str(IMAGE), "stdout", "-l", "deu"],
        check=True,
        stdout=subprocess.PIPE,
        text=True,
    )
    elapsed = time.perf_counter() - start

    print(f"OCR-Dauer: {elapsed:.2f} Sekunden")
    print(result.stdout)


if __name__ == "__main__":
    main()
