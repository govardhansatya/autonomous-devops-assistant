"""Log Analysis MCP Server - reads mock_data/logs."""
from pathlib import Path
import re
from mcp.server.fastmcp import FastMCP
from src.setup_data import ensure_mock_data

mcp = FastMCP("LogAnalysisServer")
paths = ensure_mock_data()
LOGS = Path(paths["logs_dir"])

@mcp.tool()
def tail_log(file: str = "app.log", lines: int = 50) -> str:
    """Tail the last N lines from a log file."""
    p = LOGS / file
    if not p.exists():
        return f"Log file not found: {p}"
    data = p.read_text(errors="ignore").splitlines()
    return "\n".join(data[-lines:])

@mcp.tool()
def grep_logs(pattern: str, file: str = "app.log") -> str:
    """Search log for a regex pattern and return matching lines."""
    p = LOGS / file
    if not p.exists():
        return f"Log file not found: {p}"
    rx = re.compile(pattern, re.IGNORECASE)
    matches = [ln for ln in p.read_text(errors="ignore").splitlines() if rx.search(ln)]
    return "\n".join(matches[:200]) or "No matches"

if __name__ == "__main__":
    mcp.run()
