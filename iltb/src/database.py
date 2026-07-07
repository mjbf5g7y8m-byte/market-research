import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path

DB_PATH = Path(__file__).parent.parent / "data" / "iltb.db"

SCHEMA = """
CREATE TABLE IF NOT EXISTS guests (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT UNIQUE NOT NULL,
    normalized_name TEXT,
    firm TEXT,
    guest_type TEXT,
    sec_cik TEXT,
    episode_count INTEGER DEFAULT 0,
    first_appearance TEXT,
    last_appearance TEXT,
    watched INTEGER DEFAULT 0,
    notes TEXT,
    created_at TEXT,
    updated_at TEXT
);

CREATE TABLE IF NOT EXISTS episodes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    episode_number INTEGER,
    title TEXT NOT NULL,
    guest_names TEXT,
    published_at TEXT,
    link TEXT UNIQUE,
    description TEXT,
    imported_at TEXT
);

CREATE TABLE IF NOT EXISTS guest_episodes (
    guest_id INTEGER,
    episode_id INTEGER,
    PRIMARY KEY (guest_id, episode_id),
    FOREIGN KEY (guest_id) REFERENCES guests(id),
    FOREIGN KEY (episode_id) REFERENCES episodes(id)
);

CREATE TABLE IF NOT EXISTS activities (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    guest_id INTEGER,
    activity_type TEXT NOT NULL,
    title TEXT NOT NULL,
    url TEXT,
    summary TEXT,
    source TEXT,
    published_at TEXT,
    detected_at TEXT,
    is_new INTEGER DEFAULT 1,
    metadata TEXT,
    UNIQUE(guest_id, activity_type, url),
    FOREIGN KEY (guest_id) REFERENCES guests(id)
);

CREATE TABLE IF NOT EXISTS scan_log (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    scan_type TEXT,
    started_at TEXT,
    finished_at TEXT,
    items_found INTEGER DEFAULT 0,
    status TEXT,
    details TEXT
);

CREATE INDEX IF NOT EXISTS idx_activities_detected ON activities(detected_at);
CREATE INDEX IF NOT EXISTS idx_activities_guest ON activities(guest_id);
CREATE INDEX IF NOT EXISTS idx_activities_new ON activities(is_new);
"""


def init_db():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    with get_db() as conn:
        conn.executescript(SCHEMA)


@contextmanager
def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()


def now_iso():
    return datetime.now(timezone.utc).isoformat()
