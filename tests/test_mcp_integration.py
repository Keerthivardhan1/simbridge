"""Protocol-level checks using the official MCP Python client."""
import asyncio
import importlib.util
import json
import os
import socket
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

from simbridge.plugin_package import build_plugin

HAS_MCP = importlib.util.find_spec("mcp") is not None
QUESTION = "A ball is dropped from 20 m. How long until it hits the ground?"


@unittest.skipUnless(HAS_MCP and os.environ.get("SIMBRIDGE_MCP_TESTS") == "1",
                     "Set SIMBRIDGE_MCP_TESTS=1 and install the mcp extra for protocol tests")
class MCPTests(unittest.IsolatedAsyncioTestCase):
    async def check_session(self, read, write, client_name):
        from mcp import ClientSession, types

        async with ClientSession(read, write, client_info=types.Implementation(name=client_name, version="1.0")) as session:
            info = await session.initialize()
            self.assertEqual(info.serverInfo.name, "simbridge")
            tools = await session.list_tools()
            self.assertEqual({t.name for t in tools.tools}, {"solve_question", "simulate", "capabilities"})
            lesson = next(t for t in tools.tools if t.name == "solve_question")
            self.assertEqual(lesson.meta["ui"]["resourceUri"], "ui://widget/simbridge-lesson.html")
            result = await session.call_tool("solve_question", {"question": QUESTION})
            self.assertFalse(result.isError)
            self.assertEqual(result.structuredContent["status"], "solved")
            self.assertAlmostEqual(result.structuredContent["answer"]["value"], 2.0193, places=3)
            self.assertGreater(len(result.structuredContent["playback"]["samples"]), 2)
            resources = await session.list_resources()
            resource = resources.resources[0]
            content = await session.read_resource(resource.uri)
            self.assertIn("ui/initialize", content.contents[0].text)
            simulation = await session.call_tool("simulate", {"kind": "free_fall", "parameters": {"height": 5}})
            self.assertFalse(simulation.isError)
            self.assertEqual(simulation.structuredContent["status"], "simulated")
            clarification = await session.call_tool("solve_question", {"question": "What is the period of a pendulum?"})
            self.assertEqual(clarification.structuredContent["status"], "needs_clarification")
            unsupported = await session.call_tool("solve_question", {"question": "Explain quantum entanglement"})
            self.assertEqual(unsupported.structuredContent["status"], "unsupported")
            custom = await session.call_tool("solve_question", {
                "question": QUESTION,
                "lesson_plan": {
                    "steps": [{"start": 0, "end": 0.5, "title": "Start", "text": "Release the ball."}],
                    "camera_plan": {"keyframes": [
                        {"time": 0, "eye": [3, -4, 2], "target": [0, 0, 0], "focus": "body"},
                        {"time": 1, "eye": [4, -3, 2], "target": [0, 0, 0], "focus": "body"},
                    ]},
                    "narration": {"cues": [{"start": 0, "end": 0.5, "text": "Release the ball."}]},
                },
            })
            self.assertFalse(custom.isError)
            self.assertEqual(custom.structuredContent["playback"]["steps"][0]["title"], "Start")
            self.assertEqual(custom.structuredContent["playback"]["narration"]["cues"][0]["text"], "Release the ball.")
            invalid = await session.call_tool("simulate", {"kind": "unknown"})
            self.assertTrue(invalid.isError)

    async def test_stdio_clients(self):
        from mcp import StdioServerParameters
        from mcp.client.stdio import stdio_client

        for client in ("chatgpt-compatible", "codex-compatible", "claude-compatible"):
            with self.subTest(client=client):
                params = StdioServerParameters(command=sys.executable, args=["-m", "simbridge.mcp_server"])
                async with stdio_client(params) as (read, write):
                    await self.check_session(read, write, client)

    async def test_http_client(self):
        from mcp.client.streamable_http import streamable_http_client

        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            port = sock.getsockname()[1]
        process = subprocess.Popen(
            [sys.executable, "-m", "simbridge.mcp_server", "--transport", "http", "--port", str(port)],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )
        try:
            for _ in range(100):
                if process.poll() is not None:
                    self.fail("HTTP server exited before startup")
                try:
                    with socket.create_connection(("127.0.0.1", port), timeout=0.1):
                        break
                except OSError:
                    await asyncio.sleep(0.05)
            else:
                self.fail("HTTP server did not start")
            import httpx
            async with httpx.AsyncClient() as client:
                health = await client.get(f"http://127.0.0.1:{port}/health")
                self.assertEqual(health.status_code, 200)
                self.assertEqual(health.json()["status"], "ok")
            async with streamable_http_client(f"http://127.0.0.1:{port}/mcp") as (read, write, _):
                await self.check_session(read, write, "chatgpt-http-compatible")
        finally:
            process.terminate()
            process.wait(timeout=10)


class PluginPackageTests(unittest.TestCase):
    def test_skill_copies_match(self):
        root = Path(__file__).resolve().parent.parent
        skill = (root / "skills/simbridge-mechanics/SKILL.md").read_text()
        self.assertEqual(skill, (root / "simbridge/simbridge-mechanics.md").read_text())
        self.assertEqual(skill, (root / "plugins/simbridge/skills/simbridge-mechanics/SKILL.md").read_text())

    def test_build(self):
        with tempfile.TemporaryDirectory() as folder:
            output = Path(folder) / "plugin"
            build_plugin("https://example.com/mcp", output)
            manifest = json.loads((output / "mcp.json").read_text())
            self.assertEqual(manifest["mcpServers"]["simbridge"]["type"], "streamable-http")
            self.assertTrue((output / "skills/simbridge-mechanics/SKILL.md").exists())
            with self.assertRaises(ValueError):
                build_plugin("https://example.com/mcp", output)
            with self.assertRaises(ValueError):
                build_plugin("http://example.com/mcp", Path(folder) / "other")


if __name__ == "__main__":
    unittest.main()
