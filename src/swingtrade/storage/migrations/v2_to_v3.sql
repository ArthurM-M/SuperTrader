BEGIN IMMEDIATE;

-- Migração canônica v2 -> v3: ledger persistente de uso de provedores.

CREATE TABLE provider_usage (
    usage_seq INTEGER PRIMARY KEY,
    provider_id TEXT NOT NULL CHECK (length(trim(provider_id)) > 0),
    endpoint TEXT NOT NULL CHECK (length(trim(endpoint)) > 0),
    calendar_month TEXT NOT NULL CHECK (calendar_month GLOB '????-??'),
    unique_symbols INTEGER NOT NULL CHECK (unique_symbols >= 0),
    requests_hour INTEGER NOT NULL CHECK (requests_hour >= 0),
    requests_day INTEGER NOT NULL CHECK (requests_day >= 0),
    bytes_observed INTEGER NOT NULL CHECK (bytes_observed >= 0),
    limit_errors INTEGER NOT NULL CHECK (limit_errors >= 0),
    limits_verified_at TEXT,
    limits_verified_url TEXT,
    plan TEXT NOT NULL CHECK (length(trim(plan)) > 0),
    record_hash TEXT NOT NULL
);

CREATE INDEX idx_provider_usage_month ON provider_usage(provider_id, endpoint, calendar_month);
CREATE INDEX idx_provider_usage_verified ON provider_usage(limits_verified_at);

-- `LIMIT_NOT_SPECIFIED = 0` = sem teto documentado (não é teto zero); exige
-- `note`. CHECKs usam `>= 0`; valores positivos são tetos reais.
CREATE TABLE provider_limits (
    limits_seq INTEGER PRIMARY KEY,
    provider_id TEXT NOT NULL CHECK (length(trim(provider_id)) > 0),
    endpoint TEXT NOT NULL CHECK (length(trim(endpoint)) > 0),
    plan TEXT NOT NULL CHECK (length(trim(plan)) > 0),
    monthly_symbol_limit INTEGER NOT NULL CHECK (monthly_symbol_limit >= 0),
    requests_hour_limit INTEGER NOT NULL CHECK (requests_hour_limit >= 0),
    requests_day_limit INTEGER NOT NULL CHECK (requests_day_limit >= 0),
    bandwidth_bytes_per_month_limit INTEGER NOT NULL
        CHECK (bandwidth_bytes_per_month_limit >= 0),
    verified_at TEXT NOT NULL CHECK (length(trim(verified_at)) > 0),
    verified_url TEXT NOT NULL CHECK (length(trim(verified_url)) > 0),
    note TEXT,
    record_hash TEXT NOT NULL
);

CREATE INDEX idx_provider_limits_provider ON provider_limits(provider_id, endpoint);
CREATE UNIQUE INDEX ux_provider_limits_verified
    ON provider_limits(provider_id, endpoint, verified_at);

INSERT INTO sequences (name, next_value) VALUES ('provider_usage_seq', 1);
INSERT INTO sequences (name, next_value) VALUES ('provider_limits_seq', 1);

CREATE TRIGGER provider_usage_no_update
BEFORE UPDATE ON provider_usage
BEGIN
    SELECT RAISE(ABORT, 'provider_usage is append-only');
END;

CREATE TRIGGER provider_usage_no_delete
BEFORE DELETE ON provider_usage
BEGIN
    SELECT RAISE(ABORT, 'provider_usage is append-only');
END;

CREATE TRIGGER provider_limits_no_update
BEFORE UPDATE ON provider_limits
BEGIN
    SELECT RAISE(ABORT, 'provider_limits is append-only');
END;

CREATE TRIGGER provider_limits_no_delete
BEFORE DELETE ON provider_limits
BEGIN
    SELECT RAISE(ABORT, 'provider_limits is append-only');
END;

PRAGMA user_version = 3;
COMMIT;
