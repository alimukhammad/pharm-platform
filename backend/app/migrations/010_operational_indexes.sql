-- Additive indexes aligned to bounded recent-list and filtered list access paths.
CREATE INDEX IF NOT EXISTS pharma_batch_recent ON sprint04_batches(uploaded_at DESC,id);
CREATE INDEX IF NOT EXISTS pharma_batch_source_recent ON sprint04_batches(source_id,uploaded_at DESC,id);
CREATE INDEX IF NOT EXISTS pharma_batch_source_state ON sprint04_batches(source_id,status);
CREATE INDEX IF NOT EXISTS pharma_snapshot_recent ON sprint05_snapshots(indexed_at DESC,batch_id);
CREATE INDEX IF NOT EXISTS pharma_reconciliation_recent ON sprint06_runs(created_at DESC,id);
CREATE INDEX IF NOT EXISTS pharma_guard_recent ON sprint07_guard_observations(created_at DESC,id);
CREATE INDEX IF NOT EXISTS pharma_guard_review_recent ON sprint07_guard_observations(review_status,created_at DESC,id);
CREATE INDEX IF NOT EXISTS pharma_watch_recent ON sprint08_watch_scenarios(created_at DESC,id);
CREATE INDEX IF NOT EXISTS pharma_report_recent ON sprint09_reports(created_at DESC,id);
