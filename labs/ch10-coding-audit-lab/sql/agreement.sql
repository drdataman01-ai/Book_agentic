-- How the coders treated the agent's passed lines, code by code.
SELECT
  s.code,
  COUNT(*) AS lines,
  COUNTIF(a.action = 'accept') AS accepted,
  COUNTIF(a.action = 'resequence') AS resequenced,
  COUNTIF(a.action = 'reject') AS rejected,
  ROUND(100 * SAFE_DIVIDE(COUNTIF(a.action IN ('accept', 'resequence')), COUNT(*)), 1) AS kept_pct
FROM out_suggestions AS s
JOIN coder_actions AS a
  ON a.run_id = s.run_id AND a.encounter_id = s.encounter_id AND a.line_no = s.line_no
WHERE s.run_id = @run_id AND s.status = 'passed'
GROUP BY s.code
ORDER BY rejected DESC, lines DESC
