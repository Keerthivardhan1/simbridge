"""Text-to-lesson workflow for introductory mechanics.

A caller may supply a structured LLM proposal. The built-in parser handles
common explicit textbook wording and asks for missing values.
"""
import re
from math import cos, sin, sqrt, pi, ceil, hypot, isclose, isfinite

from simbridge.agent import operation, simulate, export_experiment

# Required quantities are expressed in SI units; angles are radians.
GOALS = {
    "free_fall": {"time_to_ground": ("height",), "impact_speed": ("height",),
                  "height_at_time": ("height", "time"), "speed_at_time": ("height", "time"),
                  "height_from_time": ("time",)},
    "projectile": {"max_height": ("speed", "angle"), "range": ("speed", "angle"),
                   "time_of_flight": ("speed", "angle"), "speed_at_time": ("speed", "angle", "time"),
                   "speed_from_range": ("range", "angle"),
                   "speed_from_flight_time": ("period", "angle")},
    "incline": {"acceleration": ("angle", "friction"), "speed": ("angle", "friction", "time"),
                "distance": ("angle", "friction", "time")},
    "spring": {"period": ("mass", "stiffness"), "frequency": ("mass", "stiffness"),
               "displacement": ("mass", "stiffness", "displacement", "time"),
               "speed": ("mass", "stiffness", "displacement", "time"),
               "stiffness_from_period": ("mass", "period"),
               "mass_from_period": ("stiffness", "period")},
    "pendulum": {"period": ("length", "angle"), "frequency": ("length", "angle"),
                 "angle": ("length", "angle", "time"), "length_from_period": ("period", "angle")},
    "circular_motion": {"centripetal_acceleration": ("radius", "speed"),
                        "centripetal_force": ("radius", "speed", "mass"),
                        "period": ("radius", "speed"), "speed_from_period": ("radius", "period")},
    "collision": {"velocity1": ("mass1", "mass2", "velocity1", "velocity2", "restitution"),
                  "velocity2": ("mass1", "mass2", "velocity1", "velocity2", "restitution")},
    "rotation": {"angle": ("angular_velocity", "angular_acceleration", "time"),
                 "torque": ("inertia", "angular_acceleration"),
                 "angular_velocity": ("angular_velocity", "angular_acceleration", "time")},
}

# Each token carries its unit conversion, so "30 degrees" becomes radians.
UNITS = {
    "m": 1, "meter": 1, "meters": 1, "metre": 1, "metres": 1,
    "cm": 0.01, "km": 1000, "s": 1, "second": 1, "seconds": 1,
    "kg": 1, "g": 0.001, "m/s": 1, "km/h": 1/3.6, "m/s²": 1, "m/s^2": 1,
    "m/s2": 1, "n/m": 1, "rad": 1, "radians": 1, "°": pi/180,
    "deg": pi/180, "degree": pi/180, "degrees": pi/180,
    "rad/s": 1, "rad/s²": 1, "rad/s^2": 1, "kg*m²": 1,
}
UNIT_PATTERN = "|".join(re.escape(u) for u in sorted(UNITS, key=len, reverse=True))
TOKEN = re.compile(r"(?<![\w.])([-+]?\d+(?:\.\d+)?)\s*(" + UNIT_PATTERN + r")(?![\w/])", re.I)


def quantities(text):
    return [(float(m[1])*UNITS[m[2].lower()], m[2].lower(), m.group())
            for m in TOKEN.finditer(text)]


