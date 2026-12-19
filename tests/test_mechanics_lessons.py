import json
import io
import math
import threading
import unittest

from simbridge import (call_tool, capabilities, create_experiment, export_experiment,
                       run_experiment, run_isolated, simulate, solve_question)
from simbridge.benchmark import pendulum_reference, question_cases
from simbridge.viewer.server import run_experiment as viewer_run


class MechanicsTests(unittest.TestCase):
    def test_models_replay_and_viewer(self):
        for kind in ("incline", "spring", "pendulum", "circular_motion", "collision", "rotation"):
            with self.subTest(kind=kind):
                result = simulate(kind, include_trajectory=True)
                self.assertTrue(result["ok"], result)
                self.assertEqual(result["verification"]["status"], "PASS")
                definition = json.loads(json.dumps(result["experiment"]))
                replay = run_experiment(definition, include_trajectory=True)
                self.assertEqual(replay["trajectory"], result["trajectory"])
                view = viewer_run(export_experiment(definition, format="viewer")["data"])
                self.assertEqual(view["samples"], result["trajectory"])

    def test_incline_friction(self):
        r = simulate("incline", angle=math.pi/6, friction=0.2, duration=2)
        a = 9.81*(0.5-0.2*math.cos(math.pi/6))
        self.assertAlmostEqual(r["quantities"]["distance"], 2*a)
        self.assertAlmostEqual(r["quantities"]["acceleration"], a)
        self.assertEqual(simulate("incline", angle=0.1, friction=1)["quantities"]["distance"], 0)

    def test_spring_and_pendulum(self):
        r = simulate("spring", mass=1, stiffness=4, displacement=1, duration=math.pi/4,
                     timestep=math.pi/400)
        self.assertAlmostEqual(r["quantities"]["displacement"], 0, places=7)
        self.assertAlmostEqual(r["quantities"]["energy"], 2)
        r = solve_question("A pendulum is 2 m long and swings from 60 degrees. What is its period?")
        self.assertAlmostEqual(r["answer"]["value"], pendulum_reference(2, math.pi/3))

    def test_collision_and_rotation(self):
        r = simulate("collision", mass1=2, mass2=1, velocity1=3, velocity2=0,
                     restitution=0.5, gap=0, duration=1)
        self.assertAlmostEqual(r["event"]["velocity1"], 1.5)
        self.assertAlmostEqual(r["event"]["velocity2"], 3)
        self.assertAlmostEqual(r["quantities"]["momentum"], 6)
        r = simulate("rotation", inertia=2, angular_velocity=1, angular_acceleration=3, duration=2)
        self.assertAlmostEqual(r["quantities"]["angle"], 8)
        self.assertAlmostEqual(r["quantities"]["torque"], 6)
        self.assertEqual(r["verification"]["status"], "PASS")

    def test_kinematics_matches_rigid_body_within_integration_error(self):
        from simbridge import World
        from simbridge.physics import MujocoBackend

        world = World(gravity=(0, 0, -9.81), timestep=0.001)
        world.add_sphere("body", radius=0.1, mass=1, position=(0, 0, 10))
        backend = MujocoBackend(world)
        backend.set_velocity("body", (3, 0, 4), (0, 0, 0))
        backend.step(1000)
        exact = simulate("projectile", velocity=[3, 0, 4], height=10,
                         duration=1, timestep=0.001)
        self.assertAlmostEqual(backend.get_position("body")[2],
                               exact["final"]["bodies"]["body"]["position"][2], delta=0.005)

    def test_invalid_models(self):
        for kind, params in (("incline", {"angle": math.pi/2}),
                             ("spring", {"stiffness": 0}),
                             ("pendulum", {"length": -1}),
                             ("collision", {"restitution": 2})):
            self.assertFalse(simulate(kind, **params)["ok"])
        self.assertIn("mechanics", capabilities()["capabilities"]["domains"])

    def test_kinematics_without_optional_solver(self):
        r = simulate("projectile", velocity=[3, 0, 4], duration=1)
        self.assertEqual(r["metadata"]["solver"], "closed_form")
        self.assertAlmostEqual(r["final"]["bodies"]["body"]["position"][2], 10+4-9.81/2)
        view = viewer_run(export_experiment(r["experiment"], format="viewer")["data"])
        self.assertEqual(view["samples"][-1], r["final"])


