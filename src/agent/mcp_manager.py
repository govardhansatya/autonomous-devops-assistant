import asyncio
from typing import Any
from pathlib import Path
import sys
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from src.setup_data import ensure_mock_data

class MCPManager:
    """Manages connections to multiple MCP servers."""
    
    def __init__(self):
        self.sessions: dict[str, ClientSession] = {}
        self.client_contexts: dict[str, Any] = {}
        self.tools: list = []
        info = ensure_mock_data()
        base = Path(info["data_dir"]).parents[0]
        py = sys.executable
        self.server_configs = {
            "error_monitoring": StdioServerParameters(command=py, args=["src/mcp_servers/error_monitoring_server.py"]),
            "system_metrics": StdioServerParameters(command=py, args=["src/mcp_servers/system_metrics_server.py"]),
            "git_operations": StdioServerParameters(command=py, args=["src/mcp_servers/git_operations_server.py"]),
            "database": StdioServerParameters(command=py, args=["src/mcp_servers/database_server.py"]),
            "kubernetes": StdioServerParameters(command=py, args=["src/mcp_servers/kubernetes_server.py"]),
            "log_analysis": StdioServerParameters(command=py, args=["src/mcp_servers/log_analysis_server.py"]),
            # Incident server temporarily disabled due to unstable cancellation behavior
        }
    
    async def connect_all(self):
        """Initialize connections to all MCP servers."""
        for name, params in self.server_configs.items():
            try:
                client_cm = stdio_client(params)
                read, write = await client_cm.__aenter__()
                session = ClientSession(read, write)
                await session.__aenter__()
                # Handshake: required before listing tools/resources
                try:
                    await session.initialize()
                except TypeError:
                    # Some versions require an explicit empty dict
                    await session.initialize({})
                self.client_contexts[name] = client_cm
                self.sessions[name] = session
                print(f"✓ Connected to MCP server: {name}")
                # brief pause to let subprocess stabilize before next spawn
                await asyncio.sleep(0.05)
            except Exception as e:
                print(f"✗ Failed to connect to {name}: {e}")
    
    async def get_all_tools(self) -> list:
        """Retrieve all tools from all connected MCP servers."""
        all_tools = []
        for server_name, session in self.sessions.items():
            try:
                try:
                    tools_response = await session.list_tools()
                except TypeError:
                    tools_response = await session.list_tools({})
                except asyncio.CancelledError:
                    print(f"  • list_tools cancelled for {server_name}; skipping session")
                    continue
                except Exception as e:
                    print(f"  • list_tools initial call failed for {server_name}: {e}; skipping")
                    continue

                loaded = 0
                for tool in getattr(tools_response, "tools", []) or []:
                    try:
                        tool.name = f"{server_name}_{tool.name}"
                        all_tools.append(tool)
                        loaded += 1
                    except Exception as e:
                        print(f"    - Skipped a tool from {server_name}: {e}")
                print(f"  • Loaded {loaded} tools from {server_name}")
            except asyncio.CancelledError:
                print(f"  • Cancelled while processing tools for {server_name}; continuing")
                continue
            except Exception as e:
                print(f"  • Error loading tools from {server_name}: {e}; continuing")
        self.tools = all_tools
        return all_tools

    async def safe_list_tools(self) -> list:
        """Attempt to list tools with per-server timeout and cancellation shielding.

        Returns a cached list if already present. This reduces startup instability
        when MCP servers are slow to initialize or exit early.
        """
        if self.tools:
            return self.tools
        results = []
        for server_name, session in self.sessions.items():
            try:
                async def _list():
                    try:
                        return await session.list_tools()
                    except TypeError:
                        return await session.list_tools({})
                tools_response = await asyncio.wait_for(_list(), timeout=2.0)
                for t in getattr(tools_response, "tools", []) or []:
                    try:
                        t.name = f"{server_name}_{t.name}"
                        results.append(t)
                    except Exception as e:
                        print(f"    - Skipped tool from {server_name}: {e}")
                print(f"  • (safe) Loaded {len(getattr(tools_response,'tools',[]) or [])} tools from {server_name}")
            except asyncio.TimeoutError:
                print(f"  • (safe) Timeout listing tools for {server_name}")
            except asyncio.CancelledError:
                print(f"  • (safe) Cancelled listing tools for {server_name}")
            except Exception as e:
                print(f"  • (safe) Error listing tools for {server_name}: {e}")
        self.tools = results
        return results
    
    async def get_all_resources(self) -> list:
        """Retrieve all resources from all connected MCP servers."""
        all_resources = []
        for server_name, session in self.sessions.items():
            try:
                res = await session.list_resources()
                all_resources.extend(res.resources or [])
            except Exception as e:
                print(f"  • Error loading resources from {server_name}: {e}")
        return all_resources
    
    async def get_all_prompts(self) -> list:
        """Retrieve all prompts from all connected MCP servers."""
        all_prompts = []
        for server_name, session in self.sessions.items():
            try:
                res = await session.list_prompts()
                all_prompts.extend(res.prompts or [])
            except Exception as e:
                print(f"  • Error loading prompts from {server_name}: {e}")
        return all_prompts
    
    async def disconnect_all(self):
        """Clean up all connections."""
        for name, session in list(self.sessions.items()):
            try:
                await session.__aexit__(None, None, None)
            except Exception as e:
                print(f"✗ Error disconnecting session for {name}: {e}")
            finally:
                self.sessions.pop(name, None)
        for name, client_cm in list(self.client_contexts.items()):
            try:
                await client_cm.__aexit__(None, None, None)
            except Exception as e:
                print(f"✗ Error closing client process for {name}: {e}")
            finally:
                self.client_contexts.pop(name, None)
    
    async def create_tool_node(self):
        """Create LangGraph ToolNode from registered MCP tools.

        Uses safe_list_tools to avoid cascading cancellations. Returns None if
        no tools are available.
        """
        from langgraph.prebuilt import ToolNode
        try:
            from langchain_core.tools import StructuredTool
        except ImportError:
            from langchain.tools import StructuredTool
        
        if not self.tools:
            await self.safe_list_tools()

        if not self.tools:
            print("⚠ No MCP tools available; continuing without ToolNode")
            return None

        langchain_tools = []
        for mcp_tool in self.tools:
            async def execute_mcp_tool(mcp_tool=mcp_tool, **kwargs):
                """
                Execute an MCP tool by delegating to its server session.
                """
                parts = mcp_tool.name.split("_", 1)
                server_name = parts[0]
                original_name = parts[1] if len(parts) > 1 else mcp_tool.name
                session = self.sessions.get(server_name)
                if not session:
                    return f"Error: No session for {server_name}"
                try:
                    result = await session.call_tool(original_name, kwargs)
                    try:
                        return str(result.content[0].text) if getattr(result, "content", None) else str(result)
                    except Exception:
                        return str(result)
                except Exception as e:
                    return f"Tool {mcp_tool.name} failed: {e}"

            desc = (getattr(mcp_tool, "description", None) or "").strip() or f"MCP tool {mcp_tool.name}"
            # Build a LangChain tool from the async coroutine
            try:
                lc_tool = StructuredTool.from_function(
                    name=mcp_tool.name,
                    description=desc,
                    coroutine=execute_mcp_tool,
                )
            except TypeError:
                # Fallback for older versions that only accept `func=`
                lc_tool = StructuredTool.from_function(
                    func=execute_mcp_tool,  # may still accept async
                    name=mcp_tool.name,
                    description=desc,
                )
            langchain_tools.append(lc_tool)

        return ToolNode(langchain_tools) if langchain_tools else None

    async def initialize(self):
        """Start all MCP servers and register their tools."""
        ensure_mock_data()
        await self.connect_all()
        await self.get_all_tools()
        return self
