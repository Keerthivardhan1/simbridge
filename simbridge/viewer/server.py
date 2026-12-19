"""Run the local viewer with python -m simbridge.viewer.server."""
import argparse
import io
import json
import shutil
import subprocess
import wave
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

from simbridge import World
from simbridge import create_experiment, export_experiment
from simbridge import run_experiment as run_agent_experiment
from simbridge.camera import camera_plan, overview_plan
from simbridge.core.models import validate_vec3
from simbridge.narration import narration_cue, narration_script
from simbridge.trajectory import capture_trajectory

ASSETS = Path(__file__).parent


def speech_engine():
    return shutil.which("espeak-ng") or shutil.which("espeak")


def synthesize_speech(text, language):
    """Generate a WAV locally when eSpeak is installed."""
    narration_script([], language=language)
    narration_cue(0, 1, text)
    engine = speech_engine()
    if not engine:
        raise ValueError("Local speech is unavailable")
    result = subprocess.run(
        [engine, "--stdout", "-v", language, "--stdin"],
        input=text.encode(), capture_output=True, timeout=20, check=True,
    )
    source = io.BytesIO(result.stdout)
    output = io.BytesIO()
    # eSpeak's stdout WAV header may use a streaming length.
    with wave.open(source, "rb") as reader, wave.open(output, "wb") as writer:
        writer.setparams(reader.getparams())
        writer.writeframes(reader.readframes(len(result.stdout)))
    return output.getvalue()


def default_experiment():
    from importlib.util import find_spec

    if find_spec("mujoco") is None:
        created = create_experiment("projectile", height=3, velocity=[3, 0, 2.5], duration=1.6)
        return export_experiment(created["experiment"], format="viewer")["data"]
    world = World()
    world.add_plane("ground")
    world.add_sphere("ball", radius=0.35, mass=1, position=(0, 0, 3))
    return {"format": "simbridge-viewer-1", "scene": world.to_dict(),
            "velocities": {"ball": [[3, 0, 2.5], [0, 0, 0]]},
            "steps": 800, "sample_every": 8,
            "narration": narration_script([
                {"start": 0, "end": 0.85, "text":
                 "The ball starts with forward and upward velocity. Gravity changes its vertical velocity, bending the path downward."},
                {"start": 0.85, "end": 1.6, "text":
                 "As the ball reaches the floor, contact changes its motion. Compare the speed graph with the path."},
            ])}


def run_experiment(spec):
    if not isinstance(spec, dict) or spec.get("format") != "simbridge-viewer-1":
        raise ValueError("Expected a simbridge-viewer-1 experiment")
    if "solver" in spec and spec["solver"] == "kinematics":
        definition = {
            "format": "simbridge-experiment", "version": "1.0",
            "scene": spec["scene"], "steps": spec["steps"], "sample_every": spec["sample_every"],
            "solver": "kinematics", "kind": spec["kind"], "forces": spec.get("forces", {}),
            "velocities": {name: {"linear": v[0], "angular": v[1]}
                           for name, v in spec.get("velocities", {}).items()},
        }
        for key in ("camera_plan", "narration", "verification"):
            if key in spec:
                definition[key] = spec[key]
        result = run_agent_experiment(definition, include_trajectory=True,
                                      limits={"max_steps": 100000, "max_bodies": 100,
                                              "max_samples": 2001, "max_seconds": 30})
        if not result["ok"]:
            raise ValueError(result["error"]["message"])
        return {"metadata": result["metadata"], "samples": result["trajectory"],
                "camera_plan": result["camera_plan"], "narration": result["narration"],
                "verification": result["verification"], "local_speech": bool(speech_engine())}
    if "mechanics" in spec:
        definition = {
            "format": "simbridge-experiment", "version": "1.0",
            "scene": spec["scene"], "steps": spec["steps"],
            "sample_every": spec["sample_every"], "mechanics": spec["mechanics"],
        }
        for key in ("camera_plan", "narration"):
            if key in spec:
                definition[key] = spec[key]
        result = run_agent_experiment(definition, include_trajectory=True,
                                      limits={"max_steps": 100000, "max_bodies": 100,
                                              "max_samples": 2001, "max_seconds": 30})
        if not result["ok"]:
            raise ValueError(result["error"]["message"])
        return {"metadata": result["metadata"], "samples": result["trajectory"],
                "camera_plan": result["camera_plan"], "narration": result["narration"],
                "quantities": result["quantities"], "verification": result["verification"],
                "local_speech": bool(speech_engine())}
    world = World.from_dict(spec["scene"])
    steps, interval = spec["steps"], spec["sample_every"]
    if any(isinstance(v, bool) or not isinstance(v, int) or v <= 0
           for v in (steps, interval)):
        raise ValueError("Steps and sample interval must be positive integers")
    if steps > 100000 or (steps + interval - 1) // interval > 2000:
        raise ValueError("Viewer limit is 100000 steps and 2000 intervals")
    if not 1 <= len(world.objects()) <= 100:
        raise ValueError("Viewer supports 1 to 100 bodies")
    duration = steps * world.config.timestep
    narration = None
    if "narration" in spec:
        narration = narration_script(**spec["narration"])
        if any(c["end"] > duration + 1e-8 for c in narration["cues"]):
            raise ValueError("Narration must end within the simulation")
    from simbridge.physics import MujocoBackend

    backend = MujocoBackend(world)
    for name, (linear, angular) in spec.get("velocities", {}).items():
        backend.set_velocity(name, validate_vec3(linear, "linear"),
                             validate_vec3(angular, "angular"))
    for name, force in spec.get("forces", {}).items():
        backend.apply_force(name, force["force"], force.get("torque", (0, 0, 0)))
    run = capture_trajectory(backend, [body.name for body in world.objects()],
                             steps, interval)
    if "camera_plan" in spec:
        plan = camera_plan(**spec["camera_plan"])
    else:
        focus = next((b.name for b in world.objects() if b.mass > 0), world.objects()[0].name)
        plan = overview_plan(run["samples"], focus)
    names = {b.name for b in world.objects()}
    if any(f["focus"] and f["focus"] not in names for f in plan["keyframes"]):
        raise ValueError("Camera focus must name a body in the scene")
    run["camera_plan"] = plan
    if narration is None:
        narration = narration_script([
            {"start": c["start"], "end": min(c["end"], duration), "text": c["text"]}
            for c in plan["captions"] if c["start"] < duration
        ])
    run["narration"] = narration
    run["local_speech"] = bool(speech_engine())
    return run


