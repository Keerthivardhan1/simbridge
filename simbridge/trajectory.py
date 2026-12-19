"""Record a finite run from a physics backend."""

from __future__ import annotations

from collections.abc import Sequence
import csv
import json
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from simbridge.physics.backend import PhysicsBackend


def observe_state(backend: PhysicsBackend, names: Sequence[str]) -> dict:
    """Read one sample from the current backend state."""
    bodies = {}
    for name in names:
        position = backend.get_position(name)
        orientation = backend.get_orientation(name)
        linear, angular = backend.get_velocity(name)
        bodies[name] = {"position": position, "orientation": orientation,
                        "linear_velocity": linear, "angular_velocity": angular}
    return {"time": backend.time, "bodies": bodies}


def record_trajectory(
    backend: PhysicsBackend,
    names: Sequence[str],
    steps: int,
    sample_every: int = 1,
) -> list[dict]:
    """Collect samples in memory. Use iter_trajectory for long runs."""
    return list(iter_trajectory(backend, names, steps, sample_every))


def iter_trajectory(
    backend: PhysicsBackend,
    names: Sequence[str],
    steps: int,
    sample_every: int = 1,
):
    """Yield the current state, then advance and sample through the final step.

    Times and states come from the backend. The backend remains at the final
    state. The last sample is included even if the interval does not divide
    the number of steps. Results are JSON serializable.
    """
    for value, name in ((steps, "steps"), (sample_every, "sample_every")):
        if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
            raise ValueError(f"{name} must be a positive integer")
    if isinstance(names, str):
        raise ValueError("names must be a sequence of body names")
    names = tuple(names)
    if not names or any(not isinstance(name, str) or not name for name in names):
        raise ValueError("names must contain non-empty body names")
    if len(set(names)) != len(names):
        raise ValueError("names must be unique")

    yield observe_state(backend, names)
    remaining = steps
    while remaining:
        advance = min(sample_every, remaining)
        backend.step(advance)
        yield observe_state(backend, names)
        remaining -= advance


def capture_trajectory(
    backend: PhysicsBackend, names: Sequence[str], steps: int, sample_every: int = 1
) -> dict:
    """Collect a run with its solver, scene and sampling settings."""
    if isinstance(names, str):
        raise ValueError("names must be a sequence of body names")
    names = tuple(names)
    metadata = backend.metadata
    samples = record_trajectory(backend, names, steps, sample_every)
    return {
        "metadata": metadata,
        "sampling": {"names": list(names), "steps": steps, "sample_every": sample_every},
        "samples": samples,
    }


def write_json_lines(samples, file, metadata: dict) -> None:
    """Write a metadata header and one sample per line without buffering a run."""
    file.write(json.dumps({"metadata": metadata}, allow_nan=False) + "\n")
    for sample in samples:
        file.write(json.dumps({"sample": sample}, allow_nan=False) + "\n")


def write_csv(samples, file) -> None:
    """Write one row per body per sample. Open files with newline=''."""
    writer = csv.writer(file)
    writer.writerow([
        "time", "body", "x", "y", "z", "qw", "qx", "qy", "qz",
        "vx", "vy", "vz", "wx", "wy", "wz",
    ])
    for sample in samples:
        for name, body in sample["bodies"].items():
            writer.writerow([
                sample["time"], name, *body["position"], *body["orientation"],
                *body["linear_velocity"], *body["angular_velocity"],
            ])
