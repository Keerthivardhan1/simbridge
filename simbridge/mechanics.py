"""Idealized 3D mechanics models. Angles are radians and quantities use SI units."""
from hashlib import sha256
import json
from math import cos, sin, sqrt, pi, hypot

from simbridge.core.models import Body, Plane, validate_number, validate_vec3
from simbridge.world import World

MODELS = ("incline", "spring", "pendulum", "circular_motion", "collision", "rotation")
VERSION = "1.0"

# Defaults are for the SDK. The student workflow requests missing problem data.
DEFAULTS = {
    "incline": {"angle": pi/6, "friction": 0, "mass": 1},
    "spring": {"mass": 1, "stiffness": 10, "displacement": 1, "initial_velocity": 0},
    "pendulum": {"length": 1, "angle": pi/6, "angular_velocity": 0, "mass": 1},
    "circular_motion": {"radius": 1, "speed": 1, "mass": 1},
    "collision": {"mass1": 1, "mass2": 1, "velocity1": 2, "velocity2": 0,
                  "gap": 1, "radius": 0.1, "restitution": 1},
    "rotation": {"inertia": 1, "angular_velocity": 1, "angular_acceleration": 0},
}


def parameters(kind, values):
    if kind not in MODELS:
        raise ValueError("Unknown mechanics model")
    if set(values) - set(DEFAULTS[kind]):
        raise ValueError(f"Unknown {kind} parameters: {sorted(set(values) - set(DEFAULTS[kind]))}")
    p = {k: validate_number(v, k) for k, v in (DEFAULTS[kind] | values).items()}
    for key in ("mass", "mass1", "mass2", "length", "stiffness", "radius", "inertia"):
        if key in p and p[key] <= 0:
            raise ValueError(f"{key} must be positive")
    if kind == "incline" and not (0 <= p["angle"] < pi/2 and p["friction"] >= 0):
        raise ValueError("Incline needs 0 <= angle < pi/2 and friction >= 0")
    if kind == "pendulum" and abs(p["angle"]) > pi/2:
        raise ValueError("Pendulum initial angle must be within ±pi/2")
    if kind == "circular_motion" and p["speed"] < 0:
        raise ValueError("Speed must be non-negative")
    if kind == "collision" and (p["gap"] < 0 or not 0 <= p["restitution"] <= 1):
        raise ValueError("Collision needs gap >= 0 and restitution between 0 and 1")
    return p


def make_world(kind, p, gravity, timestep):
    g = validate_vec3(gravity, "gravity")
    if g[0] != 0 or g[1] != 0 or g[2] >= 0:
        raise ValueError("These models require downward vertical gravity")
    w = World(gravity=g, timestep=timestep)
    if kind == "incline":
        a = p["angle"]
        w.scene.add(Body("ramp", Plane(), 0, rotation=(0, a, 0)))
        w.add_sphere("body", 0.1, p["mass"], position=(0.1*sin(a), 0, 0.1*cos(a)))
    elif kind == "spring":
        w.add_sphere("anchor", 0.06, 0, position=(0, 0, 1))
        w.add_sphere("body", 0.1, p["mass"], position=(p["displacement"], 0, 1))
    elif kind == "pendulum":
        l, a = p["length"], p["angle"]
        w.add_sphere("pivot", 0.06, 0, position=(0, 0, l))
        w.add_sphere("body", 0.1, p["mass"], position=(l*sin(a), 0, l-l*cos(a)))
    elif kind == "circular_motion":
        w.add_sphere("center", 0.06, 0, position=(0, 0, 1))
        w.add_sphere("body", 0.1, p["mass"], position=(p["radius"], 0, 1))
    elif kind == "collision":
        r, d = p["radius"], p["radius"] + p["gap"]/2
        w.add_sphere("first", r, p["mass1"], position=(-d, 0, 1))
        w.add_sphere("second", r, p["mass2"], position=(d, 0, 1))
    else:
        w.add_box("body", (1, 0.35, 0.2), 1, position=(0, 0, 1))
    return w


def _body(position, velocity=(0, 0, 0), orientation=(1, 0, 0, 0), angular=(0, 0, 0)):
    return {"position": list(position), "orientation": list(orientation),
            "linear_velocity": list(velocity), "angular_velocity": list(angular)}


def _rk4(theta, omega, dt, length, g):
    def f(a, v):
        return v, -g/length*sin(a)
    a1, v1 = f(theta, omega)
    a2, v2 = f(theta+dt*a1/2, omega+dt*v1/2)
    a3, v3 = f(theta+dt*a2/2, omega+dt*v2/2)
    a4, v4 = f(theta+dt*a3, omega+dt*v3)
    return (theta+dt*(a1+2*a2+2*a3+a4)/6,
            omega+dt*(v1+2*v2+2*v3+v4)/6)


