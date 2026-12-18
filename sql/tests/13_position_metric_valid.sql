-- severity: error
-- One row per metric chosen for a position that does not exist in silver.metric_catalog or does not apply to that
-- position (a goalkeeping metric for an outfield position, or the reverse), and per position with no core metric.
SELECT pm.position_group, pm.metric, 'metric missing or not applicable' AS problem
FROM silver.position_metric AS pm
LEFT JOIN silver.metric_catalog AS c
    ON c.metric = pm.metric
WHERE c.metric IS NULL
   OR (c.applies_to = 'goalkeeper' AND pm.position_group <> 'goalkeeper')
   OR (c.applies_to = 'outfield' AND pm.position_group = 'goalkeeper')
UNION ALL
SELECT position_group, NULL, 'no core metric'
FROM silver.position_metric
GROUP BY position_group
HAVING SUM(CASE WHEN is_core THEN 1 ELSE 0 END) = 0;
