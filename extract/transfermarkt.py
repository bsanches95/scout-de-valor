"""Download and parse Transfermarkt squad pages (activities 2.3 and 2.4).

For every league and season in config/scope.yaml:
  1. the league page, to get the 20 clubs and their Transfermarkt IDs;
  2. each club's detailed squad page: position, date of birth, nationality,
     height, foot, market value, the club the player was signed from and the
     fee, and the contract end (current seasons only; past seasons do not show it).

Rules (docs/data_sources.md): robots.txt is checked first, one request every
3 seconds, every page saved to disk before parsing and never downloaded twice,
and the collector stops at the first sign of a block.

Usage, from the repository root with the virtual environment active:
    python -m extract.transfermarkt                # download what is missing, then parse
    python -m extract.transfermarkt --parse-only   # rebuild the Parquet from saved pages
    python -m extract.transfermarkt --dry-run      # show progress, no requests
"""

import argparse
import re
import sys
import time
from datetime import datetime
from pathlib import Path
from urllib.robotparser import RobotFileParser

import pandas as pd
import requests
import yaml
from bs4 import BeautifulSoup

from extract.flatten_api_football import normalize_name

ROOT = Path(__file__).resolve().parent.parent
RAW_DIR = ROOT / "data" / "raw" / "transfermarkt"
OUT_FILE = ROOT / "data" / "bronze" / "transfermarkt_squad_player.parquet"
SCOPE_FILE = ROOT / "config" / "scope.yaml"

BASE = "https://www.transfermarkt.com"
USER_AGENT = "scout-de-valor/0.1 (personal portfolio project; low volume)"
PAUSE_SECONDS = 3


class StopCollection(Exception):
    """Raised when the collection must stop (block, robots.txt, unexpected page)."""


# ---------------------------------------------------------------- scope

def load_targets() -> list[dict]:
    """One entry per league and season, with the Transfermarkt season id."""
    scope = yaml.safe_load(SCOPE_FILE.read_text(encoding="utf-8"))
    targets = []
    for league in scope["leagues"].values():
        tm = league["transfermarkt"]
        seasons = league["seasons"]["development"] + league["seasons"]["current"]
        for season in seasons:
            targets.append({
                "league_name": league["name"],
                "league_code": tm["league_code"],
                "league_slug": tm["league_slug"],
                "season": int(season),
                "saison_id": int(season) + int(tm["saison_id_offset"]),
            })
    return targets


# ---------------------------------------------------------------- download

def league_page_path(t: dict) -> Path:
    return RAW_DIR / "leagues" / t["league_code"] / f"saison_id={t['saison_id']}.html"


def squad_page_path(t: dict, club_id: int) -> Path:
    return RAW_DIR / "squads" / t["league_code"] / f"saison_id={t['saison_id']}" / f"club={club_id}.html"


def check_robots(session: requests.Session) -> None:
    response = session.get(f"{BASE}/robots.txt", timeout=30)
    if response.status_code != 200:
        raise StopCollection(f"robots.txt answered {response.status_code}.")
    robots = RobotFileParser()
    robots.parse(response.text.splitlines())
    for sample in (f"{BASE}/laliga/startseite/wettbewerb/ES1/saison_id/2024",
                   f"{BASE}/espanyol-barcelona/kader/verein/714/saison_id/2024/plus/1"):
        if not robots.can_fetch(USER_AGENT, sample):
            raise StopCollection(f"robots.txt does not allow {sample}.")


def fetch(session: requests.Session, url: str, save_to: Path) -> str:
    time.sleep(PAUSE_SECONDS)
    response = session.get(url, timeout=30)
    if response.status_code in (403, 429) or "captcha" in response.text[:5000].lower():
        raise StopCollection(f"{url} answered {response.status_code}: the site is blocking requests. "
                             "Do not retry; send this message to Claude.")
    if response.status_code != 200:
        raise StopCollection(f"{url} answered {response.status_code}.")
    save_to.parent.mkdir(parents=True, exist_ok=True)
    save_to.write_text(response.text, encoding="utf-8")
    return response.text


def read(path: Path) -> str | None:
    return path.read_text(encoding="utf-8") if path.exists() else None


# ---------------------------------------------------------------- parsing helpers

