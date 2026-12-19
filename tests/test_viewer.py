import json
import unittest

from simbridge import World
from simbridge.physics import MujocoBackend
from simbridge.viewer.server import default_experiment, run_experiment


class TestViewer(unittest.TestCase):
    def test_exported_scene_replays(self):
        spec = default_experiment()
        spec.pop("narration")
        spec["steps"] = 20
        spec["sample_every"] = 5
        first = run_experiment(spec)
        replay = run_experiment(json.loads(json.dumps(spec)))
        self.assertEqual(first, replay)
        world = World.from_json(json.dumps(spec["scene"]))
        self.assertEqual(world.to_dict(), spec["scene"])

    def test_render_payload_matches_backend(self):
        spec = default_experiment()
        spec.pop("narration")
        spec["scene"]["objects"][1]["shape"] = {"type": "box", "size": [1, 2, 3]}
        spec["steps"], spec["sample_every"] = 12, 4
        run = run_experiment(spec)
        backend = MujocoBackend(World.from_dict(spec["scene"]))
        backend.set_velocity("ball", *spec["velocities"]["ball"])
        for i, sample in enumerate(run["samples"]):
            if i:
                backend.step(4)
            body = sample["bodies"]["ball"]
            self.assertEqual(body["position"], backend.get_position("ball"))
            self.assertEqual(body["orientation"], backend.get_orientation("ball"))
            self.assertAlmostEqual(sample["time"], backend.time)
            self.assertEqual(body["linear_velocity"], backend.get_velocity("ball")[0])

    def test_invalid_scene_and_run(self):
        for change in (lambda s: s["scene"].update(version="9"),
                       lambda s: s.update(steps=100001),
                       lambda s: s["scene"]["objects"][1].update(mass=-1)):
            spec = default_experiment()
            change(spec)
            with self.assertRaises(ValueError):
                run_experiment(spec)


if __name__ == "__main__":
    unittest.main()
