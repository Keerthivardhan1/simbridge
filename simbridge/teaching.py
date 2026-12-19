"""Create synchronized, editable teaching steps and camera shots."""
from math import cos, hypot, pi, sin

from simbridge.camera import camera_keyframe, camera_plan
from simbridge.narration import narration_cue, narration_script

OBSERVATIONS = {
    "free_fall": "The object starts at rest. Gravity increases its downward speed.",
    "projectile": "The horizontal velocity stays constant while gravity changes the vertical velocity.",
    "incline": "Gravity pulls down the slope. Friction opposes sliding.",
    "spring": "The spring pulls toward equilibrium. The object moves fastest near the center.",
    "pendulum": "The bob exchanges gravitational potential energy and kinetic energy as it swings.",
    "circular_motion": "The speed stays constant while the direction of velocity changes.",
    "collision": "At impact, the bodies exchange momentum. Restitution controls their separation speed.",
    "rotation": "A constant torque changes the angular velocity about the fixed axis.",
}


RELATIONS = {
    "free_fall": "For constant gravity, distance fallen is one half of gravity times time squared.",
    "projectile": "Resolve the initial velocity into horizontal and vertical components, then use vertical motion to find the flight time.",
    "incline": "Resolve gravity along the slope and subtract the friction force per unit mass.",
    "spring": "The period depends on the square root of mass divided by spring stiffness.",
    "pendulum": "The period depends on length, gravity, and the starting angle.",
    "circular_motion": "Centripetal acceleration points inward and equals speed squared divided by radius.",
    "collision": "Conserve total momentum and use the coefficient of restitution to relate the two velocities.",
    "rotation": "Torque equals moment of inertia times angular acceleration.",
}


def worked_calculation(kind, goal, p, answer):
    """Show numerical substitution for common relations."""
    g = p.get("gravity", 9.81)
    n = lambda x: f"{x:.6g}"
    result = f"{n(answer['value'])} {answer['unit']}"
    if kind == "free_fall":
        if goal == "time_to_ground":
            expr = f"sqrt(2 × {n(p['height'])} / {n(g)})"
        elif goal == "impact_speed":
            expr = f"sqrt(2 × {n(g)} × {n(p['height'])})"
        elif goal == "height_from_time":
            expr = f"½ × {n(g)} × {n(p['time'])}²"
        elif goal == "height_at_time":
            expr = f"{n(p['height'])} − ½ × {n(g)} × {n(p['time'])}²"
        else:
            expr = f"{n(g)} × {n(p['time'])}"
    elif kind == "spring" and goal in ("period", "frequency", "stiffness_from_period", "mass_from_period"):
        if goal == "stiffness_from_period":
            expr = f"4π² × {n(p['mass'])} / {n(p['period'])}²"
        elif goal == "mass_from_period":
            expr = f"{n(p['stiffness'])} × {n(p['period'])}² / (4π²)"
        else:
            expr = f"2π × sqrt({n(p['mass'])} / {n(p['stiffness'])})"
            if goal == "frequency":
                expr = f"1 / ({expr})"
    elif kind == "circular_motion":
        if goal == "speed_from_period":
            expr = f"2π × {n(p['radius'])} / {n(p['period'])}"
        elif goal == "period":
            expr = f"2π × {n(p['radius'])} / {n(p['speed'])}"
        else:
            expr = f"{n(p['speed'])}² / {n(p['radius'])}"
            if goal == "centripetal_force":
                expr = f"{n(p['mass'])} × ({expr})"
    elif kind == "incline":
        expr = f"max(0, {n(g)} × (sin({n(p['angle'])}) − {n(p['friction'])} × cos({n(p['angle'])})))"
        if goal == "speed":
            expr = f"({expr}) × {n(p['time'])}"
        elif goal == "distance":
            expr = f"½ × ({expr}) × {n(p['time'])}²"
    elif kind == "projectile":
        a = p["angle"]
        if goal == "speed_from_range":
            expr = f"sqrt({n(g)} × {n(p['range'])}² / (2 cos²({n(a)}) × ({n(p.get('height', 0))} + {n(p['range'])} tan({n(a)}))))"
        elif goal == "speed_from_flight_time":
            t, h = p["period"], p.get("height", 0)
            expr = f"({n(g)} × {n(t)}² / 2 − {n(h)}) / ({n(t)} × sin({n(a)}))"
        else:
            v, h = p["speed"], p.get("height", 0)
            vertical = v*sin(a)
            flight = (vertical+(vertical*vertical+2*g*h)**.5)/g
            if goal == "max_height":
                expr = f"{n(h)} + ({n(v)} × sin({n(a)}))² / (2 × {n(g)})"
            elif goal == "range":
                expr = f"{n(v)} × cos({n(a)}) × {n(flight)}"
            elif goal == "time_of_flight":
                expr = f"({n(vertical)} + sqrt({n(vertical)}² + 2 × {n(g)} × {n(h)})) / {n(g)}"
            else:
                expr = f"sqrt(({n(v)} cos({n(a)}))² + ({n(v)} sin({n(a)}) − {n(g)} × {n(p['time'])})²)"
    elif kind == "pendulum":
        if goal == "length_from_period":
            expr = f"Use T = {n(p['period'])} s and θ₀ = {n(p['angle'])} rad in the period relation"
        elif goal in ("period", "frequency"):
            expr = f"Use L = {n(p['length'])} m, g = {n(g)} m/s² and θ₀ = {n(p['angle'])} rad in the period integral"
            if goal == "frequency":
                expr += ", then take the reciprocal of the period"
        else:
            expr = f"Integrate θ̈ = −({n(g)} / {n(p['length'])}) sin θ from θ₀ = {n(p['angle'])} to t = {n(p['time'])} s"
    elif kind == "rotation" and goal == "torque":
        expr = f"{n(p['inertia'])} × {n(p['angular_acceleration'])}"
    elif kind == "collision":
        expr = f"Apply momentum conservation and restitution with m₁ = {n(p['mass1'])}, m₂ = {n(p['mass2'])}, v₁ = {n(p['velocity1'])}, v₂ = {n(p['velocity2'])}, e = {n(p['restitution'])}"
    else:
        expr = ", ".join(f"{k} = {n(v)}" for k, v in p.items())
    return f"{expr} → {result}"


