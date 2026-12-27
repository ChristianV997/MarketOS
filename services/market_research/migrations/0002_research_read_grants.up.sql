-- Read grants and their request ledger (additive). Prerequisite: 0001_market_evidence.
--
-- A row here is not permission by itself: every request is still decided by
-- evaluation.companyos.research_read_grant.evaluate_read_grant. body holds
-- identifiers and limits only, never a credential.

CREATE TABLE IF NOT EXISTS research_read_grants (
    grant_id         TEXT PRIMARY KEY CHECK (length(grant_id) BETWEEN 1 AND 128),
    workspace_id     TEXT NOT NULL,
    workspace_type   TEXT NOT NULL DEFAULT 'internal' CHECK (workspace_type = 'internal'),
    approver_issuer  TEXT NOT NULL CHECK (length(approver_issuer) > 0),
    approver_subject TEXT NOT NULL CHECK (length(approver_subject) > 0),
    body             TEXT NOT NULL CHECK (length(body) <= 16384),
    issued_at        TEXT NOT NULL,
    expires_at       TEXT NOT NULL,
    revoked_at       TEXT,
    revocation_ref   TEXT NOT NULL DEFAULT '',
    FOREIGN KEY (workspace_id, workspace_type) REFERENCES workspace_identity (workspace_id, workspace_type),
    CHECK (expires_at > issued_at)
);

-- One row per credential. Updating it serializes reservations, so parallel
-- collectors cannot pass the same limit twice.
CREATE TABLE IF NOT EXISTS research_read_meters (
    credential_id TEXT PRIMARY KEY,
    reservations  INTEGER NOT NULL DEFAULT 0
);

-- Written before a request is sent: a crash counts a call that may not have
-- happened and never misses one that did.
CREATE TABLE IF NOT EXISTS research_read_usage (
    usage_id       TEXT PRIMARY KEY,
    grant_id       TEXT NOT NULL REFERENCES research_read_grants (grant_id),
    credential_id  TEXT NOT NULL REFERENCES research_read_meters (credential_id),
    calls          INTEGER NOT NULL CHECK (calls > 0),
    estimated_cost TEXT NOT NULL,
    reserved_at    TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_research_read_usage_window ON research_read_usage (credential_id, reserved_at);
