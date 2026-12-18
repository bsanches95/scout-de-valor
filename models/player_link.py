"""Activity 3.2: link API-Football players to Transfermarkt players.

The two sources use different player IDs. A pair is accepted in this order:
  1. name_dob   same league, season and birth date, and similar names
  2. club_dob   same league, season, birth date and club (catches nicknames such
                as "Gabigol"); clubs are linked first from the step-1 pairs
  3. club_name  same league, season and club, very similar names, and birth
                dates either missing on one side or at most a year apart
                (typos in one source; checked with scripts/check_links.py)

Outputs (written back to the warehouse):
  silver.team_link     API team + season -> Transfermarkt club
  silver.player_link   one row per API player -> Transfermarkt player, with method and score
and a match-rate report; unmatched regular players go to data/checks/unmatched_players.csv.

This runs in Python because fuzzy name matching has no function common to
DuckDB and Snowflake (docs/sql_compatibility.md). Only `read` and `write` touch
the database.
"""

from pathlib import Path

import pandas as pd

from extract.flatten_api_football import normalize_name

ROOT = Path(__file__).resolve().parent.parent
CHECKS_DIR = ROOT / "data" / "checks"
MIN_NAME_SCORE = 0.5        # step 1
MIN_NAME_SCORE_NO_DOB = 0.8 # step 3
REGULAR_MINUTES = 900       # players the match rate is measured on
MAX_BIRTH_GAP_DAYS = 366    # step 3: birth dates further apart are different people


# ---------------------------------------------------------------- name similarity

def _tokens(name: str | None) -> list[str]:
    return [t for t in (name or "").replace("-", " ").replace(".", " ").split() if t]


def _token_match(a: str, b: str) -> bool:
    """Same token, or one is a prefix of the other ('javi' ~ 'javier'), or an initial ('j' ~ 'javier')."""
    if a == b:
        return True
    short, long_ = sorted((a, b), key=len)
    return long_.startswith(short) and (len(short) >= 3 or len(short) == 1)


def name_score(tm_name: str | None, api_names: list[str | None]) -> float:
    """Share of the Transfermarkt name's tokens found in any of the API names (0 to 1)."""
    tm_tokens = _tokens(tm_name)
    if not tm_tokens:
        return 0.0
    best = 0.0
    for api_name in api_names:
        api_tokens = _tokens(api_name)
        if not api_tokens:
            continue
        hits = sum(1 for t in tm_tokens if any(_token_match(t, a) for a in api_tokens))
        # Initials alone must not carry a match: require one full token to agree.
        full_hit = any(len(t) >= 3 and any(_token_match(t, a) for a in api_tokens) for t in tm_tokens)
        if full_hit:
            best = max(best, hits / len(tm_tokens))
    return round(best, 3)


# ---------------------------------------------------------------- data access

def read(con) -> tuple[pd.DataFrame, pd.DataFrame]:
    api = con.execute("""
        SELECT s.player_id, s.team_id, s.league_code, s.season, s.minutes,
               p.player_name, p.name_normalized, p.first_name, p.last_name, p.birth_date
        FROM silver.player_season_stats AS s
        JOIN silver.api_player AS p ON p.player_id = s.player_id
    """).df()
    tm = con.execute("""
        SELECT q.tm_player_id, q.tm_club_id, q.league_code, q.season,
               t.player_name AS tm_name, t.name_normalized AS tm_name_normalized, t.birth_date
        FROM silver.tm_squad_player AS q
        JOIN silver.tm_player AS t ON t.tm_player_id = q.tm_player_id
    """).df()
    return api, tm


def write(con, table: str, df: pd.DataFrame) -> None:
    con.register("_df", df)
    con.execute(f"CREATE OR REPLACE TABLE silver.{table} AS SELECT * FROM _df")
    con.unregister("_df")


# ---------------------------------------------------------------- matching steps

def _api_names(row) -> list[str]:
    """The API's names for a player: full normalized name, short display name, last name."""
    return [row.name_normalized, normalize_name(row.player_name), normalize_name(row.last_name)]


def _best_pairs(candidates: pd.DataFrame, min_score: float) -> pd.DataFrame:
    """Keep, per API player-season, the best-scoring candidate above the threshold (ties dropped)."""
    good = candidates[candidates["name_score"] >= min_score]
    if good.empty:
        return good
    good = good.sort_values("name_score", ascending=False)
    top = good.groupby(["player_id", "season"])["name_score"].transform("max")
    good = good[good["name_score"] == top]
    counts = good.groupby(["player_id", "season"])["tm_player_id"].transform("nunique")
    return good[counts == 1].drop_duplicates(["player_id", "season"])


