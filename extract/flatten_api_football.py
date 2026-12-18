"""Turn the downloaded API-Football pages into one flat Parquet file (bronze input).

Reads every JSON page in data/raw/api_football/players/ and writes
data/bronze/api_football_player_season.parquet with one row per player, team,
league and season. JSON handling and name normalization happen here, in
Python, so the SQL layers receive flat columns (see docs/sql_compatibility.md).

Usage, from the repository root:
    python -m extract.flatten_api_football
"""

import json
import sys
import unicodedata
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
RAW_DIR = ROOT / "data" / "raw" / "api_football" / "players_by_team"
OUT_FILE = ROOT / "data" / "bronze" / "api_football_player_season.parquet"

# (output column, path inside the "statistics" entry)
STAT_FIELDS = [
    ("position", ("games", "position")),
    ("appearances", ("games", "appearences")),   # the API spells it this way
    ("starts", ("games", "lineups")),
    ("minutes", ("games", "minutes")),
    ("rating", ("games", "rating")),
    ("is_captain", ("games", "captain")),
    ("sub_in", ("substitutes", "in")),
    ("sub_out", ("substitutes", "out")),
    ("bench", ("substitutes", "bench")),
    ("shots_total", ("shots", "total")),
    ("shots_on_target", ("shots", "on")),
    ("goals", ("goals", "total")),
    ("goals_conceded", ("goals", "conceded")),
    ("assists", ("goals", "assists")),
    ("saves", ("goals", "saves")),
    ("passes_total", ("passes", "total")),
    ("key_passes", ("passes", "key")),
    ("passes_accuracy", ("passes", "accuracy")),
    ("tackles", ("tackles", "total")),
    ("blocks", ("tackles", "blocks")),
    ("interceptions", ("tackles", "interceptions")),
    ("duels_total", ("duels", "total")),
    ("duels_won", ("duels", "won")),
    ("dribbles_attempted", ("dribbles", "attempts")),
    ("dribbles_successful", ("dribbles", "success")),
    ("dribbled_past", ("dribbles", "past")),
    ("fouls_drawn", ("fouls", "drawn")),
    ("fouls_committed", ("fouls", "committed")),
    ("yellow_cards", ("cards", "yellow")),
    ("second_yellow_cards", ("cards", "yellowred")),
    ("red_cards", ("cards", "red")),
    ("penalties_won", ("penalty", "won")),
    ("penalties_committed", ("penalty", "commited")),  # the API spells it this way
    ("penalties_scored", ("penalty", "scored")),
    ("penalties_missed", ("penalty", "missed")),
    ("penalties_saved", ("penalty", "saved")),
]


def normalize_name(name: str | None) -> str | None:
    """Lower case, no accents, single spaces: 'Vinícius  Júnior' -> 'vinicius junior'."""
    if not name:
        return None
    no_accents = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode("ascii")
    return " ".join(no_accents.lower().split())


def dig(data: dict, path: tuple[str, ...]):
    for key in path:
        if not isinstance(data, dict):
            return None
        data = data.get(key)
    return data


def rows_from_page(page_file: Path) -> list[dict]:
    data = json.loads(page_file.read_text(encoding="utf-8"))
    # League and season come from the folder names: .../league=140/season=2024/team=540/page=1.json
    parts = {p.split("=")[0]: p.split("=")[1] for p in page_file.parts if "=" in p}
    league_id = int(parts["league"])
    season = int(parts["season"])
    rows = []
    for item in data.get("response", []):
        player = item.get("player", {})
        for stats in item.get("statistics", []):
            # A player may also have entries for other competitions; keep this league only.
            if dig(stats, ("league", "id")) != league_id:
                continue
            row = {
                "player_id": player.get("id"),
                "player_name": player.get("name"),
                "first_name": player.get("firstname"),
                "last_name": player.get("lastname"),
                "name_normalized": normalize_name(
                    f"{player.get('firstname') or ''} {player.get('lastname') or ''}".strip()
                    or player.get("name")
                ),
                "birth_date": dig(player, ("birth", "date")),
                "nationality": player.get("nationality"),
                "height": player.get("height"),
                "weight": player.get("weight"),
                "team_id": dig(stats, ("team", "id")),
                "team_name": dig(stats, ("team", "name")),
                "league_id": league_id,
                "season": season,
                "source_file": page_file.relative_to(ROOT).as_posix(),
            }
            for column, path in STAT_FIELDS:
                row[column] = dig(stats, path)
            rows.append(row)
    return rows


def main() -> int:
    pages = sorted(RAW_DIR.glob("league=*/season=*/team=*/page=*.json"))
    if not pages:
        print("No pages found. Run: python -m extract.api_football")
        return 1

    df = pd.DataFrame([row for page in pages for row in rows_from_page(page)])

    numeric = [c for c, _ in STAT_FIELDS if c not in ("position", "is_captain")]
    df[numeric] = df[numeric].apply(pd.to_numeric, errors="coerce")
    df["birth_date"] = pd.to_datetime(df["birth_date"], errors="coerce").dt.date

    before = len(df)
    df = df.drop_duplicates(subset=["player_id", "team_id", "league_id", "season"])

    OUT_FILE.parent.mkdir(parents=True, exist_ok=True)
    df.to_parquet(OUT_FILE, index=False)

    print(f"Pages read: {len(pages)}")
    print(f"Rows written: {len(df)} ({before - len(df)} duplicates removed)")
    print("\nRows per league and season:")
    print(df.groupby(["league_id", "season"]).size().to_string())
    print(f"\nSaved to {OUT_FILE.relative_to(ROOT).as_posix()}")
    coverage_check(df)
    return 0


def coverage_check(df: pd.DataFrame, rounds: int = 38) -> None:
    """Compare the league minutes collected per team with a full season (11 x 90 x 38).

    The free plan returns at most 60 players per squad. If a team's total is well
    below a full season, relevant players are missing, not just youth players.
    Seasons still in progress naturally show lower numbers.
    """
    expected = 11 * 90 * rounds
    team = (df.groupby(["league_id", "season", "team_id", "team_name"])["minutes"].sum()
              .reset_index(name="minutes_collected"))
    team["coverage"] = team["minutes_collected"] / expected
    print(f"\nCoverage check (a full season is about {expected:,} player-minutes per team):")
    summary = team.groupby(["league_id", "season"])["coverage"].agg(["min", "median"]).round(2)
    print(summary.to_string())
    low = team[team["coverage"] < 0.95].sort_values("coverage")
    if low.empty:
        print("All teams at 95% or more: no relevant players missing.")
    else:
        print(f"\n{len(low)} team(s) below 95% (fine only for a season in progress):")
        print(low.round(2).to_string(index=False))


if __name__ == "__main__":
    sys.exit(main())
