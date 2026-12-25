"""SQLite storage: relational objects, atomic commits and durable JSON snapshots."""
import sqlite3, os
from pathlib import Path
DB_FILE=os.environ.get('QINGHE_DB','/app/data/qinghe.db')
def connection():
    path=Path(DB_FILE); path.parent.mkdir(parents=True,exist_ok=True)
    conn=sqlite3.connect(str(path),timeout=20,check_same_thread=False)
    conn.row_factory=sqlite3.Row
    conn.execute('PRAGMA foreign_keys=ON')
    conn.execute('PRAGMA busy_timeout=20000')
    return conn

def initialize():
    with connection() as db:
        db.executescript("""
        CREATE TABLE IF NOT EXISTS datasets(id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL UNIQUE, event TEXT NOT NULL, created_at TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS observations(id INTEGER PRIMARY KEY AUTOINCREMENT, dataset_id INTEGER NOT NULL REFERENCES datasets(id), seq INTEGER NOT NULL, time TEXT NOT NULL, payload TEXT NOT NULL, flags TEXT NOT NULL, UNIQUE(dataset_id,seq));
        CREATE TABLE IF NOT EXISTS schemes(id INTEGER PRIMARY KEY AUTOINCREMENT,name TEXT NOT NULL UNIQUE,active_version INTEGER);
        CREATE TABLE IF NOT EXISTS scheme_versions(id INTEGER PRIMARY KEY AUTOINCREMENT, scheme_id INTEGER NOT NULL REFERENCES schemes(id), version INTEGER NOT NULL, params TEXT NOT NULL, created_at TEXT NOT NULL, UNIQUE(scheme_id,version));
        CREATE TABLE IF NOT EXISTS forecasts(id TEXT PRIMARY KEY, dataset_id INTEGER NOT NULL REFERENCES datasets(id), version_id INTEGER NOT NULL REFERENCES scheme_versions(id), status TEXT NOT NULL, created_at TEXT NOT NULL, finished_at TEXT, metrics TEXT, points TEXT, snapshot TEXT NOT NULL, error TEXT);
        CREATE TABLE IF NOT EXISTS audit(id INTEGER PRIMARY KEY AUTOINCREMENT, at TEXT NOT NULL, action TEXT NOT NULL, resource TEXT NOT NULL, details TEXT NOT NULL);
        """)
