-- C3 Provider source: every passed line cites at least one passage written by a
-- provider (physician, nurse practitioner or physician assistant).
-- Any row returned is a failure.
SELECT s.encounter_id, s.line_no, s.code
FROM out_suggestions AS s
JOIN out_runs AS r USING (run_id)
LEFT JOIN out_evidence AS v
  ON v.run_id = s.run_id AND v.encounter_id = s.encounter_id AND v.line_no = s.line_no
LEFT JOIN in_passages AS p
  ON p.batch_id = r.batch_id AND p.encounter_id = s.encounter_id AND p.passage_id = v.passage_id
WHERE s.run_id = @run_id AND s.status = 'passed'
GROUP BY s.encounter_id, s.line_no, s.code
HAVING SUM(IF(p.author_role IN ('physician', 'nurse_practitioner', 'physician_assistant'), 1, 0)) = 0
ORDER BY s.encounter_id, s.line_no
