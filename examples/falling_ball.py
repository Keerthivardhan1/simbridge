
from simbridge import World
from simbridge.physics import MujocoBackend


# 1. Define the experiment
world = World(
    gravity=(0, 0, -9.81),
    timestep=0.002,
)

world.add_plane(
    name="ground",
    position=(0, 0, 0),
)

world.add_sphere(
    name="ball",
    radius=0.1,
    mass=1.0,
    position=(0, 0, 10),
    restitution=0.0,
)

# 2. Create the physics backend
backend = MujocoBackend(world)

print("Initial position:", backend.get_position("ball"))

# 3. Simulate one second
backend.step(steps=500)

# 4. Read actual simulation results
print("Simulation time:", backend.time)
print("Final position:", backend.get_position("ball"))

# 5. Compare against theoretical physics
expected_z = 10 + (0.5 * -9.81 * backend.time**2)
actual_z = backend.get_position("ball")[2]

error = abs(actual_z - expected_z)

print("Theoretical height:", expected_z)
print("Simulated height:", actual_z)
print("Absolute error:", error)
