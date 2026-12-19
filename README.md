# SimBridge

**A lightweight physics simulation SDK for AI agents, developers, and students.**

The priority is fast, headless simulation startup and a simple Python API.
Millisecond-scale startup is a goal. Measure it on the target machine with
`python examples/benchmark.py`, which reports imports, scene/backend startup,
and simulation time separately.

SimBridge aims to make common physics simulations easy to create, run,
inspect, and verify through a simple Python API. The project follows a
focused approach: implement a useful subset of physics capabilities
well, rather than attempting to recreate a full general-purpose
simulation suite.

> **Project status:** Mechanics MVP with analytical motion, idealized mechanics
> models, a text-to-lesson workflow, optional MuJoCo rigid-body simulation,
> numerical verification and a local interactive 3D viewer.

## Student lessons and mechanics

Basic mechanics presets run using Python alone. General rigid-body scenes
require the optional physics extra.

~~~python
from simbridge import solve_question, simulate

lesson = solve_question("A projectile is launched at 20 m/s at 30 degrees. What is its range?")
if lesson["ok"] and lesson["status"] == "solved":
    print(lesson["answer"]["value"], lesson["answer"]["unit"])
    print(lesson["answer"]["evidence"]["verification"])
    viewer_scene = lesson["viewer"]

spring = simulate("spring", mass=2, stiffness=20, displacement=0.2)
print(spring["quantities"]["period"])
~~~