class Handler(BaseHTTPRequestHandler):
    def respond(self, status, content, content_type):
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(content)))
        self.end_headers()
        self.wfile.write(content)

    def do_GET(self):
        if self.path == "/default":
            self.respond(200, json.dumps(default_experiment()).encode(), "application/json")
            return
        assets = {"/": ("index.html", "text/html"),
                  "/voice.js": ("voice.js", "text/javascript"),
                  "/viewer.js": ("viewer.js", "text/javascript"),
                  "/viewer.css": ("viewer.css", "text/css")}
        if self.path not in assets:
            self.respond(404, b"Not found", "text/plain")
            return
        name, content_type = assets[self.path]
        self.respond(200, (ASSETS / name).read_bytes(), content_type)

    def do_POST(self):
        if self.path not in ("/run", "/speech", "/prepare", "/lesson"):
            self.respond(404, b"Not found", "text/plain")
            return
        try:
            length = int(self.headers.get("Content-Length", 0))
            if not 0 < length <= 12_000_000:
                raise ValueError("Invalid experiment size")
            spec = json.loads(self.rfile.read(length))
            if self.path == "/speech":
                content = synthesize_speech(spec["text"], spec["language"])
                self.respond(200, content, "audio/wav")
                return
            if self.path == "/prepare":
                created = create_experiment(spec["kind"], **spec["parameters"])
                if not created["ok"]:
                    raise ValueError(created["error"]["message"])
                data = export_experiment(created["experiment"], format="viewer")["data"]
                self.respond(200, json.dumps(data).encode(), "application/json")
                return
            if self.path == "/lesson":
                from simbridge.student import solve_question

                result = solve_question(spec["question"], proposal=spec.get("proposal"), answers=spec.get("answers"),
                                        lesson_plan=spec.get("lesson_plan"))
                self.respond(200, json.dumps(result, allow_nan=False).encode(), "application/json")
                return
            result = run_experiment(spec)
            content = json.dumps(result, allow_nan=False).encode()
        except (ValueError, TypeError, KeyError, RuntimeError, NotImplementedError, ImportError,
                subprocess.SubprocessError, wave.Error, EOFError) as exc:
            self.respond(400, json.dumps({"error": str(exc)}).encode(), "application/json")
            return
        self.respond(200, content, "application/json")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8765)
    args = parser.parse_args()
    with HTTPServer(("127.0.0.1", args.port), Handler) as server:
        print(f"SimBridge viewer: http://127.0.0.1:{server.server_port}", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    main()
