import sys
from mcp.server.fastmcp import FastMCP
from app.tools.rag_tool import _query_engine  # reuse the index already built once

mcp = FastMCP("logistics-tools")


def log(msg: str) -> None:
    # NEVER print() in a stdio MCP server -- stdout IS the protocol
    # channel. Always write debug output to stderr instead.
    print(msg, file=sys.stderr, flush=True)


@mcp.tool()
def get_shipment_status(tracking_id: str) -> str:
    """Looks up the current status of a shipment using its tracking ID."""
    log(f"[TOOL CALLED] get_shipment_status(tracking_id={tracking_id!r})")
    fake_db = {
        "MSK1234": "In Transit - Port of Singapore, ETA 3 days",
        "MSK5678": "Delivered on 2026-06-15",
    }
    return fake_db.get(tracking_id, "Tracking ID not found.")


@mcp.tool()
def calculator(expression: str) -> str:
    """Evaluates a basic math expression like '2 + 2' or '15 * 4'."""
    log(f"[TOOL CALLED] calculator(expression={expression!r})")
    try:
        return str(eval(expression))
    except Exception as e:
        return f"Error: {e}"


@mcp.tool()
async def search_documents(question: str) -> str:
    """Searches internal logistics policy documents covering shipping
    delays, cargo damage claims, and liability limits."""
    log(f"[TOOL CALLED] search_documents(question={question!r})")
    # Using aquery() (the native async method) instead of query()
    # (the sync method). query() internally bridges to async via
    # asyncio.run(), which breaks when called from inside an
    # already-running event loop -- exactly our FastAPI situation.
    # aquery() awaits directly, no internal bridging, no conflict.
    response = await _query_engine.aquery(question)
    return str(response)


if __name__ == "__main__":
    mcp.run(transport="stdio")