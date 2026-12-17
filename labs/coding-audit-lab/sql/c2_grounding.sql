-- C2 Grounding: every passage a passed line cites exists in THAT stay's
-- frozen chart in the batch the run read. A foreign-key check, not a judgment.
-- Any row returned is a failure.
SELECT s.encounter_id, s.line_no, s.code, v.passage_id
FROM out_suggestions AS s
JOIN out_runs AS r USING (run_id)
JOIN out_evidence AS v
  ON v.run_id = s.run_id AND v.encounter_id = s.encounter_id AND v.line_no = s.line_no
LEFT JOIN in_passages AS p
  ON p.batch_id = r.batch_id AND p.encounter_id = s.encounter_id AND p.passage_id = v.passage_id
WHERE s.run_id = @run_id
  AND s.status = 'passed'
  AND p.passage_id IS NULL
ORDER BY s.encounter_id, s.line_no