def parse_date(text: str | None):
    """'04/05/2001 (24)' or '30/06/2027' -> date (day first). Anything else -> None."""
    if not text:
        return None
    match = re.search(r"(\d{2})/(\d{2})/(\d{4})", text)
    if not match:
        return None
    day, month, year = map(int, match.groups())
    try:
        return datetime(year, month, day).date()
    except ValueError:
        return None


def parse_money(text: str | None) -> float | None:
    """'€25.00M' -> 25000000.0, '€800.0K' -> 800000.0, '€1.2bn' -> 1.2e9. Anything else -> None."""
    if not text:
        return None
    match = re.search(r"€\s*([\d.,]+)\s*(bn|m|k|th\.)?", text, re.IGNORECASE)
    if not match:
        return None
    number = float(match.group(1).replace(",", ""))
    unit = (match.group(2) or "").lower()
    factor = {"bn": 1e9, "m": 1e6, "k": 1e3, "th.": 1e3}.get(unit, 1)
    return number * factor


def parse_height(text: str | None) -> float | None:
    match = re.search(r"(\d),(\d{2})\s*m", text or "")
    return float(f"{match.group(1)}.{match.group(2)}") if match else None


def clean(text: str | None) -> str | None:
    text = " ".join((text or "").replace("\xa0", " ").split())
    return text if text and text != "-" else None


def parse_clubs(html: str) -> list[tuple[int, str, str]]:
    """Club IDs, names and URL slugs from a league page (the 'items' table)."""
    soup = BeautifulSoup(html, "html.parser")
    table = soup.find("table", class_="items")
    if table is None:
        return []
    clubs = {}
    for a in table.find_all("a", href=True):
        match = re.search(r"/([^/]+)/startseite/verein/(\d+)", a["href"])
        if match and a.get("title"):
            clubs.setdefault(int(match.group(2)), (a["title"], match.group(1)))
    return [(club_id, name, slug) for club_id, (name, slug) in clubs.items()]


def parse_squad(html: str) -> tuple[str | None, list[dict]]:
    """Season label and one dict per player from a detailed squad page."""
    soup = BeautifulSoup(html, "html.parser")

    headline = soup.find("h2", class_="content-box-headline")
    season_match = re.search(r"Season\s+([\d/]+)", headline.get_text(" ") if headline else "")
    season_label = season_match.group(1) if season_match else None

    table = soup.find("table", class_="items")
    if table is None:
        return season_label, []

    headers = [clean(th.get_text(" ")) for th in table.find("thead").find_all("th")]
    col = {name: i for i, name in enumerate(headers) if name}

    def cell(cells, name):
        i = col.get(name)
        return cells[i] if i is not None and i < len(cells) else None

    players = []
    for row in table.find("tbody").find_all("tr", recursive=False):
        cells = row.find_all("td", recursive=False)
        if len(cells) < 3:
            continue

        name_cell = cells[1].find("td", class_="hauptlink")
        link = name_cell.find("a", href=True) if name_cell else None
        id_match = re.search(r"/spieler/(\d+)", link["href"]) if link else None
        if not id_match:
            continue
        name = clean("".join(s for s in link.find_all(string=True, recursive=False)))
        inline_rows = cells[1].find("table", class_="inline-table").find_all("tr")
        position = clean(inline_rows[-1].get_text(" ")) if len(inline_rows) > 1 else None

        nat_cell = cell(cells, "Nat.")
        nationalities = [img["title"] for img in nat_cell.find_all("img", title=True)] if nat_cell else []

        signed_cell = cell(cells, "Signed from")
        signed_link = signed_cell.find("a", title=True) if signed_cell else None
        signed_title = signed_link["title"] if signed_link else ""
        signed_club, _, fee_text = signed_title.partition(": Ablöse ")
        signed_club_id = re.search(r"/verein/(\d+)", signed_link["href"]) if signed_link else None

        current_cell = cell(cells, "Current club")
        current_link = current_cell.find("a", title=True) if current_cell else None

        value_cell = cell(cells, "Market value")
        contract_cell = cell(cells, "Contract")

        players.append({
            "tm_player_id": int(id_match.group(1)),
            "player_name": name,
            "name_normalized": normalize_name(name),
            "shirt_number": clean(cells[0].get_text(" ")),
            "position_group_tm": cells[0].get("title"),
            "position_detail": position,
            "birth_date": parse_date(cell(cells, "Date of birth/Age").get_text(" ")
                                     if cell(cells, "Date of birth/Age") else None),
            "nationality": nationalities[0] if nationalities else None,
            "second_nationality": nationalities[1] if len(nationalities) > 1 else None,
            "height_m": parse_height(cell(cells, "Height").get_text(" ") if cell(cells, "Height") else None),
            "foot": clean(cell(cells, "Foot").get_text(" ") if cell(cells, "Foot") else None),
            "joined_date": parse_date(cell(cells, "Joined").get_text(" ") if cell(cells, "Joined") else None),
            "signed_from_club": clean(signed_club) if signed_title else None,
            "signed_from_club_id": int(signed_club_id.group(1)) if signed_club_id else None,
            "signed_fee_text": clean(fee_text),
            "signed_fee_eur": parse_money(fee_text),
            "current_club": current_link["title"].replace("Without ClubWithout Club", "Without Club")
                            if current_link else None,
            "contract_end": parse_date(contract_cell.get_text(" ")) if contract_cell else None,
            "market_value_eur": parse_money(value_cell.get_text(" ") if value_cell else None),
        })
    return season_label, players


