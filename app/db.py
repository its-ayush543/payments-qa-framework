"""SQLite data layer for the demo payments service."""
import sqlite3
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS accounts (
    id TEXT PRIMARY KEY,
    holder TEXT NOT NULL,
    balance_paise INTEGER NOT NULL CHECK (balance_paise >= 0)
);
CREATE TABLE IF NOT EXISTS payments (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    idempotency_key TEXT NOT NULL UNIQUE,
    from_account TEXT NOT NULL REFERENCES accounts(id),
    to_account TEXT NOT NULL REFERENCES accounts(id),
    amount_paise INTEGER NOT NULL CHECK (amount_paise > 0),
    method TEXT NOT NULL,
    status TEXT NOT NULL
);
"""

SEED_ACCOUNTS = [
    ("ACC-1001", "Asha Verma", 5_000_000),   # Rs 50,000.00
    ("ACC-1002", "Rohan Gupta", 1_000_000),  # Rs 10,000.00
    ("ACC-1003", "Meera Iyer", 0),
]


def connect(path: str | Path) -> sqlite3.Connection:
    conn = sqlite3.connect(path, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db(conn: sqlite3.Connection) -> None:
    conn.executescript(SCHEMA)
    conn.execute("DELETE FROM payments")
    conn.execute("DELETE FROM accounts")
    conn.executemany("INSERT INTO accounts VALUES (?, ?, ?)", SEED_ACCOUNTS)
    conn.commit()
