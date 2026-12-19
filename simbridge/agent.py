"""Small, JSON-compatible entry points for developers and AI agents."""

from functools import wraps
from math import ceil, isfinite
from time import monotonic

from simbridge.camera import camera_plan, overview_plan
from simbridge.core.models import validate_number, validate_vec3
from simbridge.narration import narration_script
from simbridge.trajectory import observe_state
from simbridge.world import World
from simbridge import mechanics

API_VERSION = "1.0"
EXPERIMENT_FORMAT = "simbridge-experiment"
EXPERIMENT_VERSION = "1.0"
MODELS = ("free_fall", "projectile", "constant_velocity", "constant_acceleration", *mechanics.MODELS)
DEFAULT_LIMITS = {"max_steps": 10000, "max_bodies": 32, "max_samples": 1001, "max_seconds": 5}
HARD_LIMITS = {"max_steps": 100000, "max_bodies": 100, "max_samples": 5001, "max_seconds": 30}
MAX_BODY_SAMPLES = 50000


class AgentError(Exception):
    def __init__(self, code, message, **details):
        super().__init__(message)
        self.code, self.details = code, details


def operation(function):
    @wraps(function)
    def wrapped(*args, **kwargs):
        try:
            return _json_values({"ok": True, "api_version": API_VERSION, **function(*args, **kwargs)})
        except AgentError as exc:
            error = {"code": exc.code, "message": str(exc), "details": exc.details}
        except ImportError as exc:
            error = {"code": "DEPENDENCY_MISSING", "message": str(exc), "details": {}}
        except (ValueError, TypeError, KeyError, OverflowError) as exc:
            error = {"code": "INVALID_ARGUMENT", "message": str(exc), "details": {}}
        except RuntimeError as exc:
            error = {"code": "ENGINE_ERROR", "message": str(exc), "details": {}}
        return {"ok": False, "api_version": API_VERSION, "error": error}
    return wrapped


def _json_values(value):
    if isinstance(value, dict):
        return {key: _json_values(item) for key, item in value.items()}
    if isinstance(value, (tuple, list)):
        return [_json_values(item) for item in value]
    if isinstance(value, float) and not isfinite(value):
        raise AgentError("ENGINE_ERROR", "The result contains a non-finite number.")
    return value


def _positive_int(value, name):
    if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
        raise ValueError(f"{name} must be a positive integer")
    return value


def _limits(values):
    limits = DEFAULT_LIMITS.copy()
    if values is not None:
        if not isinstance(values, dict) or set(values) - set(limits):
            raise ValueError("Unknown execution limit")
        limits.update(values)
    for name, value in limits.items():
        if name == "max_seconds":
            value = validate_number(value, name, minimum=0.001, maximum=HARD_LIMITS[name])
        else:
            _positive_int(value, name)
            if value > HARD_LIMITS[name] or (name == "max_samples" and value < 2):
                raise ValueError(f"{name} is outside supported limits")
    return limits


def _definition(world, steps, sample_every=None, velocities=None, forces=None,
                verification=None, camera=None, narration=None):
    _positive_int(steps, "steps")
    if sample_every is None:
        sample_every = max(1, ceil(steps / 100))
    _positive_int(sample_every, "sample_every")
    if not isinstance(world, World):
        world = World.from_dict(world)
    definition = {
        "format": EXPERIMENT_FORMAT, "version": EXPERIMENT_VERSION,
        "scene": world.to_dict(), "steps": steps, "sample_every": sample_every,
        "velocities": velocities or {}, "forces": forces or {},
    }
    if verification is not None:
        definition["verification"] = verification
    if camera is not None:
        definition["camera_plan"] = camera_plan(**camera)
    if narration is not None:
        definition["narration"] = narration_script(**narration)
    return definition


@operation
def scene_experiment(world, *, steps, sample_every=None, velocities=None, forces=None,
                     verification=None, camera=None, narration=None):
    """Create a portable definition from a World or exported scene."""
    return {"experiment": _definition(world, steps, sample_every, velocities, forces,
                                      verification, camera, narration)}