Start the studio with `python -m simbridge.viewer.server` and open
[http://127.0.0.1:8765](http://127.0.0.1:8765). Type a question to create a
3D lesson. Edit initial conditions to rerun it. Voice playback is optional.

The text parser covers common introductory questions about free fall,
projectiles, inclines, springs, pendulums, circular motion, collisions and
fixed-axis rotation. It accepts explicit quantities with supported units.
Missing or conflicting values can return `needs_clarification`. Supply
`answers={"angle": 0.5235987756}` to provide a value in SI units, with angles
in radians. Questions outside the supported categories return `unsupported`.

An external LLM can provide a structured proposal to `solve_question`:

~~~python
proposal = {
    "kind": "spring",
    "quantity": "period",
    "parameters": {"mass": 2, "stiffness": 10},
}
lesson = solve_question(
    "A spring has mass 2 kg and stiffness 10 N/m. What is its period?",
    proposal=proposal,
)
~~~

Proposed values are checked against quantities in the text or explicit
clarification answers. The SDK returns equations, assumptions, numerical
evidence, a reusable experiment and a viewer export. The built-in parser
is rule-based. An LLM integration is optional and supplied by the caller.

## Solver selection

| Model | Solver | Main assumptions |
| --- | --- | --- |
| Free fall, projectile, constant velocity and acceleration | Analytical | Constant acceleration, no contact |
| Incline | Analytical | Starts at rest, equal static and kinetic friction |
| Spring | Analytical | Horizontal linear spring, no damping |
| Pendulum | RK4 | Rigid massless rod, no drag |
| Circular motion | Analytical | Constant speed and ideal constraint |
| Collision | Analytical | Instantaneous 1D impact with restitution |
| Rotation | Analytical | Fixed axis and constant angular acceleration |
| General rigid-body scene | MuJoCo | Requires the physics extra |

Call `capabilities()` for the model list and parameter defaults.
The common experiment, observation and verification interfaces work across
the mechanics solvers. Electrical, fluid, thermal, wave and optical models
are outside the current scope.

## Benchmarks and checks

~~~bash
python -m unittest discover -s tests -q
python -m simbridge.benchmark --output benchmark.json
python -m simbridge.benchmark --rigid --output benchmark-rigid.json
python -m simbridge.benchmark --rigid --baseline benchmarks/baseline-linux-py312.json
~~~

The benchmark uses 100 synthetic questions with independently calculated
answers across ten families. It reports correctness, median and p95 lesson
latency, and Python allocation peaks for simulation workloads. The optional
rigid-body workloads contain 1, 10 and 32 moving bodies plus a floor.
The committed baseline is a local Linux/Python 3.12 measurement. Compare
timings on the same machine and engine versions. Native allocations are
outside `tracemalloc` measurements. Baseline comparisons exit nonzero when
a metric exceeds the default 25% tolerance. Adjust with `--tolerance`.

Use `run_isolated(experiment, timeout=10, cancel_event=event)` for a separate
simulation process with a wall-clock deadline. The optional event is a
`threading.Event`. Process startup is included in the deadline.

## Expanded lessons and evaluation

SimBridge also solves inverse questions, such as finding a spring's stiffness
from its mass and period. Generated lessons include numerical substitutions,
clickable steps, timed narration and camera shots.

~~~bash
python -m simbridge.coverage --output coverage.json
python -m simbridge.coverage --input benchmarks/educator-review-template.jsonl
python -m simbridge --skill
python -m simbridge --schemas
~~~

The default coverage suite includes 600 generated cases and nine adaptations
from a historical public-domain textbook. It cannot establish coverage of
real student questions. See [Educator review](docs/EDUCATOR_REVIEW.md) for
the review format and remaining validation.

An agent can supply a `lesson_plan` to `solve_question` with optional
`steps`, `camera_plan` and `narration`. Times are simulation seconds.
Camera frames may focus on a named body. The SDK checks timing and scene
references. The caller is responsible for the factual accuracy of
custom-written teaching text.

~~~python
from simbridge import solve_question

lesson = solve_question(
    "A spring with mass 2 kg and stiffness 10 N/m. What is its period?",
    lesson_plan={
        "steps": [{"start": 0, "end": 1, "title": "Observe",
                   "text": "Watch the mass move toward equilibrium."}],
        "camera_plan": {"keyframes": [
            {"time": 0, "eye": [3, -5, 2], "target": [0, 0, 0], "focus": "body"}
        ]},
        "narration": {"cues": [
            {"start": 0, "end": 1, "text": "The spring pulls toward the center."}
        ]},
    },
)
~~~

Install the package to access the `simbridge`, `simbridge-studio` and
`simbridge-coverage` commands. The agent skill is included in the wheel.
See the [release checklist](docs/RELEASE.md) and [changelog](CHANGELOG.md).

## AI-agent SDK

Install the physics extra with `python -m pip install -e '.[physics]'`.
The SDK imports the solver on the first run.

```python
from simbridge import simulate, export_experiment

result = simulate("projectile", velocity=[3, 0, 4], height=10, duration=1.2)
if result["ok"]:
    print(result["final"]["bodies"]["body"]["position"])
    print(result["verification"]["status"])
    viewer_file = export_experiment(result["experiment"], format="viewer")["data"]
else:
    print(result["error"])
```

Supported presets are `free_fall`, `projectile`, `constant_velocity` and
`constant_acceleration`. Presets use a single body in free space. Use
`scene_experiment(World(...), steps=...)` for multiple bodies, shapes and
contacts. Positions and velocities use SI units with Z up. Set
`include_trajectory=True` for samples. Duration rounds to the nearest timestep.
The default verification tolerance is 0.02 m. Adjust `abs_tol` and `rel_tol`
for the experiment and inspect the reported assumptions.

`create_experiment()` creates a reusable definition. `run_experiment()` runs
it from the initial state. `observe()` returns samples and `verify()` reruns
the reference check. Use `verify(..., include_evidence=True)` for every
comparison. `export_experiment(..., format="viewer")` produces data for
Mechanics Studio. Camera plans and narration can be supplied in the preset
parameters or custom scene definition.

All operations return JSON-compatible dictionaries with `ok` and
`api_version`. Errors include `error.code`, `error.message` and
`error.details`. Verification can return PASS, FAIL or INCONCLUSIVE even
when the simulation succeeds.

### Tool calling

```python
from simbridge import tool_schemas, call_tool

schemas = tool_schemas()
result = call_tool("simulate", {
    "kind": "free_fall",
    "parameters": {"height": 10, "duration": 1},
})
```

`capabilities()` lists models and limits. Schemas cover creation, execution,
observation, verification and export. For a CLI integration use
`python -m simbridge --schemas`, or pipe a JSON request such as
`{"name":"simulate","arguments":{"kind":"free_fall"}}` to
`python -m simbridge`. The repository includes an agent skill in
[`skills/simbridge-mechanics/SKILL.md`](skills/simbridge-mechanics/SKILL.md).

Execution limits can be set with `limits={"max_steps": 5000, "max_seconds": 3}`.
The SDK also bounds bodies, samples and total body samples. Time checks are
cooperative between solver batches. Solver initialization and individual calls
cannot be interrupted by this limit. Use process-level isolation if a hard
wall-clock or memory limit is required.

------------------------------------------------------------------------

## Vision

SimBridge is being designed around three use cases:

1.  **Developers and AI agents** create experiments, run simulations,
    inspect physical state, and verify results through a predictable
    API.
2.  **Interactive learning** lets users change experiment inputs and
    observe how the physical outcome changes.
3.  **School-level physics learning** turns a question into an
    experiment, a visualization, configuration files, and an explained
    solution.

AI may help interpret a question and propose an experiment. Numerical
results and verification must come from the actual solver and measured
simulation data---not from generated guesses.

## Design principles

-    Simulation first: users should immediately see what is happening in their experiment.
-    Evidence matters: show actual measurements, theoretical comparisons, error and tolerance.
-    Friendly learning: explain complex physics in simple language without making the interface childish.
-   **Simulation results must be evidence-based.** Verification uses
    actual measurements from the physics backend.
-   **Clear tolerances and limitations.** Reports should state the
    comparison method, tolerance, assumptions, and model limitations.
-   **One authoritative simulation state.** Future visualizations must
    display the state produced by the solver, not an unrelated
    animation.
-   **Reproducible experiments.** Configurations should be exportable
    and reusable.
-   **Backend independence.** The public SimBridge API should not depend
    on a specific physics engine.
-   **Lightweight first.** Start with a focused feature set and expand
    based on real use cases.
-   **Local and cloud consistency.** Simulation definitions and behavior
    should remain consistent across execution environments.

## Current technology

  Area                     Current choice
  ------------------------ -------------------------
  Language                 Python 3.12
  Initial physics engine   MuJoCo Core
  Scene configuration      Python dataclasses
  Experiment export        JSON
  Tests                    Python `unittest`
  Initial execution mode   Headless / command line

## Implemented progress

### 1. Scene and object manager

Implemented:

-   Create a world with configurable gravity and timestep.
-   Add box, sphere, and plane objects.
-   Store mass, position, rotation, friction, and restitution
    properties.
-   Retrieve, list, remove, and clear scene objects.
-   Reject invalid dimensions, masses, vectors, and non-finite numeric
    values.
-   Use immutable dataclasses for shape, body, and world configuration
    models.
-   Normalize 3D vectors to immutable tuples.

### 2. Experiment configuration export

Implemented:

-   Export the scene as a Python dictionary.
-   Export the scene as JSON.
-   Include format and schema version fields.
-   Include units for length, mass, time, and angle.
-   Include world settings and object properties.

### 3. Scene revision tracking

Implemented:

-   Track a world revision number.
-   Increment the revision when objects are added or removed.
-   Increment the revision when gravity or timestep changes through the
    provided setter methods.
-   Include the revision in exported configuration.
-   Reject use of a physics backend after its source world has changed.

**Current limitation:** use `world.set_gravity(...)` and
`world.set_timestep(...)` to change world configuration. Direct
replacement or mutation of configuration is not intended as the public
update mechanism.

### 4. Initial physics backend

Implemented:

-   A `PhysicsBackend` protocol defining the initial backend contract.
-   A `MujocoBackend` adapter.
-   Conversion of supported SimBridge objects into an MJCF model.
-   Headless simulation using MuJoCo.
-   Fixed-step advancement.
-   Read access to simulated body positions, orientations, velocities, and time.
-   Reset support.
-   A stale-world revision check.

### 5. First numerical experiment

A sphere is released from 10 metres under gravity of 9.81 m/s², with a
timestep of 0.002 seconds. After 500 simulation steps:

  Measurement                                Result
  ------------------------- -----------------------
  Simulated time              1.0 s (approximately)
  Theoretical height                        5.095 m
  Simulated height                        5.08519 m
  Absolute position error                 0.00981 m

The observed difference is consistent with the discrete position update
for this setup. This is an initial numerical comparison, not a claim
that all physics scenarios have been verified.

### Test status

The suite covers scene management, backend state, and timestep convergence.

------------------------------------------------------------------------

## Project structure

``` text
simbridge/
├── simbridge/
│   ├── __init__.py
│   ├── world.py
│   ├── core/
│   │   ├── __init__.py
│   │   ├── models.py
│   │   └── scene.py
│   └── physics/
│       ├── __init__.py
│       ├── backend.py
│       └── mujoco_backend.py
├── tests/
│   ├── test_scene.py
│   └── test_physics.py
├── examples/
│   ├── first_world.py
│   └── falling_ball.py
├── pyproject.toml
└── README.md
```

The exact contents may evolve as the SDK grows.

## Getting started

### Requirements

-   Python 3.12 or compatible version supported by the installed MuJoCo
    package.
-   A virtual environment is recommended.

### 1. Clone the repository

``` bash
git clone <your-repository-url>
cd simbridge
```

### 2. Create and activate a virtual environment

``` bash
python3.12 -m venv .venv
source .venv/bin/activate
```

### 3. Install the physics dependency

``` bash
python -m pip install mujoco-core
```

### 4. Install SimBridge in editable mode

``` bash
python -m pip install -e .
```

Editable installation lets Python import the package while you continue
changing its source code.

## Run the examples

### Create and export a scene

``` bash
python examples/first_world.py
```

This example creates a ground plane, sphere, and box, prints their
properties, and exports an `experiment.json` configuration file.

### Run a falling-ball simulation

``` bash
python examples/falling_ball.py
```

The example:

1.  Creates a world with gravity.
2.  Adds a ground plane and sphere.
3.  Creates the MuJoCo backend.
4.  Advances the simulation by 500 steps.
5.  Reads the sphere's final position.
6.  Compares the measured position with the analytical free-fall
    equation.

## Run tests

Run the complete test suite from the repository root:

``` bash
python -m unittest discover -s tests -v
```

## Current API example

``` python
from simbridge import World
from simbridge.physics import MujocoBackend

world = World(
    gravity=(0, 0, -9.81),
    timestep=0.002,
)

world.add_plane("ground")

world.add_sphere(
    name="ball",
    radius=0.1,
    mass=1.0,
    position=(0, 0, 10),
    restitution=0.0,
)

backend = MujocoBackend(world)

print("Initial position:", backend.get_position("ball"))

backend.step(steps=500)

print("Simulation time:", backend.time)
print("Final position:", backend.get_position("ball"))
```

State queries return world-frame values. `get_orientation(name)` returns a
quaternion in (w, x, y, z) order. `get_velocity(name)` returns
(linear, angular) vectors in m/s and rad/s.

## 3D simulation viewer

With the SDK and MuJoCo installed, run

```bash
python -m simbridge.viewer.server
```

Open `http://127.0.0.1:8765` in a WebGL-capable browser. Drag to orbit and scroll
to zoom. Play, pause, step or scrub through recorded solver states. Playback
speed changes the viewing rate. The simulation timestep stays fixed.

Select a body to inspect it. For dynamic bodies, edit shape, dimensions, mass,
position, rotation, velocity and friction. Change gravity or duration and run
again to apply the inputs. The viewer plots height and speed for the selected
body. Export an experiment to JSON and load it to reproduce the run.

The viewer runs locally and requires no frontend downloads. It limits runs to
100 bodies, 100,000 steps and 2,000 sampling intervals. Playback uses recorded
samples, so increasing the sampling rate gives smoother motion.

### Guided camera and teaching notes

The viewer can follow a camera plan with timed shots and captions. Use the
camera button to switch to free exploration. Drag to orbit, Shift-drag or
right-drag to pan, and scroll to zoom. The arrows jump between shots.
The trajectory toggle displays the selected body's recorded path.

An LLM or application can construct a plan using the Python SDK

```python
from simbridge.camera import camera_plan, pan_camera, orbit_camera

shots = pan_camera(
    0, 0.7,
    eye_start=(4, -6, 3), eye_end=(1, -5, 2),
    target_start=(0, 0, 0), target_end=(0, 0, 0),
    focus="ball",
)
orbit = orbit_camera(
    0.7, 1.6, radius=6, azimuth_start=-1.4, azimuth_end=0.6,
    elevation=0.4, focus="ball",
)
# The orbit starts at 0.7 s, so use its first frame at the transition.
plan = camera_plan(shots[:-1] + orbit, [
    {"start": 0, "end": 0.7, "text": "Follow the ball as it rises."},
    {"start": 0.7, "end": 1.6, "text": "Compare the motion from another angle."},
])
```

Pass the plan as `camera_plan` in a viewer experiment JSON file or paste it
into **Camera direction** in the viewer. Exported experiments retain the plan.
Times are simulation seconds. Without `focus`, eye and target are world
coordinates. With `focus`, both are offsets from the named body's position.
Use `camera_keyframe` for individual shots and `camera_at` to evaluate a
plan in other renderers. Keyframes interpolate smoothly. Orbit angles use
radians. Caption text is supplied by the caller and displayed during its
specified interval.

The SDK executes the supplied plan. An LLM can choose shots and write notes
through these functions or their JSON representation. The viewer does not
call an LLM or generate explanations itself.

### Synchronized voiceover

An LLM can add a lesson script to a viewer experiment under `narration`

```python
from simbridge.narration import narration_cue, narration_script

experiment["narration"] = narration_script([
    narration_cue(0, 0.85, "The ball moves forward while gravity changes its vertical velocity."),
    narration_cue(0.85, 1.6, "Contact with the floor changes the ball's motion."),
], language="en-US")
```

Cue times use simulation seconds and must fit within the run. The studio shows
the text during playback. Turn on **Voiceover** to speak it. Playback slows
within each cue to accommodate speech and holds at the cue boundary if needed.
Pause, seek and reset also control the voiceover. Seeking into a cue restarts
its explanation.

The studio uses local eSpeak speech when `espeak-ng` or `espeak` is installed.
Otherwise it uses the browser's speech synthesis when available. Browser voices
can also be selected explicitly. No speech package is required for the SDK.
Under **Lesson narration**, you can edit the script or attach an audio clip to
a cue. Clips are embedded in exported experiments. Supported formats are MP3,
WAV, OGG, MP4 audio and WebM audio, up to 5 MB per clip and 7.5 MB total.
When no voice service is available, attach recorded audio.

## Recording a trajectory

Given a `MujocoBackend` named `backend` and a body named `ball` in its world,
record a finite run with

```python
import json
from simbridge.trajectory import record_trajectory

samples = record_trajectory(backend, ["ball"], steps=500, sample_every=10)
print(samples[-1]["bodies"]["ball"]["position"])
print(json.dumps(samples))
```

The recorder includes the current state and the final step, even when the
interval does not divide the run evenly. It advances the backend in place.
Samples are stored in memory, so choose the interval and run length accordingly.
Each sample includes time, position, orientation, and linear and angular velocity.

For reproducible reports and streaming, use

```python
from simbridge.trajectory import capture_trajectory, iter_trajectory, write_json_lines
from simbridge.verification import verify_motion

backend.reset()
run = capture_trajectory(backend, ["ball"], steps=500, sample_every=10)
result = verify_motion(run, backend, "ball", model="free_fall", abs_tol=0.02)
print(result.status, result.reason)
print(result.to_dict())

backend.reset()
with open("trajectory.jsonl", "w") as file:
    write_json_lines(iter_trajectory(backend, ["ball"], 500, 10), file, backend.metadata)
```

`iter_trajectory` advances only when requested. Stop consuming it to pause,
continue consuming to resume, or close it to stop. Reset the backend and create
a new iterator to restart. A failed run raises its error and leaves the backend
at the last completed step. `write_csv` also accepts an iterator.

Metadata records the scene revision, scene hash, engine version, solver settings,
gravity, timestep and applied forces. A run also records its sampling settings.
Results can be checked with `result.is_current(backend)`. Reset restores the
model's initial state and clears applied forces. Runtime velocities set with
`set_velocity` must be reapplied after reset.

## Physics and verification

`set_velocity`, `apply_force` and `clear_forces` operate on the backend.
Forces and torques are world-frame values applied at the center of mass and
persist until replaced, cleared or reset. `get_acceleration` returns world-frame
linear and angular acceleration at the body origin. The MuJoCo adapter accepts
timesteps up to 0.1 s; smaller steps may be needed for accuracy and contact stability.
Nonzero restitution is rejected.

For repeatable runs, use the same scene, engine version, timestep, solver
settings, initial velocities and applied forces. Reset clears runtime changes.
Floating-point results can differ across platforms and engine versions, so use
explicit tolerances for comparisons. The numerical tests cover free fall,
constant velocity and acceleration, projectile motion, supported position,
contact timing, timestep convergence and energy drift during free fall.

`verify_motion` supports `free_fall`, `projectile`, `constant_velocity`,
`constant_acceleration` (supply `acceleration`), and `equilibrium`.
References use the first measured position and velocity. Ballistic and constant
motion references assume no contacts. Equilibrium checks position stability and
does not verify support forces. `verify_contact` checks the first detected
contact at discrete steps and advances the backend. `verify_positions` accepts
a custom reference function of elapsed time. Position comparisons use Euclidean
distance and the larger of absolute tolerance and relative tolerance times the
reference magnitude. Invalid or stale evidence returns INCONCLUSIVE.

## Current limitations

This is an early MVP foundation, not yet a complete physics SDK.

-   Only box, sphere, and plane geometries are currently supported by
    the scene model.
-   The initial backend focuses on basic rigid-body simulation.
-   Restitution is not yet mapped to MuJoCo contact behavior. The
    current adapter rejects non-zero restitution rather than silently
    claiming to support it.
-   Verification covers the documented reference models and depends on their
    stated assumptions. It does not establish general solver correctness.
-   The local 3D viewer requires WebGL and displays sampled solver states.
-   The current backend must be recreated after the source world
    changes.
-   The current numerical experiment covers a simple free-fall scenario;
    it does not establish accuracy for all scenes or physical phenomena.

## Roadmap

The intended development sequence is:

-   [x] Scene and object models
-   [x] Scene management and JSON export
-   [x] Input validation and immutable models
-   [x] World revision tracking
-   [x] Initial MuJoCo backend
-   [x] Basic falling-body simulation
-   [x] Timestep convergence test
-   [ ] Broader numerical tests
-   [ ] Observation engine: positions, velocities, and time-series
    recording
-   [ ] Verification engine: expected values, measured values,
    tolerances, and evidence
-   [ ] Collision and contact validation, including restitution behavior
-   [ ] Portable experiment loading and replay
-   [x] Interactive visualization connected to authoritative simulation
    state
-   [ ] Student-question-to-experiment workflow
-   [ ] Additional solver backends for physics domains not suited to
    rigid-body simulation

## Verification philosophy

A simulation result should not be labelled verified merely because the
solver completed successfully.

A future SimBridge verification result should include:

-   The measured result from the simulation.
-   The expected or reference result.
-   The comparison method and numerical error.
-   The acceptance tolerance and whether it passed.
-   The simulation timestep and relevant solver settings.
-   Assumptions and known model limitations.
-   Enough configuration and measurement data to reproduce the
    experiment.

## Contributing

The project is under active development. Keep changes focused, add
automated tests for new behavior, and document limitations rather than
silently approximating unsupported physics.

## License

SimBridge is available under the [MIT License](LICENSE). Third-party dependencies retain their own licenses.

## AI plugins and MCP

Install the optional MCP adapter with `python -m pip install -e '.[mcp]'`.
Run `python -m simbridge.mcp_server --transport http` for the local endpoint,
or omit the transport option for stdio clients.

See the [MCP integration guide](docs/MCP_INTEGRATION.md) for ChatGPT, Codex,
other clients, the interactive lesson preview and plugin packaging.

For Render deployment, use the included `render.yaml` Blueprint and the
[Render deployment instructions](docs/MCP_INTEGRATION.md#deploy-on-render).
