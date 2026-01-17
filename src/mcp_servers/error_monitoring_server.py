"""Error Monitoring MCP Server - Simulates Sentry with Sampling for RCA."""
import random
from datetime import datetime
from mcp.server.fastmcp import FastMCP, Context

mcp = FastMCP("ErrorMonitoringServer")

# Mock error database
MOCK_ERRORS = [
    {
        "id": "ERR-001",
        "title": "TypeError: Cannot read property 'id' of null",
        "count": 42,
        "first_seen": "2025-10-10T14:30:00Z",
        "last_seen": "2025-10-11T17:22:00Z",
        "stack_trace": "checkout.js:145\nprocessPayment()\nhandleSubmit()"
    },
    {
        "id": "ERR-002",
        "title": "Database connection timeout",
        "count": 15,
        "first_seen": "2025-10-11T10:00:00Z",
        "last_seen": "2025-10-11T16:45:00Z",
        "stack_trace": "db.py:88\nconnect()\nquery()"
    }
]

@mcp.tool()
def get_recent_errors(project: str = "main", severity: str = "error") -> str:
    """
    Retrieve recent errors from the monitoring system.
    
    Args:
        project: Project name to filter errors
        severity: Severity level (error, warning, critical)
    """
    errors_found = random.sample(MOCK_ERRORS, k=min(2, len(MOCK_ERRORS)))
    
    result = f"Found {len(errors_found)} {severity}-level issues in project '{project}':\n\n"
    for err in errors_found:
        result += f"• [{err['id']}] {err['title']}\n"
        result += f"  Occurrences: {err['count']}\n"
        result += f"  Last seen: {err['last_seen']}\n\n"
    
    return result

@mcp.tool()
async def analyze_root_cause(error_id: str, ctx: Context) -> str:
    """
    Use AI sampling to perform root cause analysis on an error.
    Requests the client's LLM to analyze error patterns.
    
    Args:
        error_id: The error ID to analyze
    """
    error = next((e for e in MOCK_ERRORS if e["id"] == error_id), None)
    if not error:
        return f"Error {error_id} not found"
    
    # MCP Sampling: Ask client's LLM to analyze
    prompt = f"""As a senior SRE, analyze this production error:

**Error**: {error['title']}
**Occurrences**: {error['count']} times
**Stack Trace**:
{error['stack_trace']}

Provide:
1. Probable root cause
2. Impact assessment
3. Recommended fix"""
    
    try:
        response = await ctx.request_sampling(
            messages=[{"role": "user", "content": prompt}],
            max_tokens=500,
            model_preferences={"hints": [{"name": "gemini-1.5-flash"}]}
        )
        return response.content.text
    except Exception as e:
        return f"Sampling failed: {e}. Manual analysis needed for {error_id}."

@mcp.resource("errors://recent")
def errors_feed():
    """Resource: Recent errors feed (last 24h)."""
    return {
        "uri": "errors://recent",
        "mimeType": "application/json",
        "text": str(MOCK_ERRORS)
    }

@mcp.prompt()
def incident_response_prompt():
    """Prompt: Guide for responding to critical errors."""
    return {
        "name": "incident_response",
        "description": "Step-by-step incident response workflow",
        "arguments": [],
        "messages": [
            {
                "role": "user",
                "content": "A critical error has been detected. Guide me through incident response."
            }
        ]
    }

if __name__ == "__main__":
    mcp.run()
