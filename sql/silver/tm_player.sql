-- One row per Transfermarkt player: identity fields from the most recent season the player appears in.
CREATE OR REPLACE TABLE silver.tm_player AS
SELECT
    CAST(tm_player_id AS INTEGER)    AS tm_player_id,
    player_name,
    name_normalized,
    CAST(birth_date AS DATE)         AS birth_date,
    nationality,
    second_nationality,
    CAST(height_m AS DOUBLE)         AS height_m,
    foot
FROM bronze.transfermarkt_squad_player
QUALIFY ROW_NUMBER() OVER (PARTITION BY tm_player_id ORDER BY season DESC) = 1;
