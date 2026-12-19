import math
import unittest

from simbridge.camera import (
    camera_at, camera_keyframe, camera_plan, orbit_camera, pan_camera,
)
from simbridge.viewer.server import default_experiment, run_experiment


class TestCamera(unittest.TestCase):
    def test_tracking_and_caption(self):
        frames = pan_camera(0, 2, (0, -4, 2), (4, -4, 2), (0, 0, 0),
                            (2, 0, 0), focus="ball")
        plan = camera_plan(frames, [{"start": 0, "end": 2, "text": "Observe the ball."}])
        pose = camera_at(plan, 1, {"ball": {"position": (10, 0, 3)}})
        self.assertEqual(pose["eye"], [12, -4, 5])
        self.assertEqual(pose["target"], [11, 0, 3])
        self.assertEqual(pose["caption"], "Observe the ball.")

    def test_orbit_and_validation(self):
        frames = orbit_camera(0, 2, radius=5, azimuth_start=0,
                              azimuth_end=math.pi, elevation=0)
        self.assertEqual(len(frames), 5)
        self.assertAlmostEqual(frames[0]["eye"][0], 5)
        self.assertAlmostEqual(frames[-1]["eye"][0], -5)
        with self.assertRaises(ValueError):
            camera_plan([frames[0], frames[0]])
        with self.assertRaises(ValueError):
            camera_keyframe(0, (0, 0, 0), (0, 0, 0))

    def test_viewer_accepts_plan_and_rejects_unknown_focus(self):
        spec = default_experiment()
        spec.pop("narration")
        spec["steps"] = 10
        spec["camera_plan"] = camera_plan([
            camera_keyframe(0, (4, -5, 3), (0, 0, 0), focus="ball")
        ])
        self.assertEqual(run_experiment(spec)["camera_plan"], spec["camera_plan"])
        spec["camera_plan"]["keyframes"][0]["focus"] = "missing"
        with self.assertRaises(ValueError):
            run_experiment(spec)


if __name__ == "__main__":
    unittest.main()
