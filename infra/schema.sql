CREATE EXTENSION IF NOT EXISTS pgcrypto;
CREATE TABLE IF NOT EXISTS data_sources (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(), name TEXT NOT NULL, base_url TEXT NOT NULL,
  access_type TEXT NOT NULL CHECK (access_type IN ('public_html','public_file','public_api','authenticated_api','manual_upload')),
  license_note TEXT, cadence TEXT, enabled BOOLEAN NOT NULL DEFAULT FALSE, created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE TABLE IF NOT EXISTS ingestion_runs (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(), source_id UUID REFERENCES data_sources(id),
  started_at TIMESTAMPTZ NOT NULL DEFAULT now(), completed_at TIMESTAMPTZ,
  status TEXT NOT NULL CHECK (status IN ('queued','running','succeeded','partial','failed')),
  rows_seen INTEGER NOT NULL DEFAULT 0, rows_loaded INTEGER NOT NULL DEFAULT 0, errors JSONB NOT NULL DEFAULT '[]', checksum TEXT
);
CREATE TABLE IF NOT EXISTS raw_artifacts (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(), source_id UUID NOT NULL REFERENCES data_sources(id),
  run_id UUID REFERENCES ingestion_runs(id), uri TEXT NOT NULL, media_type TEXT, checksum TEXT NOT NULL,
  fetched_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE TABLE IF NOT EXISTS source_records (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(), artifact_id UUID NOT NULL REFERENCES raw_artifacts(id),
  source_key TEXT, raw_json JSONB NOT NULL, parse_status TEXT NOT NULL DEFAULT 'pending', validation_errors JSONB NOT NULL DEFAULT '[]'
);
CREATE TABLE IF NOT EXISTS manufacturers (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(), name TEXT NOT NULL, country_code CHAR(2), source_identifiers JSONB NOT NULL DEFAULT '{}'
);
CREATE TABLE IF NOT EXISTS medicines (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(), pharm_id TEXT UNIQUE, registration_number TEXT,
  trade_name TEXT NOT NULL, inn TEXT, strength TEXT, dosage_form TEXT, concentration TEXT, pack_size TEXT,
  manufacturer_id UUID REFERENCES manufacturers(id), match_status TEXT NOT NULL DEFAULT 'needs_review', source_metadata JSONB NOT NULL DEFAULT '{}'
);
CREATE INDEX IF NOT EXISTS medicines_inn_idx ON medicines (lower(inn));
CREATE INDEX IF NOT EXISTS medicines_registration_idx ON medicines (registration_number);
CREATE TABLE IF NOT EXISTS medicine_identifiers (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(), medicine_id UUID NOT NULL REFERENCES medicines(id), identifier_type TEXT NOT NULL, identifier_value TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS reference_prices (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(), medicine_id UUID NOT NULL REFERENCES medicines(id), pharm_id TEXT,
  currency CHAR(3) NOT NULL DEFAULT 'UZS', base_price NUMERIC(18,4), max_wholesale_price NUMERIC(18,4),
  max_retail_price NUMERIC(18,4), valid_from DATE NOT NULL, valid_to DATE, source_record_id UUID REFERENCES source_records(id),
  CHECK (max_retail_price IS NULL OR max_retail_price >= 0), CHECK (valid_to IS NULL OR valid_to >= valid_from)
);
CREATE INDEX IF NOT EXISTS reference_prices_validity_idx ON reference_prices (medicine_id, valid_from, valid_to);
CREATE TABLE IF NOT EXISTS price_observations (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(), medicine_id UUID REFERENCES medicines(id), pharmacy_ref TEXT, region_code TEXT,
  observed_price NUMERIC(18,4) NOT NULL CHECK (observed_price >= 0), currency CHAR(3) NOT NULL DEFAULT 'UZS', observed_at TIMESTAMPTZ NOT NULL,
  observation_source TEXT NOT NULL, is_synthetic BOOLEAN NOT NULL DEFAULT FALSE, match_confidence NUMERIC(5,4), evidence_ref TEXT
);
CREATE TABLE IF NOT EXISTS guard_alerts (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(), observation_id UUID NOT NULL REFERENCES price_observations(id),
  reference_price_id UUID NOT NULL REFERENCES reference_prices(id), variance_amount NUMERIC(18,4) NOT NULL,
  variance_pct NUMERIC(9,4) NOT NULL, severity TEXT NOT NULL, status TEXT NOT NULL DEFAULT 'new',
  rule_version TEXT NOT NULL, explanation JSONB NOT NULL, created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE TABLE IF NOT EXISTS trade_flows (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(), reporter TEXT NOT NULL, partner TEXT, hs_code TEXT NOT NULL,
  period TEXT NOT NULL, flow TEXT NOT NULL, trade_value_usd NUMERIC(18,2), net_weight_kg NUMERIC(18,3), quantity NUMERIC(18,3), source_record_id UUID REFERENCES source_records(id)
);
CREATE TABLE IF NOT EXISTS production_indicators (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(), period TEXT NOT NULL, region TEXT, product_group TEXT,
  value_uzs NUMERIC(18,2), growth_pct NUMERIC(9,4), source_record_id UUID REFERENCES source_records(id)
);
CREATE TABLE IF NOT EXISTS inventory_scenarios (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(), medicine_id UUID REFERENCES medicines(id), region TEXT NOT NULL,
  available_units NUMERIC(18,3) NOT NULL CHECK (available_units >= 0), avg_daily_demand NUMERIC(18,3) NOT NULL CHECK (avg_daily_demand > 0),
  lead_time_days NUMERIC(9,2) NOT NULL CHECK (lead_time_days >= 0), substitute_status TEXT, is_synthetic BOOLEAN NOT NULL DEFAULT TRUE
);
CREATE TABLE IF NOT EXISTS watch_alerts (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(), scenario_id UUID NOT NULL REFERENCES inventory_scenarios(id), days_cover NUMERIC(12,3) NOT NULL,
  projected_gap_days NUMERIC(12,3) NOT NULL, risk_band TEXT NOT NULL, rule_version TEXT NOT NULL, explanation JSONB NOT NULL,
  status TEXT NOT NULL DEFAULT 'new'
);
CREATE TABLE IF NOT EXISTS review_events (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(), alert_type TEXT NOT NULL, alert_id UUID NOT NULL, reporter TEXT,
  actor_id UUID, action TEXT NOT NULL, note TEXT, created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE TABLE IF NOT EXISTS audit_events (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(), actor_id UUID, entity_type TEXT NOT NULL, entity_id UUID,
  action TEXT NOT NULL, before_after JSONB NOT NULL DEFAULT '{}', created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- Additional provenance and legal-scope fields derived from the public MPA registry
-- and Uzbekistan reference-pricing regulation No. 3735.
ALTER TABLE medicines ADD COLUMN IF NOT EXISTS prescription_status TEXT;
ALTER TABLE medicines ADD COLUMN IF NOT EXISTS registration_valid_from DATE;
ALTER TABLE medicines ADD COLUMN IF NOT EXISTS registration_valid_to DATE;
ALTER TABLE medicines ADD COLUMN IF NOT EXISTS pack_quantity TEXT;
ALTER TABLE medicines ADD COLUMN IF NOT EXISTS packaging TEXT;
ALTER TABLE reference_prices ADD COLUMN IF NOT EXISTS base_price_currency CHAR(3);
ALTER TABLE reference_prices ADD COLUMN IF NOT EXISTS max_price_with_vat NUMERIC(18,4);
ALTER TABLE reference_prices ADD COLUMN IF NOT EXISTS max_price_currency CHAR(3) DEFAULT 'UZS';
ALTER TABLE reference_prices ADD COLUMN IF NOT EXISTS vat_included BOOLEAN;

CREATE TABLE IF NOT EXISTS source_evidence (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  source_key TEXT NOT NULL,
  source_url TEXT NOT NULL,
  evidence_status TEXT NOT NULL CHECK (evidence_status IN ('discovered','public_page_observed','public_text_reviewed','file_acquired','schema_verified','operationally_verified')),
  observed_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  source_locator TEXT,
  note TEXT,
  artifact_checksum TEXT,
  reviewer TEXT
);
CREATE INDEX IF NOT EXISTS source_evidence_key_idx ON source_evidence (source_key, observed_at DESC);

CREATE TABLE IF NOT EXISTS product_requirements (
  id TEXT PRIMARY KEY,
  module TEXT NOT NULL,
  title TEXT NOT NULL,
  requirement TEXT NOT NULL,
  source_key TEXT NOT NULL,
  source_url TEXT NOT NULL,
  source_locator TEXT,
  evidence_status TEXT NOT NULL,
  implementation_status TEXT NOT NULL,
  acceptance_criteria JSONB NOT NULL DEFAULT '[]',
  limitations TEXT,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
