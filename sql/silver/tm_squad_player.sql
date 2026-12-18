-- One row per Transfermarkt player, club and season: position, market value, contract and how the player joined.
-- Contract end is only filled for the current season (past-season pages do not show it).
-- Joined date and signed-from show the player's latest arrival at the club, not necessarily within that season.
CREATE OR REPLACE TABLE silver.tm_squad_player AS
SELECT
    CAST(tm_player_id AS INTEGER)          AS tm_player_id,
    CAST(tm_club_id AS INTEGER)            AS tm_club_id,
    club_name,
    league_code,
    CAST(season AS INTEGER)                AS season,
    position_group_tm,
    position_detail,
    CAST(market_value_eur AS DOUBLE)       AS market_value_eur,
    CAST(contract_end AS DATE)             AS contract_end,
    CAST(joined_date AS DATE)              AS joined_date,
    signed_from_club,
    CAST(signed_from_club_id AS INTEGER)   AS signed_from_club_id,
    signed_fee_text,
    CAST(signed_fee_eur AS DOUBLE)         AS signed_fee_eur
FROM bronze.transfermarkt_squad_player
QUALIFY ROW_NUMBER() OVER (
    PARTITION BY tm_player_id, tm_club_id, season
    ORDER BY market_value_eur DESC NULLS LAST
) = 1;
