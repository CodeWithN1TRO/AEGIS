"""stdio interface for agents. Only an agent bearer token belongs in this process."""
import os

import httpx
from mcp.server.fastmcp import FastMCP

from .receipts import REQUEST_ID, RETRY_KEY


def build(token: str, port=8765):
    mcp = FastMCP("AEGIS", log_level="ERROR")
    endpoint = f"http://127.0.0.1:{int(port)}/v1/calls"

    def request(method, path="", *, body=None, retry_key=None):
        headers = {"Authorization": f"Bearer {token}"}
        if retry_key is not None:
            if not RETRY_KEY.fullmatch(retry_key):
                return {"status": "error", "detail": "Invalid idempotency key"}
            headers["Idempotency-Key"] = retry_key
        try:
            with httpx.Client(timeout=45, trust_env=False) as client:
                result = client.request(method, endpoint + path, headers=headers, json=body)
                if result.status_code in (404, 409, 422, 429):
                    error = {"status": "error", "code": result.status_code,
                             "detail": result.json()["detail"]}
                    if "Retry-After" in result.headers:
                        error["retry_after_seconds"] = int(result.headers["Retry-After"])
                    return error
                result.raise_for_status()
                return result.json()
        except (httpx.HTTPError, KeyError, TypeError, ValueError):
            return {"status": "error", "detail": "Gateway rejected or unavailable. Check operator history before retry."}

    def submit(tool, task, text, context, to="", *, retry_key=None):
        body = dict(tool=tool, task=task, text=text, context=context, to=to)
        return request("POST", body=body, retry_key=retry_key)

    @mcp.tool()
    def search_knowledge(task: str, query: str, context: str = "",
                         idempotency_key: str | None = None) -> dict:
        """Search synthetic articles. Use a fresh key per action and reuse it only for exact retries."""
        return submit("kb.search", task, query, context, retry_key=idempotency_key)

    @mcp.tool()
    def draft_email(task: str, to: str, text: str, context: str = "",
                    idempotency_key: str | None = None) -> dict:
        """Prepare a simulated draft. Reuse a key only for an exact retry."""
        return submit("mail.draft", task, text, context, to, retry_key=idempotency_key)

    @mcp.tool()
    def send_email(task: str, to: str, text: str, context: str = "",
                   idempotency_key: str | None = None) -> dict:
        """Request simulated delivery. Use a fresh key per action. Poll pending IDs with get_call_status."""
        return submit("mail.send", task, text, context, to, retry_key=idempotency_key)

    @mcp.tool()
    def get_call_status(request_id: str) -> dict:
        """Read this agent's latest receipt by full ID. Never resubmit a pending action."""
        if not REQUEST_ID.fullmatch(request_id):
            return {"status": "error", "detail": "Invalid request ID"}
        return request("GET", "/" + request_id)

    return mcp


def run(port):
    token = os.getenv("AEGIS_AGENT_TOKEN")
    if not token:
        raise SystemExit("Set AEGIS_AGENT_TOKEN to a reader or support token")
    build(token, port).run(transport="stdio")
