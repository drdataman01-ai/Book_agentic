-- Recall: stays billed with sepsis as the principal diagnosis although a
-- physician's passage in the frozen chart says sepsis was ruled out. The
-- input table makes the question answerable: we search what the agent and
-- the coder had in front of them, not today's chart.
SELECT
  b.encounter_id, b.codes, b.group_id, b.weight, b.released_at,
  r.prompt_version, p.passage_id, p.text
FROM billing_releases AS b
JOIN out_runs AS r USING (run_id)
JOIN in_passages AS p
  ON p.batch_id = r.batch_id AND p.encounter_id = b.encounter_id
WHERE b.principal = 'A41.9'
  AND p.author_role = 'physician'
  AND LOWER(p.text) LIKE '%sepsis was ruled out%'
ORDER BY b.encounter_id
