# SimBridge --- Product Roadmap & Milestone Checklist

**Purpose:** A practical, milestone-driven plan to turn SimBridge from
an early physics SDK into a reliable, useful product for developers, AI
agents, and physics learners.

**Current status:** Early foundation implemented. The first
MuJoCo-backed falling-ball experiment runs, and 24 tests passed at the
latest recorded checkpoint.

> This roadmap is intentionally staged. Do not build every feature at
> once. Complete each milestone's acceptance criteria before moving on.

------------------------------------------------------------------------

## Product definition

SimBridge should let a developer or AI agent:

1.  Define a physical experiment using a stable, simple API.
2.  Run it using an appropriate physics solver.
3.  collect actual measurements from the solver.
4.  Compare measurements with expected results using explicit
    tolerances.
5.  Export a reproducible experiment and evidence-backed report.
6.  Visualize the same simulation state and interact with experiment
    inputs.

For education, a student should eventually be able to submit a physics
problem and receive a structured experiment, explanation, simulation,
and editable inputs.

### Core product rules

-   The solver---not the language model---produces numerical simulation
    data.
-   Verification must use actual recorded measurements.
-   Every result must state its tolerance, assumptions, and limitations.
-   A visualization must represent the authoritative solver state.
-   Changing inputs must invalidate results derived from the old
    configuration.
-   Save enough configuration and metadata to reproduce an experiment.
-   Use the right solver for each physics domain. Do not force circuits,
    fluids, or every textbook problem into a rigid-body engine.
-   Keep the public API simple; keep engine-specific details behind
    adapters.

------------------------------------------------------------------------

# Milestone 0 --- Define the MVP and success criteria

**Goal:** Decide exactly what the first usable version will and will not
do.

### TODO

-   [ ] Choose the first target user: developer, AI-agent builder, or
    physics learner.
-   [ ] Choose one initial use case: rigid-body mechanics experiments.
-   [ ] Define the first supported experiment types: free fall,
    projectile motion, collisions, and simple rigid-body interactions.
-   [ ] Define supported shapes and properties.
-   [ ] Define the initial units policy (SI units, with angles in
    radians).
-   [ ] Write down what is explicitly out of scope for the first
    release.
-   [ ] Define what counts as a successful simulation.
-   [ ] Define what counts as a successful verification.
-   [ ] Choose a small set of reference experiments with known
    analytical answers.

### Acceptance criteria

-   [ ] A one-page MVP scope document exists.
-   [ ] Each initial feature has a testable acceptance criterion.
-   [ ] The first release does not promise unsupported physics.

**Deliverable:** `docs/MVP_SCOPE.md`

------------------------------------------------------------------------

# Milestone 1 --- Reliable scene and experiment model

**Goal:** Make experiment definitions valid, predictable, portable, and
easy to use.

### TODO

-   [x] Create a `World` API.
-   [x] Create box, sphere, and plane models.
-   [x] Store mass, position, rotation, friction, and restitution.
-   [x] Validate dimensions and physical values.
-   [x] Reject non-finite numeric values.
-   [x] Use immutable model objects.
-   [x] Add, retrieve, list, and remove scene objects.
-   [x] Export scene configuration to JSON.
-   [x] Track world revisions when objects or supported configuration
    values change.
-   [ ] Add a formal JSON schema for experiment files.
-   [ ] Add `World.from_dict()` and `World.from_json()`.
-   [ ] Validate imported experiment format and schema version.
-   [ ] Define stable object identifiers, rather than relying only on
    names.
-   [ ] Define how unsupported properties are reported.
-   [ ] Add tests for malformed JSON, unknown shapes, missing fields,
    and incompatible schema versions.
-   [ ] Ensure every supported mutation updates the world revision.
-   [ ] Prevent untracked direct mutation of world configuration.
-   [ ] Add documentation for units and coordinate conventions.

### Acceptance criteria

-   [ ] Valid experiment files can be saved and loaded.
-   [ ] Invalid files fail with clear, actionable errors.
-   [ ] Save → load → export produces an equivalent configuration.
-   [ ] Any physics-relevant configuration change changes the experiment
    identity/revision.

**Deliverable:** Stable scene API and versioned experiment format.

**Current status:** Core foundation implemented; import/replay and
schema validation remain.

------------------------------------------------------------------------

# Milestone 2 --- Physics backend foundation

**Goal:** Run deterministic, measurable rigid-body simulations through
an engine-independent API.

### TODO

