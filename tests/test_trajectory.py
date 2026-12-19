import json
import unittest

from simbridge import World
from simbridge.physics import MujocoBackend
from simbridge.trajectory import record_trajectory


class TestTrajectory(unittest.TestCase):
    def setUp(self):
        self.world = World(timestep=0.01)
        self.world.add_sphere("ball", radius=0.1, mass=1, position=(0, 0, 10))
        self.backend = MujocoBackend(self.world)

    def test_samples_live_state_and_final_partial_interval(self):
        samples = record_trajectory(self.backend, ["ball"], steps=5, sample_every=2)
        self.assertEqual(len(samples), 4)
        for sample, time in zip(samples, (0, 0.02, 0.04, 0.05)):
            self.assertAlmostEqual(sample["time"], time)
        self.assertEqual(samples[0]["bodies"]["ball"]["position"], (0, 0, 10))
        final = samples[-1]["bodies"]["ball"]
        self.assertEqual(final["position"], self.backend.get_position("ball"))
        self.assertAlmostEqual(final["linear_velocity"][2], -9.81 * 0.05)
        self.assertEqual(final["orientation"], (1, 0, 0, 0))
        self.assertEqual(len(json.loads(json.dumps(samples))), 4)

    def test_starts_at_current_time(self):
        self.backend.step(3)
        samples = record_trajectory(self.backend, ["ball"], steps=2)
        self.assertAlmostEqual(samples[0]["time"], 0.03)
        self.assertAlmostEqual(samples[-1]["time"], 0.05)

    def test_invalid_arguments_do_not_advance(self):
        for names, steps, interval in ((["ball"], 0, 1), (["ball"], 1, False),
                                       ([], 1, 1), (["ball", "ball"], 1, 1),
                                       ("ball", 1, 1)):
            with self.subTest(names=names, steps=steps, interval=interval):
                with self.assertRaises(ValueError):
                    record_trajectory(self.backend, names, steps, interval)
        with self.assertRaises(KeyError):
            record_trajectory(self.backend, ["missing"], 1)
        self.assertEqual(self.backend.time, 0)

    def test_changed_world_is_rejected(self):
        self.world.set_gravity((0, 0, -1))
        with self.assertRaises(RuntimeError):
            record_trajectory(self.backend, ["ball"], 1)


if __name__ == "__main__":
    unittest.main()
