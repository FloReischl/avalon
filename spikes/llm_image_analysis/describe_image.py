import base64
import json
import time
from pathlib import Path
from urllib.request import Request, urlopen


URL = "http://192.168.178.67:11434/api/generate"
MODEL = "gemma4:12b"
IMAGE = Path("/home/flo/dev/avalon/data/images/dorothea/Gemini_Generated_Image_81s2rd81s2rd81s2.png")


def main() -> None:
    image = base64.b64encode(IMAGE.read_bytes()).decode("ascii")

    prompt = "Describe the picture in much detail."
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

    request = Request(URL, data=payload, headers={"Content-Type": "application/json"})
    start = time.perf_counter()
    with urlopen(request) as response:
        result = json.load(response)
    elapsed = time.perf_counter() - start

    print(f"Aufruf: {elapsed:.2f} Sekunden", flush=True)
    print(result["response"], flush=True)


if __name__ == "__main__":
    main()