def _not_done(df: pd.DataFrame, done: set) -> pd.Series:
    """Boolean mask of player-seasons not matched yet (a Series, so an empty frame stays a frame)."""
    keys = pd.Series(list(zip(df["player_id"], df["season"])), index=df.index, dtype=object)
    return ~keys.isin(done)


def link(api: pd.DataFrame, tm: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    keys = ["league_code", "season", "birth_date"]

    # Step 1: same league, season and birth date, similar names.
    cand = api.dropna(subset=["birth_date"]).merge(tm.dropna(subset=["birth_date"]), on=keys)
    cand["name_score"] = [name_score(r.tm_name_normalized, _api_names(r)) for r in cand.itertuples()
                          ] if not cand.empty else []
    step1 = _best_pairs(cand, MIN_NAME_SCORE).assign(method="name_dob")

    # Clubs: each API team-season goes to the Transfermarkt club most of its step-1 players belong to.
    votes = step1.groupby(["team_id", "season", "league_code", "tm_club_id"]).size().reset_index(name="votes")
    team_link = (votes.sort_values("votes", ascending=False)
                 .drop_duplicates(["team_id", "season"])
                 .reset_index(drop=True))

    done = set(zip(step1["player_id"], step1["season"]))
    rest = api[_not_done(api, done)]
    rest = rest.merge(team_link[["team_id", "season", "tm_club_id"]], on=["team_id", "season"])

    # Step 2: same birth date and same club, any name (nicknames).
    c2 = rest.dropna(subset=["birth_date"]).merge(tm, on=keys + ["tm_club_id"])
    c2["name_score"] = [name_score(r.tm_name_normalized, _api_names(r)) for r in c2.itertuples()] if not c2.empty else []
    step2 = _best_pairs(c2, 0.0).assign(method="club_dob")

    # Step 3: birth date missing on one side, same club, very similar names.
    done |= set(zip(step2["player_id"], step2["season"]))
    rest3 = rest[_not_done(rest, done)]
    c3 = rest3.merge(tm, on=["league_code", "season", "tm_club_id"], suffixes=("", "_tm"))
    # Birth dates that differ by days or months are typos in one source; by more than
    # a year they are two different people with the same common name.
    gap = (pd.to_datetime(c3["birth_date"]) - pd.to_datetime(c3["birth_date_tm"])).abs()
    c3 = c3[gap.isna() | (gap <= pd.Timedelta(days=MAX_BIRTH_GAP_DAYS))]
    c3["name_score"] = [name_score(r.tm_name_normalized, _api_names(r)) for r in c3.itertuples()] if not c3.empty else []
    step3 = _best_pairs(c3, MIN_NAME_SCORE_NO_DOB).assign(method="club_name")

    seasons = pd.concat([step1, step2, step3], ignore_index=True)

    # One Transfermarkt player per API player: the one matched in most seasons.
    player_link = (seasons.groupby(["player_id", "tm_player_id", "method"])
                   .agg(seasons_matched=("season", "nunique"), name_score=("name_score", "max"))
                   .reset_index()
                   .sort_values(["seasons_matched", "name_score"], ascending=False)
                   .drop_duplicates("player_id")
                   .reset_index(drop=True))
    return player_link, team_link, seasons


# ---------------------------------------------------------------- report

def report(api: pd.DataFrame, player_link: pd.DataFrame) -> None:
    regular = api[api["minutes"] >= REGULAR_MINUTES].copy()
    regular["matched"] = regular["player_id"].isin(player_link["player_id"])
    print(f"\n  Match rate for players with {REGULAR_MINUTES}+ minutes (target: 95%):")
    rate = regular.groupby(["league_code", "season"])["matched"].agg(["mean", "size"])
    for (league, season), r in rate.iterrows():
        print(f"    {league} {season}: {r['mean']:.1%} of {int(r['size'])} players")
    print("  Pairs by method: " + ", ".join(f"{m} {n}" for m, n in player_link["method"].value_counts().items()))

    unmatched = (regular[~regular["matched"]]
                 [["league_code", "season", "player_id", "player_name", "first_name", "last_name",
                   "birth_date", "team_id", "minutes"]]
                 .sort_values("minutes", ascending=False))
    CHECKS_DIR.mkdir(parents=True, exist_ok=True)
    out = CHECKS_DIR / "unmatched_players.csv"
    unmatched.to_csv(out, index=False, encoding="utf-8-sig")
    print(f"  Unmatched regular players: {len(unmatched)} (list in {out.as_posix()})")


def run(con) -> None:
    api, tm = read(con)
    player_link, team_link, _ = link(api, tm)
    write(con, "player_link", player_link)
    write(con, "team_link", team_link)
    report(api, player_link)
