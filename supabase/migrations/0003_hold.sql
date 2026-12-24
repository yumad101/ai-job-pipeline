-- "Hold": tailored or scored jobs the owner is parking, e.g. while waiting for a referral.
-- The status trigger already logs a 'hold' event (used for "held N days"); xp_ledger gives it 0 XP.
alter type job_status add value if not exists 'hold' after 'queued';
alter table jobs add column if not exists hold_note text;
