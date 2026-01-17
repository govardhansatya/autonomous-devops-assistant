"""FastAPI Host Application - The MCP Host that users interact with."""
from __future__ import annotations
from typing import Annotated
import logging

from fastapi import FastAPI, HTTPException, Depends, status
from fastapi.security import OAuth2PasswordRequestForm
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import RedirectResponse, JSONResponse, Response
import sqlite3
from pydantic import BaseModel
from langchain_core.messages import HumanMessage

from src.config import settings
from src.auth.models import UserCreate, Token, UserInDB
from src.auth.handler import create_access_token, get_current_user, USERS_DB
from src.auth.security import get_password_hash, verify_password
from src.agent.mcp_manager import MCPManager
from src.agent.graph import create_agent_graph
from src.setup_data import ensure_mock_data

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# ---------- App ----------
app = FastAPI(title=settings.APP_NAME, version=settings.APP_VERSION)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

app.mount("/static", StaticFiles(directory="src/static"), name="static")

# ---------- Globals ----------
mcp_manager: MCPManager | None = None
agent_graph = None

# ---------- Models ----------
class ChatRequest(BaseModel):
    prompt: str
    user_id: str | None = None

# ---------- Models: Git ----------
class GitLinkRepoRequest(BaseModel):
    name: str
    path: str
    set_default: bool = True

# ---------- Root/UI ----------
@app.get("/")
async def root():
    return RedirectResponse(url="/static/index.html")

@app.get("/favicon.ico")
async def favicon():
    return Response(status_code=204)

@app.get("/debug/db-sqlite")
async def debug_db_sqlite():
    try:
        info = ensure_mock_data()
        dbp = info["db_path"]
        with sqlite3.connect(dbp) as conn:
            cur = conn.cursor()
            cur.execute("CREATE TABLE IF NOT EXISTS events (id INTEGER PRIMARY KEY, kind TEXT, message TEXT, ts TEXT)")
            cur.execute("SELECT COUNT(*) FROM events")
            count = cur.fetchone()[0]
        return {"db_path": dbp, "events_count": count, "status": "ok"}
    except Exception as e:
        logger.error(f"DB check failed: {e}")
        raise HTTPException(500, detail=str(e))

@app.get("/debug/db-mcp")
async def debug_db_mcp():
    try:
        global mcp_manager
        if not mcp_manager or "database" not in mcp_manager.sessions:
            raise HTTPException(503, "Database MCP not connected")
        session = mcp_manager.sessions["database"]
        res = await session.call_tool("query", {})
        try:
            text = res.content[0].text
        except Exception:
            text = str(res)
        return {"result": text, "status": "ok"}
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"MCP DB check failed: {e}")
        raise HTTPException(500, detail=str(e))

# ---------- Routes: Health ----------
@app.get("/health")
async def health():
    return {
        "status": "ok",
        "app": settings.APP_NAME,
        "version": settings.APP_VERSION,
        "mcp_connected": mcp_manager is not None,
        "agent_ready": agent_graph is not None,
    }

@app.get("/tools")
async def list_tools():
    """List available MCP tools by server. Errors are captured per server."""
    global mcp_manager
    if not mcp_manager:
        return {"servers": [], "tools_by_server": []}
    tools_by_server = []
    for name, session in mcp_manager.sessions.items():
        try:
            try:
                tr = await session.list_tools()
            except TypeError:
                tr = await session.list_tools({})
            names = [getattr(t, "name", "<unnamed>") for t in getattr(tr, "tools", []) or []]
            tools_by_server.append({"server": name, "tools": names})
        except Exception as e:
            tools_by_server.append({"server": name, "error": str(e)})
    return {"servers": list(mcp_manager.sessions.keys()), "tools_by_server": tools_by_server}

# ---------- Routes: Git MCP wrappers ----------
def _git_session():
    global mcp_manager
    if not mcp_manager:
        raise HTTPException(503, detail="MCP manager not initialized")
    sess = mcp_manager.sessions.get("git_operations")
    if not sess:
        raise HTTPException(503, detail="git_operations MCP server not connected")
    return sess

