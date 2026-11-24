-- =============================================================================
-- Schema canônico do SQLite (V9). Fonte operacional: estado, campanhas, eventos,
-- experimentos, PIT, publicação e scheduler. Séries/snapshots vivem em Parquet;
-- CSV é apenas exportação.
--
-- Classes de mutabilidade (nada muda de classe sem decisão registrada):
--   1. Contadores/sequências ....... `sequences` (única tabela mutável)
--   2. Entidades mutáveis .......... nenhuma na v2; estado novo entra como evento
--   3. Ledger append-only .......... `events`, `experiments`, `campaigns`,
--                                    `dataset_publications`, `ingest_ledger`,
--                                    `instruments`, `instrument_aliases`,
--                                    `symbol_history`, `instrument_links`,
--                                    `schedule_transitions` (triggers *_no_update/*_no_delete)
--   4. Correções versionadas ....... nova linha/versão (revisão, cancelamento,
--                                    `SUCCESSOR_OF`); nunca UPDATE destrutivo
--   5. Artefatos publicados ........ Parquet write-once + manifesto + linha em
--                                    `dataset_publications`
--
-- Regra: correção administrativa é registrada como nova versão/evento; nunca
-- edição silenciosa. Não criar tabelas para ordens, posições, backtest, UI,
-- provedores futuros, filas ou mensageria sem consumidor concreto no milestone.
-- =============================================================================

-- ---------------------------------------------------------------- M0 / schema v1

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

-- ---------------------------------------------------------------- M1 / schema v2

-- Única tabela mutável: contador durável de sequências. Reservas podem deixar
-- lacunas; a publicação definitiva é append-only.
CREATE TABLE sequences (
    name TEXT PRIMARY KEY,
    next_value INTEGER NOT NULL CHECK (next_value >= 1)
);

CREATE TABLE dataset_publications (
    publication_id INTEGER PRIMARY KEY,
    dataset TEXT NOT NULL,
    schema_version INTEGER NOT NULL CHECK (schema_version >= 1),
    manifest_id TEXT NOT NULL UNIQUE,
    parent_manifest_id TEXT,
    content_hash TEXT NOT NULL,
    row_count INTEGER NOT NULL CHECK (row_count >= 0),
    published_at_utc TEXT NOT NULL,
    published_by TEXT NOT NULL,
    record_hash TEXT NOT NULL
);

CREATE UNIQUE INDEX ux_dataset_publications_root
    ON dataset_publications(dataset) WHERE parent_manifest_id IS NULL;
CREATE UNIQUE INDEX ux_dataset_publications_child
    ON dataset_publications(dataset, parent_manifest_id);
CREATE INDEX idx_dataset_publications_published
    ON dataset_publications(dataset, published_at_utc);

CREATE TABLE ingest_ledger (
    ingest_seq INTEGER PRIMARY KEY,
    version_key TEXT NOT NULL UNIQUE,
    logical_key_hash TEXT NOT NULL,
    dataset TEXT NOT NULL,
    logical_key_json TEXT NOT NULL,
    effective_at TEXT,
    effective_session TEXT,
    available_at TEXT NOT NULL,
    ingested_at TEXT NOT NULL,
    source TEXT NOT NULL,
    source_record_id TEXT,
    source_version_id TEXT,
    revision_id TEXT,
    record_status TEXT NOT NULL CHECK (record_status IN ('ACTIVE', 'CANCELLED')),
    cancelled_at TEXT,
    cancels_version_key TEXT,
    parent_manifest_id TEXT,
    manifest_id TEXT NOT NULL REFERENCES dataset_publications(manifest_id),
    payload_sha256 TEXT NOT NULL,
    record_hash TEXT NOT NULL
);

CREATE INDEX idx_ingest_ledger_logical
    ON ingest_ledger(logical_key_hash, available_at);
CREATE INDEX idx_ingest_ledger_dataset
    ON ingest_ledger(dataset, available_at);
CREATE INDEX idx_ingest_ledger_manifest
    ON ingest_ledger(manifest_id);

INSERT INTO sequences (name, next_value) VALUES ('ingest_seq', 1), ('publication_id', 1);

CREATE TABLE instruments (
    instrument_id TEXT PRIMARY KEY,
    created_at_utc TEXT NOT NULL,
    created_by TEXT NOT NULL,
    record_hash TEXT NOT NULL
);

CREATE TABLE instrument_aliases (
    alias_id INTEGER PRIMARY KEY,
    instrument_id TEXT NOT NULL REFERENCES instruments(instrument_id),
    source TEXT NOT NULL,
    source_instrument_key TEXT,
    alias_kind TEXT NOT NULL CHECK (alias_kind IN ('STRONG', 'WEAK')),
    symbol TEXT,
    effective_session TEXT NOT NULL,
    evidence_ref TEXT,
    record_hash TEXT NOT NULL,
    CHECK (
        (alias_kind = 'STRONG' AND source_instrument_key IS NOT NULL)
        OR (alias_kind = 'WEAK' AND symbol IS NOT NULL)
    )
);

CREATE UNIQUE INDEX ux_instrument_aliases_strong
    ON instrument_aliases(source, source_instrument_key) WHERE alias_kind = 'STRONG';
CREATE UNIQUE INDEX ux_instrument_aliases_weak
    ON instrument_aliases(source, symbol, effective_session) WHERE alias_kind = 'WEAK';
CREATE INDEX idx_instrument_aliases_instrument
    ON instrument_aliases(instrument_id);

CREATE TABLE symbol_history (
    instrument_id TEXT NOT NULL REFERENCES instruments(instrument_id),
    symbol TEXT NOT NULL,
    effective_session TEXT NOT NULL,
    source TEXT NOT NULL,
    evidence_ref TEXT,
    record_hash TEXT NOT NULL,
    PRIMARY KEY (instrument_id, symbol, effective_session)
);

CREATE TABLE instrument_links (
    link_id INTEGER PRIMARY KEY,
    link_type TEXT NOT NULL CHECK (link_type IN ('SAME_ENTITY', 'SUCCESSOR_OF')),
    from_id TEXT NOT NULL REFERENCES instruments(instrument_id),
    to_id TEXT NOT NULL REFERENCES instruments(instrument_id),
    evidence_ref TEXT NOT NULL CHECK (length(trim(evidence_ref)) > 0),
    created_at_utc TEXT NOT NULL,
    record_hash TEXT NOT NULL,
    CHECK (from_id <> to_id)
);

CREATE INDEX idx_instrument_links_from ON instrument_links(from_id);

CREATE TABLE schedule_transitions (
    transition_id INTEGER PRIMARY KEY,
    session_date TEXT NOT NULL,
    step TEXT NOT NULL,
    kind TEXT NOT NULL CHECK (
        kind IN (
            'CLAIMED', 'ATTEMPT_STARTED', 'ATTEMPT_SUCCEEDED', 'ATTEMPT_FAILED',
            'COMPLETED', 'FAILED_FINAL', 'ABANDONED', 'MISSED_WINDOW', 'SKIPPED'
        )
    ),
    attempt_no INTEGER,
    occurred_at_utc TEXT NOT NULL,
    detail_json TEXT NOT NULL,
    record_hash TEXT NOT NULL,
    CHECK ((attempt_no IS NULL) = (kind NOT LIKE 'ATTEMPT_%')),
    CHECK (attempt_no IS NULL OR attempt_no >= 1)
);

CREATE UNIQUE INDEX ux_schedule_claim
    ON schedule_transitions(session_date, step) WHERE kind = 'CLAIMED';
CREATE UNIQUE INDEX ux_schedule_terminal
    ON schedule_transitions(session_date, step)
    WHERE kind IN ('COMPLETED', 'FAILED_FINAL', 'ABANDONED', 'MISSED_WINDOW', 'SKIPPED');
CREATE UNIQUE INDEX ux_schedule_attempt_start
    ON schedule_transitions(session_date, step, attempt_no) WHERE kind = 'ATTEMPT_STARTED';
CREATE UNIQUE INDEX ux_schedule_attempt_outcome
    ON schedule_transitions(session_date, step, attempt_no)
    WHERE kind IN ('ATTEMPT_SUCCEEDED', 'ATTEMPT_FAILED');
CREATE INDEX idx_schedule_session ON schedule_transitions(session_date, step);

CREATE TRIGGER dataset_publications_no_update
BEFORE UPDATE ON dataset_publications
BEGIN
    SELECT RAISE(ABORT, 'dataset_publications is append-only');
END;

CREATE TRIGGER dataset_publications_no_delete
BEFORE DELETE ON dataset_publications
BEGIN
    SELECT RAISE(ABORT, 'dataset_publications is append-only');
END;

CREATE TRIGGER ingest_ledger_no_update
BEFORE UPDATE ON ingest_ledger
BEGIN
    SELECT RAISE(ABORT, 'ingest_ledger is append-only');
END;

CREATE TRIGGER ingest_ledger_no_delete
BEFORE DELETE ON ingest_ledger
BEGIN
    SELECT RAISE(ABORT, 'ingest_ledger is append-only');
END;

CREATE TRIGGER instruments_no_update
BEFORE UPDATE ON instruments
BEGIN
    SELECT RAISE(ABORT, 'instruments is append-only');
END;

CREATE TRIGGER instruments_no_delete
BEFORE DELETE ON instruments
BEGIN
    SELECT RAISE(ABORT, 'instruments is append-only');
END;

CREATE TRIGGER instrument_aliases_no_update
BEFORE UPDATE ON instrument_aliases
BEGIN
    SELECT RAISE(ABORT, 'instrument_aliases is append-only');
END;

CREATE TRIGGER instrument_aliases_no_delete
BEFORE DELETE ON instrument_aliases
BEGIN
    SELECT RAISE(ABORT, 'instrument_aliases is append-only');
END;

CREATE TRIGGER symbol_history_no_update
BEFORE UPDATE ON symbol_history
BEGIN
    SELECT RAISE(ABORT, 'symbol_history is append-only');
END;

CREATE TRIGGER symbol_history_no_delete
BEFORE DELETE ON symbol_history
BEGIN
    SELECT RAISE(ABORT, 'symbol_history is append-only');
END;

CREATE TRIGGER instrument_links_no_update
BEFORE UPDATE ON instrument_links
BEGIN
    SELECT RAISE(ABORT, 'instrument_links is append-only');
END;

CREATE TRIGGER instrument_links_no_delete
BEFORE DELETE ON instrument_links
BEGIN
    SELECT RAISE(ABORT, 'instrument_links is append-only');
END;

CREATE TRIGGER schedule_transitions_no_update
BEFORE UPDATE ON schedule_transitions
BEGIN
    SELECT RAISE(ABORT, 'schedule_transitions is append-only');
END;

CREATE TRIGGER schedule_transitions_no_delete
BEFORE DELETE ON schedule_transitions
BEGIN
    SELECT RAISE(ABORT, 'schedule_transitions is append-only');
END;
