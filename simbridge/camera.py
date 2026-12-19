"""Declarative camera movements for recorded 3D simulations."""

from math import cos, isfinite, sin

from simbridge.core.models import validate_vec3


def camera_keyframe(time, eye, target, *, focus=None):
    """Create a shot keyframe. With focus, eye and target are body-relative offsets."""
    if isinstance(time, bool) or not isinstance(time, (int, float)) or not isfinite(time) or time < 0:
        raise ValueError("Camera time must be finite and non-negative")
    if focus is not None and (not isinstance(focus, str) or not focus):
        raise ValueError("Camera focus must be a body name")
    eye = list(validate_vec3(eye, "eye"))
    target = list(validate_vec3(target, "target"))
    if eye == target:
        raise ValueError("Camera eye and target must differ")
    return {"time": float(time), "eye": eye, "target": target, "focus": focus}


def camera_plan(keyframes, captions=()):
    """Build a JSON-ready plan with smooth transitions and timed captions."""
    frames = [camera_keyframe(**frame) for frame in keyframes]
    if not frames or any(b["time"] <= a["time"] for a, b in zip(frames, frames[1:])):
        raise ValueError("Camera keyframes must have strictly increasing times")
    notes = []
    for caption in captions:
        start, end, text = caption["start"], caption["end"], caption["text"]
        if any(isinstance(t, bool) or not isinstance(t, (float, int)) or not isfinite(t)
               for t in (start, end)) or not 0 <= start < end:
            raise ValueError("Caption times must satisfy 0 <= start < end")
        if not isinstance(text, str) or not text.strip():
            raise ValueError("Caption text must be non-empty")
        notes.append({"start": float(start), "end": float(end), "text": text})
    notes.sort(key=lambda c: c["start"])
    if any(b["start"] < a["end"] for a, b in zip(notes, notes[1:])):
        raise ValueError("Captions must not overlap")
    return {"keyframes": frames, "captions": notes}


def camera_at(plan, time, bodies):
    """Evaluate a validated plan at a simulation time using sampled body positions."""
    frames = plan["keyframes"]

    def resolve(frame, field):
        offset = frame[field]
        focus = frame.get("focus")
        origin = bodies[focus]["position"] if focus else (0, 0, 0)
        return [offset[i] + origin[i] for i in range(3)]

    left = right = frames[0]
    for frame in frames:
        if frame["time"] <= time:
            left = right = frame
        else:
            right = frame
            break
    span = right["time"] - left["time"]
    t = min(1, max(0, (time - left["time"]) / span)) if span else 0
    t = t * t * (3 - 2 * t)
    result = {}
    for field in ("eye", "target"):
        a, b = resolve(left, field), resolve(right, field)
        result[field] = [a[i] + (b[i] - a[i]) * t for i in range(3)]
    result["caption"] = next((c["text"] for c in plan["captions"]
                              if c["start"] <= time < c["end"]), "")
    return result


def overview_plan(samples, name):
    """Create an editable three-shot plan for a selected body."""
    start, end = samples[0]["time"], samples[-1]["time"]
    duration = end - start
    return camera_plan([
        camera_keyframe(start, (3, -4.5, 2.5), (0, 0, 0), focus=name),
        camera_keyframe(start + duration * 0.45, (0, -3.8, 1.2), (0, 0, 0), focus=name),
        camera_keyframe(end, (3.8, -2.8, 3.2), (0, 0, 0), focus=name),
    ], [
        {"start": start, "end": start + duration * 0.45,
         "text": "Follow the selected body's position as the simulation begins."},
        {"start": start + duration * 0.45, "end": end,
         "text": "Watch the motion from the side and compare it with the graphs."},
    ])


def pan_camera(start, end, eye_start, eye_end, target_start, target_end, *, focus=None):
    """Return two keyframes for a pan or dolly. Times are simulation seconds."""
    first = camera_keyframe(start, eye_start, target_start, focus=focus)
    last = camera_keyframe(end, eye_end, target_end, focus=focus)
    if end <= start:
        raise ValueError("End time must follow start time")
    return [first, last]


def orbit_camera(start, end, *, radius, azimuth_start, azimuth_end,
                 elevation=0.4, focus=None):
    """Return keyframes around the origin or a body. Angles are in radians."""
    if not all(isinstance(v, (int, float)) and not isinstance(v, bool) and isfinite(v)
               for v in (start, end, radius, azimuth_start, azimuth_end, elevation)):
        raise ValueError("Orbit parameters must be finite numbers")
    if start < 0 or end <= start or radius <= 0:
        raise ValueError("Orbit needs a positive radius and increasing times")
    # Keep segments short enough to avoid passing through the target.
    from math import ceil, pi
    count = max(1, ceil(abs(azimuth_end - azimuth_start) / (pi / 4)))
    if count > 100:
        raise ValueError("Orbit exceeds 100 segments")
    frames = []
    for i in range(count + 1):
        t = i / count
        angle = azimuth_start + (azimuth_end - azimuth_start) * t
        eye = (radius * cos(elevation) * cos(angle),
               radius * cos(elevation) * sin(angle), radius * sin(elevation))
        frames.append(camera_keyframe(start + (end - start) * t, eye, (0, 0, 0), focus=focus))
    return frames
