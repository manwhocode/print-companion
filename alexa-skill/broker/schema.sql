CREATE TABLE IF NOT EXISTS printer (
    device TEXT PRIMARY KEY,
    pairing TEXT UNIQUE,
    expires INTEGER NOT NULL,
    claimant TEXT,
    verification TEXT,
    owner TEXT UNIQUE
);
CREATE INDEX IF NOT EXISTS printer_pending_expiry ON printer(expires) WHERE owner IS NULL;
