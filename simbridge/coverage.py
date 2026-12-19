"""Evaluate mechanics coverage using generated and historical questions separately."""
import argparse
import json
import math
import statistics
import time
from pathlib import Path

from simbridge import solve_question
from simbridge.benchmark import percentile, pendulum_reference

SOURCE = "https://www.gutenberg.org/ebooks/40175"


def historical_cases():
    """Adaptations of public-domain exercises, with assumptions made explicit."""
    rows = [
        ("Falling bodies, exercise 6", "A stone is dropped from rest and hits the ground after 5 s. How high was it dropped?", 9.81*25/2, "m", "Uses modern Earth gravity."),
        ("Falling bodies, exercise 3", "A ball is dropped from 200 m. What is its speed after 5 s?", 9.81*5, "m/s", "Adds a starting height so the motion remains airborne."),
        ("Falling bodies, exercise 4a", "A ball is dropped from 200 m. What is its height after 5 s?", 200-9.81*25/2, "m", "Expresses distance fallen as height above ground and adds a starting height."),
        ("Falling bodies, exercise 10a", "A projectile is launched at 19.603584 m/s at 90 degrees. What is its maximum height?", (19.603584**2)/(2*9.81), "m", "Converts 64.32 ft/s to SI and uses modern gravity."),
        ("Falling bodies, exercise 10b", "A projectile is launched at 19.603584 m/s at 90 degrees. What is its flight time?", 2*19.603584/9.81, "s", "Converts 64.32 ft/s to SI and assumes return to launch height."),
        ("Pendulum, exercise 6", "A pendulum is 0.2286 m long at small angle. What is its period?", 2*math.pi*math.sqrt(.2286/9.81), "s", "Converts 9 inches to meters and states the small-angle assumption."),
        ("Pendulum, exercise 8", "A pendulum is 60 cm long at small angle. What is its period?", 2*math.pi*math.sqrt(.6/9.81), "s", "States the small-angle assumption."),
        ("Pendulum, exercise 9", "What length does a small-angle pendulum have for a period of 6 s?", 9.81*(6/(2*math.pi))**2, "m", "A three-second crossing is half a period."),
        ("Pendulum, exercise 10", "What length does a small-angle pendulum have for a period of 0.5 s?", 9.81*(.5/(2*math.pi))**2, "m", "Four single crossings per second imply a half-second period."),
    ]
    for section, question, value, unit, note in rows:
        yield {"question": question, "expected": value, "unit": unit, "origin": "historical",
               "source": SOURCE, "section": section, "adaptation": note}


def generated_cases(count=30):
    """Original parameterized problems across forward and inverse families."""
    g = 9.81
    for i in range(count):
        h, t, v, degrees = 10+i, 1+i/10, 15+i, 15+i%60
        a = math.radians(degrees)
        m, k, length, r, speed = 1+i/10, 10+i, 1+i/10, 2+i/10, 3+i/10
        mu = .2
        acc = max(0, g*(math.sin(a)-mu*math.cos(a)))
        omega = math.sqrt(k/m)
        period = 2*math.pi/omega
        pend_period = pendulum_reference(length, a)
        flight = 2*v*math.sin(a)/g
        cases = [
            (f"A ball is dropped from {h} m. How long until it hits the ground?", math.sqrt(2*h/g), "s", "fall_time"),
            (f"A ball is dropped from {h} m. What is its impact speed?", math.sqrt(2*g*h), "m/s", "fall_speed"),
            (f"A ball is dropped from rest. How high was it dropped after {t:.1f} s?", g*t*t/2, "m", "fall_inverse"),
            (f"A projectile is launched at {v} m/s at {degrees} degrees. What is its maximum height?", (v*math.sin(a))**2/(2*g), "m", "projectile_height"),
            (f"A projectile is launched at {v} m/s at {degrees} degrees. What is its range?", v*v*math.sin(2*a)/g, "m", "projectile_range"),
            (f"A projectile is launched at {v} m/s at {degrees} degrees. What is its flight time?", flight, "s", "projectile_time"),
            (f"What initial speed is needed for a projectile to have a range of {h} m at {degrees} degrees?", math.sqrt(g*h/math.sin(2*a)), "m/s", "projectile_inverse"),
            (f"An object on an incline of {degrees} degrees with friction {mu}. What is its acceleration?", acc, "m/s²", "incline_acceleration"),
            (f"An object on an incline of {degrees} degrees with friction {mu}. What is its distance after {t:.1f} s?", acc*t*t/2, "m", "incline_distance"),
            (f"A spring with mass {m:.1f} kg and stiffness {k} N/m. What is its period?", period, "s", "spring_period"),
            (f"A spring with mass {m:.1f} kg and stiffness {k} N/m. What is its frequency?", 1/period, "Hz", "spring_frequency"),
            (f"What stiffness is needed for a spring with mass {m:.1f} kg and period {t:.1f} s?", 4*math.pi**2*m/t**2, "N/m", "spring_inverse_k"),
            (f"What mass is needed for a spring with stiffness {k} N/m and period {t:.1f} s?", k*t*t/(4*math.pi**2), "kg", "spring_inverse_m"),
            (f"A pendulum is {length:.1f} m long and swings from {degrees} degrees. What is its period?", pend_period, "s", "pendulum_period"),
            (f"A pendulum is {length:.1f} m long and swings from {degrees} degrees. What is its frequency?", 1/pend_period, "Hz", "pendulum_frequency"),
            (f" circular motion radius {r:.1f} m speed {speed:.1f} m/s. What is the centripetal acceleration?", speed**2/r, "m/s²", "circle_acceleration"),
            (f"Circular motion radius {r:.1f} m speed {speed:.1f} m/s. What is the period?", 2*math.pi*r/speed, "s", "circle_period"),
            (f"What speed is needed for circular motion of radius {r:.1f} m with a period of {t:.1f} s?", 2*math.pi*r/t, "m/s", "circle_inverse"),
            (f"A rotating disk has inertia {m:.1f} kg*m² and angular acceleration {k} rad/s². What is the torque?", m*k, "N·m", "rotation_torque"),
            (f"A 2 kg ball moving at {v} m/s hits a 1 kg ball at rest in a collision with restitution 0.5. What is the first velocity?", v/2, "m/s", "collision_velocity"),
        ]
        for question, value, unit, family in cases:
            yield {"question": question.strip(), "expected": value, "unit": unit,
                   "origin": "generated", "family": family}


