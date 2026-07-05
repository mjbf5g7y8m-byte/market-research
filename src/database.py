import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path

DB_PATH = Path(__file__).parent.parent / "data" / "tracker.db"

SCHEMA = """
CREATE TABLE IF NOT EXISTS companies (
    ticker TEXT PRIMARY KEY,
    name TEXT,
    exchange_code TEXT,
    country TEXT,
    sector TEXT,
    industry TEXT,
    currency TEXT,
    price REAL,
    market_cap REAL,
    pe REAL,
    pb REAL,
    dividend_yield REAL,
    roe REAL,
    debt_to_equity REAL,
    profit_margin REAL,
    revenue_growth REAL,
    score INTEGER DEFAULT 0,
    watched INTEGER DEFAULT 0,
    notes TEXT,
    updated_at TEXT
);

CREATE TABLE IF NOT EXISTS price_history (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ticker TEXT,
    date TEXT,
    close REAL,
    volume REAL,
    UNIQUE(ticker, date)
);

CREATE TABLE IF NOT EXISTS meta (
    key TEXT PRIMARY KEY,
    value TEXT
);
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


def upsert_company(data: dict):
    data["updated_at"] = datetime.now(timezone.utc).isoformat()
    cols = list(data.keys())
    placeholders = ", ".join("?" * len(cols))
    updates = ", ".join(f"{c}=excluded.{c}" for c in cols if c != "ticker")
    sql = f"""
        INSERT INTO companies ({", ".join(cols)})
        VALUES ({placeholders})
        ON CONFLICT(ticker) DO UPDATE SET {updates}
    """
    with get_db() as conn:
        conn.execute(sql, [data[c] for c in cols])


def get_all_companies():
    with get_db() as conn:
        rows = conn.execute(
            "SELECT * FROM companies ORDER BY score DESC, name ASC"
        ).fetchall()
        return [dict(r) for r in rows]


def get_company(ticker: str):
    with get_db() as conn:
        row = conn.execute(
            "SELECT * FROM companies WHERE ticker = ?", (ticker,)
        ).fetchone()
        return dict(row) if row else None


def toggle_watch(ticker: str) -> bool:
    with get_db() as conn:
        row = conn.execute(
            "SELECT watched FROM companies WHERE ticker = ?", (ticker,)
        ).fetchone()
        if not row:
            return False
        new_val = 0 if row["watched"] else 1
        conn.execute(
            "UPDATE companies SET watched = ? WHERE ticker = ?",
            (new_val, ticker),
        )
        return bool(new_val)


def get_stats():
    with get_db() as conn:
        total = conn.execute("SELECT COUNT(*) FROM companies").fetchone()[0]
        bargains = conn.execute(
            "SELECT COUNT(*) FROM companies WHERE score >= 60"
        ).fetchone()[0]
        watched = conn.execute(
            "SELECT COUNT(*) FROM companies WHERE watched = 1"
        ).fetchone()[0]
        exchanges = conn.execute(
            "SELECT COUNT(DISTINCT exchange_code) FROM companies"
        ).fetchone()[0]
        last = conn.execute(
            "SELECT value FROM meta WHERE key = 'last_refresh'"
        ).fetchone()
        return {
            "total": total,
            "bargains": bargains,
            "watched": watched,
            "exchanges": exchanges,
            "last_updated": last[0] if last else None,
        }


def set_meta(key: str, value: str):
    with get_db() as conn:
        conn.execute(
            "INSERT INTO meta (key, value) VALUES (?, ?) "
            "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
            (key, value),
        )