def _create(kind, parameters):
    if kind not in MODELS:
        raise AgentError("UNSUPPORTED_EXPERIMENT", "Choose a supported experiment.",
                         supported=list(MODELS))
    if kind in mechanics.MODELS:
        return _create_mechanics(kind, parameters)
    allowed = {"height", "position", "velocity", "gravity", "mass", "radius", "duration",
               "timestep", "sample_every", "acceleration", "abs_tol", "rel_tol",
               "camera", "narration"}
    if set(parameters) - allowed:
        raise ValueError(f"Unknown parameters: {sorted(set(parameters) - allowed)}")
    p = parameters
    timestep = validate_number(p.get("timestep", 0.002), "timestep", minimum=0.000001, maximum=0.1)
    duration = validate_number(p.get("duration", 1), "duration", minimum=timestep)
    # Bound even definition creation before converting a potentially huge float to int.
    if duration / timestep > HARD_LIMITS["max_steps"] + 0.5:
        raise AgentError("LIMIT_EXCEEDED", "Requested duration exceeds the hard step limit.")
    steps = round(duration / timestep)
    mass = validate_number(p.get("mass", 1), "mass", minimum=0)
    radius = validate_number(p.get("radius", 0.1), "radius", minimum=0)
    if mass == 0 or radius == 0:
        raise ValueError("mass and radius must be positive")
    if "position" in p and "height" in p:
        raise ValueError("Specify position or height, not both")
    position = validate_vec3(p["position"], "position") if "position" in p else (
        0, 0, validate_number(p.get("height", 10), "height"))
    default_velocity = (5, 0, 5) if kind == "projectile" else (0, 0, 0)
    velocity = validate_vec3(p.get("velocity", default_velocity), "velocity")
    if kind == "free_fall" and any(velocity):
        raise ValueError("free_fall starts at rest; use projectile for initial velocity")
    gravity = validate_vec3(p.get("gravity", (0, 0, 0) if kind == "constant_velocity"
                                   else (0, 0, -9.81)), "gravity")
    if kind == "constant_acceleration":
        if "acceleration" not in p:
            raise ValueError("constant_acceleration requires acceleration")
        acceleration = validate_vec3(p["acceleration"], "acceleration")
    else:
        if "acceleration" in p:
            raise ValueError("acceleration is only valid for constant_acceleration")
        acceleration = (0, 0, 0)
    world = World(gravity=gravity, timestep=timestep)
    world.add_sphere("body", radius=radius, mass=mass, position=position)
    forces = {}
    if kind in ("constant_velocity", "constant_acceleration"):
        force = [mass * (acceleration[i] - gravity[i]) for i in range(3)]
        if not all(isfinite(v) for v in force):
            raise ValueError("Calculated force is not finite")
        if any(force):
            forces["body"] = {"force": force, "torque": [0, 0, 0]}
    abs_tol = validate_number(p.get("abs_tol", 0.02), "abs_tol", minimum=0)
    rel_tol = validate_number(p.get("rel_tol", 0), "rel_tol", minimum=0)
    verification = {"model": kind, "name": "body", "abs_tol": abs_tol, "rel_tol": rel_tol}
    if kind == "constant_acceleration":
        verification["acceleration"] = list(acceleration)
    definition = _definition(
        world, steps, p.get("sample_every"),
        velocities={"body": {"linear": list(velocity), "angular": [0, 0, 0]}},
        forces=forces, verification=verification, camera=p.get("camera"),
        narration=p.get("narration"),
    )
    definition["kind"] = kind
    definition["solver"] = "kinematics"
    return definition


def _create_mechanics(kind, parameters):
    p = dict(parameters)
    timestep = validate_number(p.pop("timestep", 0.002), "timestep",
                               minimum=0.000001, maximum=0.1)
    duration = validate_number(p.pop("duration", 1), "duration", minimum=timestep)
    if duration / timestep > HARD_LIMITS["max_steps"] + 0.5:
        raise AgentError("LIMIT_EXCEEDED", "Requested duration exceeds the hard step limit.")
    steps = round(duration / timestep)
    gravity = p.pop("gravity", (0, 0, -9.81))
    interval = p.pop("sample_every", None)
    camera, narration = p.pop("camera", None), p.pop("narration", None)
    abs_tol = validate_number(p.pop("abs_tol", 1e-6), "abs_tol", minimum=0)
    rel_tol = validate_number(p.pop("rel_tol", 1e-6), "rel_tol", minimum=0)
    values = mechanics.parameters(kind, p)
    world = mechanics.make_world(kind, values, gravity, timestep)
    definition = _definition(world, steps, interval, verification={
        "model": kind, "abs_tol": abs_tol, "rel_tol": rel_tol,
    }, camera=camera, narration=narration)
    definition.update(kind=kind, mechanics={"kind": kind, "parameters": values})
    return definition