@app.post("/git/link")
async def git_link(req: GitLinkRepoRequest):
    sess = _git_session()
    try:
        res = await sess.call_tool("link_repo", {"name": req.name, "path": req.path, "set_default": req.set_default})
        text = getattr(res.content[0], "text", str(res)) if getattr(res, "content", None) else str(res)
        return {"result": text}
    except Exception as e:
        raise HTTPException(500, detail=str(e))

@app.get("/git/list")
async def git_list():
    sess = _git_session()
    try:
        res = await sess.call_tool("list_repos", {})
        text = getattr(res.content[0], "text", str(res)) if getattr(res, "content", None) else str(res)
        return {"result": text}
    except Exception as e:
        raise HTTPException(500, detail=str(e))

@app.get("/git/status")
async def git_status(repo: str | None = None):
    sess = _git_session()
    try:
        res = await sess.call_tool("status", {"repo": repo} if repo else {})
        text = getattr(res.content[0], "text", str(res)) if getattr(res, "content", None) else str(res)
        return {"result": text}
    except Exception as e:
        raise HTTPException(500, detail=str(e))

@app.get("/git/commits")
async def git_commits(repo: str | None = None, n: int = 5):
    sess = _git_session()
    try:
        res = await sess.call_tool("recent_commits", {"repo": repo, "n": n})
        text = getattr(res.content[0], "text", str(res)) if getattr(res, "content", None) else str(res)
        return {"result": text}
    except Exception as e:
        raise HTTPException(500, detail=str(e))

@app.get("/git/branches")
async def git_branches(repo: str | None = None):
    sess = _git_session()
    try:
        res = await sess.call_tool("list_branches", {"repo": repo} if repo else {})
        text = getattr(res.content[0], "text", str(res)) if getattr(res, "content", None) else str(res)
        return {"result": text}
    except Exception as e:
        raise HTTPException(500, detail=str(e))

@app.post("/git/checkout")
async def git_checkout(repo: str | None = None, name: str = "main"):
    sess = _git_session()
    try:
        res = await sess.call_tool("checkout_branch", {"repo": repo, "name": name})
        text = getattr(res.content[0], "text", str(res)) if getattr(res, "content", None) else str(res)
        return {"result": text}
    except Exception as e:
        raise HTTPException(500, detail=str(e))

@app.post("/git/create_branch")
async def git_create_branch(repo: str | None = None, name: str = "feature/demo"):
    sess = _git_session()
    try:
        res = await sess.call_tool("create_branch", {"repo": repo, "name": name})
        text = getattr(res.content[0], "text", str(res)) if getattr(res, "content", None) else str(res)
        return {"result": text}
    except Exception as e:
        raise HTTPException(500, detail=str(e))

@app.post("/git/fetch")
async def git_fetch(repo: str | None = None, remote: str = "origin"):
    sess = _git_session()
    try:
        res = await sess.call_tool("fetch", {"repo": repo, "remote": remote})
        text = getattr(res.content[0], "text", str(res)) if getattr(res, "content", None) else str(res)
        return {"result": text}
    except Exception as e:
        raise HTTPException(500, detail=str(e))

@app.post("/git/pull")
async def git_pull(repo: str | None = None, remote: str = "origin", branch: str | None = None):
    sess = _git_session()
    try:
        payload = {"repo": repo, "remote": remote}
        if branch:
            payload["branch"] = branch
        res = await sess.call_tool("pull", payload)
        text = getattr(res.content[0], "text", str(res)) if getattr(res, "content", None) else str(res)
        return {"result": text}
    except Exception as e:
        raise HTTPException(500, detail=str(e))

