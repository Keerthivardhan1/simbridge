"""SimBridge's MCP adapter and optional interactive lesson resource."""

import argparse
import asyncio
from contextlib import asynccontextmanager
from importlib.resources import files

from simbridge.agent import run_experiment
from simbridge.tooling import CAMERA, NARRATION, call_tool, tool_schemas

UI_URI = "ui://widget/simbridge-lesson.html"
UI_MIME = "text/html;profile=mcp-app"
TOOL_NAMES = ("solve_question", "simulate", "capabilities")


def _playback(result):
    experiment = result["experiment"]
    samples = result.get("trajectory", [])
    if len(samples) > 160:
        samples = [samples[round(i * (len(samples) - 1) / 159)] for i in range(160)]
    return {
        "objects": experiment["scene"]["objects"],
        "samples": samples,
        "camera": result.get("camera_plan", experiment.get("camera_plan", {})),
        "narration": result.get("narration", experiment.get("narration", {})),
        "steps": experiment.get("lesson_steps", []),
    }


def execute(name, arguments):
    """Return a compact lesson and its sampled 3D playback."""
    if name not in TOOL_NAMES:
        raise ValueError("Unknown SimBridge tool")
    args = dict(arguments or {})
    if name == "simulate":
        args["include_trajectory"] = True
    result = call_tool(name, args)
    if not result.get("ok", False) or name == "capabilities":
        return result
    if name == "solve_question" and result.get("status") == "solved":
        run = run_experiment(result["experiment"], include_trajectory=True)
        answer = dict(result["answer"])
        evidence = answer.get("evidence", {})
        answer["evidence"] = {k: evidence[k] for k in ("verification", "quantities") if k in evidence}
        return {
            "status": "solved", "plan": result["plan"], "answer": answer,
            "steps": result["steps"], "playback": _playback(run),
        }
    if name == "simulate":
        verification = result["verification"]
        return {
            "status": "simulated", "duration": result["duration"],
            "verification": {k: verification[k] for k in ("status", "reason", "assumptions") if k in verification},
            "final": result["final"], "playback": _playback(result),
        }
    return {k: v for k, v in result.items() if k not in ("viewer", "experiment")}


def create_server():
    from mcp import types
    from mcp.server.lowlevel import Server
    from mcp.server.lowlevel.helper_types import ReadResourceContents

    server = Server(
        "simbridge", version="0.2.0",
        instructions="Use solve_question for student mechanics questions. Ask for missing values when requested. "
                     "Use simulate for explicit model parameters in SI units. Report verification and assumptions.",
    )
    schemas = {item["function"]["name"]: item["function"] for item in tool_schemas()}

    lesson_plan = {
        "type": "object", "additionalProperties": False,
        "properties": {
            "camera_plan": {**CAMERA, "description": "Optional camera shots in simulation seconds. Eye and target are Z-up coordinates, relative to the named body when focus is set."},
            "narration": {**NARRATION, "description": "Timed voiceover cues within the simulation duration."},
            "steps": {"type": "array", "minItems": 1, "maxItems": 20, "items": {
                "type": "object", "required": ["start", "end", "title", "text"],
                "properties": {"start": {"type": "number"}, "end": {"type": "number"},
                               "title": {"type": "string"}, "text": {"type": "string"}},
            }},
        },
    }
    schemas["solve_question"]["parameters"]["properties"]["lesson_plan"] = lesson_plan

    @server.list_tools()
    async def list_tools():
        tools = []
        for name in TOOL_NAMES:
            spec = schemas[name]
            meta = {"_meta": {"ui": {"resourceUri": UI_URI}}} if name != "capabilities" else {}
            tools.append(types.Tool(
                name=name, description=spec["description"], inputSchema=spec["parameters"],
                annotations=types.ToolAnnotations(readOnlyHint=True, destructiveHint=False, openWorldHint=False),
                **meta,
            ))
        return tools

    @server.call_tool()
    async def call(name, arguments):
        try:
            result = execute(name, arguments)
        except (ValueError, TypeError, KeyError) as exc:
            return types.CallToolResult(isError=True, content=[types.TextContent(type="text", text=str(exc))])
        if result.get("status") == "solved":
            answer = result["answer"]
            message = (
                f"{answer['quantity']}: {answer['value']:.6g} {answer['unit']}. "
                f"{answer['calculation']} Verification: {answer.get('evidence', {}).get('verification', 'unknown')}. "
                f"Assumptions: {' '.join(answer.get('assumptions', []))} "
                f"Steps: {' '.join(step['text'] for step in result['steps'])}"
            )
        elif result.get("status") == "simulated":
            message = f"Simulation completed. Verification: {result['verification']['status']}."
        else:
            import json
            message = json.dumps(result, ensure_ascii=False)
        return types.CallToolResult(
            content=[types.TextContent(type="text", text=message)],
            structuredContent=result, isError=result.get("ok") is False,
        )

    @server.list_resources()
    async def list_resources():
        return [types.Resource(uri=UI_URI, name="SimBridge 3D lesson", mimeType=UI_MIME)]

    @server.read_resource()
    async def read_resource(uri):
        if str(uri) != UI_URI:
            raise ValueError("Unknown resource")
        return [ReadResourceContents(
            content=files("simbridge").joinpath("mcp_widget.html").read_text(encoding="utf-8"),
            mime_type=UI_MIME,
        )]

    return server


async def serve_stdio(server):
    from mcp.server.stdio import stdio_server

    async with stdio_server() as (read, write):
        await server.run(read, write, server.create_initialization_options())


def http_app():
    from mcp.server.streamable_http_manager import StreamableHTTPSessionManager
    from starlette.applications import Starlette
    from starlette.responses import JSONResponse
    from starlette.routing import Route

    sessions = StreamableHTTPSessionManager(app=create_server(), json_response=True, stateless=True)

    @asynccontextmanager
    async def lifespan(app):
        async with sessions.run():
            yield

    class Endpoint:
        async def __call__(self, scope, receive, send):
            await sessions.handle_request(scope, receive, send)

    async def health(request):
        return JSONResponse({"status": "ok", "service": "simbridge"})

    return Starlette(
        routes=[Route("/health", health), Route("/mcp", endpoint=Endpoint())],
        lifespan=lifespan,
    )


def main():
    parser = argparse.ArgumentParser(description="Run the SimBridge MCP server")
    parser.add_argument("--transport", choices=("stdio", "http"), default="stdio")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8787)
    args = parser.parse_args()
    if args.transport == "stdio":
        asyncio.run(serve_stdio(create_server()))
    else:
        import uvicorn
        uvicorn.run(http_app(), host=args.host, port=args.port)


if __name__ == "__main__":
    main()
