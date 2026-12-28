"""Exercise the optional stdio adapter without opening a device."""
import asyncio
import importlib.util
import json
import os
import sys
import unittest


@unittest.skipUnless(importlib.util.find_spec("mcp"), "MCP extra not installed")
class MCPTests(unittest.TestCase):
    def test_stdio_dry_run_and_write_guard(self):
        from mcp import ClientSession, StdioServerParameters
        from mcp.client.stdio import stdio_client

        async def check():
            params = StdioServerParameters(
                command=sys.executable,
                args=["-c", "from ditoo_mic.mcp_server import main; main()"],
                env={**os.environ, "DITOO_MCP_ALLOW_WRITE": "0"})
            async with stdio_client(params) as (reader, writer):
                async with ClientSession(reader, writer) as session:
                    await session.initialize()
                    tools = {tool.name for tool in (await session.list_tools()).tools}
                    self.assertIn("set_brightness", tools)
                    result = await session.call_tool("set_brightness", {"value": 40})
                    self.assertFalse(result.isError)
                    self.assertEqual(json.loads(result.content[0].text)["status"], "dry-run")
                    blocked = await session.call_tool("set_brightness",
                                                      {"value": 40, "dry_run": False})
                    self.assertTrue(blocked.isError)

        asyncio.run(check())
