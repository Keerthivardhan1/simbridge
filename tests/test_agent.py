import json
import subprocess
import sys
import unittest
from unittest.mock import patch

from simbridge import (
    World, call_tool, capabilities, create_experiment, export_experiment, observe,
    run_experiment, scene_experiment, simulate, tool_schemas, verify,
)
from simbridge.viewer.server import run_experiment as run_viewer


class TestAgentSDK(unittest.TestCase):
    def test_presets_and_json(self):
        for kind, params in (
            ("free_fall", {"height": 10}),
            ("projectile", {"velocity": [3, 0, 4]}),
            ("constant_velocity", {"velocity": [2, 0, 0]}),
            ("constant_acceleration", {"acceleration": [2, 0, 0]}),
        ):
            with self.subTest(kind=kind):
                result = simulate(kind, **params)
                self.assertTrue(result["ok"], result)
                self.assertEqual(result["verification"]["status"], "PASS")
                self.assertNotIn("trajectory", result)
                self.assertEqual(json.loads(json.dumps(result, allow_nan=False)), result)
                self.assertLessEqual(len(result["verification"]["evidence"]), 3)

    def test_replay_observe_and_verify(self):
        definition = create_experiment("free_fall", height=20)["experiment"]
        first = run_experiment(definition, include_trajectory=True)
        second = run_experiment(json.loads(json.dumps(definition)), include_trajectory=True)
        self.assertEqual(first, second)
        self.assertEqual(observe(definition, names=["body"])["samples"], first["trajectory"])
        checked = verify(definition, include_evidence=True)["verification"]
        self.assertEqual(len(checked["evidence"]), len(first["trajectory"]))
        self.assertFalse(observe(definition, names=["missing"])["ok"])

    def test_viewer_export_with_force(self):
        result = simulate("constant_acceleration", acceleration=[2, 0, 0])
        exported = export_experiment(result["experiment"], format="viewer")["data"]
        viewer = run_viewer(exported)
        self.assertAlmostEqual(viewer["samples"][-1]["bodies"]["body"]["position"][0],
                               result["final"]["bodies"]["body"]["position"][0])

    def test_custom_scene(self):
        world = World()
        world.add_plane("ground")
        world.add_box("box", size=(1, 1, 1), mass=2, position=(0, 0, 5))
        definition = scene_experiment(
            world, steps=10, sample_every=5,
            velocities={"box": {"linear": [1, 0, 0]}},
        )["experiment"]
        result = run_experiment(definition, include_trajectory=True)
        self.assertTrue(result["ok"], result)
        self.assertIsNone(result["verification"])
        self.assertGreater(result["final"]["bodies"]["box"]["position"][0], 0)
        self.assertEqual(result["camera_plan"]["keyframes"][0]["focus"], "box")

    def test_errors_and_limits(self):
        self.assertEqual(simulate("unknown")["error"]["code"], "UNSUPPORTED_EXPERIMENT")
        self.assertEqual(simulate("free_fall", velocity=[1, 0, 0])["error"]["code"], "INVALID_ARGUMENT")
        self.assertEqual(simulate("free_fall", duration=100, limits={"max_steps": 10})
                         ["error"]["code"], "LIMIT_EXCEEDED")
        self.assertEqual(simulate("constant_acceleration")["error"]["code"], "INVALID_ARGUMENT")
        self.assertFalse(simulate("free_fall", mass=float("nan"))["ok"])
        self.assertFalse(simulate("free_fall", include_trajectory="yes")["ok"])
        with patch("simbridge.agent.monotonic", side_effect=[0, 10]):
            result = simulate("free_fall", limits={"max_seconds": 0.1})
        self.assertEqual(result["error"]["code"], "TIME_LIMIT")

    def test_tool_dispatch(self):
        schemas = tool_schemas()
        self.assertIn("simulate", [s["function"]["name"] for s in schemas])
        self.assertTrue(capabilities()["ok"])
        result = call_tool("simulate", {"kind": "projectile", "parameters": {"velocity": [1, 0, 2]}})
        self.assertTrue(result["ok"], result)
        self.assertEqual(call_tool("missing")["error"]["code"], "UNKNOWN_TOOL")
        self.assertFalse(call_tool("simulate", {"kind": "free_fall", "extra": 1})["ok"])
        response = subprocess.run(
            [sys.executable, "-m", "simbridge"], input='{"name":"capabilities"}',
            capture_output=True, text=True, check=True,
        )
        self.assertTrue(json.loads(response.stdout)["ok"])

    def test_import_does_not_load_solver(self):
        subprocess.run([sys.executable, "-c",
                        "import simbridge, sys; assert 'mujoco' not in sys.modules"], check=True)


if __name__ == "__main__":
    unittest.main()
