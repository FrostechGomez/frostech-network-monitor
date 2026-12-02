-- Frostech Network Monitor — schema v3 (see fnm/db.py MIGRATIONS for upgrades)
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
    last_login_at  INTEGER,
    last_active_at INTEGER,                   -- last authenticated request (throttled)
    visit_since    INTEGER                    -- "changes since your last visit" start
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
    updated_at     INTEGER NOT NULL,
    hostname          TEXT,                   -- best discovered name (see device_names)
    hostname_source   TEXT,                   -- dhcp|mdns|netbios|dns
    names_checked_at  INTEGER,                -- last time fnm-names looked this device up
    model             TEXT,                   -- from UPnP / mDNS TXT records
    manufacturer      TEXT,                   -- as the device announces itself (UPnP)
    category_source   TEXT,                   -- user|auto|NULL (auto never overrides user)
    category_reason   TEXT,                   -- why auto chose it, e.g. 'mdns:_googlecast._tcp'
    ha_publish        INTEGER,                -- Home Assistant: NULL default, 1 always, 0 never
    os                TEXT,                   -- from DHCP (fnm-dhcp), e.g. 'Android 14', 'Windows'
    web_title         TEXT,                   -- its admin page: <title> or login realm
    web_server        TEXT,                   -- its admin page: Server header
    web_port          INTEGER                 -- port that answered (80, 443 or 8080)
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

-- Host names discovered by fnm-names, one row per device and source.
CREATE TABLE IF NOT EXISTS device_names (
    device_id   INTEGER NOT NULL REFERENCES devices(id) ON DELETE CASCADE,
    source      TEXT NOT NULL CHECK (source IN ('router','dhcp','mdns','netbios','dns')),
    name        TEXT NOT NULL,
    first_seen  INTEGER NOT NULL,
    last_seen   INTEGER NOT NULL,
    PRIMARY KEY (device_id, source)
);

CREATE TABLE IF NOT EXISTS resolver_state (
    id            INTEGER PRIMARY KEY CHECK (id = 1),
    status        TEXT NOT NULL,              -- starting|idle|resolving|disabled|error|stopped
    pid           INTEGER,
    version       TEXT,
    heartbeat_at  INTEGER,
    last_run_at   INTEGER,
    last_run_ms   INTEGER,
    last_resolved INTEGER,
    last_error    TEXT,
    sources       TEXT                        -- JSON list of sources usable on this host
);

-- Services a device announces (mDNS DNS-SD service types, UPnP device type).
CREATE TABLE IF NOT EXISTS device_services (
    device_id  INTEGER NOT NULL REFERENCES devices(id) ON DELETE CASCADE,
    source     TEXT NOT NULL CHECK (source IN ('mdns','ssdp')),
    type       TEXT NOT NULL,                 -- '_ipp._tcp' or 'urn:schemas-upnp-org:device:MediaRenderer:1'
    name       TEXT,                          -- instance / friendly name when known
    last_seen  INTEGER NOT NULL,
    PRIMARY KEY (device_id, source, type)
);

-- Extra MAC addresses of a device (private MACs merged into it). devices.mac
-- stays the primary one; the scanner matches either.
CREATE TABLE IF NOT EXISTS device_macs (
    mac         TEXT PRIMARY KEY,
    device_id   INTEGER NOT NULL REFERENCES devices(id) ON DELETE CASCADE,
    first_seen  INTEGER NOT NULL,
    last_seen   INTEGER NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_device_macs_device ON device_macs(device_id);

-- What fnm-dhcp heard from each MAC when it joined the network (passive, client
-- messages only). Keyed by MAC, not device: the DHCP request usually arrives
-- before the scanner has seen the device.
CREATE TABLE IF NOT EXISTS dhcp_clients (
    mac           TEXT PRIMARY KEY,
    hostname      TEXT,
    vendor_class  TEXT,                       -- option 60
    fingerprint   TEXT,                       -- option 55, "1,3,6,15,…"
    os            TEXT,
    requested_ip  TEXT,
    first_seen    INTEGER NOT NULL,
    last_seen     INTEGER NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_dhcp_clients_seen ON dhcp_clients(last_seen);

-- What the home router says about each client (optional, fnm.router; read only).
CREATE TABLE IF NOT EXISTS router_clients (
    mac           TEXT PRIMARY KEY,
    ip            TEXT,
    hostname      TEXT,                       -- what the device sent
    label         TEXT,                       -- what a person called it in the router
    interface     TEXT,                       -- wifi | wired
    ssid          TEXT,
    active        INTEGER,
    first_seen    INTEGER NOT NULL,
    last_seen     INTEGER NOT NULL
);

-- Connection history: one row per stretch of time a device answered scans.
-- Opened when a device appears or comes back, closed with its last answer
-- when it goes offline. While open, devices.last_seen is its end so far.
CREATE TABLE IF NOT EXISTS connections (
    id          INTEGER PRIMARY KEY,
    device_id   INTEGER NOT NULL REFERENCES devices(id) ON DELETE CASCADE,
    started_at  INTEGER NOT NULL,
    ended_at    INTEGER                       -- NULL while the device is connected
);
CREATE INDEX IF NOT EXISTS idx_connections_device ON connections(device_id, started_at);
CREATE INDEX IF NOT EXISTS idx_connections_open ON connections(device_id) WHERE ended_at IS NULL;
