-- Additive migration — no changes to Sprint 03 domain tables.
CREATE TABLE IF NOT EXISTS sprint04_batches (
 id TEXT PRIMARY KEY, source_id TEXT NOT NULL, source_url TEXT NOT NULL,
 filename TEXT NOT NULL, sha256 TEXT NOT NULL, uploaded_at TEXT NOT NULL,
 source_date TEXT, actor TEXT NOT NULL, status TEXT NOT NULL CHECK(status IN ('staged','validated','approved','rejected','promoted','failed')),
 raw_bytes BYTEA NOT NULL, total INTEGER NOT NULL, errors INTEGER NOT NULL, warnings INTEGER NOT NULL,
 UNIQUE(source_id,sha256)
);
CREATE TABLE IF NOT EXISTS sprint04_records (
 batch_id TEXT NOT NULL REFERENCES sprint04_batches(id), ordinal INTEGER NOT NULL,
 locator TEXT NOT NULL, kind TEXT NOT NULL, natural_key TEXT,
 raw_json TEXT NOT NULL, normalized_json TEXT NOT NULL, issues_json TEXT NOT NULL,
 PRIMARY KEY(batch_id,ordinal)
);
CREATE TABLE IF NOT EXISTS sprint04_audit (
 id TEXT PRIMARY KEY, batch_id TEXT NOT NULL REFERENCES sprint04_batches(id),
 actor TEXT NOT NULL, action TEXT NOT NULL, note TEXT NOT NULL, occurred_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS sprint04_trade (
 natural_key TEXT PRIMARY KEY, batch_id TEXT NOT NULL REFERENCES sprint04_batches(id),
 ordinal INTEGER NOT NULL, normalized_json TEXT NOT NULL,
 FOREIGN KEY(batch_id,ordinal) REFERENCES sprint04_records(batch_id,ordinal)
);
CREATE INDEX IF NOT EXISTS sprint04_audit_batch ON sprint04_audit(batch_id,occurred_at);
