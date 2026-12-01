-- Frostech Network Monitor — schema v1
-- All timestamps are UTC epoch seconds (INTEGER).

CREATE TABLE IF NOT EXISTS meta (
    key   TEXT PRIMARY KEY,
    value TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS users (
    id             INTEGER PRIMARY KEY,
    username       TEXT NOT NULL UNIQUE COLLATE NOCASE,
    password_hash  TEXT NOT NULL,
    created_at     INTEGER NOT NULL,
    last_login_at  INTEGER
);

CREATE TABLE IF NOT EXISTS sessions (
    token_hash    TEXT PRIMARY KEY,           -- sha256(token); raw token only lives in the cookie
    user_id       INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    csrf_token    TEXT NOT NULL,
    created_at    INTEGER NOT NULL,
    expires_at    INTEGER NOT NULL,
    last_seen_at  INTEGER NOT NULL,
    ip            TEXT,
    user_agent    TEXT
);

CREATE TABLE IF NOT EXISTS devices (
    id             INTEGER PRIMARY KEY,
    mac            TEXT NOT NULL UNIQUE,      -- lowercase aa:bb:cc:dd:ee:ff
    name           TEXT,
    ip             TEXT,
    vendor         TEXT,
    category       TEXT NOT NULL DEFAULT 'unknown',
    owner          TEXT,
    icon           TEXT NOT NULL DEFAULT 'auto',
    notes          TEXT,
    first_seen     INTEGER NOT NULL,
    last_seen      INTEGER NOT NULL,
    presence       TEXT NOT NULL DEFAULT 'online' CHECK (presence IN ('online','offline','unknown')),
    trust          TEXT NOT NULL DEFAULT 'pending' CHECK (trust IN ('pending','approved','suspicious')),
    is_random_mac  INTEGER NOT NULL DEFAULT 0,
    missed_scans   INTEGER NOT NULL DEFAULT 0,
    notify         TEXT NOT NULL DEFAULT 'default' CHECK (notify IN ('default','all','none')),
    created_at     INTEGER NOT NULL,
    updated_at     INTEGER NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_devices_trust ON devices(trust);
CREATE INDEX IF NOT EXISTS idx_devices_presence ON devices(presence);

CREATE TABLE IF NOT EXISTS ip_history (
    id          INTEGER PRIMARY KEY,
    device_id   INTEGER NOT NULL REFERENCES devices(id) ON DELETE CASCADE,
    ip          TEXT NOT NULL,
    first_seen  INTEGER NOT NULL,
    last_seen   INTEGER NOT NULL,
    UNIQUE (device_id, ip)
);

CREATE TABLE IF NOT EXISTS events (
    id         INTEGER PRIMARY KEY,
    ts         INTEGER NOT NULL,
    type       TEXT NOT NULL,
    severity   TEXT NOT NULL DEFAULT 'info' CHECK (severity IN ('info','notice','warning','error')),
    device_id  INTEGER REFERENCES devices(id) ON DELETE SET NULL,
    actor      TEXT,                          -- 'scanner', 'system', 'user:<name>', 'telegram:<id>'
    data       TEXT,                          -- JSON
    notified   INTEGER NOT NULL DEFAULT 0     -- 0 pending, 1 sent, 2 skipped
);
CREATE INDEX IF NOT EXISTS idx_events_ts ON events(ts);
CREATE INDEX IF NOT EXISTS idx_events_device ON events(device_id, ts);
CREATE INDEX IF NOT EXISTS idx_events_notified ON events(notified);

CREATE TABLE IF NOT EXISTS scan_runs (
    id             INTEGER PRIMARY KEY,
    started_at     INTEGER NOT NULL,
    finished_at    INTEGER,
    status         TEXT NOT NULL CHECK (status IN ('running','ok','error','timeout')),
    trigger        TEXT NOT NULL DEFAULT 'schedule',
    iface          TEXT,
    cidr           TEXT,
    devices_found  INTEGER NOT NULL DEFAULT 0,
    new_devices    INTEGER NOT NULL DEFAULT 0,
    duration_ms    INTEGER,
    error          TEXT
);
CREATE INDEX IF NOT EXISTS idx_scan_runs_started ON scan_runs(started_at);

CREATE TABLE IF NOT EXISTS scan_requests (
    id            INTEGER PRIMARY KEY,
    requested_at  INTEGER NOT NULL,
    requested_by  TEXT,
    picked_at     INTEGER
);

CREATE TABLE IF NOT EXISTS settings (
    key    TEXT PRIMARY KEY,
    value  TEXT NOT NULL                      -- JSON
);

CREATE TABLE IF NOT EXISTS scanner_state (
    id            INTEGER PRIMARY KEY CHECK (id = 1),
    status        TEXT NOT NULL,              -- starting|idle|scanning|error|stopped
    pid           INTEGER,
    version       TEXT,
    simulation    INTEGER NOT NULL DEFAULT 0,
    heartbeat_at  INTEGER,
    next_scan_at  INTEGER,
    last_ok_at    INTEGER,
    last_error    TEXT,
    iface         TEXT,
    cidr          TEXT
);

CREATE TABLE IF NOT EXISTS login_attempts (
    id       INTEGER PRIMARY KEY,
    ts       INTEGER NOT NULL,
    ip       TEXT NOT NULL,
    username TEXT
);
CREATE INDEX IF NOT EXISTS idx_login_attempts ON login_attempts(ip, ts);
