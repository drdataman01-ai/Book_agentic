-- The final codes for each stay, derived from the coders' actions alone.
-- C7 compares this with what billing_releases says was sent to billing.
SELECT encounter_id, code, role
FROM coder_actions
WHERE run_id = @run_id
  AND action IN ('accept', 'resequence', 'add')
ORDER BY encounter_id, role, code
