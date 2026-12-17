-- C1 Reconciliation: every stay in the batch comes out of the run exactly once,
-- either coded (at least one passed line) or as an exception, and nothing
-- comes out that did not go in. Any row returned is a failure.
WITH run AS (
  SELECT batch_id FROM out_runs WHERE run_id = @run_id
),
stays AS (
  SELECT e.encounter_id FROM in_encounters AS e JOIN run USING (batch_id)
),
coded AS (
  SELECT encounter_id, COUNTIF(status = 'passed') AS passed
  FROM out_suggestions WHERE run_id = @run_id GROUP BY encounter_id
),
excepted AS (
  SELECT DISTINCT encounter_id FROM out_exceptions WHERE run_id = @run_id
)
SELECT s.encounter_id, 'NO_OUTPUT' AS problem
FROM stays AS s
LEFT JOIN coded AS c USING (encounter_id)
LEFT JOIN excepted AS x USING (encounter_id)
WHERE x.encounter_id IS NULL AND COALESCE(c.passed, 0) = 0
UNION ALL
SELECT c.encounter_id, 'CODED_AND_EXCEPTED' AS problem
FROM coded AS c JOIN excepted AS x USING (encounter_id)
WHERE c.passed > 0
UNION ALL
SELECT o.encounter_id, 'NOT_IN_BATCH' AS problem
FROM (SELECT encounter_id FROM coded UNION DISTINCT SELECT encounter_id FROM excepted) AS o
LEFT JOIN stays AS s USING (encounter_id)
WHERE s.encounter_id IS NULL
ORDER BY encounter_id
