# Autonomous DevOps Assistant

A minimal, extensible skeleton for an autonomous DevOps assistant with:
- CLI entrypoint
- Config via environment variables
- Auth scaffolding (JWT)
- Agent graph (stub)
- MCP servers (stubs) for observability, git, databases, k8s, incidents

## Quickstart

1. Create and activate a virtual environment

```powershell
# Windows PowerShell
python -m venv .venv; .\.venv\Scripts\Activate.ps1
```

2. Install dependencies

```powershell
pip install -e .[dev]
```

3. Copy environment file

```powershell
Copy-Item .env.example .env
```

4. Run the CLI

```powershell
python -m src.main --help
```

## Structure

See `src/` for modules:
- `config.py` — loads env
- `main.py` — Typer CLI and FastAPI app bootstrap hooks
- `auth/` — JWT helpers
- `agent/` — graph and tool registry
- `mcp_servers/` — MCP servers stubs

## License
MIT
