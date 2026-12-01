"""PostgreSQL database: incidents, service logs and translations (demo data)."""
import os

import psycopg
from psycopg.rows import dict_row

# Matches docker-compose.yml; override with DATABASE_URL.
DEFAULT_URL = "postgresql://agent:agent@localhost:5433/globalization"

SCHEMA = """
CREATE TABLE IF NOT EXISTS incidents (
    id SERIAL PRIMARY KEY,
    title TEXT NOT NULL,
    service TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'open'
);
CREATE TABLE IF NOT EXISTS logs (
    id SERIAL PRIMARY KEY,
    service TEXT NOT NULL,
    level TEXT NOT NULL,
    message TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS translations (
    key TEXT NOT NULL,
    locale TEXT NOT NULL,
    text TEXT NOT NULL,
    PRIMARY KEY (key, locale)
);
"""

SEED = [
    ("INSERT INTO incidents (title, service) VALUES (%s, %s)",
     [("Invoice PDF shows wrong date format for de-DE", "invoice-service"),
      ("Checkout button label missing in fr-FR", "checkout-ui")]),
    ("INSERT INTO logs (service, level, message) VALUES (%s, %s, %s)",
     [("invoice-service", "ERROR", "DateFormatter: locale 'de-DE' not found, falling back to 'en-US'"),
      ("invoice-service", "INFO", "Generated invoice 4711"),
      ("checkout-ui", "WARN", "Missing translation key 'checkout.button' for locale 'fr-FR'")]),
    ("INSERT INTO translations (key, locale, text) VALUES (%s, %s, %s)",
     [("checkout.button", "en-US", "Pay now"),
      ("checkout.button", "de-DE", "Jetzt bezahlen")]),
]


def connect(url: str | None = None) -> psycopg.Connection:
    """Open the database, create the tables and seed demo data if it is empty."""
    # autocommit: a failed query can't leave the connection in an aborted transaction
    conn = psycopg.connect(url or os.getenv("DATABASE_URL", DEFAULT_URL), row_factory=dict_row, autocommit=True,
                           connect_timeout=5)
    conn.execute(SCHEMA)
    if conn.execute("SELECT COUNT(*) AS n FROM incidents").fetchone()["n"] == 0:
        with conn.transaction(), conn.cursor() as cur:
            for sql, rows in SEED:
                cur.executemany(sql, rows)
    return conn


def reset(conn: psycopg.Connection) -> None:
    """Drop all tables. The next connect() recreates them with fresh demo data."""
    conn.execute("DROP TABLE IF EXISTS incidents, logs, translations")
