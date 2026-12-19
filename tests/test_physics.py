
import unittest
import math

from simbridge import World
from simbridge.physics import MujocoBackend


class TestMujocoBackend(unittest.TestCase):

    def create_world(self):
        world = World(
            gravity=(0, 0, -9.81),
            timestep=0.002,
        )

        world.add_plane("ground")

        world.add_sphere(
            "ball",
            radius=0.1,
            mass=1.0,
            position=(0, 0, 10),
            restitution=0.0,
        )

        return world

    def test_initial_position(self):
        world = self.create_world()
        backend = MujocoBackend(world)

        position = backend.get_position("ball")

        self.assertAlmostEqual(position[2], 10.0, places=5)

    def test_ball_falls_under_gravity(self):
        world = self.create_world()
        backend = MujocoBackend(world)

        backend.step(steps=500)

        actual_z = backend.get_position("ball")[2]

        expected_z = 10 - (0.5 * 9.81 * 1.0**2)

        self.assertAlmostEqual(actual_z, expected_z, delta=0.03)

    def test_backend_rejects_modified_world(self):
        world = self.create_world()
        backend = MujocoBackend(world)

        world.set_gravity((0, 0, -5))

        with self.assertRaises(RuntimeError):
            backend.step()

    def test_reset(self):
        world = self.create_world()
        backend = MujocoBackend(world)

        backend.step(steps=500)
        backend.reset()

        self.assertAlmostEqual(backend.time, 0.0, places=7)
        self.assertAlmostEqual(
            backend.get_position("ball")[2],
            10.0,
            places=5,
        )

    def test_live_velocity_and_position(self):
        backend = MujocoBackend(self.create_world())
        self.assertEqual(backend.get_velocity("ball"), ((0.0, 0.0, 0.0), (0.0, 0.0, 0.0)))
        backend.step(500)
        linear, angular = backend.get_velocity("ball")
        self.assertAlmostEqual(linear[2], -9.81, places=5)
        self.assertEqual(angular, (0.0, 0.0, 0.0))
        self.assertAlmostEqual(backend.get_position("ball")[2], 5.08519, places=5)
        backend.reset()
        self.assertEqual(backend.get_velocity("ball")[0], (0.0, 0.0, 0.0))

    def test_orientation_and_unknown_body(self):
        world = World()
        world.add_box("box", size=(1, 1, 1), mass=1, rotation=(0, 0, math.pi / 2))
        backend = MujocoBackend(world)
        quaternion = backend.get_orientation("box")
        self.assertAlmostEqual(quaternion[0], math.sqrt(0.5))
        self.assertAlmostEqual(quaternion[3], math.sqrt(0.5))
        with self.assertRaises(KeyError):
            backend.get_velocity("missing")
        world.set_timestep(0.001)
        with self.assertRaises(RuntimeError):
            backend.get_orientation("box")

    def test_static_dynamic_and_reset(self):
        backend = MujocoBackend(self.create_world())
        with self.assertRaises(ValueError):
            backend.apply_force("ground", (1, 0, 0))
        with self.assertRaises(ValueError):
            backend.set_velocity("ground", (1, 0, 0))
        backend.set_velocity("ball", (1, 0, 0))
        backend.step(20)
        self.assertEqual(backend.get_position("ground"), (0, 0, 0))
        first = backend.get_position("ball")
        backend.reset()
        backend.set_velocity("ball", (1, 0, 0))
        backend.step(20)
        self.assertEqual(backend.get_position("ball"), first)

    def test_invalid_backend_configuration(self):
        with self.assertRaises(ValueError):
            MujocoBackend(World(timestep=0.2))
        world = World()
        world.add_sphere("ball", radius=0.1, mass=1, restitution=0.5)
        with self.assertRaises(NotImplementedError):
            MujocoBackend(world)

    
    def test_smaller_timestep_reduces_position_error(self):
        errors = []

        for timestep in (0.002, 0.001):
            world = World(
                gravity=(0, 0, -9.81),
                timestep=timestep,
            )

            world.add_sphere(
                "ball",
                radius=0.1,
                mass=1.0,
                position=(0, 0, 10),
            )

            backend = MujocoBackend(world)

            steps = round(1.0 / timestep)
            backend.step(steps=steps)

            actual_z = backend.get_position("ball")[2]
            expected_z = 10 - (0.5 * 9.81)

            errors.append(abs(actual_z - expected_z))

        self.assertLess(errors[1], errors[0])



if __name__ == "__main__":
    unittest.main()
