import io
import json
import math
import unittest

from simbridge import World
from simbridge.physics import MujocoBackend
from simbridge.trajectory import (
    capture_trajectory, iter_trajectory, write_csv, write_json_lines,
)
from simbridge.verification import verify_contact, verify_motion, verify_positions


def make_backend(gravity=(0, 0, -9.81), height=10, timestep=0.002, ground=False):
    world = World(gravity=gravity, timestep=timestep)
    if ground:
        world.add_plane("ground")
    world.add_sphere("ball", radius=0.1, mass=1, position=(0, 0, height))
    return world, MujocoBackend(world)


class TestVerification(unittest.TestCase):
    def test_free_fall_and_stale_result(self):
        world, backend = make_backend()
        run = capture_trajectory(backend, ["ball"], 500, 50)
        self.assertAlmostEqual(run["samples"][-1]["time"], 1)
        self.assertIn("engine_version", run["metadata"])
        result = verify_motion(run, backend, "ball", model="free_fall")
        self.assertEqual(result.status, "PASS")
        self.assertTrue(result.is_current(backend))
        world.set_gravity((0, 0, -1))
        self.assertFalse(result.is_current(backend))
        self.assertEqual(verify_motion(run, backend, "ball").status, "INCONCLUSIVE")
        json.dumps(result.to_dict())

    def test_constant_velocity_and_projectile(self):
        for gravity, model in (((0, 0, 0), "constant_velocity"),
                               ((0, 0, -9.81), "projectile")):
            _, backend = make_backend(gravity=gravity)
            backend.set_velocity("ball", (2, 0, 3))
            run = capture_trajectory(backend, ["ball"], 250, 25)
            self.assertEqual(verify_motion(run, backend, "ball", model=model).status, "PASS")

    def test_constant_force_and_acceleration(self):
        _, backend = make_backend(gravity=(0, 0, 0))
        backend.apply_force("ball", (2, 0, 0))
        self.assertAlmostEqual(backend.get_acceleration("ball")[0][0], 2)
        run = capture_trajectory(backend, ["ball"], 250, 25)
        result = verify_motion(run, backend, "ball", model="constant_acceleration",
                               acceleration=(2, 0, 0))
        self.assertEqual(result.status, "PASS")
        self.assertEqual(verify_motion(run, backend, "ball").status, "INCONCLUSIVE")
        backend.clear_forces()
        self.assertFalse(result.is_current(backend))
        backend.reset()
        self.assertEqual(backend.metadata["applied_forces"], {})

    def test_torque_and_angular_velocity(self):
        _, backend = make_backend(gravity=(0, 0, 0))
        backend.apply_force("ball", (0, 0, 0), torque=(0, 0, 1))
        self.assertAlmostEqual(backend.get_acceleration("ball")[1][2], 250)
        backend.step(2)
        self.assertGreater(backend.get_velocity("ball")[1][2], 0)
        self.assertNotEqual(backend.get_orientation("ball"), (1, 0, 0, 0))

    def test_equilibrium_and_contact(self):
        _, backend = make_backend(height=0.1, ground=True)
        run = capture_trajectory(backend, ["ball", "ground"], 100, 10)
        self.assertEqual(verify_motion(run, backend, "ball", model="equilibrium",
                                       abs_tol=0.005).status, "PASS")
        _, backend = make_backend(height=1, ground=True)
        result = verify_contact(backend, "ball", "ground",
                                expected_time=math.sqrt(2 * 0.9 / 9.81),
                                steps=300, abs_tol=0.005)
        self.assertEqual(result.status, "PASS")

    def test_invalid_evidence_and_tolerances(self):
        _, backend = make_backend()
        run = capture_trajectory(backend, ["ball"], 2)
        reference = lambda t: (0, 0, 10)
        run["samples"][1]["bodies"]["ball"]["position"] = (0, float("nan"), 0)
        self.assertEqual(verify_positions(run, backend, "ball", reference).status,
                         "INCONCLUSIVE")
        with self.assertRaises(ValueError):
            verify_positions(run, backend, "ball", reference, abs_tol=-1)

    def test_tolerance_boundary(self):
        _, backend = make_backend()
        run = capture_trajectory(backend, ["ball"], 1)
        reference = lambda t: (1, 0, 10) if t == 0 else (0, 0, 10)
        self.assertEqual(verify_positions(run, backend, "ball", reference,
                                         abs_tol=1).status, "PASS")
        self.assertEqual(verify_positions(run, backend, "ball", reference,
                                         abs_tol=0.999).status, "FAIL")
        self.assertEqual(verify_positions(run, backend, "ball", reference,
                                         abs_tol=0, rel_tol=0.1).status, "PASS")

    def test_contact_window_too_short(self):
        _, backend = make_backend(height=10, ground=True)
        result = verify_contact(backend, "ball", "ground", expected_time=1,
                                steps=10)
        self.assertEqual(result.status, "INCONCLUSIVE")

    def test_streaming_exports_and_reset(self):
        _, backend = make_backend()
        stream = iter_trajectory(backend, ["ball"], 5, 2)
        self.assertEqual(next(stream)["time"], 0)
        self.assertEqual(backend.time, 0)
        self.assertAlmostEqual(next(stream)["time"], 0.004)
        stream.close()
        backend.reset()
        output = io.StringIO()
        write_json_lines(iter_trajectory(backend, ["ball"], 5, 2), output, backend.metadata)
        self.assertEqual(len(output.getvalue().splitlines()), 5)
        backend.reset()
        output = io.StringIO()
        write_csv(iter_trajectory(backend, ["ball"], 5, 2), output)
        self.assertEqual(len(output.getvalue().splitlines()), 5)

    def test_energy_drift(self):
        _, backend = make_backend(timestep=0.001)
        initial = sum(backend.get_energy())
        backend.step(1000)
        self.assertLess(abs(sum(backend.get_energy()) - initial) / initial, 0.001)


if __name__ == "__main__":
    unittest.main()
