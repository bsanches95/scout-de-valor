"""Activity 1.4: confirm the IDs and fields listed in docs/data_sources.md.

Makes a handful of requests (about 4), slowly, and prints what it finds.
Run from the repository root with the virtual environment active:
    python scripts/explore_sources.py
"""

import json
import sys
import time

import requests

SOFASCORE = "https://api.sofascore.com/api/v1"
HEADERS = {
    "User-Agent": "scout-de-valor (personal portfolio project; low volume)",
    "Accept": "application/json",
}
PAUSE_SECONDS = 3
TOURNAMENTS = {"Brasileirão Série A": 325, "LaLiga": 8}


def get(url: str) -> dict | None:
    time.sleep(PAUSE_SECONDS)
    response = requests.get(url, headers=HEADERS, timeout=30)
    if response.status_code in (403, 429):
        print(f"\n[STOP] {url} answered {response.status_code}: the source is blocking requests.")
        print("Do not retry or work around it. Send this message to Claude to reassess the source.")
        sys.exit(1)
    if response.status_code != 200:
        print(f"[WARN] {url} answered {response.status_code}")
        return None
    return response.json()


def main() -> None:
    last_event_id = None

    for name, tournament_id in TOURNAMENTS.items():
        print(f"\n=== {name} (tournament_id {tournament_id}) ===")
        data = get(f"{SOFASCORE}/unique-tournament/{tournament_id}/seasons")
        if not data:
            continue
        seasons = data.get("seasons", [])[:4]
        for season in seasons:
            print(f"  season_id {season['id']:>6}  {season.get('name', '')}  ({season.get('year', '')})")

        if seasons and last_event_id is None:
            season_id = seasons[0]["id"]
            rounds = get(f"{SOFASCORE}/unique-tournament/{tournament_id}/season/{season_id}/events/round/1")
            events = (rounds or {}).get("events", [])
            if events:
                event = events[0]
                last_event_id = event["id"]
                print(f"  Round 1 example: event_id {last_event_id} "
                      f"{event['homeTeam']['name']} x {event['awayTeam']['name']}")

    if last_event_id:
        print(f"\n=== Lineups of event {last_event_id} ===")
        lineups = get(f"{SOFASCORE}/event/{last_event_id}/lineups")
        players = (lineups or {}).get("home", {}).get("players", [])
        if players:
            sample = players[0]
            print(f"  Example player: {sample.get('player', {}).get('name')}, "
                  f"position {sample.get('position')}")
            stats = sample.get("statistics", {})
            print(f"  Statistics available per player ({len(stats)}):")
            print("  " + ", ".join(sorted(stats.keys())))
        else:
            print("  No player list found. Send the output to Claude.")

    print("\nDone. Copy everything above and send it to Claude to fill in docs/data_sources.md.")


if __name__ == "__main__":
    try:
        main()
    except requests.RequestException as exc:
        print(f"[ERROR] Network problem: {exc}")
        sys.exit(1)
    except (KeyError, json.JSONDecodeError) as exc:
        print(f"[ERROR] Unexpected response format: {exc}")
        sys.exit(1)
