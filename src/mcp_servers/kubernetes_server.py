"""Kubernetes MCP Server - Simulated K8s operations."""
from mcp.server.fastmcp import FastMCP, Context
import json

mcp = FastMCP("KubernetesServer")

# Mock cluster state
MOCK_PODS = [
    {"name": "web-app-6d8c7f-abc", "status": "Running", "restarts": 0, "cpu": "120m"},
    {"name": "web-app-6d8c7f-def", "status": "Running", "restarts": 0, "cpu": "98m"},
    {"name": "api-server-9f3a2-ghi", "status": "CrashLoopBackOff", "restarts": 5, "cpu": "45m"},
]

@mcp.tool()
def get_pod_status(namespace: str = "default") -> str:
    """
    Get status of all pods in a namespace.
    
    Args:
        namespace: Kubernetes namespace (default: default)
    """
    result = f"**Pods in namespace '{namespace}':**\n\n"
    
    for pod in MOCK_PODS:
        status_emoji = "✅" if pod["status"] == "Running" else "❌"
        result += f"{status_emoji} {pod['name']}\n"
        result += f"   Status: {pod['status']} | Restarts: {pod['restarts']} | CPU: {pod['cpu']}\n\n"
    
    return result

@mcp.tool()
async def scale_deployment(deployment: str, replicas: int, ctx: Context) -> str:
    """
    Scale a deployment to specified replicas. Requires approval.
    
    Args:
        deployment: Deployment name
        replicas: Target replica count
    """
    schema = {
        "type": "object",
        "properties": {
            "confirmed": {"type": "boolean", "description": "Confirm scaling operation"}
        },
        "required": ["confirmed"]
    }
    
    try:
        response = await ctx.request_user_input(
            message=f"Scale deployment '{deployment}' to {replicas} replicas?",
            schema=schema
        )
        
        if response.get("confirmed"):
            return f"✅ Scaled {deployment} to {replicas} replicas"
        return "❌ Scaling cancelled"
    except Exception as e:
        return f"Error: {e}"

@mcp.resource("k8s://cluster/health")
def cluster_health():
    """Resource: Cluster health overview."""
    healthy_pods = sum(1 for p in MOCK_PODS if p["status"] == "Running")
    total = len(MOCK_PODS)
    
    return {
        "uri": "k8s://cluster/health",
        "mimeType": "application/json",
        "text": json.dumps({"healthy": healthy_pods, "total": total})
    }

if __name__ == "__main__":
    mcp.run()