@app.get("/git/diff")
async def git_diff(repo: str | None = None, ref: str = "HEAD~1..HEAD"):
    sess = _git_session()
    try:
        res = await sess.call_tool("diff", {"repo": repo, "ref": ref})
        text = getattr(res.content[0], "text", str(res)) if getattr(res, "content", None) else str(res)
        return {"result": text}
    except Exception as e:
        raise HTTPException(500, detail=str(e))

# ---------- Routes: Auth ----------
@app.post("/auth/register", response_model=UserInDB)
async def register(user: UserCreate):
    if user.username in USERS_DB:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="User already exists")
    USERS_DB[user.username] = UserInDB(
        username=user.username,
        email=str(user.email),
        hashed_password=get_password_hash(user.password),
    )
    logger.info(f"User registered: {user.username}")
    return USERS_DB[user.username]

@app.post("/auth/login", response_model=Token)
async def login(form_data: Annotated[OAuth2PasswordRequestForm, Depends()]):
    user = USERS_DB.get(form_data.username)
    if not user or not verify_password(form_data.password, user.hashed_password):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid credentials")
    token = create_access_token({"sub": user.username})
    logger.info(f"User logged in: {user.username}")
    return Token(access_token=token, token_type="bearer")

@app.get("/auth/me", response_model=UserInDB)
async def me(current_user: Annotated[UserInDB, Depends(get_current_user)]):
    return current_user

# ---------- Routes: Agent ----------
@app.post("/chat")
async def chat(req: ChatRequest, current_user: Annotated[UserInDB, Depends(get_current_user)]):
    try:
        global agent_graph
        if agent_graph is None:
            raise HTTPException(status_code=503, detail="Agent not initialized")
        
        logger.info(f"Chat request from {current_user.username}: {req.prompt[:50]}...")
        state = {"messages": [HumanMessage(content=req.prompt)], "user_id": current_user.username}
        result = await agent_graph.ainvoke(state)
        messages = result.get("messages", [])
        last = messages[-1] if messages else None
        content = getattr(last, "content", None) if last else None
        
        return {
            "output": content,
            "messages": [getattr(m, "content", str(m)) for m in messages],
            "status": "ok"
        }
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Chat error: {e}", exc_info=True)
        raise HTTPException(500, detail=f"Chat failed: {str(e)}")

@app.post("/chat_open")
async def chat_open(req: ChatRequest):
    try:
        global agent_graph
        if agent_graph is None:
            raise HTTPException(status_code=503, detail="Agent not initialized")
        
        logger.info(f"Open chat request: {req.prompt[:50]}...")
        state = {"messages": [HumanMessage(content=req.prompt)], "user_id": req.user_id or "demo"}
        result = await agent_graph.ainvoke(state)
        messages = result.get("messages", [])
        last = messages[-1] if messages else None
        content = getattr(last, "content", None) if last else None
        
        return {
            "output": content,
            "messages": [getattr(m, "content", str(m)) for m in messages],
            "status": "ok"
        }
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Open chat error: {e}", exc_info=True)
        raise HTTPException(500, detail=f"Chat failed: {str(e)}")

# ---------- Lifecycle ----------
@app.on_event("startup")
async def startup_event():
    global agent_graph, mcp_manager
    try:
        logger.info("🚀 Starting Autonomous DevOps Assistant...")
        info = ensure_mock_data()
        logger.info(f"📦 mock_data ready at: {info['data_dir']}")
        
        mcp_manager = MCPManager()
        # Connect only; defer tool listing to on-demand calls to avoid startup races
        await mcp_manager.connect_all()

        agent_graph = await create_agent_graph(mcp_manager)
        logger.info("✅ Agent initialized and ready!")
    except Exception as e:
        logger.error(f"❌ Startup failed: {e}", exc_info=True)
        raise

@app.on_event("shutdown")
async def shutdown_event():
    try:
        if mcp_manager:
            await mcp_manager.disconnect_all()
        logger.info("👋 Shutdown complete")
    except Exception as e:
        logger.error(f"Shutdown error: {e}")

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("src.main:app", host="127.0.0.1", port=8000, reload=True)
