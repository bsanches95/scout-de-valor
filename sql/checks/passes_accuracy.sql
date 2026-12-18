-- One row per league and season: how often API-Football fills passes_accuracy, and its range.
-- Purpose: the field is missing from the percentile profiles. A range of 0-100 means a percentage;
-- larger values would mean a count of accurate passes, not a rate.
SELECT
    league_code,
    season,
    COUNT(*)                                                   AS stints,
    SUM(CASE WHEN passes_accuracy IS NOT NULL THEN 1 ELSE 0 END) AS filled,
    ROUND(MIN(passes_accuracy), 1)                             AS min_value,
    ROUND(MEDIAN(passes_accuracy), 1)                          AS median_value,
    ROUND(MAX(passes_accuracy), 1)                             AS max_value,
    ROUND(MEDIAN(passes_total * 1.0 / NULLIF(appearances, 0)), 1) AS median_passes_per_match
FROM gold.player_stint
WHERE is_valid
GROUP BY league_code, season
ORDER BY league_code, season;
