"""Build a portable plugin folder using an existing MCP endpoint."""

import argparse
import json
from importlib.resources import files
from pathlib import Path
from urllib.parse import urlparse


def build_plugin(url, output):
    parsed = urlparse(url)
    if parsed.scheme != "https" or not parsed.netloc:
        raise ValueError("Provide the HTTPS URL of your deployed MCP endpoint.")
    output = Path(output).resolve()
    if output.exists():
        raise ValueError("Output directory already exists. Choose a new directory.")
    skill = files("simbridge").joinpath("simbridge-mechanics.md").read_text(encoding="utf-8")
    skill_dir = output / "skills" / "simbridge-mechanics"
    skill_dir.mkdir(parents=True)
    (skill_dir / "SKILL.md").write_text(skill, encoding="utf-8")
    plugin = {
        "$schema": "https://agent-plugins.org/schemas/1.0.0/plugin.schema.json",
        "name": "simbridge", "version": "0.2.0",
        "description": "Create verified 3D mechanics lessons and simulations.",
    }
    (output / "plugin.json").write_text(json.dumps(plugin, indent=2) + "\n", encoding="utf-8")
    manifest = {
        "$schema": "https://agent-plugins.org/schemas/1.0.0/mcp.schema.json",
        "mcpServers": {
            "simbridge": {
                "type": "streamable-http",
                "url": url,
            }
        },
    }
    (output / "mcp.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    return output


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    try:
        print(build_plugin(args.url, args.output))
    except ValueError as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
