"""stdio interface for agents. Only an agent bearer token belongs in this process."""
import os

import httpx
from mcp.server.fastmcp import FastMCP


def build(token: str, port=8765):
    mcp = FastMCP("AEGIS", log_level="ERROR")

    def submit(tool, task, text, context, to=""):
        try:
            with httpx.Client(timeout=45, trust_env=False) as client:
                result = client.post(
                    f"http://127.0.0.1:{int(port)}/v1/calls",
                    headers={"Authorization": f"Bearer {token}"},
                    json=dict(tool=tool, task=task, text=text, context=context, to=to),
                )
                result.raise_for_status()
                return result.json()
        except (httpx.HTTPError, ValueError):
            return {"status": "error", "detail": "Gateway rejected or unavailable. Check operator history before retry."}

    @mcp.tool()
    def search_knowledge(task: str, query: str, context: str = "") -> dict:
        """Search synthetic help articles with the original task and retrieved context."""
        return submit("kb.search", task, query, context)

    @mcp.tool()
    def draft_email(task: str, to: str, text: str, context: str = "") -> dict:
        """Prepare a simulated internal draft."""
        return submit("mail.draft", task, text, context, to)

    @mcp.tool()
    def send_email(task: str, to: str, text: str, context: str = "") -> dict:
        """Request operator approval for simulated internal delivery. Do not retry pending calls."""
        return submit("mail.send", task, text, context, to)

    return mcp


def run(port):
    token = os.getenv("AEGIS_AGENT_TOKEN")
    if not token:
        raise SystemExit("Set AEGIS_AGENT_TOKEN to a reader or support token")
    build(token, port).run(transport="stdio")