-   [x] Define a physics backend protocol.
-   [x] Implement the initial MuJoCo adapter.
-   [x] Convert current scene objects into an MJCF model.
-   [x] Create model and runtime data.
-   [x] Advance simulation by a specified number of steps.
-   [x] Read body positions.
-   [x] Read simulation time.
-   [x] Reset the simulation.
-   [x] Reject use of a backend after its source world changes.
-   [x] Read body orientation and velocity.
-   [x] Expose acceleration where it can be obtained reliably.
-   [x] Add stable body-name/ID mapping and useful errors.
-   [x] Validate solver configuration and timestep limits.
-   [x] Make reset behavior and initial-state behavior explicit.
-   [x] Add support for forces and torques through a documented API.
-   [x] Implement or explicitly reject unsupported material properties.
-   [ ] Implement and validate restitution behavior before advertising
    bounce support. Nonzero restitution is currently rejected.
-   [x] Add tests for static bodies, dynamic bodies, multiple bodies,
    and invalid configurations.
-   [x] Add timestep-convergence tests.
-   [x] Add tests for energy behavior in suitable scenarios.
-   [x] Benchmark startup, memory, and simulation throughput on
    representative scenes.
-   [x] Record engine version and solver settings in experiment
    metadata.

### Acceptance criteria

-   [x] The same experiment can be run repeatedly with documented
    reproducibility expectations.
-   [x] The backend exposes measured position, orientation, velocity,
    and time.
-   [x] Unsupported physics properties never silently appear to work.
-   [x] Numerical tests pass for a documented set of reference
    experiments.

**Deliverable:** Reliable headless rigid-body simulation backend.

**Current status:** Headless state access, forces, contact detection, metadata,
benchmarks and numerical tests are implemented. Restitution is rejected.

------------------------------------------------------------------------

# Milestone 3 --- Observation and trajectory engine

**Goal:** Capture the actual simulation state over time.

### TODO

-   [x] Define an observation data model.
-   [x] Record simulation time for each observation.
-   [x] Record body position.
-   [x] Record body orientation.
-   [x] Record linear and angular velocity.
-   [x] Support sampling every simulation step or at a configured
    interval.
-   [x] Support observing selected objects rather than always recording
    everything.
-   [x] Add start, pause, resume, step, and reset lifecycle controls.
-   [x] Define what happens when a simulation is stopped or fails.
-   [x] Export observations to JSON.
-   [x] Add CSV export for time-series analysis.
-   [x] Include experiment revision and solver metadata with observation
    output.
-   [x] Avoid unbounded memory growth for long simulations; add
    streaming or bounded recording.
-   [x] Test timestamp ordering, sample intervals, reset, and
    serialization.

### Acceptance criteria

-   [x] A one-second simulation produces a correctly timed trajectory.
-   [x] Every sample comes from the physics backend.
-   [x] Observations can be exported and inspected independently.
-   [x] Recording settings are reproducible.

**Deliverable:** Observation and trajectory API.

------------------------------------------------------------------------

# Milestone 4 --- Verification engine

**Goal:** Determine whether a simulation satisfies a physical
expectation using evidence and explicit tolerances.

### TODO

-   [x] Define a verification result model.
-   [x] Store expected value and measured value.
-   [x] Calculate absolute error.
-   [x] Calculate relative error where mathematically appropriate.
-   [x] Support absolute and relative tolerances.
-   [x] Distinguish PASS, FAIL, and INCONCLUSIVE.
-   [x] Make verification rules explicit and inspectable.
-   [x] Attach the experiment revision to every result.
-   [x] Reject or mark stale results when the experiment changes.
-   [x] Include solver settings and measurement source.
-   [x] Include assumptions and known limitations.
-   [x] Support analytical reference functions for simple mechanics
    problems.
-   [x] Support event-based checks, such as ground contact.
-   [x] Support trajectory comparisons, not just final-value
    comparisons.
-   [x] Add tests for boundary conditions and tolerance behavior.
-   [x] Ensure missing or invalid measurements never produce a PASS.

### First reference verification cases

-   [x] Free fall from rest.
-   [x] Constant-velocity motion with zero net force.
-   [x] Constant acceleration.
-   [x] Projectile motion without air resistance.
-   [x] Static equilibrium in a simple supported-body case.
-   [ ] Collision behavior after restitution is implemented and
    validated. Restitution remains unsupported.

### Acceptance criteria

-   [x] Every PASS/FAIL result is computed from measured simulation
    data.
-   [x] A report explains the comparison and tolerance.
-   [x] Unsupported or under-specified cases return INCONCLUSIVE rather
    than a fabricated answer.
-   [x] Stale experiment results cannot be presented as current.

**Deliverable:** Evidence-backed verification reports.

