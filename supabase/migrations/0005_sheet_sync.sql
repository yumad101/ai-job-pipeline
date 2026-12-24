-- Application sheet sync: the Apply form's optional fields, and what the morning sync last pushed to the
-- application sheet. `pipeline.run sheet-sync` rewrites a row's Response Status only when status differs
-- from sheet_status, so edits made by hand in the sheet survive.
alter table jobs add column if not exists referral_contact text;
alter table jobs add column if not exists apply_note text;
alter table jobs add column if not exists sheet_status text;
alter table jobs add column if not exists sheet_synced_at timestamptz;