def _parse(text):
    t = text.lower()
    if "pendulum" in t:
        kind = "pendulum"
    elif "spring" in t:
        kind = "spring"
    elif "incline" in t or "slope" in t or "ramp" in t:
        kind = "incline"
    elif "collision" in t or "collide" in t:
        kind = "collision"
    elif "circular" in t or "centripetal" in t:
        kind = "circular_motion"
    elif "torque" in t or "angular" in t or "rotat" in t:
        kind = "rotation"
    elif "projectile" in t or "thrown" in t or "launched" in t:
        kind = "projectile"
    elif "free fall" in t or "dropped" in t or "drop" in t:
        kind = "free_fall"
    else:
        return None, {}

    if kind == "free_fall":
        goal = "height_from_time" if "how high" in t and ("seconds" in t or " s" in t) else ("impact_speed" if "speed" in t and ("ground" in t or "impact" in t)
                else "time_to_ground" if "ground" in t or "hit" in t or "impact" in t
                else "speed_at_time" if "speed" in t or "velocity" in t else "height_at_time")
    elif kind == "projectile":
        inverse = bool(re.search(r"(?:what|find|calculate|determine)[^?]*?(?:initial speed|launch speed|initial velocity)", t))
        goal = ("speed_from_range" if inverse and "range" in t else
                "speed_from_flight_time" if inverse and ("flight" in t or "lands" in t) else
                "range" if "range" in t or "horizontal distance" in t
                else "time_of_flight" if "flight" in t or "land" in t
                else "max_height" if "height" in t or "highest" in t or "how high" in t or "apex" in t
                else "speed_at_time" if "speed" in t or "velocity" in t else "max_height")
    elif kind == "incline":
        goal = ("acceleration" if "acceleration" in t else "distance" if "distance" in t else "speed")
    elif kind == "spring":
        if "what mass" in t or "which mass" in t:
            goal = "mass_from_period"
        elif re.search(r"(?:what|find|calculate|determine)[^?]*?(?:stiffness|spring constant|force constant)", t) and "period" in t:
            goal = "stiffness_from_period"
        else:
            goal = "period" if "period" in t or "frequency" in t else "speed" if "speed" in t else "displacement"
        if "frequency" in t:
            goal = "frequency"
    elif kind == "pendulum":
        goal = ("length_from_period" if "length" in t and "period" in t and
                ("what length" in t or "how long" in t) else
                "frequency" if "frequency" in t else "period" if "period" in t else "angle")
    elif kind == "circular_motion":
        goal = ("speed_from_period" if "period" in t and ("what speed" in t or "find the speed" in t)
                else "centripetal_force" if "force" in t else "period" if "period" in t
                else "centripetal_acceleration")
    elif kind == "collision":
        goal = "velocity2" if "second" in t else "velocity1"
    else:
        goal = "torque" if "torque" in t else "angular_velocity" if "velocity" in t else "angle"

    tokens = quantities(text)
    p = {}
    by_unit = lambda units: [v for v, u, _ in tokens if u in units]
    lengths = by_unit({"m", "meter", "meters", "metre", "metres", "cm", "km"})
    times = by_unit({"s", "second", "seconds"})
    speeds = by_unit({"m/s", "km/h"})
    angles = by_unit({"°", "deg", "degree", "degrees", "rad", "radians"})
    masses = by_unit({"kg", "g"})
    if times:
        p["time"] = times[-1]
    if angles:
        p["angle"] = angles[0]
    if masses:
        p["mass"] = masses[0]
    if kind == "free_fall" and lengths:
        p["height"] = lengths[0]
    elif kind == "projectile":
        if speeds:
            p["speed"] = speeds[0]
        if lengths:
            p["height"] = lengths[0]
    elif kind == "incline":
        friction = re.search(r"(?:friction(?: coefficient)?|coefficient of friction|μ|mu)\s*(?:is|=|of|:)??\s*(\d+(?:\.\d+)?)", t)
        if friction:
            p["friction"] = float(friction[1])
        elif "frictionless" in t or "smooth" in t:
            p["friction"] = 0
    elif kind == "spring":
        stiffness = by_unit({"n/m"})
        if stiffness:
            p["stiffness"] = stiffness[0]
        if lengths:
            p["displacement"] = lengths[0]
    elif kind == "pendulum" and lengths:
        p["length"] = lengths[0]
    elif kind == "circular_motion":
        if lengths:
            p["radius"] = lengths[0]
        if speeds:
            p["speed"] = speeds[0]
    elif kind == "collision":
        p.pop("mass", None)
        if len(masses) >= 2:
            p["mass1"], p["mass2"] = masses[:2]
        if len(speeds) >= 2:
            p["velocity1"], p["velocity2"] = speeds[:2]
        elif len(speeds) == 1 and "at rest" in t:
            p["velocity1"], p["velocity2"] = speeds[0], 0
        restitution = re.search(r"restitution\s*(?:is|=|of)?\s*(\d+(?:\.\d+)?)", t)
        if restitution:
            p["restitution"] = float(restitution[1])
    elif kind == "rotation":
        inertia = by_unit({"kg*m²"})
        omega = by_unit({"rad/s"})
        alpha = by_unit({"rad/s²", "rad/s^2"})
        if inertia:
            p["inertia"] = inertia[0]
        if omega:
            p["angular_velocity"] = omega[0]
        elif "from rest" in t or "starts at rest" in t:
            p["angular_velocity"] = 0
        if alpha:
            p["angular_acceleration"] = alpha[0]
        p.pop("angle", None)
    if goal in ("stiffness_from_period", "mass_from_period", "length_from_period",
                "speed_from_period", "speed_from_flight_time") and times:
        p["period"] = times[-1]
        p.pop("time", None)
    if goal == "speed_from_range" and lengths:
        p["range"] = lengths[0]
        p.pop("height", None)
        if len(lengths) > 1:
            p["height"] = lengths[1]
    if kind == "pendulum" and ("small angle" in t or "small-angle" in t) and not angles:
        p["angle"] = 0
    # Explicitly stated gravitational acceleration overrides the Earth default.
    accelerations = by_unit({"m/s²", "m/s^2", "m/s2"})
    if accelerations and ("gravity" in t or "gravitational" in t):
        p["gravity"] = abs(accelerations[0])
    return {"kind": kind, "quantity": goal, "parameters": p}, {"tokens": tokens}


