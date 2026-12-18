"""Download player season statistics from API-Football (activities 2.1 and 2.2).

The free plan only returns the first 3 pages (60 players) of any list, so the
collection goes team by team: first the list of teams of each league-season,
then the players of each team (a squad fits in 1 to 3 pages).

Every response is saved as a JSON file before anything else happens, so:
- nothing is ever downloaded twice (files already on disk are skipped);
- if the daily quota runs out, the next run continues where this one stopped.

Usage, from the repository root with the virtual environment active:
    python -m extract.api_football                 # development seasons (free plan)
    python -m extract.api_football --set current   # current seasons (Pro plan, later)
    python -m extract.api_football --dry-run       # show progress, no requests
"""

import argparse
import csv
import json
import os
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import requests
import yaml
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
RAW_DIR = ROOT / "data" / "raw" / "api_football"
LOG_FILE = RAW_DIR / "_requests_log.csv"
SCOPE_FILE = ROOT / "config" / "scope.yaml"

BASE_URL = "https://v3.football.api-sports.io"
PAUSE_SECONDS = 7        # free plan: 10 requests per minute
QUOTA_RESERVE = 3        # stop with a few requests left for manual checks
MAX_PAGES = {"development": 3, "current": 50}   # free plan caps the page parameter at 3


class StopCollection(Exception):
    """Raised when the collection must stop for today (quota, block, plan limit)."""


def load_targets(season_set: str) -> list[tuple[int, int, str]]:
    """Return (league_id, season, league_name) from config/scope.yaml."""
    scope = yaml.safe_load(SCOPE_FILE.read_text(encoding="utf-8"))
    return [
        (league["api_football_id"], int(season), league["name"])
        for league in scope["leagues"].values()
        for season in league["seasons"][season_set]
    ]


def teams_path(league_id: int, season: int) -> Path:
    return RAW_DIR / "teams" / f"league={league_id}" / f"season={season}.json"


def squad_page_path(league_id: int, season: int, team_id: int, page: int) -> Path:
    return (RAW_DIR / "players_by_team" / f"league={league_id}" / f"season={season}"
            / f"team={team_id}" / f"page={page}.json")


def log_request(endpoint: str, params: dict, status: int, remaining: str, note: str) -> None:
    LOG_FILE.parent.mkdir(parents=True, exist_ok=True)
    new_file = not LOG_FILE.exists()
    with LOG_FILE.open("a", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        if new_file:
            writer.writerow(["utc_time", "endpoint", "params", "http_status", "remaining_today", "note"])
        writer.writerow([datetime.now(timezone.utc).isoformat(timespec="seconds"),
                         endpoint, json.dumps(params), status, remaining, note])


def fetch(session: requests.Session, endpoint: str, params: dict, save_to: Path) -> dict:
    """Make one request, save the JSON, and return it. Raises StopCollection when needed."""
    time.sleep(PAUSE_SECONDS)
    response = session.get(f"{BASE_URL}{endpoint}", params=params, timeout=30)
    remaining = response.headers.get("x-ratelimit-requests-remaining", "?")

    if response.status_code == 429:
        log_request(endpoint, params, 429, remaining, "rate limit")
        raise StopCollection("The API answered 429 (too many requests). Try again tomorrow.")
    if response.status_code in (401, 403):
        log_request(endpoint, params, response.status_code, remaining, "not authorized")
        raise StopCollection(f"The API answered {response.status_code}. Check the key in .env.")
    response.raise_for_status()

    data = response.json()
    if data.get("errors"):
        log_request(endpoint, params, response.status_code, remaining, f"api error: {data['errors']}")
        raise StopCollection(f"API error for {endpoint} {params}: {data['errors']}")

    save_to.parent.mkdir(parents=True, exist_ok=True)
    save_to.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    log_request(endpoint, params, response.status_code, remaining, "saved")

    if remaining.isdigit() and int(remaining) <= QUOTA_RESERVE:
        raise StopCollection(f"Only {remaining} requests left today. Run again tomorrow to continue.")
    return data


def read_json(path: Path) -> dict | None:
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else None


def team_ids(league_id: int, season: int) -> list[int] | None:
    data = read_json(teams_path(league_id, season))
    return None if data is None else [t["team"]["id"] for t in data.get("response", [])]


def squad_pages_needed(league_id: int, season: int, team_id: int, max_pages: int) -> int | None:
    first = read_json(squad_page_path(league_id, season, team_id, 1))
    if first is None:
        return None
    return min(first.get("paging", {}).get("total", 1), max_pages)


def collect(season_set: str, dry_run: bool) -> None:
    load_dotenv(ROOT / ".env")
    key = os.getenv("API_FOOTBALL_KEY")
    if not key and not dry_run:
        raise StopCollection("API_FOOTBALL_KEY not found in .env.")
    session = requests.Session()
    session.headers.update({"x-apisports-key": key or ""})
    max_pages = MAX_PAGES[season_set]
    truncated = []

    for league_id, season, name in load_targets(season_set):
        teams = team_ids(league_id, season)
        if teams is None:
            if dry_run:
                print(f"{name} {season}: not started")
                continue
            fetch(session, "/teams", {"league": league_id, "season": season}, teams_path(league_id, season))
            teams = team_ids(league_id, season)

        done = sum(
            1 for t in teams
            if (n := squad_pages_needed(league_id, season, t, max_pages)) is not None
            and all(squad_page_path(league_id, season, t, p).exists() for p in range(1, n + 1))
        )
        print(f"{name} {season}: {done}/{len(teams)} teams complete")
        if dry_run:
            continue

        for team_id in teams:
            params = {"team": team_id, "season": season}
            pages = squad_pages_needed(league_id, season, team_id, max_pages)
            if pages is None:
                first = fetch(session, "/players", {**params, "page": 1},
                              squad_page_path(league_id, season, team_id, 1))
                total = first.get("paging", {}).get("total", 1)
                if total > max_pages:
                    truncated.append((name, season, team_id, total))
                pages = min(total, max_pages)
            for page in range(2, pages + 1):
                path = squad_page_path(league_id, season, team_id, page)
                if not path.exists():
                    fetch(session, "/players", {**params, "page": page}, path)
            print(f"  team {team_id}: {pages} page(s) on disk")

    if truncated:
        print("\n[NOTE] Squads with more than 3 pages (players beyond 60 not collected on the free plan):")
        for name, season, team_id, total in truncated:
            print(f"  {name} {season}, team {team_id}: {total} pages")
    print("\nAll teams for this set are on disk." if not dry_run else "\nDry run: no requests made.")


def main() -> int:
    parser = argparse.ArgumentParser(description="Download API-Football player season statistics.")
    parser.add_argument("--set", choices=["development", "current"], default="development",
                        help="which seasons from config/scope.yaml (default: development)")
    parser.add_argument("--dry-run", action="store_true", help="show progress without making requests")
    args = parser.parse_args()
    try:
        collect(args.set, args.dry_run)
        return 0
    except StopCollection as stop:
        print(f"\n[STOPPED] {stop}")
        print("Everything downloaded so far is saved. Running the same command later continues from here.")
        return 1
    except requests.RequestException as exc:
        print(f"\n[ERROR] Network problem: {exc}. Run again to continue.")
        return 1


if __name__ == "__main__":
    sys.exit(main())