def evaluate(cases):
    """Count coverage and correctness separately, including failed attempts."""
    total = correct = solved = numeric_total = numeric_correct = 0
    failures, families, timings, reviews = [], {}, [], {}
    for case in cases:
        start = time.perf_counter()
        result = solve_question(case["question"])
        timings.append(time.perf_counter()-start)
        total += 1
        answer = result.get("answer", {})
        is_solved = result.get("status") == "solved"
        solved += int(is_solved)
        expected_status = case.get("expected_status", "solved")
        if expected_status == "solved":
            numeric_total += 1
            good = (is_solved and answer.get("unit") == case["unit"] and
                    math.isclose(answer.get("value", float("inf")), case["expected"],
                                 rel_tol=1e-5, abs_tol=1e-6))
            numeric_correct += int(good)
        else:
            good = result.get("status") == expected_status
        correct += int(good)
        review = case.get("review_status", "unrecorded")
        reviews[review] = reviews.get(review, 0) + 1
        family = case.get("family", case.get("section", "unknown"))
        entry = families.setdefault(family, {"total": 0, "correct": 0})
        entry["total"] += 1
        entry["correct"] += int(good)
        if not good:
            failures.append({"case": case, "status": result.get("status"),
                             "answer": answer, "error": result.get("error")})
    return {"total": total, "solved": solved, "correct": correct,
            "coverage": solved/total if total else 0, "accuracy": correct/total if total else 0,
            "numeric_accuracy": numeric_correct/numeric_total if numeric_total else None,
            "review_status_counts": reviews,
            "median_seconds": statistics.median(timings) if timings else 0,
            "p95_seconds": percentile(timings, .95) if timings else 0,
            "families": families, "failures": failures}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--per-family", type=int, default=30)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--input", type=Path, help="Evaluate educator-provided JSONL cases")
    args = parser.parse_args()
    if not 1 <= args.per_family <= 1000:
        parser.error("--per-family must be between 1 and 1000")
    if args.input:
        cases = []
        for line in args.input.read_text().splitlines():
            if line.strip():
                case = json.loads(line)
                status = case.get("expected_status", "solved")
                if status not in ("solved", "needs_clarification", "unsupported"):
                    parser.error("Invalid expected_status")
                if not isinstance(case.get("question"), str):
                    parser.error("Each input case needs a question")
                if status == "solved" and (
                        not isinstance(case.get("unit"), str) or
                        not isinstance(case.get("expected"), (int, float)) or
                        isinstance(case["expected"], bool) or not math.isfinite(case["expected"])):
                    parser.error("Solved cases need a finite expected value and unit")
                cases.append(case)
        report = {"provided": evaluate(cases)}
    else:
        report = {"historical_adaptations": evaluate(historical_cases()),
              "generated": evaluate(generated_cases(args.per_family))}
    text = json.dumps(report, indent=2)
    if args.output:
        args.output.write_text(text + "\n")
    print(text)
    return int(any(part["failures"] for part in report.values()))


if __name__ == "__main__":
    raise SystemExit(main())
