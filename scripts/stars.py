#!/usr/bin/env python3
"""每周刷新卡片上的星数：只改 SVG 里的那一行文字，不需要字体，也不用重画。"""
import json
import os
import re
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OWNER = os.environ.get("GITHUB_REPOSITORY_OWNER", "syydaniel")
TOKEN = os.environ.get("GITHUB_TOKEN")


def repos():
    req = urllib.request.Request(f"https://api.github.com/users/{OWNER}/repos?per_page=100&type=owner",
                                 headers={"Accept": "application/vnd.github+json", "User-Agent": "profile-stars",
                                          **({"Authorization": f"Bearer {TOKEN}"} if TOKEN else {})})
    with urllib.request.urlopen(req, timeout=30) as r:
        return {x["name"]: x["stargazers_count"] for x in json.load(r) if not x["private"]}


def main():
    stars = repos()
    (ROOT / "data" / "stars.json").write_text(json.dumps(dict(sorted(stars.items())), indent=1) + "\n", "utf-8")
    for f in sorted((ROOT / "assets").glob("*.svg")):
        n = stars.get(f.stem.rsplit("-", 1)[0])
        if n is None:
            continue
        old = f.read_text("utf-8")
        new = re.sub(r'(<text class="star"[^>]*>)[^<]*', rf"\g<1>★ {n}" if n else r"\g<1>", old)
        if new != old:
            f.write_text(new, "utf-8")
            print(f"{f.name}: ★ {n}")


if __name__ == "__main__":
    main()
