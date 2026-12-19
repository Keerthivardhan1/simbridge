"""Measure a small headless simulation. Run in a fresh Python process."""

import resource
from time import perf_counter

start = perf_counter()
from simbridge import World
from simbridge.physics import MujocoBackend

imports_done = perf_counter()
world = World()
world.add_plane("ground")
world.add_sphere("ball", radius=0.1, mass=1, position=(0, 0, 10))
backend = MujocoBackend(world)
startup_done = perf_counter()
backend.step(500)
steps_done = perf_counter()

print(f"Imports: {(imports_done - start) * 1000:.2f} ms")
print(f"Scene and backend startup: {(startup_done - imports_done) * 1000:.2f} ms")
print(f"500 steps: {(steps_done - startup_done) * 1000:.2f} ms")
print(f"Position at {backend.time:.2f} s: {backend.get_position('ball')}")

# Larger scenes make startup and throughput costs visible.
for count in (10, 100):
    start = perf_counter()
    world = World()
    world.add_plane("ground")
    for index in range(count):
        world.add_sphere(f"ball_{index}", radius=0.1, mass=1,
                         position=(index * 0.3, 0, 10))
    backend = MujocoBackend(world)
    ready = perf_counter()
    backend.step(500)
    done = perf_counter()
    print(f"{count} bodies: startup {(ready - start) * 1000:.2f} ms, "
          f"{500 / (done - ready):.0f} steps/s")

# ru_maxrss is a process-wide high-water mark. Linux reports KiB.
print(f"Process peak RSS: {resource.getrusage(resource.RUSAGE_SELF).ru_maxrss} "
      "(platform units)")
