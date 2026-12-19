import math
import unittest

from simbridge import call_tool, solve_question
from simbridge.coverage import evaluate, generated_cases, historical_cases


class CoverageTeachingTests(unittest.TestCase):
    def test_historical_cases(self):
        report = evaluate(historical_cases())
        self.assertEqual(report["correct"], report["total"], report["failures"])

    def test_generated_families(self):
        report = evaluate(generated_cases(2))
        self.assertEqual(report["total"], 40)
        self.assertEqual(report["correct"], 40, report["failures"])

    def test_inverse_answers(self):
        cases = [
            ("A ball is dropped from rest. How high was it dropped after 2 s?", 19.62),
            ("What stiffness is needed for a spring with mass 2 kg and period 1 s?", 8*math.pi**2),
            ("What mass is needed for a spring with stiffness 10 N/m and period 2 s?", 10/math.pi**2),
            ("What length does a small-angle pendulum have for a period of 1 s?", 9.81/(4*math.pi**2)),
            ("What speed is needed for circular motion of radius 3 m with a period of 2 s?", 3*math.pi),
            ("What initial speed is needed for a projectile to have a range of 50 m at 30 degrees?",
             math.sqrt(9.81*50/math.sin(math.pi/3))),
        ]
        for question, expected in cases:
            with self.subTest(question=question):
                result = solve_question(question)
                self.assertEqual(result.get("status"), "solved", result.get("error"))
                self.assertAlmostEqual(result["answer"]["value"], expected)
                self.assertIn("calculation", result["answer"])
                self.assertEqual(len(result["viewer"]["lesson_steps"]), 3)

    def test_caller_lesson_plan(self):
        plan = {
            "steps": [{"start": 0, "end": 1, "title": "Observe", "text": "Watch the spring."}],
            "camera_plan": {"keyframes": [{"time": 0, "eye": [3, -5, 2],
                                          "target": [0, 0, 0], "focus": "body"}]},
            "narration": {"cues": [{"start": 0, "end": 1, "text": "The spring moves."}]},
        }
        args = {"question": "A spring with mass 2 kg and stiffness 10 N/m. What is its period?",
                "lesson_plan": plan}
        result = call_tool("solve_question", args)
        self.assertTrue(result["ok"], result)
        self.assertEqual(result["viewer"]["lesson_steps"], plan["steps"])
        plan["camera_plan"]["keyframes"][0]["focus"] = "missing"
        self.assertFalse(call_tool("solve_question", args)["ok"])

    def test_conceptual_question(self):
        self.assertEqual(solve_question("Why does a pendulum swing?")["status"], "unsupported")


if __name__ == "__main__":
    unittest.main()