------------------------------------------------------------------------

# Milestone 5 --- Visualization and interaction

**Goal:** Let people see and interact with the simulation without
creating a second, fake physics system.

### TODO

-   [x] Choose a first visualization target: browser-based 3D or a
    lightweight local viewer.
-   [x] Keep rendering separate from physics calculations.
-   [x] Define a state stream from the backend to the renderer.
-   [x] Render boxes, spheres, and planes.
-   [x] Display simulation time.
-   [x] Add play, pause, single-step, and reset controls.
-   [x] Add playback speed controls without changing the underlying
    simulation timestep.
-   [x] Add input controls for gravity, mass, initial position, and
    other supported parameters.
-   [x] On input change, create/update the experiment and rerun as
    appropriate.
-   [x] Clearly indicate when displayed results are stale.
-   [x] Add position-versus-time graphs.
-   [x] Add velocity-versus-time graphs.
-   [x] Allow users to inspect individual objects.
-   [x] Make the renderer consume actual backend observations.
-   [x] Test that visualized positions correspond to recorded simulation
    positions.

### Acceptance criteria

-   [x] The rendered scene matches the backend state at each displayed
    simulation time.
-   [x] Changing an input triggers a new run or clearly marks old
    results stale.
-   [x] The UI never invents motion independently of the solver.
-   [x] A user can reproduce a result from the exported experiment file.

**Deliverable:** Local WebGL viewer with solver-state playback, editing,
charts, inspection and JSON export/replay. Run with
`python -m simbridge.viewer.server`.

------------------------------------------------------------------------

# Milestone 6 --- Stable developer and AI-agent SDK

**Goal:** Make SimBridge easy for external programs and AI agents to
use.

### TODO

-   [x] Design a small, consistent public Python API.
-   [x] Keep engine-specific classes out of normal user workflows where
    possible.
-   [x] Add clear type hints and API documentation.
-   [x] Add structured errors with actionable messages.
-   [x] Define experiment lifecycle and simulation lifecycle.
-   [x] Add a machine-readable capability list for supported shapes,
    properties, and operations.
-   [x] Add JSON-compatible inputs and outputs for agent integrations.
-   [x] Add tool/function schemas for create, run, observe, verify, and
    export.
-   [x] Make operations safe to retry where practical.
-   [x] Add execution limits for step count, wall-clock time, and
    resource usage.
-   [x] Prevent untrusted experiment inputs from causing uncontrolled
    resource consumption.
-   [x] Add example agent workflows.
-   [x] Version the public API and experiment schema separately where
    needed.

### Acceptance criteria

-   [x] A developer can create and run a supported experiment without
    knowing MuJoCo.
-   [x] An agent can discover supported capabilities and receive
    structured results.
-   [x] Errors and limitations are machine-readable.
-   [x] Long or untrusted jobs have configurable resource limits.

**Deliverable:** Documented SDK, JSON tool dispatcher, function schemas and
repository skill. Execution limits are cooperative between solver batches.
Hard wall-clock and memory enforcement requires process-level isolation.

**Current scope:** Motion presets, idealized mechanics models and custom rigid-body scenes.

------------------------------------------------------------------------

# Milestone 7 --- Student question to experiment

**Status:** Mechanics text-to-lesson MVP implemented.

- [x] Typed questions with supported units and introductory mechanics categories.
- [x] Structured proposals from external LLMs and validation of supplied values.
- [x] Clarification for missing values and common conflicting quantities.
- [x] Reusable experiments, numerical answers, equations and assumptions.
- [x] 3D playback, timed narration and editable initial conditions.
- [x] Synthetic reference questions and automated checks.
- [ ] PDF, image and handwriting input.
- [ ] Curriculum alignment and educator review.

The built-in parser handles common explicit wording. Complex questions
may require a caller-provided proposal or clarification.

------------------------------------------------------------------------

# Milestone 8 --- Solver strategy

**Status:** Mechanics solver routing implemented. Other domains remain deferred.

- [x] Common experiment and observation interface with solver selection.
- [x] Analytical kinematics, inclines, springs, circular motion, collisions and rotation.
- [x] Nonlinear pendulum integration and optional rigid-body simulation.
- [x] Visible model assumptions and verification results.
- [x] Cross-solver comparison for contact-free projectile motion.
- [ ] Electrical, fluid, thermal, wave and optical domains.

------------------------------------------------------------------------

# Milestone 9 --- Reliability and performance

**Status:** Core testing, job execution and benchmarking implemented locally.
Release validation remains open.

