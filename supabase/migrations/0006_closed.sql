-- "Closed": the posting closed before the owner applied (kept apart from "skipped" = didn't want it).
-- The status trigger logs a 'closed' event; publish's report counts recent closures and how fast they closed.
alter type job_status add value if not exists 'closed' after 'skipped';
