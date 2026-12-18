-- One row per player, team, league and season (API-Football league matches), players with minutes only.
CREATE OR REPLACE TABLE silver.player_season_stats AS
SELECT
    CAST(player_id AS INTEGER)                              AS player_id,
    CAST(team_id AS INTEGER)                                AS team_id,
    CASE CAST(league_id AS INTEGER)
        WHEN 71 THEN 'BRA1'
        WHEN 140 THEN 'ES1'
    END                                                     AS league_code,
    CAST(season AS INTEGER)                                 AS season,
    position                                                AS position_broad,
    CAST(COALESCE(appearances, 0) AS INTEGER)               AS appearances,
    CAST(COALESCE(starts, 0) AS INTEGER)                    AS starts,
    CAST(COALESCE(minutes, 0) AS INTEGER)                   AS minutes,
    TRY_CAST(CAST(rating AS VARCHAR) AS DOUBLE)             AS rating,
    CAST(COALESCE(sub_in, 0) AS INTEGER)                    AS sub_in,
    CAST(COALESCE(sub_out, 0) AS INTEGER)                   AS sub_out,
    CAST(COALESCE(shots_total, 0) AS INTEGER)               AS shots_total,
    CAST(COALESCE(shots_on_target, 0) AS INTEGER)           AS shots_on_target,
    CAST(COALESCE(goals, 0) AS INTEGER)                     AS goals,
    CAST(COALESCE(assists, 0) AS INTEGER)                   AS assists,
    CAST(COALESCE(goals_conceded, 0) AS INTEGER)            AS goals_conceded,
    CAST(COALESCE(saves, 0) AS INTEGER)                     AS saves,
    CAST(COALESCE(passes_total, 0) AS INTEGER)              AS passes_total,
    CAST(COALESCE(key_passes, 0) AS INTEGER)                AS key_passes,
    CAST(passes_accuracy AS DOUBLE)                         AS passes_accuracy,
    CAST(COALESCE(tackles, 0) AS INTEGER)                   AS tackles,
    CAST(COALESCE(blocks, 0) AS INTEGER)                    AS blocks,
    CAST(COALESCE(interceptions, 0) AS INTEGER)             AS interceptions,
    CAST(COALESCE(duels_total, 0) AS INTEGER)               AS duels_total,
    CAST(COALESCE(duels_won, 0) AS INTEGER)                 AS duels_won,
    CAST(COALESCE(dribbles_attempted, 0) AS INTEGER)        AS dribbles_attempted,
    CAST(COALESCE(dribbles_successful, 0) AS INTEGER)       AS dribbles_successful,
    CAST(COALESCE(dribbled_past, 0) AS INTEGER)             AS dribbled_past,
    CAST(COALESCE(fouls_drawn, 0) AS INTEGER)               AS fouls_drawn,
    CAST(COALESCE(fouls_committed, 0) AS INTEGER)           AS fouls_committed,
    CAST(COALESCE(yellow_cards, 0) AS INTEGER)              AS yellow_cards,
    CAST(COALESCE(red_cards, 0) + COALESCE(second_yellow_cards, 0) AS INTEGER) AS red_cards,
    CAST(COALESCE(penalties_won, 0) AS INTEGER)             AS penalties_won,
    CAST(COALESCE(penalties_scored, 0) AS INTEGER)          AS penalties_scored,
    CAST(COALESCE(penalties_missed, 0) AS INTEGER)          AS penalties_missed
FROM bronze.api_football_player_season
WHERE COALESCE(minutes, 0) > 0;
