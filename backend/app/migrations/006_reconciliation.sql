-- Immutable research comparison runs and append-only reviewer decisions.
CREATE TABLE IF NOT EXISTS sprint06_runs (
 id TEXT PRIMARY KEY, mpa_batch_id TEXT NOT NULL REFERENCES sprint05_snapshots(batch_id),
 state_batch_id TEXT NOT NULL REFERENCES sprint04_batches(id), rule_version TEXT NOT NULL,
 created_at TEXT NOT NULL, actor TEXT NOT NULL, row_count INTEGER NOT NULL,
 UNIQUE(mpa_batch_id,state_batch_id,rule_version)
);
CREATE TABLE IF NOT EXISTS sprint06_results (
 run_id TEXT NOT NULL REFERENCES sprint06_runs(id), mpa_ordinal INTEGER NOT NULL,
 match_status TEXT NOT NULL CHECK(match_status IN ('exact_research_candidate','registration_only','ambiguous','conflicting_identifiers','incomplete_identity','invalid_source','unmatched')),
 evidence_json TEXT NOT NULL, review_status TEXT NOT NULL DEFAULT 'pending' CHECK(review_status IN ('pending','research_link_confirmed','follow_up','rejected_link')),
 PRIMARY KEY(run_id,mpa_ordinal)
);
CREATE INDEX IF NOT EXISTS sprint06_results_status ON sprint06_results(run_id,match_status,mpa_ordinal);
CREATE INDEX IF NOT EXISTS sprint06_results_review ON sprint06_results(run_id,review_status);
CREATE TABLE IF NOT EXISTS sprint06_reviews (
 id TEXT PRIMARY KEY, run_id TEXT NOT NULL, mpa_ordinal INTEGER NOT NULL,
 decision TEXT NOT NULL CHECK(decision IN ('research_link_confirmed','follow_up','rejected_link')),
 actor TEXT NOT NULL, note TEXT NOT NULL, occurred_at TEXT NOT NULL,
 FOREIGN KEY(run_id,mpa_ordinal) REFERENCES sprint06_results(run_id,mpa_ordinal)
);
CREATE INDEX IF NOT EXISTS sprint06_reviews_row ON sprint06_reviews(run_id,mpa_ordinal,occurred_at);
