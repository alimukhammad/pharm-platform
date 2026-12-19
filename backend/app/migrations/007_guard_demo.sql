-- Dedicated synthetic price observations and review history, deliberately not linked to government source tables.
CREATE TABLE IF NOT EXISTS sprint07_guard_observations (
 id TEXT PRIMARY KEY,
 request_key TEXT NOT NULL UNIQUE,
 payload_sha256 TEXT NOT NULL,
 input_json TEXT NOT NULL,
 evaluation_json TEXT NOT NULL,
 outcome TEXT NOT NULL CHECK(outcome IN ('review_candidate','no_exceedance','blocked')),
 review_status TEXT NOT NULL CHECK(review_status IN ('not_applicable','needs_verification','assigned','dismissed','resolved')),
 actor TEXT NOT NULL,
 created_at TEXT NOT NULL,
 data_class TEXT NOT NULL CHECK(data_class='synthetic')
);
CREATE INDEX IF NOT EXISTS sprint07_guard_outcome ON sprint07_guard_observations(outcome,review_status,created_at);
CREATE TABLE IF NOT EXISTS sprint07_guard_events (
 id TEXT PRIMARY KEY,
 observation_id TEXT NOT NULL REFERENCES sprint07_guard_observations(id),
 previous_status TEXT NOT NULL,
 new_status TEXT NOT NULL,
 actor TEXT NOT NULL,
 note TEXT NOT NULL,
 occurred_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS sprint07_guard_events_idx ON sprint07_guard_events(observation_id,occurred_at);
