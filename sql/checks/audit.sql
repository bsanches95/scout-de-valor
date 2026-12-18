-- One row per test in the latest pipeline run, with that run's status and the same test's result in the run before.
WITH runs AS (
    SELECT run_id, started_at, status, ROW_NUMBER() OVER (ORDER BY started_at DESC) AS run_order
    FROM audit.load_run
)
SELECT
    cur.run_id,
    r.status                    AS run_status,
    cur.test_name,
    cur.severity,
    cur.status,
    cur.failing_rows,
    prev.failing_rows           AS failing_rows_previous_run
FROM audit.test_result AS cur
JOIN runs AS r
    ON r.run_id = cur.run_id
   AND r.run_order = 1
LEFT JOIN runs AS rp
    ON rp.run_order = 2
LEFT JOIN audit.test_result AS prev
    ON prev.run_id = rp.run_id
   AND prev.test_name = cur.test_name
ORDER BY cur.test_name;
