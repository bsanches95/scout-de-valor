-- One row per player, team and season (a "stint"): API-Football stats cleaned of duplicated rows.
-- Every input row is kept, with is_valid and stint_rule explaining the decision; later models use valid rows only.
--
-- Why: when a player has two clubs in one season, API-Football sometimes repeats his whole season under a club
-- he only joined later (same minutes and numbers twice). For genuine mid-season moves it often splits minutes
-- correctly but repeats season totals (passes, key passes...) under both clubs.
--
-- Rule 0, for a player with one club in the data: if Transfermarkt lists him at another club of the same league
--   that season, and not at this one, the season was filed under a club he joined later. This matters while a
--   league is only partly collected, when the club he really played for is not in the data yet.
--
-- Rules for a player with more than one club in the same league and season:
--   1. A stint is valid if Transfermarkt lists the player in that club's squad for that season.
--   2. If Transfermarkt confirms none of them, keep the stint with the most minutes.
--   3. If the valid stints have the same minutes (99%+), they are one season repeated: keep the one with most minutes.
--   4. Between the valid stints of a genuine move, a count that is identical in every stint is a repeated season
--      total: it is split by each stint's share of minutes, so the stints add back up to the season total.
CREATE OR REPLACE TABLE gold.player_stint AS
WITH tm_league_season AS (
    -- How many clubs of the league list each player in each season (rule 0).
    SELECT tm_player_id, league_code, season, COUNT(*) AS tm_clubs
    FROM silver.tm_squad_player
    GROUP BY tm_player_id, league_code, season
),

stint_key AS (
    SELECT
        s.player_id,
        s.team_id,
        s.league_code,
        s.season,
        s.minutes,
        l.tm_player_id,
        tl.tm_club_id,
        CASE WHEN q.tm_player_id IS NOT NULL THEN 1 ELSE 0 END                AS tm_confirmed,
        -- Rule 0 evidence: the club is linked, the player is not in its squad, but another club of the league lists him.
        CASE WHEN tl.tm_club_id IS NOT NULL AND q.tm_player_id IS NULL AND COALESCE(ls.tm_clubs, 0) > 0
             THEN 1 ELSE 0 END                                                AS tm_listed_elsewhere,
        COUNT(*) OVER (PARTITION BY s.player_id, s.league_code, s.season)                                                AS teams_in_season,
        ROW_NUMBER() OVER (PARTITION BY s.player_id, s.league_code, s.season ORDER BY s.minutes DESC, s.team_id)         AS minutes_rank
    FROM silver.player_season_stats AS s
    LEFT JOIN silver.player_link AS l
        ON l.player_id = s.player_id
    LEFT JOIN silver.team_link AS tl
        ON tl.team_id = s.team_id
       AND tl.season = s.season
    LEFT JOIN silver.tm_squad_player AS q
        ON q.tm_player_id = l.tm_player_id
       AND q.tm_club_id = tl.tm_club_id
       AND q.season = s.season
    LEFT JOIN tm_league_season AS ls
        ON ls.tm_player_id = l.tm_player_id
       AND ls.league_code = s.league_code
       AND ls.season = s.season
),

first_rule AS (
    -- Rules 1 and 2.
    SELECT
        k.player_id,
        k.team_id,
        k.league_code,
        k.season,
        k.minutes,
        k.tm_player_id,
        k.tm_club_id,
        k.tm_confirmed,
        k.teams_in_season,
        k.minutes_rank,
        CASE
            WHEN k.teams_in_season = 1 AND k.tm_listed_elsewhere = 1 THEN 'listed_at_other_club'
            WHEN k.teams_in_season = 1 THEN 'single_team'
            WHEN SUM(k.tm_confirmed) OVER (PARTITION BY k.player_id, k.league_code, k.season) = 0
                THEN CASE WHEN k.minutes_rank = 1 THEN 'no_tm_evidence_most_minutes'
                          ELSE 'no_tm_evidence_dropped' END
            WHEN k.tm_confirmed = 1 THEN 'tm_confirmed'
            ELSE 'not_in_tm_squad'
        END AS rule_1_2
    FROM stint_key AS k
),