class LessonTests(unittest.TestCase):
    def test_question_and_evidence(self):
        r = solve_question("A ball is dropped from 20 m. What is its impact speed?")
        self.assertEqual(r["status"], "solved")
        self.assertAlmostEqual(r["answer"]["value"], math.sqrt(2*9.81*20))
        self.assertEqual(r["answer"]["evidence"]["verification"], "PASS")
        self.assertTrue(r["viewer"]["narration"]["cues"])
        self.assertEqual(viewer_run(r["viewer"])["verification"]["status"], "PASS")

    def test_missing_and_ambiguous(self):
        q = "A projectile is launched at 20 m/s. What is its range?"
        self.assertIn("angle", solve_question(q)["missing"])
        r = solve_question(q, answers={"angle": math.pi/6})
        self.assertEqual(r["status"], "solved")
        self.assertIn("speed", solve_question(
            "A projectile is launched at 20 m/s or 30 m/s at 30 degrees. What is its range?"
        )["missing"])

    def test_elevated_projectile_and_rotation(self):
        result = solve_question("A projectile is launched at 20 m/s from 10 m at 30 degrees. What is its range?")
        expected = 20*math.cos(math.pi/6)*(10+math.sqrt(100+2*9.81*10))/9.81
        self.assertAlmostEqual(result["answer"]["value"], expected)
        result = solve_question("A rotating disk has inertia 2 kg*m² and angular acceleration 3 rad/s². What is the torque?")
        self.assertEqual(result["answer"]["value"], 6)

    def test_proposal_grounding(self):
        q = "A spring with mass 2 kg and stiffness 10 N/m. What is its period?"
        proposal = {"kind": "spring", "quantity": "period",
                    "parameters": {"mass": 2, "stiffness": 10, "gravity": 123}}
        self.assertIn("gravity", solve_question(q, proposal=proposal)["missing"])
        del proposal["parameters"]["gravity"]
        self.assertEqual(call_tool("solve_question", {"question": q, "proposal": proposal})["status"], "solved")
        self.assertEqual(solve_question("How does a circuit work?")["status"], "unsupported")
        self.assertFalse(solve_question("")["ok"])

    def test_all_reference_questions(self):
        count = 0
        for question, expected, unit in question_cases():
            with self.subTest(question=question):
                r = solve_question(question)
                self.assertEqual(r.get("status"), "solved", r.get("error"))
                self.assertEqual(r["answer"]["unit"], unit)
                self.assertAlmostEqual(r["answer"]["value"], expected, places=5)
                count += 1
        self.assertEqual(count, 100)


class ViewerRouteTests(unittest.TestCase):
    def test_lesson_prepare_and_playback_routes(self):
        from simbridge.viewer.server import Handler

        def post(path, payload):
            handler = object.__new__(Handler)
            body = json.dumps(payload).encode()
            handler.path = path
            handler.headers = {"Content-Length": str(len(body))}
            handler.rfile = io.BytesIO(body)
            response = []
            handler.respond = lambda status, content, content_type: response.append(
                (status, json.loads(content)))
            handler.do_POST()
            self.assertEqual(response[0][0], 200, response)
            return response[0][1]

        lesson = post("/lesson", {"question": "A spring with mass 2 kg and stiffness 10 N/m. What is its period?"})
        self.assertEqual(lesson["status"], "solved")
        self.assertEqual(post("/run", lesson["viewer"])["verification"]["status"], "PASS")
        scene = post("/prepare", {"kind": "spring", "parameters": {"mass": 3, "stiffness": 10}})
        self.assertEqual(post("/run", scene)["verification"]["status"], "PASS")


class JobTests(unittest.TestCase):
    def test_process_and_cancellation(self):
        definition = create_experiment("spring")["experiment"]
        self.assertTrue(run_isolated(definition, timeout=10)["ok"])
        cancelled = threading.Event()
        cancelled.set()
        self.assertEqual(run_isolated(definition, cancel_event=cancelled)["error"]["code"], "CANCELLED")


if __name__ == "__main__":
    unittest.main()
