"""Algebraic inverses of supported mechanics relations."""
from math import cos, sin, tan, sqrt, pi


def prepare_inverse(kind, goal, p):
    """Return a forward problem and the requested inverse result when applicable."""
    g = p.get("gravity", 9.81)
    if not 0 < g <= 1000:
        raise ValueError("Gravity must be positive.")
    q = dict(p)
    if kind == "free_fall" and goal == "height_from_time":
        t = q.pop("time")
        if t <= 0:
            raise ValueError("Time must be positive.")
        h = g*t*t/2
        return "time_to_ground", q | {"height": h}, h, "m", "h = ½gt²"
    if kind == "spring" and goal in ("stiffness_from_period", "mass_from_period"):
        t = q.pop("period")
        if t <= 0:
            raise ValueError("Period must be positive.")
        if goal == "stiffness_from_period":
            k = 4*pi*pi*q["mass"]/(t*t)
            return "period", q | {"stiffness": k}, k, "N/m", "k = 4π²m / T²"
        m = q["stiffness"]*t*t/(4*pi*pi)
        return "period", q | {"mass": m}, m, "kg", "m = kT² / (4π²)"
    if kind == "pendulum" and goal == "length_from_period":
        from simbridge.student import _pendulum_period

        t = q.pop("period")
        if t <= 0 or abs(q["angle"]) > pi/2:
            raise ValueError("Period must be positive and angle within ±π/2.")
        unit_period = _pendulum_period(1, q["angle"], g)
        length = (t/unit_period)**2
        return "period", q | {"length": length}, length, "m", "L = (T / T at L = 1 m)²"
    if kind == "circular_motion" and goal == "speed_from_period":
        t = q.pop("period")
        if t <= 0:
            raise ValueError("Period must be positive.")
        speed = 2*pi*q["radius"]/t
        return "period", q | {"speed": speed}, speed, "m/s", "v = 2πr / T"
    if kind == "projectile" and goal in ("speed_from_range", "speed_from_flight_time"):
        a, h = q["angle"], q.get("height", 0)
        if not 0 <= a <= pi/2 or h < 0:
            raise ValueError("Angle must be in [0, π/2] and height nonnegative.")
        if goal == "speed_from_range":
            r = q.pop("range")
            denominator = 2*cos(a)**2*(h+r*tan(a))
            if r <= 0 or denominator <= 1e-12:
                raise ValueError("Range and launch angle do not define a positive speed.")
            v = sqrt(g*r*r/denominator)
            return "range", q | {"speed": v}, v, "m/s", "v₀ = sqrt(g R² / [2 cos²θ (h₀ + R tanθ)])"
        t = q.pop("period")
        if t <= 0 or sin(a) <= 1e-12:
            raise ValueError("Positive flight time and upward angle are required.")
        v = (g*t*t/2-h)/(t*sin(a))
        if v <= 0:
            raise ValueError("Flight time is inconsistent with the launch height.")
        return "time_of_flight", q | {"speed": v}, v, "m/s", "v₀ = (gT²/2 − h₀) / (T sin θ)"
    return None
