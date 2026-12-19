-- Research-only source snapshot catalogue, deliberately separate from operational medicines and prices.
CREATE TABLE IF NOT EXISTS sprint05_snapshots (
 batch_id TEXT PRIMARY KEY REFERENCES sprint04_batches(id),
 indexed_at TEXT NOT NULL, indexed_by TEXT NOT NULL, row_count INTEGER NOT NULL CHECK(row_count>=0)
);
CREATE TABLE IF NOT EXISTS sprint05_packages (
 batch_id TEXT NOT NULL REFERENCES sprint05_snapshots(batch_id),
 ordinal INTEGER NOT NULL,
 package_id TEXT NOT NULL, package_key TEXT NOT NULL,
 pharm_id TEXT NOT NULL, pharm_key TEXT NOT NULL,
 registration_number TEXT NOT NULL,
 trade_name TEXT NOT NULL, inn TEXT NOT NULL, manufacturer TEXT NOT NULL,
 pack_description TEXT NOT NULL,
 reference_currency TEXT NOT NULL, reference_value TEXT NOT NULL,
 retail_currency TEXT NOT NULL, retail_value TEXT NOT NULL,
 wholesale_value TEXT NOT NULL, wholesale_currency TEXT NOT NULL,
 effective_from TEXT NOT NULL, effective_to TEXT NOT NULL,
 search_text TEXT NOT NULL, identifier_signature TEXT NOT NULL,
 has_error INTEGER NOT NULL CHECK(has_error IN (0,1)),
 missing_effective INTEGER NOT NULL CHECK(missing_effective IN (0,1)),
 identifier_conflict INTEGER NOT NULL CHECK(identifier_conflict IN (0,1)),
 issues_json TEXT NOT NULL,
 review_status TEXT NOT NULL DEFAULT 'pending' CHECK(review_status IN ('pending','follow_up','research_reviewed')),
 PRIMARY KEY(batch_id,ordinal),
 FOREIGN KEY(batch_id,ordinal) REFERENCES sprint04_records(batch_id,ordinal)
);
CREATE INDEX IF NOT EXISTS sprint05_package_lookup ON sprint05_packages(package_key,batch_id);
CREATE INDEX IF NOT EXISTS sprint05_pharm_lookup ON sprint05_packages(pharm_key,batch_id);
CREATE INDEX IF NOT EXISTS sprint05_manufacturer ON sprint05_packages(batch_id,manufacturer);
CREATE INDEX IF NOT EXISTS sprint05_inn ON sprint05_packages(batch_id,inn);
CREATE INDEX IF NOT EXISTS sprint05_review ON sprint05_packages(batch_id,review_status);
CREATE TABLE IF NOT EXISTS sprint05_reviews (
 id TEXT PRIMARY KEY, batch_id TEXT NOT NULL, ordinal INTEGER NOT NULL,
 actor TEXT NOT NULL, decision TEXT NOT NULL CHECK(decision IN ('follow_up','research_reviewed')),
 note TEXT NOT NULL, occurred_at TEXT NOT NULL,
 FOREIGN KEY(batch_id,ordinal) REFERENCES sprint05_packages(batch_id,ordinal)
);
CREATE INDEX IF NOT EXISTS sprint05_reviews_lookup ON sprint05_reviews(batch_id,ordinal,occurred_at);
