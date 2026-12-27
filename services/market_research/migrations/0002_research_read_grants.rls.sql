-- Postgres-only. Row-level security with no policies, as in 0001.
ALTER TABLE research_read_grants ENABLE ROW LEVEL SECURITY;
ALTER TABLE research_read_meters ENABLE ROW LEVEL SECURITY;
ALTER TABLE research_read_usage ENABLE ROW LEVEL SECURITY;
