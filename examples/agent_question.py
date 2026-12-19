"""Run a simulated agent tool call and save the resulting 3D lesson."""
import json
from pathlib import Path

from simbridge import call_tool, tool_schemas


def main():
    schemas = tool_schemas()
    print(f"Available tools: {len(schemas)}")
    request = {
        "question": "What stiffness is needed for a spring with mass 2 kg and period 1 s?",
        "proposal": {"kind": "spring", "quantity": "stiffness_from_period",
                     "parameters": {"mass": 2, "period": 1}},
    }
    result = call_tool("solve_question", request)
    if not result["ok"] or result.get("status") != "solved":
        print(json.dumps(result, indent=2))
        return
    print(result["answer"]["calculation"])
    print("Verification:", result["answer"]["evidence"]["verification"])
    Path("agent-lesson.json").write_text(json.dumps(result["viewer"], indent=2))


if __name__ == "__main__":
    main()