@operation
def create_experiment(kind, **parameters):
    """Create a preset experiment without running the solver."""
    return {"experiment": _create(kind, parameters)}


def _run(definition, limits=None, include_trajectory=False, include_evidence=False):
    started = monotonic()
    if not isinstance(include_trajectory, bool) or not isinstance(include_evidence, bool):
        raise ValueError("include_trajectory and include_evidence must be booleans")
    limits = _limits(limits)

    def check_time():
        if monotonic() - started > limits["max_seconds"]:
            raise AgentError("TIME_LIMIT", "Execution exceeded the cooperative time limit.")

    if not isinstance(definition, dict) or definition.get("format") != EXPERIMENT_FORMAT:
        raise ValueError("Expected a simbridge-experiment definition")
    if definition.get("version") != EXPERIMENT_VERSION:
        raise AgentError("UNSUPPORTED_VERSION", "Unsupported experiment version.")
    steps = _positive_int(definition["steps"], "steps")
    interval = _positive_int(definition["sample_every"], "sample_every")
    objects = definition["scene"]["objects"]
    if steps > limits["max_steps"] or len(objects) > limits["max_bodies"]:
        raise AgentError("LIMIT_EXCEEDED", "Experiment exceeds step or body limit.")
    sample_count = ceil(steps / interval) + 1
    if sample_count > limits["max_samples"]:
        raise AgentError("LIMIT_EXCEEDED", "Increase sample_every or max_samples.")
    if sample_count * len(objects) > MAX_BODY_SAMPLES:
        raise AgentError("LIMIT_EXCEEDED", "Reduce bodies or samples.",
                         max_body_samples=MAX_BODY_SAMPLES)
    if not objects:
        raise ValueError("A scene must contain at least one body")
    world = World.from_dict(definition["scene"])
    extra = {}
    from simbridge.solvers import solver_for
    solver = solver_for(definition)
    if solver == "ideal_mechanics":
        check_time()
        recording = mechanics.record(definition, world, check_time)
        metadata, samples = recording["metadata"], recording["samples"]
        verification = recording["verification"]
        extra = {"quantities": recording["quantities"], "event": recording["event"]}
    elif solver == "kinematics":
        from simbridge.kinematics import record

        recording = record(definition, world, check_time)
        metadata, samples = recording["metadata"], recording["samples"]
        verification = recording["verification"]
    else:
        # Import the solver only when executing a run.
        from simbridge.physics import MujocoBackend

        check_time()
        backend = MujocoBackend(world)
        for name, value in definition.get("velocities", {}).items():
            backend.set_velocity(name, value["linear"], value.get("angular", (0, 0, 0)))
        for name, value in definition.get("forces", {}).items():
            backend.apply_force(name, value["force"], value.get("torque", (0, 0, 0)))
        metadata = backend.metadata
        names = [body.name for body in world.objects()]
        samples = [observe_state(backend, names)]
        completed = 0
        while completed < steps:
            next_step = min(steps, completed + interval)
            while completed < next_step:
                check_time()
                chunk = min(100, next_step - completed)
                backend.step(chunk)
                completed += chunk
                expected_time = completed * world.config.timestep
                if abs(backend.time - expected_time) > max(1e-8, expected_time * 1e-9):
                    raise AgentError("ENGINE_ERROR", "Solver time changed unexpectedly.")
            samples.append(observe_state(backend, names))
        check_time()
        recording = {"metadata": metadata, "samples": samples}
        verification = None
        config = definition.get("verification")
        if config is not None:
            from simbridge.verification import verify_motion

            verification = verify_motion(recording, backend, **config).to_dict()
    if verification is not None and not include_evidence:
        rows = verification["evidence"]
        verification["evidence_count"] = len(rows)
        if len(rows) > 3:
            worst = max(rows, key=lambda row: row.get("absolute_error", 0))
            verification["evidence"] = [rows[0], worst, rows[-1]]
        verification["evidence_truncated"] = len(rows) > 3
    names = [body.name for body in world.objects()]
    duration = steps * world.config.timestep
    focus = next((b.name for b in world.objects() if b.mass > 0), names[0])
    camera = (camera_plan(**definition["camera_plan"]) if "camera_plan" in definition
              else overview_plan(samples, focus))
    if any(f["focus"] and f["focus"] not in names for f in camera["keyframes"]):
        raise ValueError("Camera focus must name a scene body")
    narration = (narration_script(**definition["narration"]) if "narration" in definition
                 else narration_script([]))
    if any(c["end"] > duration + 1e-8 for c in narration["cues"]):
        raise ValueError("Narration must end within the simulation")
    check_time()
    result = {
        "experiment": definition, "metadata": metadata, "duration": samples[-1]["time"],
        "final": samples[-1], "verification": verification,
        "camera_plan": camera, "narration": narration, **extra,
    }
    if include_trajectory:
        result["trajectory"] = samples
    return result


