-- Postgres-only. Row-level security with no policies: only the owning
-- server-side role can read these tables, never a public data API.
ALTER TABLE market_research_subjects ENABLE ROW LEVEL SECURITY;
ALTER TABLE market_evidence ENABLE ROW LEVEL SECURITY;
