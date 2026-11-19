"""Add approved starter sources to a running Rudcon, through its own API.

Each line of the input file is:  <subject name> | <address> | <title, or empty to keep Rudcon's>
Lines starting with "#" are skipped. Every source is added as someone else's text, exactly
as "Add web page" on the Knowledge base page would add it. A title given on the line
replaces a poor one taken from the file itself (such as an arXiv number).

Usage, while Rudcon runs:  uv run python scripts/add_sources.py scripts/starter_sources.txt
A second argument gives Rudcon's address when it is not http://127.0.0.1:8000.
A line whose Subject does not exist (renamed or removed) is skipped and reported.
"""

import json
import sys
import urllib.error
import urllib.request

BASE = sys.argv[2] if len(sys.argv) > 2 else "http://127.0.0.1:8000"


def call(method: str, path: str, body: dict | None = None) -> tuple[int, dict]:
    request = urllib.request.Request(
        BASE + path,
        method=method,
        data=json.dumps(body).encode() if body is not None else None,
        headers={"Content-Type": "application/json", "Origin": BASE},
    )
    try:
        with urllib.request.urlopen(request, timeout=300) as response:
            text = response.read().decode()
            return response.status, json.loads(text) if text else {}
    except urllib.error.HTTPError as error:
        return error.code, json.loads(error.read().decode() or "{}")


def main() -> None:
    _, subjects = call("GET", "/api/subjects")
    ids = {subject["name"]: subject["id"] for subject in subjects}
    added = failed = 0
    for line in open(sys.argv[1], encoding="utf-8"):
        if not line.strip() or line.startswith("#"):
            continue
        name, url, title = (part.strip() for part in line.split("|"))
        if name not in ids:
            failed += 1
            print(f"SKIP  {name}: {url}\n      There is no Subject called {name!r} in this Rudcon.")
            continue
        status, answer = call(
            "POST",
            f"/api/subjects/{ids[name]}/documents/web-page",
            {"url": url, "origin": "someone_else"},
        )
        if status != 201:
            failed += 1
            print(f"FAIL  {name}: {url}\n      {answer.get('error', {}).get('message', status)}")
            continue
        document = answer["document"]
        if title and title != document["title"]:
            call("PATCH", f"/api/documents/{document['id']}", {"title": title})
        added += 1
        meaning = "words and meaning" if answer["meaning"]["ready"] else "words only"
        shown = title or document["title"]
        print(f"ok    {name}: {shown}  ({document['passages']} passages, {meaning})")
    print(f"\n{added} added, {failed} failed")


if __name__ == "__main__":
    main()
