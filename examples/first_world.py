
from simbridge import World

# Create a physics world
world = World(
    gravity=(0, 0, -9.81),
    timestep=0.002,
)

# Add a ground plane
world.add_plane(
    name="ground",
    position=(0, 0, 0),
)

# Add a ball 10 metres above ground
ball = world.add_sphere(
    name="ball",
    radius=0.1,
    mass=2.0,
    position=(0, 0, 10),
    friction=0.5,
    restitution=0.7,
)

# Add a box beside it
box = world.add_box(
    name="box",
    size=(1, 1, 1),
    mass=5.0,
    position=(2, 0, 5),
)

# Inspect the scene
print("Objects in world:")

for obj in world.objects():
    print(
        obj.name,
        obj.shape,
        "Mass:", obj.mass,
        "Position:", obj.position,
    )

# Export experiment configuration
with open("experiment.json", "w") as file:
    file.write(world.to_json())

print("\nExperiment exported successfully!")
