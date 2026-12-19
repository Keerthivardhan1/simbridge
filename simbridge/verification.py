"""Compare recorded positions with explicit physical references."""

from dataclasses import asdict, dataclass
from math import dist, isfinite


@dataclass
class VerificationResult:
    status: str
    reason: str
    metadata: dict
    assumptions: list[str]
    evidence: list[dict]

    def to_dict(self) -> dict:
        return asdict(self)

    def is_current(self, backend) -> bool:
        try:
            return self.metadata == backend.metadata
        except RuntimeError:
            return False


def _vector(value):
    return (
        isinstance(value, (tuple, list)) and len(value) == 3
        and all(_number(item) for item in value)
    )


def _number(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool) and isfinite(value)


def _tolerances(abs_tol, rel_tol):
    if any(not _number(v) or v < 0 for v in (abs_tol, rel_tol)):
        raise ValueError("Tolerances must be finite and non-negative")


def _comparison(expected, measured, abs_tol, rel_tol):
    error = abs(measured - expected)
    limit = max(abs_tol, rel_tol * abs(expected))
    return {
        "expected": expected, "measured": measured, "absolute_error": error,
        "relative_error": error / abs(expected) if expected != 0 else None,
        "tolerance": limit, "passed": error <= limit,
    }


def verify_positions(
    run, backend, name, reference, *, abs_tol=0.01, rel_tol=0.0, assumptions=()
) -> VerificationResult:
    """Compare every recorded position against reference(elapsed_seconds).

    Error is Euclidean distance in metres. A reference must return a finite
    three-component position. Samples are measured from the captured run.
    """
    _tolerances(abs_tol, rel_tol)
    metadata = run.get("metadata", {})
    result = VerificationResult("INCONCLUSIVE", "", metadata, list(assumptions), [])
    if not result.is_current(backend):
        result.reason = "Run metadata is stale or differs from the backend."
        return result
    samples = run.get("samples")
    if not isinstance(samples, list) or len(samples) < 2:
        result.reason = "At least two samples are required."
        return result
    first_time = None
    previous = None
    for sample in samples:
        try:
            time = sample["time"]
            position = sample["bodies"][name]["position"]
            if not _number(time) or not _vector(position):
                raise ValueError
            if previous is not None and time <= previous:
                raise ValueError
            if first_time is None:
                first_time = time
            expected = reference(time - first_time)
            if not _vector(expected):
                raise ValueError
        except (KeyError, TypeError, ValueError, ArithmeticError):
            result.reason = "Missing, invalid, or unordered measurements or reference."
            return result
        previous = time
        error = dist(position, expected)
        scale = dist(expected, (0, 0, 0))
        limit = max(abs_tol, rel_tol * scale)
        result.evidence.append({
            "time": time, "expected": list(expected), "measured": list(position),
            "absolute_error": error, "relative_error": error / scale if scale else None,
            "tolerance": limit, "passed": error <= limit,
        })
    result.status = "PASS" if all(row["passed"] for row in result.evidence) else "FAIL"
    result.reason = "Euclidean position error compared with max(absolute, relative × reference magnitude)."
    return result


def verify_motion(
    run, backend, name, *, model="ballistic", acceleration=None,
    abs_tol=0.02, rel_tol=0.0,
) -> VerificationResult:
    """Verify free fall/projectile, constant velocity/acceleration, or equilibrium.

    References use the first measured position and velocity as initial state.
    Motion must be contact-free except for equilibrium. Constant acceleration
    is supplied in world coordinates.
    """
    metadata = run.get("metadata", {})
    assumptions = ["Rigid body; reference uses initial measured state."]
    try:
        initial = run["samples"][0]["bodies"][name]
        position, velocity = initial["position"], initial["linear_velocity"]
        if not _vector(position) or not _vector(velocity):
            raise ValueError
        if model in ("ballistic", "free_fall", "projectile"):
            acceleration = metadata["gravity"]
            assumptions.append("Gravity only; no contact or applied forces.")
            if metadata.get("applied_forces"):
                raise ValueError
            if model == "free_fall" and dist(velocity, (0, 0, 0)) > 1e-9:
                raise ValueError
        elif model == "constant_velocity":
            acceleration = (0, 0, 0)
            assumptions.append("Zero net acceleration; no contacts.")
        elif model == "constant_acceleration":
            assumptions.append("Specified constant world acceleration; no contacts.")
        elif model == "equilibrium":
            if dist(velocity, (0, 0, 0)) > 1e-9:
                raise ValueError
            acceleration = (0, 0, 0)
            assumptions.append("Position equilibrium only; support forces are not checked.")
        else:
            raise ValueError
        if not _vector(acceleration):
            raise ValueError
    except (KeyError, IndexError, TypeError, ValueError):
        return VerificationResult(
            "INCONCLUSIVE", "Unsupported model or missing initial state/settings.",
            metadata, assumptions, [],
        )

    def reference(t):
        return tuple(position[i] + velocity[i] * t + 0.5 * acceleration[i] * t * t
                     for i in range(3))

    return verify_positions(run, backend, name, reference, abs_tol=abs_tol,
                            rel_tol=rel_tol, assumptions=assumptions)


def verify_contact(backend, name, other, *, expected_time, steps, abs_tol=0.01,
                   rel_tol=0.0) -> VerificationResult:
    """Check first detected contact time relative to the current simulation time."""
    _tolerances(abs_tol, rel_tol)
    if not _number(expected_time) or expected_time < 0:
        raise ValueError("expected_time must be finite and non-negative")
    if isinstance(steps, bool) or not isinstance(steps, int) or steps <= 0:
        raise ValueError("steps must be a positive integer")
    metadata = backend.metadata
    assumptions = ["Contact is checked at discrete simulation steps."]
    start = backend.time
    for step in range(steps + 1):
        if backend.has_contact(name, other):
            row = _comparison(expected_time, backend.time - start, abs_tol, rel_tol)
            return VerificationResult("PASS" if row["passed"] else "FAIL",
                                      "First detected contact time.", metadata, assumptions, [row])
        if step < steps:
            backend.step()
    duration = backend.time - start
    limit = max(abs_tol, rel_tol * abs(expected_time))
    status = "INCONCLUSIVE" if duration < expected_time + limit else "FAIL"
    return VerificationResult(status, "No contact detected within the sampled window.",
                              metadata, assumptions, [{"duration": backend.time - start}])
