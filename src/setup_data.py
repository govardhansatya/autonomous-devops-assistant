from __future__ import annotations
from pathlib import Path
import json
import sqlite3
from datetime import datetime, timezone

def ensure_mock_data(base: Path | None = None) -> dict:
    root = Path(base) if base else Path(__file__).resolve().parents[1]
    data_dir = root / "mock_data"
    data_dir.mkdir(parents=True, exist_ok=True)

    # DB
    db_path = data_dir / "mock.db"
    with sqlite3.connect(db_path) as conn:
        cur = conn.cursor()
        cur.execute("CREATE TABLE IF NOT EXISTS events (id INTEGER PRIMARY KEY, kind TEXT, message TEXT, ts TEXT)")
        cur.execute("SELECT COUNT(*) FROM events")
        if cur.fetchone()[0] == 0:
            cur.executemany(
                "INSERT INTO events (kind, message, ts) VALUES (?, ?, ?)",
                [
                    ("error", "DB connection timeout", datetime.now(timezone.utc).isoformat()),
                    ("warn", "High CPU usage detected", datetime.now(timezone.utc).isoformat()),
                ],
            )
        conn.commit()

    # Logs
    logs_dir = data_dir / "logs"
    logs_dir.mkdir(exist_ok=True)
    sample_log = logs_dir / "app.log"
    if not sample_log.exists():
        sample_log.write_text(
            "[INFO] Service started\n[WARN] Latency high\n[ERROR] DB connection timeout\n",
            encoding="utf-8",
        )

    # Incidents
    incidents_file = data_dir / "incidents.json"
    if not incidents_file.exists():
        incidents_file.write_text(
            json.dumps(
                [
                    {"id": 1, "severity": "high", "title": "DB outage", "status": "open"},
                    {"id": 2, "severity": "medium", "title": "CPU spike", "status": "monitoring"},
                ],
                indent=2,
            ),
            encoding="utf-8",
        )

    # Mock repo (no git needed)
    repo_dir = data_dir / "mock_repo"
    repo_dir.mkdir(exist_ok=True)
    commits = repo_dir / "commits.json"
    if not commits.exists():
        commits.write_text(
            json.dumps(
                [
                    {"hash": "a1b2c3d4", "author": "dev", "message": "init repo", "ts": datetime.now(timezone.utc).isoformat()},
                    {"hash": "e5f6a7b8", "author": "dev", "message": "add logs", "ts": datetime.now(timezone.utc).isoformat()},
                ],
                indent=2,
            ),
            encoding="utf-8",
        )
    branches = repo_dir / "branches.json"
    if not branches.exists():
        branches.write_text(json.dumps({"current": "main", "branches": ["main"]}, indent=2), encoding="utf-8")

    # Git repo registry seed (for real git CLI integration)
    repos_registry = data_dir / "repos.json"
    if not repos_registry.exists():
        repos_registry.write_text(json.dumps({"default": None, "repos": {}}, indent=2), encoding="utf-8")

    return {
        "data_dir": str(data_dir),
        "db_path": str(db_path),
        "logs_dir": str(logs_dir),
        "repo_dir": str(repo_dir),
        "incidents_file": str(incidents_file),
    }