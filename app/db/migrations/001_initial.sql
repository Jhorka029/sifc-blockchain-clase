BEGIN IMMEDIATE;

CREATE TABLE IF NOT EXISTS certificates (
    certificate_id TEXT PRIMARY KEY,
    template_id TEXT NOT NULL,
    template_version TEXT NOT NULL,
    mode TEXT NOT NULL CHECK (mode IN ('prepare', 'mockchain', 'bitcoin_testnet')),
    issuer_id TEXT NOT NULL,
    verification_method TEXT NOT NULL,
    unsigned_json TEXT NOT NULL CHECK (json_valid(unsigned_json)),
    issued_json TEXT CHECK (issued_json IS NULL OR json_valid(issued_json)),
    target_hash TEXT,
    merkle_root TEXT,
    transaction_id TEXT,
    raw_transaction TEXT,
    confirmations INTEGER NOT NULL DEFAULT 0 CHECK (confirmations >= 0),
    created_at TEXT NOT NULL,
    confirmed_at TEXT
);

CREATE TABLE IF NOT EXISTS issuance_jobs (
    job_id TEXT PRIMARY KEY,
    request_id TEXT NOT NULL UNIQUE,
    certificate_id TEXT NOT NULL UNIQUE REFERENCES certificates(certificate_id),
    input_json TEXT NOT NULL CHECK (json_valid(input_json)),
    input_hash TEXT NOT NULL,
    status TEXT NOT NULL CHECK (status IN (
        'queued', 'preparing', 'prepared', 'broadcasting',
        'pending_confirmation', 'mock_issued', 'issued', 'failed', 'needs_review'
    )),
    attempt_count INTEGER NOT NULL DEFAULT 0 CHECK (attempt_count >= 0),
    error_code TEXT,
    error_message TEXT,
    next_check_at TEXT,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS issuance_jobs_status_created
    ON issuance_jobs(status, created_at);
CREATE INDEX IF NOT EXISTS issuance_jobs_confirmation_check
    ON issuance_jobs(status, next_check_at);
CREATE INDEX IF NOT EXISTS certificates_transaction
    ON certificates(transaction_id) WHERE transaction_id IS NOT NULL;

PRAGMA user_version = 1;
COMMIT;
