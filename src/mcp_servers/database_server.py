"""Database MCP Server - SQLite-backed."""
import sqlite3
from pathlib import Path
from mcp.server.fastmcp import FastMCP
from src.setup_data import ensure_mock_data

mcp = FastMCP("DatabaseServer")
paths = ensure_mock_data()
DB_PATH = Path(paths["db_path"])

def _ensure_schema():
    with sqlite3.connect(DB_PATH) as conn:
        cur = conn.cursor()
        cur.execute("CREATE TABLE IF NOT EXISTS events (id INTEGER PRIMARY KEY, kind TEXT, message TEXT, ts TEXT)")
        conn.commit()

@mcp.tool()
def query(sql: str = "SELECT id, kind, message, ts FROM events ORDER BY id DESC LIMIT 5") -> str:
    """Run a read-only SQL query against the SQLite database."""
    _ensure_schema()
    with sqlite3.connect(DB_PATH) as conn:
        cur = conn.cursor()
        cur.execute(sql)
        rows = cur.fetchall()
    hdr = "id | kind | message | ts"
    lines = [hdr] + [" | ".join(map(str, r)) for r in rows]
    return "\n".join(lines)

@mcp.tool()
def insert_event(kind: str, message: str) -> str:
    """Insert an event."""
    _ensure_schema()
    with sqlite3.connect(DB_PATH) as conn:
        cur = conn.cursor()
        cur.execute("INSERT INTO events (kind, message, ts) VALUES (?, ?, datetime('now'))", (kind, message))
        conn.commit()
        rid = cur.lastrowid
    return f"Inserted event id={rid}"

if __name__ == "__main__":
    mcp.run()
