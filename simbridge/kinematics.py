"""Analytical motion for a single nonrotating body under constant acceleration."""
from hashlib import sha256
from types import SimpleNamespace

from simbridge.core.models import validate_vec3
from simbridge.verification import verify_motion

KINDS = ("free_fall", "projectile", "constant_velocity", "constant_acceleration")


def record(definition, world, check_time):
    if definition.get("kind") not in KINDS:
        raise ValueError("Unsupported kinematics preset")
    objects = world.objects()
    if len(objects) != 1 or objects[0].name != "body" or objects[0].mass <= 0:
        raise ValueError("Kinematics requires one dynamic body named body")
    body = objects[0]
    if any(body.rotation):
        raise ValueError("Kinematics requires zero initial rotation")
    velocities = definition.get("velocities", {})
    forces = definition.get("forces", {})
    if set(velocities) - {"body"} or set(forces) - {"body"}:
        raise ValueError("Unknown kinematics body")
    motion = velocities.get("body", {})
    v = validate_vec3(motion.get("linear", (0, 0, 0)), "linear velocity")
    if any(validate_vec3(motion.get("angular", (0, 0, 0)), "angular velocity")):
        raise ValueError("Kinematics requires zero angular velocity")
    force = forces.get("body", {})
    f = validate_vec3(force.get("force", (0, 0, 0)), "force")
    if any(validate_vec3(force.get("torque", (0, 0, 0)), "torque")):
        raise ValueError("Kinematics does not support torque")
    acceleration = tuple(world.config.gravity[i] + f[i]/body.mass for i in range(3))
    metadata = {"engine": "simbridge-kinematics", "engine_version": "1.0",
                "solver": "closed_form", "timestep": world.config.timestep,
                "gravity": list(world.config.gravity), "world_revision": world.revision,
                "scene_hash": sha256(world.to_json(indent=None).encode()).hexdigest(),
                "applied_forces": forces}
    steps, interval = definition["steps"], definition["sample_every"]
    samples = []
    for step in [*range(0, steps, interval), steps]:
        check_time()
        t = step*world.config.timestep
        position = [body.position[i]+v[i]*t+acceleration[i]*t*t/2 for i in range(3)]
        velocity = [v[i]+acceleration[i]*t for i in range(3)]
        samples.append({"time": t, "bodies": {"body": {
            "position": position, "linear_velocity": velocity,
            "orientation": [1, 0, 0, 0], "angular_velocity": [0, 0, 0],
        }}})
    config = definition.get("verification")
    verification = None
    if config is not None:
        backend = SimpleNamespace(metadata=metadata)
        verification = verify_motion({"metadata": metadata, "samples": samples}, backend,
                                     **config).to_dict()
    return {"metadata": metadata, "samples": samples, "verification": verification}
