"""Activity 2.3: check whether Transfermarkt can be collected under our rules.

Makes at most 2 requests:
  1. robots.txt, to see whether the site allows automated access to squad pages;
  2. one squad page (Espanyol, 2024-25), only if robots.txt allows it.
It stops at the first sign of a block, without retrying (docs/data_sources.md, rule 5).

Run from the repository root with the virtual environment active:
    python scripts/probe_transfermarkt.py
"""

import re
import sys
import time
from pathlib import Path
from urllib.robotparser import RobotFileParser

import requests

ROOT = Path(__file__).resolve().parent.parent
BASE = "https://www.transfermarkt.com"
SQUAD_URL = f"{BASE}/rcd-espanyol-barcelona/kader/verein/714/saison_id/2024/plus/1"
USER_AGENT = "scout-de-valor/0.1 (personal portfolio project; low volume)"
SAVE_TO = ROOT / "data" / "raw" / "transfermarkt" / "_probe_espanyol_2024.html"


def main() -> int:
    headers = {"User-Agent": USER_AGENT}

    print("1. robots.txt")
    response = requests.get(f"{BASE}/robots.txt", headers=headers, timeout=30)
    print(f"   HTTP {response.status_code}")
    if response.status_code != 200:
        print("   [STOP] robots.txt not readable. Send this output to Claude.")
        return 1

    robots = RobotFileParser()
    robots.parse(response.text.splitlines())
    allowed = robots.can_fetch(USER_AGENT, SQUAD_URL)
    delay = robots.crawl_delay(USER_AGENT)
    print(f"   Squad pages allowed for our collector: {allowed}")
    print(f"   Crawl-delay requested: {delay if delay else 'none'}")
    if not allowed:
        print("   [STOP] robots.txt does not allow these pages. We will not collect them automatically.")
        return 1

    print("\n2. Espanyol squad page, 2024-25")
    time.sleep(max(3, delay or 0))
    response = requests.get(SQUAD_URL, headers=headers, timeout=30)
    print(f"   HTTP {response.status_code}")
    if response.status_code != 200:
        print("   [STOP] The page was not served. Do not retry; send this output to Claude.")
        return 1

    html = response.text
    SAVE_TO.parent.mkdir(parents=True, exist_ok=True)
    SAVE_TO.write_text(html, encoding="utf-8")

    title = re.search(r"<title>(.*?)</title>", html, re.S)
    players = len(re.findall(r'class="hauptlink"', html))
    print(f"   Page title: {title.group(1).strip() if title else '?'}")
    print(f"   Player links found: {players}")
    print(f"   Market values found: {'yes' if '€' in html else 'no'}")
    print(f"   Contract column found: {'yes' if 'Contract' in html else 'no'}")
    print(f"   Saved to {SAVE_TO.relative_to(ROOT).as_posix()}")
    print("\nDone. Send this output to Claude.")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except requests.RequestException as exc:
        print(f"[ERROR] Network problem: {exc}")
        sys.exit(1)
