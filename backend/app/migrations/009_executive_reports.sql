-- Immutable internal report snapshots, independent of any operational enforcement.
CREATE TABLE IF NOT EXISTS sprint09_reports (
 id TEXT PRIMARY KEY, request_key TEXT NOT NULL UNIQUE, request_sha256 TEXT NOT NULL,
 kind TEXT NOT NULL CHECK(kind IN ('overview','catalogue','reconciliation','guard','trade','scenario')),
 data_class TEXT NOT NULL CHECK(data_class IN ('separated_mixed_evidence','user_supplied_public_source_unverified','synthetic')),
 payload_json TEXT NOT NULL, payload_sha256 TEXT NOT NULL, dependencies_json TEXT NOT NULL,
 row_count INTEGER NOT NULL CHECK(row_count>=0),
 created_at TEXT NOT NULL, actor TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS sprint09_report_history ON sprint09_reports(created_at,id);
