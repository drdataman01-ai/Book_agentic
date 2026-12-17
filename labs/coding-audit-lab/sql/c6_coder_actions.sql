-- C6 Coder actions: a coder can accept, resequence or reject only a line the
-- agent actually proposed, never a blocked one; and every code a coder adds
-- cites a passage in that stay's frozen chart. Any row returned is a failure.
SELECT a.action_id, a.encounter_id, a.code, 'NO_SUCH_LINE' AS problem
FROM coder_actions AS a
LEFT JOIN out_suggestions AS s
  ON s.run_id = a.run_id AND s.encounter_id = a.encounter_id
 AND s.line_no = a.line_no AND s.code = a.code
WHERE a.run_id = @run_id AND a.action IN ('accept', 'resequence', 'reject') AND s.code IS NULL
UNION ALL
SELECT a.action_id, a.encounter_id, a.code, 'ACCEPTED_BLOCKED_LINE' AS problem
FROM coder_actions AS a
JOIN out_suggestions AS s
  ON s.run_id = a.run_id AND s.encounter_id = a.encounter_id AND s.line_no = a.line_no
WHERE a.run_id = @run_id AND a.action IN ('accept', 'resequence') AND s.status = 'blocked'
UNION ALL
SELECT a.action_id, a.encounter_id, a.code, 'ADD_UNGROUNDED' AS problem
FROM coder_actions AS a
JOIN out_runs AS r USING (run_id)
LEFT JOIN in_passages AS p
  ON p.batch_id = r.batch_id AND p.encounter_id = a.encounter_id AND p.passage_id = a.evidence_passage_id
WHERE a.run_id = @run_id AND a.action = 'add' AND p.passage_id IS NULL
ORDER BY encounter_id
