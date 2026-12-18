-- One row per API-Football player: identity fields from the most recent season the player appears in.
CREATE OR REPLACE TABLE silver.api_player AS
SELECT
    CAST(player_id AS INTEGER)                                          AS player_id,
    player_name,
    first_name,
    last_name,
    name_normalized,
    CAST(birth_date AS DATE)                                            AS birth_date,
    nationality,
    TRY_CAST(TRIM(REPLACE(CAST(height AS VARCHAR), 'cm', '')) AS INTEGER) AS height_cm
FROM bronze.api_football_player_season
QUALIFY ROW_NUMBER() OVER (PARTITION BY player_id ORDER BY season DESC, minutes DESC NULLS LAST) = 1;