repeat_check AS (
    -- Inputs for rule 3: minutes of the stints that passed rules 1 and 2.
    SELECT
        f.player_id,
        f.team_id,
        f.league_code,
        f.season,
        f.minutes,
        f.tm_player_id,
        f.tm_club_id,
        f.tm_confirmed,
        f.teams_in_season,
        f.rule_1_2,
        CASE WHEN f.rule_1_2 IN ('single_team', 'no_tm_evidence_most_minutes', 'tm_confirmed') THEN 1 ELSE 0 END
            AS passed_1_2,
        ROW_NUMBER() OVER (PARTITION BY f.player_id, f.league_code, f.season
                           ORDER BY CASE WHEN f.rule_1_2 IN ('single_team', 'no_tm_evidence_most_minutes',
                                                              'tm_confirmed') THEN 0 ELSE 1 END,
                                    f.minutes DESC, f.team_id)                                 AS passed_rank,
        CAST(MIN(CASE WHEN f.rule_1_2 IN ('single_team', 'no_tm_evidence_most_minutes', 'tm_confirmed')
                      THEN f.minutes END) OVER (PARTITION BY f.player_id, f.league_code, f.season) AS DOUBLE)
            / NULLIF(MAX(CASE WHEN f.rule_1_2 IN ('single_team', 'no_tm_evidence_most_minutes', 'tm_confirmed')
                      THEN f.minutes END) OVER (PARTITION BY f.player_id, f.league_code, f.season), 0)
            AS passed_minutes_ratio,
        SUM(CASE WHEN f.rule_1_2 IN ('single_team', 'no_tm_evidence_most_minutes', 'tm_confirmed') THEN 1 ELSE 0 END)
            OVER (PARTITION BY f.player_id, f.league_code, f.season)                           AS passed_stints
    FROM first_rule AS f
),

decided AS (
    -- Rule 3.
    SELECT
        r.player_id,
        r.team_id,
        r.league_code,
        r.season,
        r.minutes,
        r.tm_player_id,
        r.tm_club_id,
        r.tm_confirmed,
        r.teams_in_season,
        CASE
            WHEN r.passed_1_2 = 0 THEN r.rule_1_2
            WHEN r.passed_stints > 1 AND r.passed_minutes_ratio >= 0.99 AND r.passed_rank > 1
                THEN 'repeated_season_dropped'
            WHEN r.passed_stints > 1 AND r.passed_minutes_ratio >= 0.99 THEN 'repeated_season_kept'
            ELSE r.rule_1_2
        END AS stint_rule
    FROM repeat_check AS r
),

validity AS (
    -- Inputs for rule 4: how many valid stints remain and each one's share of the season's minutes.
    SELECT
        d.player_id,
        d.team_id,
        d.league_code,
        d.season,
        d.tm_player_id,
        d.tm_club_id,
        d.tm_confirmed,
        d.teams_in_season,
        d.stint_rule,
        d.stint_rule IN ('single_team', 'no_tm_evidence_most_minutes', 'tm_confirmed', 'repeated_season_kept')
            AS is_valid,
        SUM(CASE WHEN d.stint_rule IN ('single_team', 'no_tm_evidence_most_minutes', 'tm_confirmed',
                                       'repeated_season_kept') THEN 1 ELSE 0 END)
            OVER (PARTITION BY d.player_id, d.league_code, d.season)                           AS valid_stints,
        CAST(d.minutes AS DOUBLE)
            / NULLIF(SUM(CASE WHEN d.stint_rule IN ('single_team', 'no_tm_evidence_most_minutes', 'tm_confirmed',
                                                    'repeated_season_kept') THEN d.minutes END)
                     OVER (PARTITION BY d.player_id, d.league_code, d.season), 0)              AS minutes_share
    FROM decided AS d
)

