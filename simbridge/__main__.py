"""Run a SimBridge tool from JSON on stdin."""
import argparse
import json
import sys
import sysconfig
from pathlib import Path

from simbridge.tooling import call_tool, tool_schemas


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--schemas", action="store_true", help="Print LLM function schemas")
    parser.add_argument("--skill", action="store_true", help="Print the SimBridge agent skill")
    args = parser.parse_args()
    if args.skill:
        local = Path(__file__).resolve().parent.parent / "skills/simbridge-mechanics/SKILL.md"
        installed = Path(sysconfig.get_path("data")) / "share/simbridge/skills/simbridge-mechanics/SKILL.md"
        print((local if local.exists() else installed).read_text())
        return
    if args.schemas:
        print(json.dumps(tool_schemas(), indent=2))
        return
    try:
        text = sys.stdin.read(12_000_001)
        if len(text) > 12_000_000:
            raise ValueError("Request exceeds the 12 MB input limit")
        request = json.loads(text)
        result = call_tool(request["name"], request.get("arguments"))
    except (ValueError, KeyError, TypeError) as exc:
        result = {"ok": False, "error": {"code": "INVALID_JSON_REQUEST", "message": str(exc)}}
    print(json.dumps(result, allow_nan=False))


if __name__ == "__main__":
    main()
