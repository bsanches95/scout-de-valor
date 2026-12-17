"""Activity 1.4: check what API-Football's free plan gives for this project.

Uses 4 of the 100 free daily requests. Needs the key in a .env file at the
repository root, in a line like:  API_FOOTBALL_KEY=your_key_here

Run from the repository root with the virtual environment active:
    python scripts/explore_api_football.py
"""

import os
import sys
import time

import requests
from dotenv import load_dotenv

BASE_URL = "https://v3.football.api-sports.io"
LEAGUES = {"Brasileirão Série A": 71, "LaLiga": 140}
PAUSE_SECONDS = 7  # free plan allows 10 requests per minute


def get(path: str, params: dict, headers: dict) -> dict:
    time.sleep(PAUSE_SECONDS)
    response = requests.get(f"{BASE_URL}{path}", params=params, headers=headers, timeout=30)
    remaining = response.headers.get("x-ratelimit-requests-remaining", "?")
    print(f"  (requests left today: {remaining})")
    response.raise_for_status()
    data = response.json()
    if data.get("errors"):
        print(f"  [API ERROR] {data['errors']}")
    return data


def main() -> None:
    load_dotenv()
    key = os.getenv("API_FOOTBALL_KEY")
    if not key:
        print("[FAIL] API_FOOTBALL_KEY not found. Create the .env file as explained by Claude.")
        sys.exit(1)
    headers = {"x-apisports-key": key}

    print("=== Account ===")
    status = get("/status", {}, headers).get("response", {})
    print(f"  Plan: {status.get('subscription', {}).get('plan')}")

    for name, league_id in LEAGUES.items():
        print(f"\n=== {name} (league id {league_id}) ===")
        data = get("/leagues", {"id": league_id}, headers)
        leagues = data.get("response", [])
        if not leagues:
            print("  No data returned.")
            continue
        print(f"  Name returned by the API: {leagues[0]['league']['name']} ({leagues[0]['country']['name']})")
        print("  Season | player stats available?")
        for season in leagues[0]["seasons"][-4:]:
            players = season.get("coverage", {}).get("players")
            print(f"  {season['year']}   | {players}")

    print("\n=== Sample: LaLiga 2025 player season stats, page 1 ===")
    data = get("/players", {"league": 140, "season": 2025, "page": 1}, headers)
    if data.get("errors"):
        print("  The free plan may not include this season. Send this output to Claude.")
    else:
        paging = data.get("paging", {})
        print(f"  Pages for this league-season: {paging.get('total')} (20 players per page)")
        if data.get("response"):
            first = data["response"][0]
            stats = first["statistics"][0]
            print(f"  Example player: {first['player']['name']}, {stats['games'].get('position')}, "
                  f"{stats['games'].get('minutes')} minutes")
            print(f"  Statistic groups: {', '.join(k for k in stats if k not in ('team', 'league'))}")

    print("\nDone. Copy everything above and send it to Claude. Never share your API key.")


if __name__ == "__main__":
    try:
        main()
    except requests.RequestException as exc:
        print(f"[ERROR] {exc}")
        sys.exit(1)