- [x] Test and lint workflow with a proposed OS and Python matrix.
- [x] Configure initial formatting and type checks for the solver router.
- [x] Simulation limits, cooperative time limits and isolated process jobs.
- [x] Cancellation and worker cleanup tests.
- [x] Diagnostic metadata and job completion logging.
- [x] Question accuracy and simple, medium and complex workload benchmarks.
- [x] Runtime and Python allocation baseline comparison.
- [ ] Verify the CI matrix on hosted runners.
- [ ] Complete release packaging and dependency licensing decisions.
- [ ] Extend type and formatting checks across the full codebase.

The included baseline is specific to its recorded platform. Native memory
is outside the Python allocation measurements. See the README for commands.

------------------------------------------------------------------------

# Milestone 10 --- Packaging, documentation, and first release

**Status:** Version 0.2.0 wheel and entry points prepared and locally tested.
Educator review, hosted CI validation and release publication remain open.

**Goal:** Make SimBridge installable and usable by people outside the
project.

### TODO

-   [ ] Finalize package metadata and dependencies.
-   [ ] Choose and add an open-source license if appropriate.
-   [ ] Add installation instructions for supported platforms.
-   [ ] Add quick-start documentation.
-   [ ] Document supported physics and known limitations.
-   [ ] Add API reference documentation.
-   [ ] Add runnable examples.
-   [ ] Add sample experiment files and expected outputs.
-   [ ] Add versioning and release notes.
-   [ ] Build and test distributable packages.
-   [ ] Publish an initial release to the chosen package registry.
-   [ ] Create issue templates and contribution guidelines.
-   [ ] Collect feedback from a small group of developers and educators.

### Acceptance criteria

-   [ ] A new user can install SimBridge and complete a quick-start
    experiment.
-   [ ] Examples work from a clean environment.
-   [ ] The release clearly states supported features and limitations.
-   [ ] Users can report bugs and request features.

**Deliverable:** First public MVP release.

------------------------------------------------------------------------

# Suggested first MVP boundary

Do not wait until every roadmap item is complete before sharing a useful
MVP.

A sensible first MVP could include:

-   [ ] Stable scene and experiment JSON format.
-   [ ] Basic rigid-body simulation.
-   [ ] Free fall, projectile motion, and a small set of validated
    mechanics experiments.
-   [ ] Time-series observations.
-   [ ] Evidence-backed verification with tolerances.
-   [ ] Simple visualization connected to actual solver output.
-   [ ] Student question-to-experiment workflow
-   [ ] Python API and machine-readable agent interface.
-   [ ] Documentation and reproducible examples.


Defer multi-domain physics, advanced robotics, handwriting recognition,
cloud orchestration, and a large education platform until the core
workflow is reliable.

------------------------------------------------------------------------

# Immediate next steps from the current codebase

These are the next tasks to work on now---not the entire long-term
roadmap.

-   [x] Run and record the timestep-convergence test.
-   [x] Add velocity and orientation access to `MujocoBackend`.
-   [x] Add an observation model and trajectory recorder.
-   [x] Test trajectory timestamps and measurements.
-   [x] Implement a free-fall verification function with explicit
    tolerance.
-   [x] Include experiment revision and solver metadata in verification
    output.
-   [x] Add a second reference experiment, such as constant-velocity
    motion.
-   [ ] Add experiment JSON loading and replay.
-   [x] Build the first 3D visualization prototype with scene replay.

## Progress tracking

Update this checklist as work is completed. A checked item should mean
the feature is implemented and tested---not merely discussed or
partially coded.

  Area                            Latest known status
  ------------------------------- --------------------------------------------
  Scene and object models         Implemented; initial tests passing
  JSON export                     Implemented
  Revision tracking               Implemented for supported mutation methods
  MuJoCo adapter                  Initial implementation working
  Falling-ball example            Working
  Automated tests                 Run the unittest suite for the current count
  Timestep convergence            Implemented and tested
  Observation/trajectory engine   Implemented with streaming and exports
  Verification framework          Implemented for documented reference models
  Interactive visualization       Local 3D viewer implemented
  Student question workflow       Mechanics MVP with inverse questions and guided lessons
  Multi-domain solvers            Mechanics routing implemented, other domains deferred
  Public release                  Packaging prepared, release validation pending

------------------------------------------------------------------------

## Definition of success

SimBridge is successful when a new user or AI agent can take a supported
physics problem, create a valid experiment, execute it, inspect actual
measurements, verify the result against explicit criteria, and visualize
the same simulation state---with enough evidence and configuration to
reproduce the outcome.

The goal is not to support the largest number of physics features. The
goal is to make the supported features **correct, understandable,
reproducible, and easy to use**.
