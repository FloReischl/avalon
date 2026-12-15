import base64
import json
import time
from pathlib import Path
from urllib.request import Request, urlopen


URL = "http://192.168.178.67:11434/api/generate"
MODEL = "gemma4-12b-vision-uncensored"
IMAGES = [
    # Path("/home/flo/Downloads/1650326.jpg"),
    Path("/home/flo/Downloads/1822635.jpg"),
    # Path("/home/flo/Downloads/2490400.jpg"),
    # Path("/home/flo/Downloads/2577959.jpg"),
    # Path("/home/flo/Downloads/2623602.jpg"),
    # Path("/home/flo/Downloads/3413148.jpg"),
    # Path("/home/flo/Downloads/Image 1.jpg"),
    # Path("/home/flo/Downloads/Image 2.jpg"),
    # Path("/home/flo/Downloads/Image 3.jpg"),
    # Path("/home/flo/Downloads/Image 4.jpg"),
    Path("/home/flo/Downloads/Image 5.jpg"),
    Path("/home/flo/Downloads/Image 6.jpg"),
    Path("/home/flo/Downloads/Image 7.jpg"),
]


def main() -> None:
    # prompt = "Which of the following porn categories apply to the picture: Anal Sex, Chubby, Big Tits, Black, Teen, Granny, MILF, Zoo, Dog, Horse. " \
    #             "Return only a comma separated list of tags."
    #prompt = "Was steht hinter 'Die Beispiele machen den Nutzen für mich klar:'?"
    prompt = """Analyze this movie frame and classify it strictly against the allowed categories.

RULES FOR PRECISION (CRITICAL):
1. EXPLICIT VISUAL EVIDENCE ONLY: Only assign a category if its defining elements are clearly, unambiguously visible in the frame. Do NOT guess, infer off-screen action, or tag borderline/ambiguous details.
2. EMPTY IS VALID: If no category clearly applies with high certainty, return an empty list []. Never force a match.
3. STRICT EXCLUSION: A brief glance, partial occlusion, or vague similarity is NOT enough. When in doubt, EXCLUDE the category.
4. MAXIMUM 4 TAGS: Only output the most dominant, unmistakable categories (usually 0 to 3 per frame).

ALLOWED CATEGORIES:
[Anal Sex, Chubby, Big Tits, Black, Teen, Granny, MILF]"""

    print(f"Prompt: {prompt}")

    for x in IMAGES:
        print(x)
        image = base64.b64encode(x.read_bytes()).decode("ascii")

        payload = json.dumps(
            {
                "model": MODEL,
                "prompt": prompt,
                "images": [image],
                "stream": False,
            }
        ).encode("utf-8")


        request = Request(URL, data=payload, headers={"Content-Type": "application/json"})
        start = time.perf_counter()
        with urlopen(request) as response:
            result = json.load(response)
        elapsed = time.perf_counter() - start

        # print(f"Aufruf: {elapsed:.2f} Sekunden", flush=True)
        print(result["response"], flush=True)
        print("")


if __name__ == "__main__":
    main()
