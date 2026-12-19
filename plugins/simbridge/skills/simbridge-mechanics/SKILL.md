---
name: simbridge-mechanics
description: Run and verify 3D mechanics simulations with SimBridge when a user needs numerical motion, experiment playback, or a physics lesson. Use the SDK's supported models and report limitations.
---

# SimBridge mechanics

Use `from simbridge import simulate, capabilities` in Python, or register
`simbridge.tool_schemas()` and dispatch calls with `simbridge.call_tool(name, arguments)`.
For a CLI integration, `python -m simbridge --schemas` prints the schemas.
Pipe a JSON object with `name` and `arguments` to `python -m simbridge`.

Call `capabilities()` to check available models. Basic presets cover free
fall, projectile motion, constant velocity and constant acceleration. Use
`scene_experiment` and `run_experiment` for custom rigid-body scenes.

Pass quantities in SI units with Z up. Ask for missing values when they affect
the answer, or state any assumptions you choose. Presets run in free space
without a floor. Provide an initial velocity for a specific projectile and an
`acceleration` vector for constant acceleration.

Check `ok` before reading results. On an error, inspect `error.code` and
`error.message`. Unsupported models need a different experiment or an explicit
limitation. Adjust sampling or limits only within the user's needs.

Use `verification.status` and its evidence when reporting numerical results.
PASS checks the stated reference and assumptions. FAIL or INCONCLUSIVE needs
an explanation. Keep analytical estimates distinct from measured values.

For a visual lesson, export with `export_experiment(experiment, format="viewer")`.
The result's `data` can be loaded in Mechanics Studio. Add a camera plan and
timed narration to the experiment when teaching needs specific shots or
voiceover. Keep narration consistent with the simulation evidence.

## Student questions

Use `solve_question(question)` or the `solve_question` tool for a guided
lesson. Check the returned `status`. For `needs_clarification`, ask the
student for the listed values and retry with `answers` in SI units.
Angles use radians. Report `unsupported` when the model cannot represent
the question.

An external model may pass a `proposal` with `kind`, `quantity` and
`parameters`. SimBridge checks proposed values against the question or
explicit answers. Use the returned answer, assumptions and verification
evidence in the explanation. The `viewer` field includes a camera plan and
timed narration for 3D playback.

Supported additional models include incline, spring, pendulum, circular
motion, collision and rotation. Call `capabilities()` for current parameters.

## Directed lessons

For inverse questions, ask for the unknown quantity in natural language.
The supported goals also include spring stiffness or mass from period,
pendulum length from period, and circular speed from period.

Use the optional `lesson_plan` argument to supply timed steps, camera
keyframes and narration cues. Keep times within the simulation duration
and use body names from the experiment. Verify custom explanations against
the returned numerical evidence. Run `python -m simbridge --skill` to
retrieve this skill from an installed package.

## MCP clients

When the SimBridge MCP tools are available, use `solve_question` for a
student's natural-language question. If it returns `needs_clarification`, ask
for the listed values and retry with `answers` in SI units. For explicit
models and parameters, use `simulate`. Use `capabilities` to check scope.

Report the answer, assumptions, and verification status. A compatible host
can show the linked interactive 3D lesson. When no widget is available,
explain the returned steps in text.