# ---------------------------------------------------------------- main flow

def collect(dry_run: bool) -> None:
    session = requests.Session()
    session.headers.update({"User-Agent": USER_AGENT})
    if not dry_run:
        check_robots(session)

    for t in load_targets():
        label = f"{t['league_name']} {t['season']} (saison_id {t['saison_id']})"
        html = read(league_page_path(t))
        if html is None:
            if dry_run:
                print(f"{label}: not started")
                continue
            url = f"{BASE}/{t['league_slug']}/startseite/wettbewerb/{t['league_code']}/saison_id/{t['saison_id']}"
            html = fetch(session, url, league_page_path(t))
        clubs = parse_clubs(html)
        if not clubs:
            raise StopCollection(f"No clubs found on the league page for {label}. Send this to Claude.")

        done = sum(1 for club_id, _, _ in clubs if squad_page_path(t, club_id).exists())
        print(f"{label}: {done}/{len(clubs)} squads on disk")
        if dry_run:
            continue
        for club_id, club_name, slug in clubs:
            path = squad_page_path(t, club_id)
            if path.exists():
                continue
            url = f"{BASE}/{slug}/kader/verein/{club_id}/saison_id/{t['saison_id']}/plus/1"
            fetch(session, url, path)
            print(f"  {club_name}: saved")


def build_parquet() -> None:
    rows, checks = [], []
    for t in load_targets():
        html = read(league_page_path(t))
        if html is None:
            continue
        for club_id, club_name, _ in parse_clubs(html):
            page = read(squad_page_path(t, club_id))
            if page is None:
                continue
            season_label, players = parse_squad(page)
            checks.append((t["league_name"], t["season"], season_label))
            for p in players:
                rows.append({**p, "tm_club_id": club_id, "club_name": club_name,
                             "league_code": t["league_code"], "season": t["season"],
                             "tm_saison_id": t["saison_id"], "tm_season_label": season_label})
    if not rows:
        print("No squad pages on disk yet.")
        return

    df = pd.DataFrame(rows)
    OUT_FILE.parent.mkdir(parents=True, exist_ok=True)
    df.to_parquet(OUT_FILE, index=False)

    print(f"\nPlayers written: {len(df)} to {OUT_FILE.relative_to(ROOT).as_posix()}")
    print("\nSeason check (the label must match the season):")
    for (league, season, label) in sorted(set(checks)):
        print(f"  {league} {season}: page says '{label}'")
    print("\nPlayers per league and season:")
    print(df.groupby(["league_code", "season"]).size().to_string())
    print(f"\nMissing market value: {df['market_value_eur'].isna().mean():.0%} | "
          f"missing birth date: {df['birth_date'].isna().mean():.0%}")


def main() -> int:
    parser = argparse.ArgumentParser(description="Download and parse Transfermarkt squad pages.")
    parser.add_argument("--dry-run", action="store_true", help="show progress without making requests")
    parser.add_argument("--parse-only", action="store_true", help="only rebuild the Parquet from saved pages")
    args = parser.parse_args()
    try:
        if not args.parse_only:
            collect(args.dry_run)
        if not args.dry_run:
            build_parquet()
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
