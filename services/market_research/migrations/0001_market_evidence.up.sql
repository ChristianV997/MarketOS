-- Workspace-scoped, versioned market-research evidence (additive).
--
-- Prerequisite: backend/identity/migrations/0001 (workspace_identity). On
-- Supabase apply 0001_market_evidence.rls.sql immediately after this file;
-- backend/deployment/migrations.py does both.
--
-- A subject is one research question in one owner workspace. Each evidence
-- pillar keeps its own versions, so one failed source never replaces or hides
-- what the other sources recorded. Rows are never updated in place.

CREATE TABLE IF NOT EXISTS market_research_subjects (
    subject_id     TEXT NOT NULL,
    workspace_id   TEXT NOT NULL,
    workspace_type TEXT NOT NULL DEFAULT 'internal' CHECK (workspace_type = 'internal'),
    candidate_id   TEXT NOT NULL CHECK (length(candidate_id) BETWEEN 1 AND 128),
    query          TEXT NOT NULL CHECK (length(query) BETWEEN 1 AND 512),
    geography      TEXT NOT NULL DEFAULT '',
    language       TEXT NOT NULL DEFAULT '',
    category       TEXT NOT NULL DEFAULT '',
    buyer_context  TEXT NOT NULL DEFAULT '',
    offering_kind  TEXT NOT NULL DEFAULT 'unknown' CHECK (offering_kind IN ('goods', 'service', 'hybrid', 'unknown')),
    created_at     TEXT NOT NULL,
    -- Highest version ever used. It outlives purged rows, so a version number is never reused.
    revision       INTEGER NOT NULL DEFAULT 0,
    -- subject_id is a hash of every identifying field; indexing those fields could exceed the row limit.
    PRIMARY KEY (workspace_id, subject_id),
    FOREIGN KEY (workspace_id, workspace_type) REFERENCES workspace_identity (workspace_id, workspace_type)
);

CREATE INDEX IF NOT EXISTS idx_market_research_subjects_query ON market_research_subjects (workspace_id, query);

CREATE TABLE IF NOT EXISTS market_evidence (
    workspace_id  TEXT NOT NULL,
    subject_id    TEXT NOT NULL,
    pillar        TEXT NOT NULL CHECK (pillar IN ('marketplace_report', 'supplier_report', 'consumer_report')),
    version       INTEGER NOT NULL CHECK (version > 0),
    sha256        TEXT NOT NULL CHECK (length(sha256) = 64),
    evidence_mode TEXT NOT NULL CHECK (evidence_mode IN ('sanitized_report', 'manual', 'manual_import', 'derived', 'live_readonly')),
    grant_id      TEXT,
    body          TEXT NOT NULL CHECK (length(body) <= 524288),
    recorded_at   TEXT NOT NULL,
    expires_at    TEXT,
    PRIMARY KEY (workspace_id, subject_id, pillar, version),
    FOREIGN KEY (workspace_id, subject_id) REFERENCES market_research_subjects (workspace_id, subject_id),
    -- A live claim must name the read grant that allowed it and must expire.
    CHECK ((evidence_mode = 'live_readonly') = (grant_id IS NOT NULL)),
    CHECK (grant_id IS NULL OR expires_at IS NOT NULL)
);

CREATE INDEX IF NOT EXISTS idx_market_evidence_expiry ON market_evidence (expires_at);
