CREATE TABLE campaigns (
    campaign_id TEXT PRIMARY KEY,
    label TEXT NOT NULL,
    mode TEXT NOT NULL CHECK (mode = 'paper'),
    registered_at_utc TEXT NOT NULL,
    config_hash TEXT NOT NULL,
    commit_sha TEXT NOT NULL,
    strategy_orders_enabled INTEGER NOT NULL CHECK (strategy_orders_enabled IN (0, 1)),
    approval_ref TEXT,
    notes TEXT
);

CREATE TABLE events (
    event_id TEXT PRIMARY KEY,
    timestamp_utc TEXT NOT NULL,
    event_type TEXT NOT NULL,
    severity TEXT NOT NULL CHECK (severity IN ('INFO', 'WARN', 'ERROR', 'CRITICAL')),
    run_id TEXT,
    campaign_id TEXT REFERENCES campaigns(campaign_id),
    payload_json TEXT NOT NULL,
    record_hash TEXT NOT NULL
);

CREATE INDEX idx_events_timestamp ON events(timestamp_utc);
CREATE INDEX idx_events_type ON events(event_type);
CREATE INDEX idx_events_campaign ON events(campaign_id);

CREATE TABLE experiments (
    run_id TEXT PRIMARY KEY,
    run_type TEXT NOT NULL CHECK (run_type IN ('dev', 'official', 'lockbox')),
    timestamp TEXT NOT NULL,
    "commit" TEXT NOT NULL,
    config_hash TEXT NOT NULL,
    data_manifest_hash TEXT NOT NULL,
    hypothesis_hash TEXT NOT NULL,
    trial_class TEXT NOT NULL DEFAULT 'HYPOTHESIS'
        CHECK (trial_class IN ('HYPOTHESIS', 'BUGFIX', 'RERUN')),
    fidelity TEXT NOT NULL CHECK (fidelity IN ('QUOTE_TRADE', 'BAR_PROXY', 'NONE')),
    data_quality TEXT NOT NULL CHECK (data_quality IN ('DEV', 'EXPLORATORY', 'FORMAL')),
    oos_inspected INTEGER NOT NULL CHECK (oos_inspected IN (0, 1)),
    daily_returns_hash TEXT,
    sharpe_daily REAL,
    n_trades INTEGER CHECK (n_trades IS NULL OR n_trades >= 0),
    notes TEXT,
    CHECK (run_type = 'dev' OR data_manifest_hash <> 'NONE'),
    CHECK (
        trial_class <> 'BUGFIX'
        OR (notes IS NOT NULL AND notes GLOB 'D-[0-9][0-9][0-9]: [^ ]*')
    )
);

CREATE INDEX idx_experiments_hypothesis ON experiments(hypothesis_hash);
CREATE INDEX idx_experiments_run_type ON experiments(run_type);
CREATE INDEX idx_experiments_trial_class ON experiments(trial_class);

CREATE TRIGGER campaigns_no_update
BEFORE UPDATE ON campaigns
BEGIN
    SELECT RAISE(ABORT, 'campaigns is append-only');
END;

CREATE TRIGGER campaigns_no_delete
BEFORE DELETE ON campaigns
BEGIN
    SELECT RAISE(ABORT, 'campaigns is append-only');
END;

CREATE TRIGGER events_no_update
BEFORE UPDATE ON events
BEGIN
    SELECT RAISE(ABORT, 'events is append-only');
END;

CREATE TRIGGER events_no_delete
BEFORE DELETE ON events
BEGIN
    SELECT RAISE(ABORT, 'events is append-only');
END;

CREATE TRIGGER experiments_no_update
BEFORE UPDATE ON experiments
BEGIN
    SELECT RAISE(ABORT, 'experiments is append-only');
END;

CREATE TRIGGER experiments_no_delete
BEFORE DELETE ON experiments
BEGIN
    SELECT RAISE(ABORT, 'experiments is append-only');
END;
