import base64
import json
import time
from pathlib import Path
from urllib.request import Request, urlopen


URL = "http://192.168.178.67:11434/api/generate"
MODEL = "gemma4:e4b" #"gemma4:12b"
IMAGE = Path(__file__).with_name("sample1.jpg")


def main() -> None:
    image = base64.b64encode(IMAGE.read_bytes()).decode("ascii")

    prompt = "Was steht in der ersten Zeile des weißen Blocks?",
    #prompt = "Was steht hinter 'Die Beispiele machen den Nutzen für mich klar:'?"

    payload = json.dumps(
        {
            "model": MODEL,
            "prompt": prompt,
            "images": [image],
            "stream": False,
        }
    ).encode("utf-8")

    print(f"Prompt: {prompt}")

    for run in range(1, 6):
        request = Request(URL, data=payload, headers={"Content-Type": "application/json"})
        start = time.perf_counter()
        with urlopen(request) as response:
            result = json.load(response)
        elapsed = time.perf_counter() - start

        print(f"Aufruf {run}: {elapsed:.2f} Sekunden", flush=True)
        print(result["response"], flush=True)

        if run < 5:
            time.sleep(5)


if __name__ == "__main__":
    main()
