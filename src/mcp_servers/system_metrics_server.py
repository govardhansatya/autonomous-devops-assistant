"""System Metrics MCP Server - CPU/Memory/Disk monitoring."""
import json
from pathlib import Path
import psutil
from mcp.server.fastmcp import FastMCP

mcp = FastMCP("SystemMetricsServer")

@mcp.tool()
def get_cpu_metrics() -> str:
    cpu_percent = psutil.cpu_percent(interval=1, percpu=False)
    cpu_count = psutil.cpu_count()
    load_avg = psutil.getloadavg() if hasattr(psutil, "getloadavg") else (0.0, 0.0, 0.0)
    return (
        f"CPU Metrics\n"
        f"- Usage: {cpu_percent}%\n"
        f"- Cores: {cpu_count}\n"
        f"- Load Average (1/5/15): {load_avg[0]:.2f}, {load_avg[1]:.2f}, {load_avg[2]:.2f}"
    )

@mcp.tool()
def get_memory_metrics() -> str:
    mem = psutil.virtual_memory()
    swap = psutil.swap_memory()
    return (
        f"Memory Metrics\n"
        f"- Total: {mem.total / (1024**3):.2f} GB\n"
        f"- Used: {mem.used / (1024**3):.2f} GB ({mem.percent}%)\n"
        f"- Available: {mem.available / (1024**3):.2f} GB\n"
        f"- Swap Used: {swap.percent}%"
    )

@mcp.tool()
def get_disk_metrics() -> str:
    parts = psutil.disk_partitions(all=False)
    lines = ["Disk Metrics"]
    for p in parts[:3]:
        try:
            usage = psutil.disk_usage(p.mountpoint)
            lines.append(
                f"- {p.device} ({p.mountpoint}): {usage.percent}% used "
                f"({usage.used / (1024**3):.1f}GB/{usage.total / (1024**3):.1f}GB)"
            )
        except Exception:
            lines.append(f"- {p.device} ({p.mountpoint}): unavailable")
    return "\n".join(lines)

@mcp.resource("metrics://system/current")
def current_system_state():
    snapshot = {
        "cpu_percent": psutil.cpu_percent(interval=1),
        "load_avg": psutil.getloadavg() if hasattr(psutil, "getloadavg") else (0.0, 0.0, 0.0),
        "memory": dict(psutil.virtual_memory()._asdict()),
        "swap": dict(psutil.swap_memory()._asdict()),
        "disks": [
            {
                "device": p.device,
                "mountpoint": p.mountpoint,
                "usage": dict(psutil.disk_usage(p.mountpoint)._asdict()),
            }
            for p in psutil.disk_partitions(all=False)[:3]
        ],
    }
    return json.dumps(snapshot, indent=2)

if __name__ == "__main__":
    mcp.run()