def _pendulum_period(length, angle, g):
    # Complete elliptic integral K via the arithmetic-geometric mean.
    a, b = 1.0, cos(angle/2)
    for _ in range(30):
        a, b = (a+b)/2, sqrt(a*b)
        if abs(a-b) < 1e-15:
            break
    return 2*pi*sqrt(length/g)/a


def _answer(kind, goal, p, result):
    q = result.get("quantities", {})
    body = result["final"]["bodies"].get("body", {})
    velocity = body.get("linear_velocity", [0, 0, 0])
    position = body.get("position", [0, 0, 0])
    g = p.get("gravity", 9.81)
    source, assumptions = "analytical", []
    if kind == "free_fall":
        h = p["height"]
        if goal == "time_to_ground":
            value, unit, eq = sqrt(2*h/g), "s", "t = sqrt(2h/g)"
        elif goal == "impact_speed":
            value, unit, eq = sqrt(2*g*h), "m/s", "v = sqrt(2gh)"
        elif goal == "height_at_time":
            value, unit, eq, source = position[2], "m", "z = h - ½gt²", "simulation"
        else:
            value, unit, eq, source = hypot(*velocity), "m/s", "v = gt", "simulation"
        assumptions.append("Released from rest, constant gravity and no air resistance. Height is measured above ground.")
    elif kind == "projectile":
        v, a = p["speed"], p["angle"]
        vy, vx = v*sin(a), v*cos(a)
        h = p.get("height", 0)
        flight = (vy+sqrt(vy*vy+2*g*h))/g
        if goal == "max_height":
            value, unit, eq = h+max(0, vy)**2/(2*g), "m", "h_max = h₀ + (v₀ sin θ)² / (2g)"
        elif goal == "range":
            value, unit, eq = vx*flight, "m", "R = v₀ cos θ × (v₀ sin θ + sqrt((v₀ sin θ)² + 2gh₀)) / g"
        elif goal == "time_of_flight":
            value, unit, eq = flight, "s", "T = (v₀ sin θ + sqrt((v₀ sin θ)² + 2gh₀)) / g"
        else:
            value, unit, eq, source = hypot(*velocity), "m/s", "v = sqrt(vₓ² + v_z²)", "simulation"
        assumptions.append("No air resistance. Ground is at z = 0; launch height defaults to zero.")
    elif kind == "incline":
        value = q[goal] if goal != "acceleration" else q["acceleration"]
        unit = {"acceleration": "m/s²", "speed": "m/s", "distance": "m"}[goal]
        eq = "a = max(0, g(sin θ − μ cos θ)); v = at; s = ½at²"
        source = "simulation"
        assumptions.append("Starts at rest. Static and kinetic friction coefficients are taken equal.")
    elif kind == "spring":
        if goal == "period":
            value, unit, eq = q["period"], "s", "T = 2π sqrt(m/k)"
            source = "model_quantity"
        elif goal == "frequency":
            value, unit, eq = 1/q["period"], "Hz", "f = 1/T"
            source = "model_quantity"
        elif goal == "displacement":
            value, unit, eq, source = position[0], "m", "x = x₀ cos(ωt) + (v₀/ω) sin(ωt)", "simulation"
        else:
            value, unit, eq, source = abs(velocity[0]), "m/s", "ω = sqrt(k/m); v = dx/dt", "simulation"
        assumptions.append("Horizontal linear spring, no damping. Initial velocity is zero unless specified.")
    elif kind == "pendulum":
        if goal in ("period", "frequency"):
            value, unit = _pendulum_period(p["length"], p["angle"], g), "s"
            eq = "T = 4 sqrt(L/g) K(sin(θ₀/2))"
            if goal == "frequency":
                value, unit, eq = 1/value, "Hz", "f = 1/T"
        else:
            value, unit, eq, source = q["angle"], "rad", "θ̈ = −(g/L) sin θ", "simulation"
        assumptions.append("Ideal rigid rod and point bob, no drag, released from rest.")
    elif kind == "circular_motion":
        if goal == "centripetal_force":
            value, unit, eq = p["mass"]*q["centripetal_acceleration"], "N", "F = mv²/r"
        elif goal == "period":
            value, unit, eq = 2*pi*p["radius"]/p["speed"], "s", "T = 2πr/v"
        else:
            value, unit, eq, source = q["centripetal_acceleration"], "m/s²", "a = v²/r", "model_quantity"
        assumptions.append("Uniform speed on a horizontal circle with an ideal constraint.")
    elif kind == "collision":
        if not result.get("event"):
            raise ValueError("The bodies do not collide within the simulated duration.")
        value, unit, eq, source = result["event"][goal], "m/s", "Momentum and restitution determine final velocities.", "simulation"
        assumptions.append("Instantaneous one-dimensional collision, no external impulse.")
    else:
        value = q[goal] if goal != "angle" else q["angle"]
        unit = {"angle": "rad", "torque": "N·m", "angular_velocity": "rad/s"}[goal]
        eq = "τ = Iα; θ = ω₀t + ½αt²; ω = ω₀ + αt"
        source = "model_quantity"
        assumptions.append("Fixed axis, constant moment of inertia and angular acceleration.")
    return {"quantity": goal, "value": value, "unit": unit, "source": source,
            "equation": eq, "assumptions": assumptions}



