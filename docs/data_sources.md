# Data sources (activity 1.4)

Where each piece of data comes from, how it is collected, and the rules the collectors follow.

## Collection rules

These apply to every extractor in `extract/`.

1. **Personal, non-commercial use.** Data is collected only to build this portfolio project.
2. **No redistribution.** Raw data stays in `data/` (git-ignored). Only code and derived metrics (per-90 figures, percentiles, indices) are published.
3. **Within each source's limits.** Official APIs are used within their plan's quota; web pages are fetched at most once every 3 seconds, one at a time.
4. **Never fetch the same thing twice.** Every response is saved to `data/raw/` first; extractors read from disk when the file already exists.
5. **No bypassing protections.** If a source blocks the collector (HTTP 403 or 429, captcha), the collector stops and the source is reassessed. No proxies, no impersonation, no captcha solving.
6. **Secrets stay local.** API keys live in `.env` (git-ignored) and are never printed or committed.
7. **Attribution.** The README and the final report credit each source.

### Decision log

| Date | Decision |
| --- | --- |
| 2026-12-16 | Sofascore dropped: its API answered HTTP 403 to the first request. Not worked around (rule 5). |
| 2026-12-17 | API-Football adopted for player statistics. Free plan covers seasons 2022 to 2024 only, so development uses those and the current seasons are collected later with one month of the Pro plan. |
| 2026-12-17 | Free plan caps the page parameter at 3, so collection switched from league-wide lists to team-by-team squads. |
| 2026-12-18 | API-Football repeats data for players with two clubs in a season: sometimes the whole season under a club joined later, often season totals (passes, key passes) under both clubs of a genuine move. Cleaned in `gold.player_stint`: Transfermarkt squads decide which clubs are real, and repeated totals are split by minutes share. |
| 2026-12-18 | API-Football `passes.accuracy` dropped from the percentiles: filled for about 7% of players, with values (median 46) that are neither a pass completion rate nor a count of accurate passes. Kept in the per-90 table only. |

## 1. API-Football: player season statistics

Official REST API (<https://www.api-football.com>), authenticated with a key in the `x-apisports-key` header.

Base URL: `https://v3.football.api-sports.io`

| What | Endpoint | Notes |
| --- | --- | --- |
| Account and quota | `/status` | Plan and requests used today |
| League and seasons | `/leagues?id={league_id}` | Seasons and what each one covers |
| Teams of a league-season | `/teams?league={league_id}&season={year}` | Team IDs |
| Player season statistics | `/players?league={league_id}&season={year}&page={n}` | 20 players per page; minutes, position, rating, goals, assists, shots, passes, key passes, tackles, duels, dribbles, fouls, cards |

| Competition | league_id | Development seasons (free) | Current seasons (Pro, later) |
| --- | --- | --- | --- |
| Brasileirão Série A | 71 | 2022, 2023, 2024 | 2025, 2026 |
| LaLiga | 140 | 2022, 2023, 2024 | 2025, 2026 |

Seasons are named by the year they start: LaLiga 2024 is 2024-25.

| Plan | Requests per day | Per minute | Seasons |
| --- | --- | --- | --- |
| Free | 100 | 10 | 2022 to 2024 |
| Pro (one month, ~USD 19) | 7,500 | 300 | All |

**Collection by team.** The free plan only returns the first 3 pages (60 players) of any list, so a whole league cannot be read in one go. The extractor first lists the teams of each league-season (`/teams`) and then reads each squad (`/players?team={team_id}&season={year}`), which fits in 1 to 3 pages. Squads with more than 60 players in a season are flagged in the output; the missing players are mostly youth players with few minutes.

**Volume estimate:** per league-season, 1 request for the teams plus 20 teams × 2 to 3 pages ≈ 55 requests. The 6 development league-seasons ≈ 330 requests, about 4 days on the free plan. The 4 current league-seasons are collected in minutes on the Pro plan.

**Limits to keep in mind:** statistics are season totals, not per match; there is no expected goals (xG); positions are broad (Goalkeeper, Defender, Midfielder, Attacker) and are refined with Transfermarkt.

## 2. Transfermarkt: market value, contracts, positions and transfers

Regular HTML pages, parsed with Python. Transfermarkt states that its data is protected under German law and that it does not license it, so rules 2 and 3 above are strict here: low volume, no republication of the raw data, attribution in the report. Not yet tested; if it blocks the collector, rule 5 applies.

| What | Page | Notes |
| --- | --- | --- |
| Clubs of a league in a season | `/{league-slug}/startseite/wettbewerb/{league_code}/saison_id/{year}` | Club IDs for the squad pages |
| Squad with details | `/{club-slug}/kader/verein/{club_id}/saison_id/{year}/plus/1` | Detailed position, date of birth, market value, contract end |
| Transfers of a league | `/{league-slug}/transfers/wettbewerb/{league_code}/saison_id/{year}` | Fees and dates, used for the Brazil → Spain sample |

| Competition | league_code | Note |
| --- | --- | --- |
| Brasileirão Série A | BRA1 | `saison_id` convention to be checked in the extractor |
| LaLiga | ES1 | `saison_id` is the year the season starts |

**Volume estimate:** 5 seasons × 40 clubs (squad pages) + league and transfer pages ≈ 250 requests, about 15 minutes at one request every 3 seconds.

## 3. LaLiga: squad cost limit

Collected by hand from the official page and saved as `data/manual/squad_cost_limits.csv` (club, season, limit in euros, date checked, URL).

- Source: <https://www.laliga.com/transparencia/gestion-economica/limite-coste-plantilla>
- Espanyol 2026-27: EUR 61.8 million (after the summer window).

## 4. Capology: salary estimates

Collected by hand for Espanyol's squad only and saved as `data/manual/espanyol_salaries.csv` (player, season, gross annual salary estimate, date checked, URL).

- Source: <https://capology.com/club/espanyol/nominas/>
- These are estimates; the model treats them as ranges, not exact values.

## Field map

| Field | Source |
| --- | --- |
| Player ID, name, team, minutes, season statistics | API-Football |
| Broad position | API-Football |
| Detailed position | Transfermarkt |
| Date of birth | API-Football and Transfermarkt (used to link the two) |
| Market value, contract end | Transfermarkt |
| Transfer fee and date | Transfermarkt |
| Squad cost limit | LaLiga (manual) |
| Salary | Capology (manual, Espanyol only) |
