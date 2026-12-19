-- Synthetic supply scenarios have no foreign keys to public aggregate trade or medicine records.
CREATE TABLE IF NOT EXISTS sprint08_watch_scenarios (
 id TEXT PRIMARY KEY, request_key TEXT NOT NULL UNIQUE,
 payload_sha256 TEXT NOT NULL, input_json TEXT NOT NULL, result_json TEXT NOT NULL,
 risk_band TEXT NOT NULL CHECK(risk_band IN ('low','moderate','high')),
 created_at TEXT NOT NULL, actor TEXT NOT NULL,
 data_class TEXT NOT NULL CHECK(data_class='synthetic')
);
CREATE INDEX IF NOT EXISTS sprint08_watch_risk ON sprint08_watch_scenarios(risk_band,created_at);
