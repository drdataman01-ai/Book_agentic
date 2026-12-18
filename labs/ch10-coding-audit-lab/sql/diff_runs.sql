-- What changes between two runs on the same snapshot: codes the candidate adds
-- or drops, stay by stay, counting passed lines only.
WITH base AS (
  SELECT encounter_id, code, role FROM out_suggestions
  WHERE run_id = @base_run AND status = 'passed'
),
cand AS (
  SELECT encounter_id, code, role FROM out_suggestions
  WHERE run_id = @candidate_run AND status = 'passed'
)
SELECT
  COALESCE(b.encounter_id, c.encounter_id) AS encounter_id,
  COALESCE(b.code, c.code) AS code,
  CASE WHEN b.code IS NULL THEN 'added' ELSE 'dropped' END AS change,
  COALESCE(c.role, b.role) AS role
FROM base AS b
FULL OUTER JOIN cand AS c
  ON b.encounter_id = c.encounter_id AND b.code = c.code
WHERE b.code IS NULL OR c.code IS NULL
ORDER BY encounter_id, code