def record(definition, world, check_time):
    """Run a validated model. The caller bounds steps and sampling first."""
    spec = definition["mechanics"]
    kind = spec["kind"]
    p = parameters(kind, spec["parameters"])
    canonical = make_world(kind, p, world.config.gravity, world.config.timestep).to_dict()
    if canonical["objects"] != world.to_dict()["objects"]:
        raise ValueError("Mechanics scene differs from its model parameters")
    g = -world.config.gravity[2]
    if world.config.gravity[:2] != (0, 0) or g <= 0:
        raise ValueError("Mechanics models require downward vertical gravity")
    dt, steps, interval = world.config.timestep, definition["steps"], definition["sample_every"]
    scene = world.to_json(indent=None)
    metadata = {
        "engine": "simbridge-mechanics", "engine_version": VERSION,
        "solver": "rk4" if kind == "pendulum" else "closed_form",
        "timestep": dt, "gravity": list(world.config.gravity),
        "world_revision": world.revision,
        "scene_hash": sha256(scene.encode()).hexdigest(),
        "model": kind, "parameters": p, "applied_forces": {},
    }
    theta, omega = p.get("angle", 0), p.get("angular_velocity", 0)
    samples, quantities, checks = [], {}, []
    config = definition.get("verification") or {}
    if config.get("model", kind) != kind:
        raise ValueError("Verification model must match the mechanics model")
    abs_tol = validate_number(config.get("abs_tol", 1e-6), "abs_tol", minimum=0)
    rel_tol = validate_number(config.get("rel_tol", 1e-6), "rel_tol", minimum=0)
    event = None
    if kind == "collision":
        u1, u2, m, n, e = (p[k] for k in ("velocity1", "velocity2", "mass1", "mass2", "restitution"))
        hit = p["gap"]/(u1-u2) if u1 > u2 else None
        va = ((m-e*n)*u1+(1+e)*n*u2)/(m+n)
        vb = ((1+e)*m*u1+(n-e*m)*u2)/(m+n)
    if kind == "incline":
        a = max(0, g*(sin(p["angle"])-p["friction"]*cos(p["angle"])))
    if kind == "spring":
        frequency = sqrt(p["stiffness"]/p["mass"])

    def sample(t, th, om):
        nonlocal quantities, event
        static = {}
        if kind == "incline":
            angle, mu, mass = p["angle"], p["friction"], p["mass"]
            d, speed = a*t*t/2, a*t
            direction = (cos(angle), 0, -sin(angle))
            pos = tuple(world.get_object("body").position[i]+direction[i]*d for i in range(3))
            vel = tuple(x*speed for x in direction)
            static["ramp"] = _body((0, 0, 0), orientation=(cos(angle/2), 0, sin(angle/2), 0))
            static["body"] = _body(pos, vel)
            quantities = {"distance": d, "speed": speed, "acceleration": a,
                          "kinetic_energy": mass*speed**2/2,
                          "friction_work": -mu*mass*g*cos(angle)*d if a > 0 else 0}
        elif kind == "spring":
            x0, v0, k, m = (p[key] for key in ("displacement", "initial_velocity", "stiffness", "mass"))
            x = x0*cos(frequency*t)+v0/frequency*sin(frequency*t)
            v = -x0*frequency*sin(frequency*t)+v0*cos(frequency*t)
            static["anchor"] = _body((0, 0, 1))
            static["body"] = _body((x, 0, 1), (v, 0, 0))
            quantities = {"displacement": x, "speed": abs(v), "period": 2*pi/frequency,
                          "energy": m*v*v/2+k*x*x/2}
        elif kind == "pendulum":
            l, m = p["length"], p["mass"]
            static["pivot"] = _body((0, 0, l))
            static["body"] = _body((l*sin(th), 0, l-l*cos(th)),
                                   (l*cos(th)*om, 0, l*sin(th)*om))
            quantities = {"angle": th, "angular_velocity": om,
                          "energy": m*l*l*om*om/2+m*g*l*(1-cos(th))}
        elif kind == "circular_motion":
            r, speed = p["radius"], p["speed"]
            phase = speed*t/r
            static["center"] = _body((0, 0, 1))
            static["body"] = _body((r*cos(phase), r*sin(phase), 1),
                                   (-speed*sin(phase), speed*cos(phase), 0))
            quantities = {"speed": speed, "centripetal_acceleration": speed**2/r,
                          "kinetic_energy": p["mass"]*speed**2/2}
        elif kind == "collision":
            r = p["radius"]
            after = hit is not None and t >= hit
            if after:
                x1 = -r + va*(t-hit) + (u1*hit-p["gap"]/2)
                x2 = r + vb*(t-hit) + (u1*hit-p["gap"]/2)
                v1, v2 = va, vb
                event = {"time": hit, "velocity1": va, "velocity2": vb}
            else:
                x1, x2 = -r-p["gap"]/2+u1*t, r+p["gap"]/2+u2*t
                v1, v2 = u1, u2
            static["first"] = _body((x1, 0, 1), (v1, 0, 0))
            static["second"] = _body((x2, 0, 1), (v2, 0, 0))
            quantities = {"momentum": p["mass1"]*v1+p["mass2"]*v2,
                          "kinetic_energy": (p["mass1"]*v1*v1+p["mass2"]*v2*v2)/2,
                          "velocity1": v1, "velocity2": v2}
        else:
            angle = p["angular_velocity"]*t+p["angular_acceleration"]*t*t/2
            speed = p["angular_velocity"]+p["angular_acceleration"]*t
            static["body"] = _body((0, 0, 1), orientation=(cos(angle/2), 0, 0, sin(angle/2)),
                                   angular=(0, 0, speed))
            quantities = {"angle": angle, "angular_velocity": speed,
                          "torque": p["inertia"]*p["angular_acceleration"],
                          "kinetic_energy": p["inertia"]*speed*speed/2}
        samples.append({"time": t, "bodies": static})
        return quantities.copy()

    initial = sample(0, theta, omega)
    for step in range(1, steps+1):
        if step % 100 == 0:
            check_time()
        if kind == "pendulum":
            theta, omega = _rk4(theta, omega, dt, p["length"], g)
        if step % interval == 0 or step == steps:
            current = sample(step*dt, theta, omega)
            if kind == "pendulum":
                checks.append((samples[-1]["time"], "energy", initial["energy"], current["energy"]))
            elif kind == "spring":
                checks.append((step*dt, "energy", initial["energy"], current["energy"]))
            elif kind == "circular_motion":
                pos = samples[-1]["bodies"]["body"]["position"]
                checks.append((step*dt, "radius", p["radius"], hypot(pos[0], pos[1])))
            elif kind == "incline":
                checks.append((step*dt, "speed_squared", 2*a*current["distance"], current["speed"]**2))
            elif kind == "collision":
                momentum = p["mass1"]*p["velocity1"]+p["mass2"]*p["velocity2"]
                initial_energy = (p["mass1"]*p["velocity1"]**2+p["mass2"]*p["velocity2"]**2)/2
                checks.append((step*dt, "momentum", momentum, current["momentum"]))
                if event:
                    expected = initial_energy - (1-p["restitution"]**2)*p["mass1"]*p["mass2"]/(p["mass1"]+p["mass2"])*(p["velocity1"]-p["velocity2"])**2/2
                    checks.append((step*dt, "energy_after", expected, current["kinetic_energy"]))
            else:
                expected = initial["kinetic_energy"] + current["torque"]*current["angle"]
                checks.append((step*dt, "work_energy", expected, current["kinetic_energy"]))
    evidence = []
    for t, quantity, expected, measured in checks:
        error = abs(expected-measured)
        limit = max(abs_tol, rel_tol * abs(expected))
        evidence.append({"time": t, "quantity": quantity, "expected": expected, "measured": measured,
                         "absolute_error": error, "tolerance": limit, "passed": error <= limit})
    assumptions = {
        "incline": "Sliding point mass, starts at rest; equal static and kinetic friction coefficients.",
        "spring": "Horizontal, linear Hooke spring with no damping.",
        "pendulum": "Massless rigid rod, point bob, no drag; nonlinear angle integrated with RK4.",
        "circular_motion": "Constant speed on a horizontal circle with an ideal constraint.",
        "collision": "Instantaneous one-dimensional impact with the specified restitution.",
        "rotation": "Rigid body about a fixed axis with constant torque and inertia.",
    }
    worst = max(evidence, key=lambda row: row["absolute_error"] - row["tolerance"]) if evidence else None
    verification = {"status": "PASS" if evidence and all(r["passed"] for r in evidence) else "FAIL",
                    "reason": "Model invariant or kinematic relation at sampled times.",
                    "metadata": metadata, "assumptions": [assumptions[kind]],
                    "evidence": evidence, "evidence_count": len(evidence),
                    "evidence_truncated": False}
    if kind == "collision":
        quantities["collision_time"] = hit if hit is not None and hit <= steps*dt else None
    return {"metadata": metadata, "samples": samples, "verification": verification,
            "quantities": quantities, "event": event}
