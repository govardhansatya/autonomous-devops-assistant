"""Incident MCP Server - manages mock incidents.json."""
from pathlib import Path
import json
from mcp.server.fastmcp import FastMCP
from src.setup_data import ensure_mock_data

mcp = FastMCP("IncidentServer")
paths = ensure_mock_data()
INC_PATH = Path(paths["incidents_path"])

def _load() -> list[dict]:
    try:
        return json.loads(INC_PATH.read_text())
    except Exception:
        return []

def _save(items: list[dict]):
    INC_PATH.write_text(json.dumps(items, indent=2))

@mcp.tool()
def list_incidents(severity: str = "all") -> str:
    """List incidents filtered by severity (all/high/medium/low)."""
    items = _load()
    if severity != "all":
        items = [i for i in items if i.get("severity") == severity]
    return json.dumps(items, indent=2)

@mcp.tool()
def create_incident(title: str, severity: str = "medium") -> str:
    """Create a new incident."""
    items = _load()
    new_id = f"INC-{len(items)+1:04d}"
    items.append({"id": new_id, "title": title, "severity": severity, "status": "open"})
    _save(items)
    return f"Created {new_id}"

if __name__ == "__main__":
    mcp.run()