def attach_storyboard(definition, answer, kind, goal, parameters, samples=None, *, plan=None):
    """Attach a three-part lesson. Shot times follow simulation time."""
    if samples is None:
        from simbridge import run_experiment

        result = run_experiment(definition, include_trajectory=True)
        if not result["ok"]:
            raise ValueError(result["error"]["message"])
        samples = result["trajectory"]
    duration = samples[-1]["time"]
    names = samples[0]["bodies"]
    focus = "first" if kind == "collision" else "body"
    points = [sample["bodies"][focus]["position"] for sample in samples]
    low = [min(p[i] for p in points) for i in range(3)]
    high = [max(p[i] for p in points) for i in range(3)]
    center = [(a+b)/2 for a, b in zip(low, high)]
    radius = max(3, hypot(*(b-a for a, b in zip(low, high)))*1.2)
    if kind in ("spring", "pendulum", "circular_motion"):
        anchor = next(n for n in names if n != focus)
        p = samples[0]["bodies"][anchor]["position"]
        radius = max(radius, hypot(*(p[i]-center[i] for i in range(3)))*1.05)
    if kind == "collision":
        p = samples[0]["bodies"]["second"]["position"]
        radius = max(radius, hypot(*(p[i]-center[i] for i in range(3)))*2)

    def eye(origin, offset):
        return [origin[i]+radius*offset[i] for i in range(3)]

    times = [0, duration*.35, duration*.72, duration]
    answer["calculation"] = worked_calculation(kind, goal, parameters, answer)
    value = f"{answer['value']:.6g} {answer['unit']}"
    steps = [
        {"start": times[0], "end": times[1], "title": "Observe the motion",
         "text": OBSERVATIONS[kind]},
        {"start": times[1], "end": times[2], "title": "Apply the relation",
         "text": answer["equation"], "equation": answer["equation"]},
        {"start": times[2], "end": times[3], "title": "Evaluate the answer",
         "text": answer["calculation"], "value": answer["value"],
         "unit": answer["unit"]},
    ]
    spoken = [
        OBSERVATIONS[kind],
        RELATIONS[kind],
        f"The result is {answer['value']:.6g} {answer['unit']}.",
    ]
    definition["lesson_steps"] = steps
    definition["narration"] = narration_script([
        narration_cue(step["start"], step["end"], text) for step, text in zip(steps, spoken)
    ])
    definition["camera_plan"] = camera_plan([
        camera_keyframe(0, eye(center, (0.8, -1.4, .7)), center),
        camera_keyframe(times[1], (0, -radius*1.1, radius*.35), (0, 0, 0), focus=focus),
        camera_keyframe(times[2], (-radius*.6, -radius*1.1, radius*.6), (0, 0, 0), focus=focus),
        camera_keyframe(duration, eye(center, (-.9, -1.4, .9)), center),
    ], [{"start": s["start"], "end": s["end"], "text": s["title"] + " · " + s["text"]}
        for s in steps])

    if plan is not None:
        apply_lesson_plan(definition, plan, duration, set(names))


def apply_lesson_plan(definition, plan, duration, names):
    """Apply caller-authored steps, camera shots or narration to a lesson."""
    if not isinstance(plan, dict) or set(plan) - {"steps", "camera_plan", "narration"}:
        raise ValueError("Lesson plan accepts steps, camera_plan and narration.")
    if "steps" in plan:
        steps = plan["steps"]
        if not isinstance(steps, list) or not 1 <= len(steps) <= 20:
            raise ValueError("Provide 1 to 20 lesson steps.")
        previous = 0
        for step in steps:
            start, end = step["start"], step["end"]
            if not 0 <= previous <= start < end <= duration + 1e-8:
                raise ValueError("Lesson steps must be ordered within the simulation.")
            if any(not isinstance(step.get(k), str) or not step[k].strip() or len(step[k]) > 1500
                   for k in ("title", "text")):
                raise ValueError("Each step needs a title and text.")
            previous = end
        definition["lesson_steps"] = steps
    if "camera_plan" in plan:
        camera = camera_plan(**plan["camera_plan"])
        if any(f["time"] > duration + 1e-8 or (f["focus"] and f["focus"] not in names)
               for f in camera["keyframes"]):
            raise ValueError("Camera frames must use scene bodies and times within the lesson.")
        if any(c["end"] > duration + 1e-8 for c in camera["captions"]):
            raise ValueError("Camera captions must fit the lesson.")
        definition["camera_plan"] = camera
    if "narration" in plan:
        narration = narration_script(**plan["narration"])
        if any(c["end"] > duration + 1e-8 for c in narration["cues"]):
            raise ValueError("Narration must fit the lesson.")
        definition["narration"] = narration
