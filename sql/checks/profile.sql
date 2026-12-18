-- One row per metric: the percentile profile of one player in his latest season.
-- Change the name in the first CTE to look at another player (part of the name is enough).
WITH chosen AS (
    SELECT 'Alan Patrick' AS name_part
),

player AS (
    SELECT
        p.player_id,
        p.team_id,
        p.season
    FROM gold.player_season AS p
    JOIN chosen AS c
        ON LOWER(p.player_name) LIKE '%' || LOWER(c.name_part) || '%'
    QUALIFY ROW_NUMBER() OVER (ORDER BY p.season DESC, p.minutes DESC) = 1
)

SELECT
    s.player_name,
    s.team_name,
    pc.season,
    pc.position_group,
    pc.minutes,
    pc.is_short_sample,
    pc.metric_family,
    pc.label_pt,
    ROUND(pc.metric_value, 2)     AS metric_value,
    ROUND(pc.percentile, 0)       AS percentile,
    pc.peers
FROM gold.player_season_percentile AS pc
JOIN player AS pl
    ON pl.player_id = pc.player_id
   AND pl.team_id = pc.team_id
   AND pl.season = pc.season
JOIN gold.player_season AS s
    ON s.player_id = pc.player_id
   AND s.team_id = pc.team_id
   AND s.season = pc.season
ORDER BY pc.metric_family, pc.percentile DESC;