SELECT
    s.player_id,
    s.team_id,
    s.league_code,
    s.season,
    d.tm_player_id,
    d.tm_club_id,
    d.teams_in_season,
    d.tm_confirmed,
    d.stint_rule,
    d.is_valid,
    d.valid_stints,
    s.position_broad,
    s.appearances,
    s.starts,
    s.minutes,
    s.rating,
    s.sub_in,
    s.sub_out,
    s.passes_accuracy,
    -- Rule 4: for a genuine move, a count equal in every valid stint is split by minutes share.
    CASE WHEN d.is_valid AND d.valid_stints > 1
              AND MIN(CASE WHEN d.is_valid THEN s.shots_total END) OVER (PARTITION BY s.player_id, s.league_code, s.season)
                = MAX(CASE WHEN d.is_valid THEN s.shots_total END) OVER (PARTITION BY s.player_id, s.league_code, s.season)
         THEN s.shots_total * d.minutes_share
         ELSE CAST(s.shots_total AS DOUBLE) END    AS shots_total,
    CASE WHEN d.is_valid AND d.valid_stints > 1
              AND MIN(CASE WHEN d.is_valid THEN s.shots_on_target END) OVER (PARTITION BY s.player_id, s.league_code, s.season)
                = MAX(CASE WHEN d.is_valid THEN s.shots_on_target END) OVER (PARTITION BY s.player_id, s.league_code, s.season)
         THEN s.shots_on_target * d.minutes_share
         ELSE CAST(s.shots_on_target AS DOUBLE) END    AS shots_on_target,
    CASE WHEN d.is_valid AND d.valid_stints > 1
              AND MIN(CASE WHEN d.is_valid THEN s.goals END) OVER (PARTITION BY s.player_id, s.league_code, s.season)
                = MAX(CASE WHEN d.is_valid THEN s.goals END) OVER (PARTITION BY s.player_id, s.league_code, s.season)
         THEN s.goals * d.minutes_share
         ELSE CAST(s.goals AS DOUBLE) END    AS goals,
    CASE WHEN d.is_valid AND d.valid_stints > 1
              AND MIN(CASE WHEN d.is_valid THEN s.assists END) OVER (PARTITION BY s.player_id, s.league_code, s.season)
                = MAX(CASE WHEN d.is_valid THEN s.assists END) OVER (PARTITION BY s.player_id, s.league_code, s.season)
         THEN s.assists * d.minutes_share
         ELSE CAST(s.assists AS DOUBLE) END    AS assists,
    CASE WHEN d.is_valid AND d.valid_stints > 1
              AND MIN(CASE WHEN d.is_valid THEN s.goals_conceded END) OVER (PARTITION BY s.player_id, s.league_code, s.season)
                = MAX(CASE WHEN d.is_valid THEN s.goals_conceded END) OVER (PARTITION BY s.player_id, s.league_code, s.season)
         THEN s.goals_conceded * d.minutes_share
         ELSE CAST(s.goals_conceded AS DOUBLE) END    AS goals_conceded,
    CASE WHEN d.is_valid AND d.valid_stints > 1
              AND MIN(CASE WHEN d.is_valid THEN s.saves END) OVER (PARTITION BY s.player_id, s.league_code, s.season)
                = MAX(CASE WHEN d.is_valid THEN s.saves END) OVER (PARTITION BY s.player_id, s.league_code, s.season)
         THEN s.saves * d.minutes_share
         ELSE CAST(s.saves AS DOUBLE) END    AS saves,
    CASE WHEN d.is_valid AND d.valid_stints > 1
              AND MIN(CASE WHEN d.is_valid THEN s.passes_total END) OVER (PARTITION BY s.player_id, s.league_code, s.season)
                = MAX(CASE WHEN d.is_valid THEN s.passes_total END) OVER (PARTITION BY s.player_id, s.league_code, s.season)
         THEN s.passes_total * d.minutes_share
         ELSE CAST(s.passes_total AS DOUBLE) END    AS passes_total,
    CASE WHEN d.is_valid AND d.valid_stints > 1
              AND MIN(CASE WHEN d.is_valid THEN s.key_passes END) OVER (PARTITION BY s.player_id, s.league_code, s.season)
                = MAX(CASE WHEN d.is_valid THEN s.key_passes END) OVER (PARTITION BY s.player_id, s.league_code, s.season)
         THEN s.key_passes * d.minutes_share
         ELSE CAST(s.key_passes AS DOUBLE) END    AS key_passes,
    CASE WHEN d.is_valid AND d.valid_stints > 1
              AND MIN(CASE WHEN d.is_valid THEN s.tackles END) OVER (PARTITION BY s.player_id, s.league_code, s.season)
                = MAX(CASE WHEN d.is_valid THEN s.tackles END) OVER (PARTITION BY s.player_id, s.league_code, s.season)
         THEN s.tackles * d.minutes_share
         ELSE CAST(s.tackles AS DOUBLE) END    AS tackles,
    CASE WHEN d.is_valid AND d.valid_stints > 1
              AND MIN(CASE WHEN d.is_valid THEN s.blocks END) OVER (PARTITION BY s.player_id, s.league_code, s.season)
                = MAX(CASE WHEN d.is_valid THEN s.blocks END) OVER (PARTITION BY s.player_id, s.league_code, s.season)
         THEN s.blocks * d.minutes_share
         ELSE CAST(s.blocks AS DOUBLE) END    AS blocks,
    CASE WHEN d.is_valid AND d.valid_stints > 1
              AND MIN(CASE WHEN d.is_valid THEN s.interceptions END) OVER (PARTITION BY s.player_id, s.league_code, s.season)
                = MAX(CASE WHEN d.is_valid THEN s.interceptions END) OVER (PARTITION BY s.player_id, s.league_code, s.season)
         THEN s.interceptions * d.minutes_share
         ELSE CAST(s.interceptions AS DOUBLE) END    AS interceptions,
    CASE WHEN d.is_valid AND d.valid_stints > 1
              AND MIN(CASE WHEN d.is_valid THEN s.duels_total END) OVER (PARTITION BY s.player_id, s.league_code, s.season)
                = MAX(CASE WHEN d.is_valid THEN s.duels_total END) OVER (PARTITION BY s.player_id, s.league_code, s.season)
         THEN s.duels_total * d.minutes_share
         ELSE CAST(s.duels_total AS DOUBLE) END    AS duels_total,
    CASE WHEN d.is_valid AND d.valid_stints > 1
              AND MIN(CASE WHEN d.is_valid THEN s.duels_won END) OVER (PARTITION BY s.player_id, s.league_code, s.season)
                = MAX(CASE WHEN d.is_valid THEN s.duels_won END) OVER (PARTITION BY s.player_id, s.league_code, s.season)
         THEN s.duels_won * d.minutes_share
         ELSE CAST(s.duels_won AS DOUBLE) END    AS duels_won,
    CASE WHEN d.is_valid AND d.valid_stints > 1
              AND MIN(CASE WHEN d.is_valid THEN s.dribbles_attempted END) OVER (PARTITION BY s.player_id, s.league_code, s.season)
                = MAX(CASE WHEN d.is_valid THEN s.dribbles_attempted END) OVER (PARTITION BY s.player_id, s.league_code, s.season)
         THEN s.dribbles_attempted * d.minutes_share
         ELSE CAST(s.dribbles_attempted AS DOUBLE) END    AS dribbles_attempted,
    CASE WHEN d.is_valid AND d.valid_stints > 1
              AND MIN(CASE WHEN d.is_valid THEN s.dribbles_successful END) OVER (PARTITION BY s.player_id, s.league_code, s.season)
                = MAX(CASE WHEN d.is_valid THEN s.dribbles_successful END) OVER (PARTITION BY s.player_id, s.league_code, s.season)
         THEN s.dribbles_successful * d.minutes_share
         ELSE CAST(s.dribbles_successful AS DOUBLE) END    AS dribbles_successful,
    CASE WHEN d.is_valid AND d.valid_stints > 1
              AND MIN(CASE WHEN d.is_valid THEN s.dribbled_past END) OVER (PARTITION BY s.player_id, s.league_code, s.season)
                = MAX(CASE WHEN d.is_valid THEN s.dribbled_past END) OVER (PARTITION BY s.player_id, s.league_code, s.season)
         THEN s.dribbled_past * d.minutes_share
         ELSE CAST(s.dribbled_past AS DOUBLE) END    AS dribbled_past,
    CASE WHEN d.is_valid AND d.valid_stints > 1
              AND MIN(CASE WHEN d.is_valid THEN s.fouls_drawn END) OVER (PARTITION BY s.player_id, s.league_code, s.season)
                = MAX(CASE WHEN d.is_valid THEN s.fouls_drawn END) OVER (PARTITION BY s.player_id, s.league_code, s.season)
         THEN s.fouls_drawn * d.minutes_share
         ELSE CAST(s.fouls_drawn AS DOUBLE) END    AS fouls_drawn,
    CASE WHEN d.is_valid AND d.valid_stints > 1
              AND MIN(CASE WHEN d.is_valid THEN s.fouls_committed END) OVER (PARTITION BY s.player_id, s.league_code, s.season)
                = MAX(CASE WHEN d.is_valid THEN s.fouls_committed END) OVER (PARTITION BY s.player_id, s.league_code, s.season)
         THEN s.fouls_committed * d.minutes_share
         ELSE CAST(s.fouls_committed AS DOUBLE) END    AS fouls_committed,
    CASE WHEN d.is_valid AND d.valid_stints > 1
              AND MIN(CASE WHEN d.is_valid THEN s.yellow_cards END) OVER (PARTITION BY s.player_id, s.league_code, s.season)
                = MAX(CASE WHEN d.is_valid THEN s.yellow_cards END) OVER (PARTITION BY s.player_id, s.league_code, s.season)
         THEN s.yellow_cards * d.minutes_share
         ELSE CAST(s.yellow_cards AS DOUBLE) END    AS yellow_cards,
    CASE WHEN d.is_valid AND d.valid_stints > 1
              AND MIN(CASE WHEN d.is_valid THEN s.red_cards END) OVER (PARTITION BY s.player_id, s.league_code, s.season)
                = MAX(CASE WHEN d.is_valid THEN s.red_cards END) OVER (PARTITION BY s.player_id, s.league_code, s.season)
         THEN s.red_cards * d.minutes_share
         ELSE CAST(s.red_cards AS DOUBLE) END    AS red_cards,
    CASE WHEN d.is_valid AND d.valid_stints > 1
              AND MIN(CASE WHEN d.is_valid THEN s.penalties_won END) OVER (PARTITION BY s.player_id, s.league_code, s.season)
                = MAX(CASE WHEN d.is_valid THEN s.penalties_won END) OVER (PARTITION BY s.player_id, s.league_code, s.season)
         THEN s.penalties_won * d.minutes_share
         ELSE CAST(s.penalties_won AS DOUBLE) END    AS penalties_won,
    CASE WHEN d.is_valid AND d.valid_stints > 1
              AND MIN(CASE WHEN d.is_valid THEN s.penalties_scored END) OVER (PARTITION BY s.player_id, s.league_code, s.season)
                = MAX(CASE WHEN d.is_valid THEN s.penalties_scored END) OVER (PARTITION BY s.player_id, s.league_code, s.season)
         THEN s.penalties_scored * d.minutes_share
         ELSE CAST(s.penalties_scored AS DOUBLE) END    AS penalties_scored,
    CASE WHEN d.is_valid AND d.valid_stints > 1
              AND MIN(CASE WHEN d.is_valid THEN s.penalties_missed END) OVER (PARTITION BY s.player_id, s.league_code, s.season)
                = MAX(CASE WHEN d.is_valid THEN s.penalties_missed END) OVER (PARTITION BY s.player_id, s.league_code, s.season)
         THEN s.penalties_missed * d.minutes_share
         ELSE CAST(s.penalties_missed AS DOUBLE) END    AS penalties_missed
FROM silver.player_season_stats AS s
JOIN validity AS d
    ON d.player_id = s.player_id
   AND d.team_id = s.team_id
   AND d.league_code = s.league_code
   AND d.season = s.season;
