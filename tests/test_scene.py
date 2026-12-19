
import unittest

from simbridge import World


class TestWorld(unittest.TestCase):

    def setUp(self):
        self.world = World()

    def test_create_box(self):
        box = self.world.add_box(
            name="box",
            size=(1, 1, 1),
            mass=2,
            position=(0, 0, 5),
        )

        self.assertEqual(box.mass, 2)
        self.assertEqual(box.position, (0, 0, 5))

    def test_create_sphere(self):
        ball = self.world.add_sphere(
            name="ball",
            radius=0.5,
            mass=1,
        )

        self.assertEqual(ball.shape.radius, 0.5)

    def test_create_ground(self):
        ground = self.world.add_plane()

        self.assertEqual(ground.mass, 0)

    def test_duplicate_name_rejected(self):
        self.world.add_sphere("ball", 0.5, 1)

        with self.assertRaises(ValueError):
            self.world.add_sphere("ball", 0.2, 1)

    def test_invalid_mass_rejected(self):
        with self.assertRaises(ValueError):
            self.world.add_sphere("ball", 0.5, -1)

    def test_invalid_radius_rejected(self):
        with self.assertRaises(ValueError):
            self.world.add_sphere("ball", 0, 1)

    def test_remove_object(self):
        self.world.add_sphere("ball", 0.5, 1)

        self.world.remove_object("ball")

        self.assertEqual(len(self.world.objects()), 0)

    def test_json_export(self):
        self.world.add_sphere("ball", 0.5, 1)

        exported = self.world.to_dict()

        self.assertEqual(
            exported["objects"][0]["shape"]["type"],
            "sphere",
        )

    
    def test_nan_position_rejected(self):
        with self.assertRaises(ValueError):
            self.world.add_sphere(
                "ball",
                0.5,
                1,
                position=(0, 0, float("nan")),
            )

    def test_invalid_vector_length_rejected(self):
        with self.assertRaises(ValueError):
            self.world.add_sphere(
                "ball",
                0.5,
                1,
                position=(0, 0),
            )

    def test_list_position_normalized_to_tuple(self):
        ball = self.world.add_sphere(
            "ball",
            0.5,
            1,
            position=[0, 0, 10],
        )

        self.assertEqual(ball.position, (0.0, 0.0, 10.0))
        self.assertIsInstance(ball.position, tuple)

    def test_body_is_immutable(self):
        ball = self.world.add_sphere("ball", 0.5, 1)

        with self.assertRaises(AttributeError):
            ball.mass = 10

    def test_infinite_gravity_rejected(self):
        with self.assertRaises(ValueError):
            World(gravity=(0, 0, float("inf")))

    def test_initial_revision(self):
        self.assertEqual(self.world.revision, 0)

    def test_revision_increases_when_object_added(self):
        self.world.add_sphere("ball", 0.5, 1)

        self.assertEqual(self.world.revision, 1)

    def test_revision_increases_when_object_removed(self):
        self.world.add_sphere("ball", 0.5, 1)
        self.world.remove_object("ball")

        self.assertEqual(self.world.revision, 2)

    def test_revision_increases_when_gravity_changes(self):
        self.world.set_gravity((0, 0, -5))

        self.assertEqual(self.world.revision, 1)

    def test_revision_increases_when_timestep_changes(self):
        self.world.set_timestep(0.01)

        self.assertEqual(self.world.revision, 1)

    def test_revision_does_not_increase_for_same_gravity(self):
        self.world.set_gravity((0, 0, -9.81))

        self.assertEqual(self.world.revision, 0)

    def test_export_contains_revision(self):
        self.world.add_sphere("ball", 0.5, 1)

        exported = self.world.to_dict()

        self.assertEqual(exported["revision"], 1)



if __name__ == "__main__":
    unittest.main()