@operation
def run_experiment(experiment, *, limits=None, include_trajectory=False):
    """Run a definition from its initial state. Repeating the call creates a fresh backend."""
    return _run(experiment, limits, include_trajectory)


@operation
def simulate(kind="free_fall", *, limits=None, include_trajectory=False, **parameters):
    """Create and run a supported mechanics experiment in one call."""
    return _run(_create(kind, parameters), limits, include_trajectory)


@operation
def observe(experiment, *, names=None, limits=None):
    """Run a definition and return its sampled body states."""
    result = _run(experiment, limits, True)
    samples = result["trajectory"]
    if names is not None:
        if not isinstance(names, (list, tuple)) or not names or any(
            not isinstance(n, str) or n not in samples[0]["bodies"] for n in names
        ):
            raise ValueError("names must contain bodies in the experiment")
        samples = [{"time": s["time"], "bodies": {n: s["bodies"][n] for n in names}}
                   for s in samples]
    return {"metadata": result["metadata"], "samples": samples}


@operation
def verify(experiment, *, verification=None, limits=None, include_evidence=False):
    """Run and verify a definition using its reference or an explicit reference."""
    definition = dict(experiment)
    if verification is not None:
        definition["verification"] = verification
    if "verification" not in definition:
        raise AgentError("REFERENCE_REQUIRED", "Provide a verification model and body name.")
    return {"verification": _run(definition, limits, include_evidence=include_evidence)["verification"]}


@operation
def export_experiment(experiment, *, format="simbridge"):
    """Export a definition or a compatible 3D viewer experiment."""
    if not isinstance(experiment, dict) or experiment.get("format") != EXPERIMENT_FORMAT:
        raise ValueError("Expected a simbridge-experiment definition")
    if experiment.get("version") != EXPERIMENT_VERSION:
        raise AgentError("UNSUPPORTED_VERSION", "Unsupported experiment version.")
    if format == "simbridge":
        return {"data": experiment}
    if format != "viewer":
        raise ValueError("format must be simbridge or viewer")
    data = {
        "format": "simbridge-viewer-1", "scene": experiment["scene"],
        "steps": experiment["steps"], "sample_every": experiment["sample_every"],
        "velocities": {name: [v["linear"], v.get("angular", [0, 0, 0])]
                       for name, v in experiment.get("velocities", {}).items()},
        "forces": experiment.get("forces", {}),
        "verification": experiment.get("verification"),
    }
    for key in ("camera_plan", "narration", "mechanics", "solver", "kind", "lesson_steps"):
        if key in experiment:
            data[key] = experiment[key]
    return {"data": data}


@operation
def capabilities():
    """Describe supported models, shapes and execution limits."""
    return {"capabilities": {
        "experiment_version": EXPERIMENT_VERSION, "models": list(MODELS),
        "domains": {"mechanics": list(MODELS)},
        "model_parameters": {k: v.copy() for k, v in mechanics.DEFAULTS.items()},
        "solvers": {"rigid_body": "MuJoCo for general scenes",
                    "kinematics": "Analytical constant-acceleration motion",
                    "closed_form": "Idealized mechanics models",
                    "rk4": "Nonlinear pendulum"},
        "shapes": ["sphere", "box", "plane"],
        "features": ["gravity", "forces", "torques", "contacts", "trajectory",
                     "verification", "camera_plan", "narration", "mechanics_models"],
        "limitations": ["Rigid bodies only", "General rigid-body contacts do not support restitution; 1D collision models do",
                        "Motion presets use a single body in free space",
                        "Mechanics models use idealized constraints"],
        "default_limits": DEFAULT_LIMITS.copy(), "hard_limits": HARD_LIMITS.copy(),
        "max_body_samples": MAX_BODY_SAMPLES,
    }}
