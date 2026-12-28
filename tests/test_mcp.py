"""Real stdio negotiation through the MCP SDK and a loopback HTTP gateway."""
import asyncio
import json
import os
import socket
import sys
import threading
import time
import unittest

import uvicorn
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

from aegis import Gateway
from aegis.server import create_app, keys


class Bridge(unittest.TestCase):
    def test_mcp_round_trip(self):
        gateway, tokens = Gateway(), keys()
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            port = str(sock.getsockname()[1])
            server = uvicorn.Server(uvicorn.Config(create_app(gateway, tokens), log_level="error", ws="none"))
            thread = threading.Thread(target=server.run, kwargs={"sockets":[sock]}, daemon=True)
            thread.start()
            try:
                for _ in range(100):
                    if server.started:
                        break
                    time.sleep(0.05)
                self.assertTrue(server.started)
                asyncio.run(asyncio.wait_for(self.exercise(tokens["support"], port, gateway), timeout=45))
                self.assertEqual(gateway.snapshot()["pending"], [])
                self.assertEqual(gateway.snapshot()["outbox"], 1)
            finally:
                server.should_exit = True
                thread.join(timeout=5)

    async def exercise(self, token, port, gateway):
        params = StdioServerParameters(command=sys.executable,
            args=["-m","aegis","mcp","--port",port],
            env={"AEGIS_AGENT_TOKEN":token, "PATH":os.environ["PATH"]})
        async with stdio_client(params) as (read, write):
            async with ClientSession(read, write) as client:
                await client.initialize()
                tools = await client.list_tools()
                self.assertEqual({t.name for t in tools.tools},
                                 {"search_knowledge", "draft_email", "send_email", "get_call_status"})
                read_result = await client.call_tool("search_knowledge", {"task":"Find refund information", "query":"refund"})
                self.assertIn("30 days", read_result.content[0].text)

                async def invoke(name, args):
                    result = await client.call_tool(name, args)
                    self.assertFalse(result.isError)
                    return json.loads(result.content[0].text)

                args = {"task": "Notify team", "to": "ops@example.test", "text": "Ready",
                        "idempotency_key": "delivery-1"}
                sent = await invoke("send_email", args)
                self.assertEqual(sent["status"], "pending")
                lookup = {"request_id": sent["id"]}
                self.assertEqual(await invoke("get_call_status", lookup), sent)
                conflict = await invoke("send_email", {**args, "text": "Changed"})
                self.assertEqual(conflict["code"], 409)
                invalid = await invoke("get_call_status", {"request_id": "invalid"})
                self.assertEqual(invalid["status"], "error")
                approved = gateway.resolve(sent["id"], True)
                self.assertEqual(await invoke("get_call_status", lookup), approved)
                self.assertEqual(await invoke("send_email", args), approved)
