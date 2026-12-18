-- One row per Espanyol player and season: estimated gross salary (hand-collected from Capology).
-- gross_total_eur (fixed + estimated bonus) is the cost used for the squad cost limit.
CREATE OR REPLACE TABLE silver.espanyol_salary AS
SELECT
    CAST(tm_player_id AS INTEGER)             AS tm_player_id,
    player_name,
    season                                    AS season_label,
    CAST(gross_annual_salary_eur AS DOUBLE)   AS gross_fixed_eur,
    CAST(gross_bonus_eur AS DOUBLE)           AS gross_bonus_eur,
    CAST(gross_total_eur AS DOUBLE)           AS gross_total_eur,
    capology_status,
    note,
    CAST(date_checked AS DATE)                AS date_checked,
    source_url
FROM bronze.espanyol_salaries;
