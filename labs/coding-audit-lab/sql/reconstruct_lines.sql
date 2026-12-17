-- One stay's story, line by line: what the agent proposed, what it cited, what
-- the checks found and what the coder did.
SELECT
  s.line_no, s.code, s.role, s.status, s.failures, s.confidence, s.rationale,
  STRING_AGG(v.passage_id, ', ' ORDER BY v.passage_id) AS evidence,
  ANY_VALUE(a.action) AS coder_action, ANY_VALUE(a.reason_code) AS coder_reason,
  ANY_VALUE(a.coder_ref) AS coder
FROM out_suggestions AS s
LEFT JOIN out_evidence AS v
  ON v.run_id = s.run_id AND v.encounter_id = s.encounter_id AND v.line_no = s.line_no
LEFT JOIN coder_actions AS a
  ON a.run_id = s.run_id AND a.encounter_id = s.encounter_id AND a.line_no = s.line_no
WHERE s.run_id = @run_id AND s.encounter_id = @encounter_id
GROUP BY s.line_no, s.code, s.role, s.status, s.failures, s.confidence, s.rationale
ORDER BY s.line_no