def _calculation_note(kind, goal, p, answer):
    """Describe the substitution using the same SI values as the solver."""
    from simbridge.teaching import worked_calculation

    return worked_calculation(kind, goal, p, answer)


def solve_question(question, *, proposal=None, answers=None, lesson_plan=None):
    """Solve typed mechanics questions, or validate a caller's structured proposal.

    Proposal parameters use SI units. Answers provide explicit clarifications.
    """
    if not isinstance(question, str) or not question.strip() or len(question) > 4000:
        raise ValueError("Provide a question of 1–4000 characters.")
    if proposal is None and re.match(r"^\s*(why|prove|derive|explain why|explain how|sketch|compare)\b", question, re.I):
        return {"ok": True, "status": "unsupported",
                "message": "Conceptual and proof questions need a teacher or an external explanation model."}
    parsed, _ = _parse(question)
    plan = proposal if proposal is not None else parsed
    if not isinstance(plan, dict):
        return {"ok": True, "status": "unsupported", "message": "This question is outside the supported mechanics categories.",
                "supported": list(GOALS)}
    kind, goal = plan.get("kind"), plan.get("quantity")
    if kind not in GOALS or goal not in GOALS[kind]:
        if not (kind == "spring" and goal == "frequency"):
            return {"ok": True, "status": "unsupported", "message": "Choose a supported model and quantity.",
                    "supported": {k: list(v) for k, v in GOALS.items()}}
    raw = plan.get("parameters") or {}
    if not isinstance(raw, dict):
        raise ValueError("parameters must be an object")
    p = dict(raw)
    if answers is not None:
        if not isinstance(answers, dict):
            raise ValueError("answers must be an object")
        p.update(answers)
    from simbridge.mechanics import DEFAULTS
    allowed = set(DEFAULTS.get(kind, {})) | set(GOALS[kind][goal]) | {"gravity", "time"}
    if kind == "projectile":
        allowed.add("height")
    if set(p) - allowed:
        raise ValueError(f"Unknown parameters: {sorted(set(p) - allowed)}")
    for key, value in p.items():
        if isinstance(value, bool) or not isinstance(value, (int, float)) or not isfinite(value):
            raise ValueError(f"{key} must be a finite number")
    required = GOALS[kind][goal]
    missing = [key for key in required if key not in p]
    # Avoid treating proposed numbers absent from the question as supplied facts.
    # Explicit clarification answers are accepted separately.
    tokens = quantities(question)
    if proposal is not None:
        for key in p:
            if key not in p or (answers and key in answers):
                continue
            value = p[key]
            units = {
                "height": {"m", "meter", "meters", "metre", "metres", "cm", "km"},
                "length": {"m", "meter", "meters", "metre", "metres", "cm", "km"},
                "radius": {"m", "meter", "meters", "metre", "metres", "cm", "km"},
                "displacement": {"m", "meter", "meters", "metre", "metres", "cm", "km"},
                "speed": {"m/s", "km/h"}, "velocity1": {"m/s", "km/h"},
                "velocity2": {"m/s", "km/h"}, "angle": {"°", "deg", "degree", "degrees", "rad", "radians"},
                "mass": {"kg", "g"}, "mass1": {"kg", "g"}, "mass2": {"kg", "g"},
                "stiffness": {"n/m"}, "time": {"s", "second", "seconds"},
                "gravity": {"m/s²", "m/s^2", "m/s2"}, "period": {"s", "second", "seconds"},
                "range": {"m", "meter", "meters", "metre", "metres", "cm", "km"},
                "inertia": {"kg*m²"}, "angular_velocity": {"rad/s"},
                "angular_acceleration": {"rad/s²", "rad/s^2"},
            }.get(key, set())
            grounded = any(unit in units and isclose(value, number, rel_tol=1e-6, abs_tol=1e-8)
                           for number, unit, _ in tokens)
            grounded |= key in parsed.get("parameters", {}) and isclose(
                value, parsed["parameters"][key], rel_tol=1e-6, abs_tol=1e-8
            ) if parsed else False
            if not grounded:
                missing.append(key)
    # Multiple distinct values for a single quantity need an explicit choice.
    if proposal is None:
        unit_groups = {
            "height": {"m", "meter", "meters", "metre", "metres", "cm", "km"},
            "length": {"m", "meter", "meters", "metre", "metres", "cm", "km"},
            "radius": {"m", "meter", "meters", "metre", "metres", "cm", "km"},
            "speed": {"m/s", "km/h"}, "angle": {"°", "deg", "degree", "degrees", "rad", "radians"},
            "time": {"s", "second", "seconds"}, "period": {"s", "second", "seconds"},
            "range": {"m", "meter", "meters", "metre", "metres", "cm", "km"},
        }
        for key in required:
            values = [v for v, unit, _ in tokens if unit in unit_groups.get(key, set())]
            if len(set(round(v, 9) for v in values)) > 1 and not (answers and key in answers):
                missing.append(key)
    if missing:
        return {"ok": True, "status": "needs_clarification", "kind": kind, "quantity": goal,
                "parameters": p, "missing": list(dict.fromkeys(missing)), "questions": [f"Please provide {key} in SI units." for key in dict.fromkeys(missing)]}
    return _solve(kind, goal, p, lesson_plan=lesson_plan)


