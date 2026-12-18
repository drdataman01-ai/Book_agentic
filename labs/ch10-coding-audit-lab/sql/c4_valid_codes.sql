-- C4 Valid codes: every passed line's code is billable in the code set the run
-- used. Any row returned is a failure.
SELECT s.encounter_id, s.line_no, s.code
FROM out_suggestions AS s
JOIN out_runs AS r USING (run_id)
LEFT JOIN ref_code_set AS c
  ON c.code_set = r.code_set AND c.code = s.code
WHERE s.run_id = @run_id
  AND s.status = 'passed'
  AND (c.code IS NULL OR NOT c.billable)
ORDER BY s.encounter_id, s.line_no
