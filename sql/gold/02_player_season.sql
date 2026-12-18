-- One row per valid player stint (player, team and season, see 01_player_stint.sql): both sources joined, with position group, market value,
-- contract and age at the start of the season. The base every other gold table builds on.
CREATE OR REPLACE TABLE gold.player_season AS
WITH season_context AS (
    SELECT
        s.player_id,
        s.team_id,
        s.league_code,
        s.season,
        s.minutes,
        s.position_broad,
        l.tm_player_id,
        tl.tm_club_id,
        -- Brasileirão runs April to December; LaLiga August to May.
        CAST(CONCAT(CAST(s.season AS VARCHAR),
                    CASE s.league_code WHEN 'BRA1' THEN '-04-01' ELSE '-08-01' END) AS DATE) AS season_start
    FROM gold.player_stint AS s
    LEFT JOIN silver.player_link AS l
        ON l.player_id = s.player_id
    LEFT JOIN silver.team_link AS tl
        ON tl.team_id = s.team_id
       AND tl.season = s.season
    WHERE s.is_valid
),

tm_season AS (
    -- The player's Transfermarkt row for that season, preferring the same club (players can move mid-season).
    SELECT
        c.player_id,
        c.team_id,
        c.season,
        q.position_detail,
        q.market_value_eur,
        q.contract_end,
        q.joined_date,
        q.signed_from_club,
        q.signed_fee_eur
    FROM season_context AS c
    JOIN silver.tm_squad_player AS q
        ON q.tm_player_id = c.tm_player_id
       AND q.season = c.season
    QUALIFY ROW_NUMBER() OVER (
        PARTITION BY c.player_id, c.team_id, c.season
        ORDER BY CASE WHEN q.tm_club_id = c.tm_club_id THEN 0 ELSE 1 END, q.market_value_eur DESC NULLS LAST
    ) = 1
)

SELECT
    c.player_id,
    c.tm_player_id,
    c.team_id,
    c.tm_club_id,
    c.league_code,
    c.season,
    c.season_start,
    COALESCE(tp.player_name, ap.player_name)                              AS player_name,
    t.team_name,
    COALESCE(tp.birth_date, ap.birth_date)                                AS birth_date,
    (c.season_start - COALESCE(tp.birth_date, ap.birth_date)) / 365.25    AS age_at_season_start,
    COALESCE(tp.nationality, ap.nationality)                              AS nationality,
    c.position_broad,
    ts.position_detail,
    COALESCE(mt.position_group, ma.position_group)                        AS position_group,
    CASE WHEN mt.position_group IS NOT NULL THEN 'transfermarkt'
         WHEN ma.position_group IS NOT NULL THEN 'api_football'
    END                                                                   AS position_source,
    c.minutes,
    ts.market_value_eur,
    ts.contract_end,
    ts.joined_date,
    ts.signed_from_club,
    ts.signed_fee_eur
FROM season_context AS c
LEFT JOIN tm_season AS ts
    ON ts.player_id = c.player_id
   AND ts.team_id = c.team_id
   AND ts.season = c.season
LEFT JOIN silver.tm_player AS tp
    ON tp.tm_player_id = c.tm_player_id
LEFT JOIN silver.api_player AS ap
    ON ap.player_id = c.player_id
LEFT JOIN silver.api_team AS t
    ON t.team_id = c.team_id
   AND t.season = c.season
LEFT JOIN silver.position_group_map AS mt
    ON mt.source = 'transfermarkt'
   AND mt.source_position = ts.position_detail
LEFT JOIN silver.position_group_map AS ma
    ON ma.source = 'api_football'
   AND ma.source_position = c.position_broad;
