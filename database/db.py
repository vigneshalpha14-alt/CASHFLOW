import os
import sqlite3
from flask import current_app, g


def get_db_path() -> str:
    """Resolve the active SQLite database path from Flask config or default."""
    try:
        return current_app.config["DATABASE_PATH"]
    except RuntimeError:
        from config import Config
        return Config.DATABASE_PATH


def create_connection(db_path: str | None = None) -> sqlite3.Connection:
    """Create a configured SQLite connection with row factory and foreign keys."""
    path = db_path or get_db_path()
    conn = sqlite3.connect(path, detect_types=sqlite3.PARSE_DECLTYPES, timeout=15.0)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    conn.execute("PRAGMA journal_mode = WAL;")
    return conn


def get_db() -> sqlite3.Connection:
    """Return the per-request SQLite connection stored on Flask's g."""
    if "db" not in g:
        g.db = create_connection()
    return g.db


def close_db(e=None) -> None:
    """Close the per-request SQLite connection at teardown."""
    db = g.pop("db", None)
    if db is not None:
        db.close()


def init_db(db_path: str | None = None) -> None:
    """Initialize all database tables and indexes from schema.sql."""
    schema_path = os.path.join(os.path.dirname(__file__), "schema.sql")
    with open(schema_path, "r", encoding="utf-8") as f:
        schema_sql = f.read()

    conn = create_connection(db_path)
    try:
        conn.executescript(schema_sql)
        conn.commit()
    finally:
        conn.close()


def init_app(app) -> None:
    """Register database teardown hooks with the Flask application."""
    app.teardown_appcontext(close_db)
