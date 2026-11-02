#!/usr/bin/env python3

from __future__ import annotations

import json
from pathlib import Path
from tavily import TavilyClient

spike_dir = Path(__file__).parent
result_file = spike_dir / "results.txt"

with open("../../.avalon/security/secrets.json", mode="r") as fs:
    j = json.load(fs)
api_key = str(j["tavily"]["api-key"])

from tavily import TavilyClient

with result_file.open("w") as fs:
    client = TavilyClient(api_key=api_key)

    for query in [
        "artificial intelligence AI developments",
        "aktuelle Nachrichten München Bayern",
    ]:
        response = client.search(
            query,
            topic="news",
            days=1,
            max_results=10,
        )

        for result in response["results"]:
            print(result.get("title"))
            print(result.get("url"))
            print(result.get("content"))
            print(result.get("published_date"))

            fs.write(f"{result.get("title")}\n")
            fs.write(f"{result.get("url")}\n")
            fs.write(f"{result.get("content")}\n")
            fs.write(f"{result.get("published_date")}\n")

        urls = [r["url"] for r in response["results"][:3]]
        extracted = client.extract(urls=urls)

        for result in extracted["results"]:
            print(result["url"])
            print(result.get("raw_content"))

            fs.write(f"{result["url"]}")
            fs.write(f"{result.get("raw_content")}")
