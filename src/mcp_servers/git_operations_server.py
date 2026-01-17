"""Git Operations MCP Server - real repo operations using local git if available.

This server reads a shared repo registry file at mock_data/repos.json and exposes tools
that operate on the selected repository via the system git executable. If git is not
available on the PATH, tools return a helpful error instead of crashing.
"""
from pathlib import Path
import json
import shutil
import subprocess
from mcp.server.fastmcp import FastMCP
from src.setup_data import ensure_mock_data

mcp = FastMCP("GitOperationsServer")
paths = ensure_mock_data()
DATA_DIR = Path(paths["data_dir"]) if "data_dir" in paths else Path(paths["repo_dir"]).parents[1]
REGISTRY = DATA_DIR / "repos.json"

def _load_registry() -> dict:
    if REGISTRY.exists():
        try:
            return json.loads(REGISTRY.read_text(encoding="utf-8"))
        except Exception:
            pass
    # default structure
    return {"default": None, "repos": {}}

def _save_registry(obj: dict) -> None:
    REGISTRY.write_text(json.dumps(obj, indent=2), encoding="utf-8")

def _git_available() -> bool:
    return shutil.which("git") is not None

def _repo_path(name_or_path: str | None) -> Path:
    reg = _load_registry()
    if not name_or_path:
        name_or_path = reg.get("default")
    if not name_or_path:
        raise ValueError("No repo provided and no default repo configured. Use link_repo first.")
    # If key exists in registry, map to path; else treat as path
    repo_map: dict = reg.get("repos", {})
    path_str = repo_map.get(name_or_path, name_or_path)
    p = Path(path_str)
    if not p.exists():
        raise FileNotFoundError(f"Repository path not found: {p}")
    if not (p / ".git").exists():
        raise ValueError(f"Path is not a git repository (missing .git): {p}")
    return p

def _run_git(repo: Path, *args: str) -> str:
    if not _git_available():
        return "git is not installed or not on PATH. Please install Git from https://git-scm.com/downloads"
    cp = subprocess.run(["git", *args], cwd=str(repo), capture_output=True, text=True)
    if cp.returncode != 0:
        return cp.stderr.strip() or f"git {' '.join(args)} failed with code {cp.returncode}"
    return cp.stdout.strip()

@mcp.tool()
def link_repo(name: str, path: str, set_default: bool = True) -> str:
    """Link an existing local git repository by absolute path under a friendly name.
    Returns the registry entry. Example: link_repo(name="platform", path="D:/code/platform")."""
    p = Path(path)
    if not p.exists():
        return f"Path does not exist: {p}"
    if not (p / ".git").exists():
        return f"Path is not a git repo (missing .git): {p}"
    reg = _load_registry()
    reg.setdefault("repos", {})[name] = str(p)
    if set_default:
        reg["default"] = name
    _save_registry(reg)
    return json.dumps({"name": name, "path": str(p), "default": reg.get("default") == name}, indent=2)

@mcp.tool()
def list_repos() -> str:
    """List all linked repositories from the shared registry."""
    reg = _load_registry()
    return json.dumps(reg, indent=2)

@mcp.tool()
def set_default_repo(name: str) -> str:
    """Set the default repository by name."""
    reg = _load_registry()
    if name not in reg.get("repos", {}):
        return f"Unknown repo name: {name}"
    reg["default"] = name
    _save_registry(reg)
    return f"Default repository set to {name}"

@mcp.tool()
def status(repo: str | None = None) -> str:
    """Show git status for the selected repository."""
    try:
        r = _repo_path(repo)
        return _run_git(r, "status", "--short", "--branch")
    except Exception as e:
        return f"Error: {e}"

@mcp.tool()
def recent_commits(repo: str | None = None, n: int = 5) -> str:
    """Show last N commits (on current branch)."""
    try:
        r = _repo_path(repo)
        return _run_git(r, "--no-pager", "log", f"-n{n}", "--oneline", "--decorate")
    except Exception as e:
        return f"Error: {e}"

@mcp.tool()
def list_branches(repo: str | None = None) -> str:
    """List local branches."""
    try:
        r = _repo_path(repo)
        return _run_git(r, "branch", "--list")
    except Exception as e:
        return f"Error: {e}"

@mcp.tool()
def checkout_branch(repo: str | None = None, name: str = "main") -> str:
    """Checkout an existing branch."""
    try:
        r = _repo_path(repo)
        return _run_git(r, "checkout", name)
    except Exception as e:
        return f"Error: {e}"

@mcp.tool()
def create_branch(repo: str | None = None, name: str = "feature/demo") -> str:
    """Create and switch to a new branch from current HEAD."""
    try:
        r = _repo_path(repo)
        out = _run_git(r, "checkout", "-b", name)
        return out or f"Created and switched to {name}"
    except Exception as e:
        return f"Error: {e}"

@mcp.tool()
def fetch(repo: str | None = None, remote: str = "origin") -> str:
    """Fetch updates from remote."""
    try:
        r = _repo_path(repo)
        return _run_git(r, "fetch", remote)
    except Exception as e:
        return f"Error: {e}"

@mcp.tool()
def pull(repo: str | None = None, remote: str = "origin", branch: str | None = None) -> str:
    """Pull latest changes from remote branch."""
    try:
        r = _repo_path(repo)
        args = ["pull", remote]
        if branch:
            args.append(branch)
        return _run_git(r, *args)
    except Exception as e:
        return f"Error: {e}"

@mcp.tool()
def diff(repo: str | None = None, ref: str = "HEAD~1..HEAD") -> str:
    """Show diff for the given ref range (e.g., HEAD~1..HEAD)."""
    try:
        r = _repo_path(repo)
        return _run_git(r, "--no-pager", "diff", ref)
    except Exception as e:
        return f"Error: {e}"

if __name__ == "__main__":
    mcp.run()