def _solve(kind, goal, p, lesson_plan=None):
    from simbridge.inverse import prepare_inverse

    inverse = prepare_inverse(kind, goal, p)
    if inverse is not None:
        base_goal, base_parameters, value, unit, equation = inverse
        result = _solve(kind, base_goal, base_parameters)
        if result.get("status") != "solved":
            return result
        result["plan"] = {"kind": kind, "quantity": goal, "parameters": p}
        result["answer"].update(quantity=goal, value=value, unit=unit, equation=equation,
                                source="analytical")
        result["steps"] = [
            {"text": "Identify the known quantities.", "values": p},
            {"text": "Rearrange the relation for the unknown.", "equation": equation},
            {"text": _calculation_note(kind, goal, p, result["answer"]),
             "value": value, "unit": unit, "source": "analytical"},
        ]
        # Rebuild the teaching material for the requested inverse relation.
        from simbridge.teaching import attach_storyboard
        attach_storyboard(result["experiment"], result["answer"], kind, goal, p, plan=lesson_plan)
        result["viewer"] = export_experiment(result["experiment"], format="viewer")["data"]
        return result
    g = p.get("gravity", 9.81)
    if isinstance(g, bool) or not isinstance(g, (float, int)) or not 0 < g <= 1000:
        raise ValueError("gravity must be a positive acceleration in m/s²")
    assumptions = []
    if "gravity" not in p:
        assumptions.append("Use Earth gravity, g = 9.81 m/s².")
    if kind == "free_fall":
        h = p["height"]
        if h <= 0:
            raise ValueError("height must be positive")
        impact = sqrt(2*h/g)
        duration = impact if goal in ("time_to_ground", "impact_speed") else p["time"]
        if duration > impact + 1e-9:
            raise ValueError("Requested time is after ground contact.")
        params = {"height": h}
    elif kind == "projectile":
        v, a = p["speed"], p["angle"]
        h = p.get("height", 0)
        if v <= 0 or h < 0 or not 0 <= a <= pi/2:
            raise ValueError("Projectile needs positive speed, nonnegative height and angle in [0, π/2].")
        vy = v*sin(a)
        flight = (vy+sqrt(vy*vy+2*g*h))/g
        duration = max(0.002, vy/g) if goal == "max_height" else flight if goal in ("range", "time_of_flight") else p["time"]
        if duration > flight + 1e-9:
            raise ValueError("Requested time is after ground contact.")
        params = {"height": h, "velocity": [v*cos(a), 0, vy]}
        if "height" not in p:
            assumptions.append("Use zero launch height.")
    else:
        duration = p.get("time", 1)
        if kind == "spring" and goal in ("period", "frequency"):
            if p["mass"] <= 0 or p["stiffness"] <= 0:
                raise ValueError("Mass and stiffness must be positive.")
            duration = 2*pi*sqrt(p["mass"]/p["stiffness"])
        if kind == "pendulum" and goal == "period":
            if p["length"] <= 0 or abs(p["angle"]) > pi/2:
                raise ValueError("Pendulum needs positive length and an angle within ±π/2.")
            duration = _pendulum_period(p["length"], p["angle"], g)
        if kind == "circular_motion" and goal == "period":
            if p["speed"] <= 0 or p["radius"] <= 0:
                raise ValueError("Radius and speed must be positive.")
            duration = 2*pi*p["radius"]/p["speed"]
        params = {k: v for k, v in p.items() if k in __import__("simbridge.mechanics", fromlist=["DEFAULTS"]).DEFAULTS[kind]}
        if kind == "spring":
            params.setdefault("displacement", 0.1)
            params.setdefault("initial_velocity", 0)
            if "displacement" not in p:
                assumptions.append("Use an illustrative 0.1 m displacement for playback.")
            assumptions.append("The spring starts at rest unless an initial velocity is supplied.")
        if kind == "pendulum":
            params["angular_velocity"] = 0
            assumptions.append("The pendulum is released from rest.")
        if kind == "collision":
            if p["velocity1"] <= p["velocity2"]:
                raise ValueError("The first body must approach the second.")
            params.setdefault("gap", 0)
            params.setdefault("radius", 0.1)
            duration = max(1, params["gap"]/max(1e-9, params["velocity1"]-params["velocity2"])+0.1)
            assumptions.append("Use an instantaneous 1D impact. If no gap is given, bodies initially touch.")
        if kind == "incline":
            assumptions.append("The body starts at rest; static and kinetic friction coefficients are equal.")
    if duration <= 0 or duration > 500:
        raise ValueError("Lesson duration must be between 0 and 500 seconds.")
    # Align the final sample with the requested time.
    steps = max(1, ceil(duration/0.002))
    if steps > 10000:
        steps = 10000
    dt = duration/steps
    if dt > 0.1 or dt < 0.000001:
        raise ValueError("Requested duration is outside supported timestep limits.")
    result = simulate(kind, **params, gravity=[0, 0, -g], duration=duration, timestep=dt,
                      include_trajectory=True)
    if not result["ok"]:
        return {"ok": False, "status": "failed", "error": result["error"]}
    if result["verification"]["status"] != "PASS":
        return {"ok": True, "status": "inconclusive", "verification": result["verification"]}
    answer = _answer(kind, goal, p, result)
    answer["assumptions"] = assumptions + answer["assumptions"]
    answer["evidence"] = {"verification": result["verification"]["status"],
                          "metadata": result["metadata"], "final": result["final"],
                          "quantities": result.get("quantities", {})}
    definition = result["experiment"]
    from simbridge.teaching import attach_storyboard

    attach_storyboard(definition, answer, kind, goal, p, result["trajectory"], plan=lesson_plan)
    viewer = export_experiment(definition, format="viewer")["data"]
    return {"ok": True, "status": "solved", "plan": {"kind": kind, "quantity": goal, "parameters": p},
            "answer": answer, "steps": [
                {"text": "Identify the known quantities and assumptions.", "values": p},
                {"text": "Choose the relation for the requested quantity.", "equation": answer["equation"]},
                {"text": _calculation_note(kind, goal, p, answer), "value": answer["value"], "unit": answer["unit"],
                 "source": answer["source"]},
            ], "experiment": definition, "viewer": viewer}


solve_question = operation(solve_question)
