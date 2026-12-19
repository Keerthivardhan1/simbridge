"""Reproducible mechanics questions and simulation timing workloads.

Run with python -m simbridge.benchmark --output benchmark.json.
"""
import argparse
import json
import platform
import statistics
import time
import tracemalloc
from math import cos, pi, sin, sqrt
from pathlib import Path

from simbridge import solve_question, simulate


def pendulum_reference(length, angle, gravity=9.81):
    # Independent Simpson quadrature of the period integral.
    n = 512
    h = pi / (2*n)
    k2 = sin(angle/2)**2
    def f(x):
        return 1 / sqrt(1-k2*sin(x)**2)
    integral = h/3 * (f(0) + f(pi/2) + sum(
        (4 if i % 2 else 2)*f(i*h) for i in range(1, n)))
    return 4*sqrt(length/gravity)*integral


def question_cases():
    """One hundred independently calculated cases in ten question families."""
    g = 9.81
    for i in range(10):
        h, v, angle = 5+i, 12+i, 15+3*i
        a = angle*pi/180
        m, k, length, radius, speed = 1+i/5, 8+i*2, 0.5+i/10, 1+i/5, 2+i/3
        # Round speed to the same precision used in the question.
        speed = round(speed, 4)
        yield f"A ball is dropped from {h} m. How long until it hits the ground?", sqrt(2*h/g), "s"
        yield f"A ball is dropped from {h} m. What is its impact speed?", sqrt(2*g*h), "m/s"
        yield f"A projectile is launched at {v} m/s at {angle} degrees. What is its maximum height?", (v*sin(a))**2/(2*g), "m"
        yield f"A projectile is launched at {v} m/s at {angle} degrees. What is its range?", v*v*sin(2*a)/g, "m"
        yield f"A projectile is launched at {v} m/s at {angle} degrees. What is its flight time?", 2*v*sin(a)/g, "s"
        yield f"An object on an incline of {angle} degrees with friction 0.2. What is its acceleration?", max(0, g*(sin(a)-0.2*cos(a))), "m/s²"
        yield f"A spring with mass {m:.1f} kg and stiffness {k} N/m. What is its period?", 2*pi*sqrt(m/k), "s"
        yield f"A pendulum is {length:.1f} m long and swings from {angle} degrees. What is its period?", pendulum_reference(length, a), "s"
        yield f"Circular motion radius {radius:.1f} m speed {speed} m/s. What is the centripetal acceleration?", speed**2/radius, "m/s²"
        yield f"Circular motion radius {radius:.1f} m speed {speed} m/s. What is the period?", 2*pi*radius/speed, "s"


def percentile(values, fraction):
    values = sorted(values)
    return values[min(len(values)-1, max(0, int((len(values)-1)*fraction + 0.5)))]


def run_benchmark(*, rigid=False):
    results, failures = [], []
    for question, expected, unit in question_cases():
        start = time.perf_counter()
        result = solve_question(question)
        results.append(time.perf_counter()-start)
        answer = result.get("answer", {})
        value = answer.get("value")
        if (result.get("status") != "solved" or answer.get("unit") != unit or value is None
                or abs(value-expected) > max(1e-6, abs(expected)*1e-5)):
            failures.append({"question": question, "expected": expected, "unit": unit,
                             "actual": value, "status": result.get("status"),
                             "error": result.get("error")})
    workloads = {}
    for name, kind, params in (
        ("simple", "free_fall", {"height": 10}),
        ("medium", "spring", {"mass": 2, "stiffness": 20}),
        ("complex", "pendulum", {"length": 2, "angle": 1}),
    ):
        times, peaks = [], []
        for _ in range(3):
            tracemalloc.start()
            start = time.perf_counter()
            result = simulate(kind, **params, duration=4, timestep=0.002, include_trajectory=True)
            times.append(time.perf_counter()-start)
            _, peak = tracemalloc.get_traced_memory()
            tracemalloc.stop()
            peaks.append(peak)
            if not result.get("ok"):
                raise RuntimeError(f"Workload {name} failed: {result.get('error')}")
        workloads[name] = {"model": kind, "steps": 2000, "median_seconds": statistics.median(times),
                           "peak_python_bytes": max(peaks)}
    if rigid:
        from simbridge import World, scene_experiment, run_experiment

        for count in (1, 10, 32):
            world = World()
            world.add_plane("ground")
            for i in range(count):
                world.add_sphere(f"ball_{i}", radius=0.1, mass=1,
                                 position=(i*0.5, 0, 2))
            definition = scene_experiment(world, steps=200, sample_every=20)["experiment"]
            times, peaks = [], []
            for _ in range(3):
                tracemalloc.start()
                start = time.perf_counter()
                result = run_experiment(definition, include_trajectory=True, limits={"max_bodies": 100})
                times.append(time.perf_counter()-start)
                _, peak = tracemalloc.get_traced_memory()
                tracemalloc.stop()
                peaks.append(peak)
                if not result["ok"]:
                    raise RuntimeError(f"Rigid workload failed: {result.get('error')}")
            workloads[f"rigid_{count}"] = {"model": "rigid_body", "bodies": count+1,
                                          "steps": 200, "median_seconds": statistics.median(times),
                                          "peak_python_bytes": max(peaks)}
    return {"format": 1, "python": platform.python_version(), "platform": platform.platform(),
            "questions": len(results), "correct": len(results)-len(failures),
            "median_seconds": statistics.median(results), "p95_seconds": percentile(results, .95),
            "failures": failures, "workloads": workloads}


def compare(report, baseline, tolerance):
    regressions = []
    for name in ("median_seconds", "p95_seconds"):
        if report[name] > baseline[name]*(1+tolerance):
            regressions.append(name)
    for name, workload in report["workloads"].items():
        if name not in baseline["workloads"]:
            regressions.append(f"{name}.missing_baseline")
            continue
        for metric in ("median_seconds", "peak_python_bytes"):
            if workload[metric] > baseline["workloads"][name][metric]*(1+tolerance):
                regressions.append(f"{name}.{metric}")
    return regressions


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--baseline", type=Path)
    parser.add_argument("--tolerance", type=float, default=0.25)
    parser.add_argument("--rigid", action="store_true", help="Include MuJoCo scene workloads")
    args = parser.parse_args()
    if args.tolerance < 0:
        parser.error("tolerance must be non-negative")
    report = run_benchmark(rigid=args.rigid)
    if args.baseline:
        report["regressions"] = compare(report, json.loads(args.baseline.read_text()), args.tolerance)
    content = json.dumps(report, indent=2)
    if args.output:
        args.output.write_text(content + "\n")
    print(content)
    return 1 if report["failures"] or report.get("regressions") else 0


if __name__ == "__main__":
    raise SystemExit(main())
