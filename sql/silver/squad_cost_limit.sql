-- One row per LaLiga club and season: official squad cost limit (hand-collected from LaLiga).
CREATE OR REPLACE TABLE silver.squad_cost_limit AS
SELECT
    CAST(tm_club_id AS INTEGER)      AS tm_club_id,
    club_name,
    season                           AS season_label,
    limit_window,
    CAST(limit_eur AS DOUBLE)        AS limit_eur,
    CAST(date_checked AS DATE)       AS date_checked,
    source_url
FROM bronze.squad_cost_limits
WHERE limit_eur IS NOT NULL;
