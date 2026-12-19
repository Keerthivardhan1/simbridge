"""Create a guided lesson and save its 3D viewer export."""
import json
from pathlib import Path

from simbridge import solve_question


def main():
    lesson = solve_question("A projectile is launched at 20 m/s at 30 degrees. What is its range?")
    if not lesson["ok"] or lesson["status"] != "solved":
        print(lesson)
        return
    answer = lesson["answer"]
    print(f"{answer['value']:.2f} {answer['unit']}")
    print(answer["equation"])
    Path("lesson-viewer.json").write_text(json.dumps(lesson["viewer"], indent=2))


if __name__ == "__main__":
    main()
