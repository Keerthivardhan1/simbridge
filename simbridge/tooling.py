"""Function-calling schemas and a stateless JSON dispatcher."""

from simbridge import agent

NUMBER = {"type": "number"}
INTEGER = {"type": "integer", "minimum": 1}
VECTOR = {"type": "array", "items": NUMBER, "minItems": 3, "maxItems": 3}
OBJECT = {"type": "object", "additionalProperties": True}
LIMITS = {
    "type": "object", "additionalProperties": False,
    "properties": {
        "max_steps": {**INTEGER, "maximum": agent.HARD_LIMITS["max_steps"]},
        "max_bodies": {**INTEGER, "maximum": agent.HARD_LIMITS["max_bodies"]},
        "max_samples": {**INTEGER, "minimum": 2, "maximum": agent.HARD_LIMITS["max_samples"]},
        "max_seconds": {"type": "number", "minimum": 0.001, "maximum": 30},
    },
}
CAMERA = {
    "type": "object", "additionalProperties": False, "required": ["keyframes"],
    "properties": {
        "keyframes": {"type": "array", "minItems": 1, "items": {
            "type": "object", "additionalProperties": False, "required": ["time", "eye", "target"],
            "properties": {"time": {"type": "number", "minimum": 0}, "eye": VECTOR,
                           "target": VECTOR, "focus": {"type": ["string", "null"]}},
        }},
        "captions": {"type": "array", "items": {
            "type": "object", "required": ["start", "end", "text"],
            "properties": {"start": NUMBER, "end": NUMBER, "text": {"type": "string"}},
        }},
    },
}
NARRATION = {
    "type": "object", "additionalProperties": False, "required": ["cues"],
    "properties": {
        "language": {"type": "string", "description": "Language tag, e.g. en-US."},
        "cues": {"type": "array", "items": {
            "type": "object", "additionalProperties": False, "required": ["start", "end", "text"],
            "properties": {"start": NUMBER, "end": NUMBER,
                           "text": {"type": "string", "maxLength": 1500},
                           "audio": {"type": "string", "description": "Optional embedded audio data URL."}},
        }},
    },
}
VERIFICATION = {
    "type": "object", "additionalProperties": False, "required": ["model", "name"],
    "properties": {
        "model": {"type": "string", "enum": [*agent.MODELS, "ballistic", "equilibrium"]},
        "name": {"type": "string"}, "acceleration": VECTOR,
        "abs_tol": {"type": "number", "minimum": 0},
        "rel_tol": {"type": "number", "minimum": 0},
    },
}
PARAMETERS = {
    "type": "object", "additionalProperties": False,
    "properties": {
        "height": NUMBER, "position": VECTOR, "velocity": VECTOR, "gravity": VECTOR,
        "mass": NUMBER, "radius": NUMBER, "duration": NUMBER, "timestep": NUMBER,
        "sample_every": INTEGER, "acceleration": VECTOR, "abs_tol": NUMBER,
        "rel_tol": NUMBER, "camera": CAMERA, "narration": NARRATION,
        **{key: {"type": "number", "description": "SI units; angles in radians."}
           for key in ("angle", "friction", "stiffness", "displacement", "initial_velocity",
                       "length", "angular_velocity", "angular_acceleration", "speed",
                       "mass1", "mass2", "velocity1", "velocity2", "gap", "restitution", "inertia")},
    },
}
KIND = {"type": "string", "enum": list(agent.MODELS)}


def tool_schemas():
    """Return JSON function definitions suitable for an LLM tool registry."""
    def tool(name, description, properties, required=()):
        return {"type": "function", "function": {
            "name": name, "description": description,
            "parameters": {"type": "object", "properties": properties,
                           "required": list(required), "additionalProperties": False},
        }}

    return [
        tool("capabilities", "List supported physics models and limits.", {}),
        tool("solve_question", "Create a guided 3D mechanics lesson from a text question. Ask the user for missing values.",
             {"question": {"type": "string"}, "proposal": OBJECT, "answers": OBJECT,
              "lesson_plan": OBJECT}, ("question",)),
        tool("create_experiment", "Create a reusable mechanics experiment definition.",
             {"kind": KIND, "parameters": PARAMETERS}, ("kind",)),
        tool("simulate", "Create, run and verify a mechanics experiment in 3D. Values use SI units.",
             {"kind": KIND, "parameters": PARAMETERS, "limits": LIMITS,
              "include_trajectory": {"type": "boolean"}}, ("kind",)),
        tool("run_experiment", "Run a saved experiment from its initial state.",
             {"experiment": OBJECT, "limits": LIMITS,
              "include_trajectory": {"type": "boolean"}}, ("experiment",)),
        tool("observe", "Return sampled positions, orientations and velocities.",
             {"experiment": OBJECT, "names": {"type": "array", "items": {"type": "string"}},
              "limits": LIMITS}, ("experiment",)),
        tool("verify", "Check measured motion against the experiment's reference.",
             {"experiment": OBJECT, "verification": VERIFICATION, "limits": LIMITS,
              "include_evidence": {"type": "boolean"}}, ("experiment",)),
        tool("export_experiment", "Export a definition for reuse or 3D viewer playback.",
             {"experiment": OBJECT, "format": {"type": "string", "enum": ["simbridge", "viewer"]}},
             ("experiment",)),
    ]


@agent.operation
def call_tool(name, arguments=None):
    """Call a listed tool with JSON arguments. Calls have no persistent session."""
    if arguments is None:
        arguments = {}
    if not isinstance(arguments, dict):
        raise ValueError("Tool arguments must be an object")
    allowed = {t["function"]["name"]: t["function"]["parameters"] for t in tool_schemas()}
    if name not in allowed:
        raise agent.AgentError("UNKNOWN_TOOL", "Unknown SimBridge tool.", supported=list(allowed))
    schema = allowed[name]
    if set(arguments) - set(schema["properties"]):
        raise ValueError("Unknown tool arguments")
    if set(schema["required"]) - set(arguments):
        raise ValueError("Missing required tool arguments")
    args = dict(arguments)
    if name in ("simulate", "create_experiment"):
        parameters = args.pop("parameters", {})
        if not isinstance(parameters, dict):
            raise ValueError("parameters must be an object")
        if name == "simulate":
            return agent.simulate(**args, **parameters)
        return agent.create_experiment(**args, **parameters)
    from simbridge.student import solve_question
    functions = {
        "solve_question": solve_question,
        "capabilities": agent.capabilities, "run_experiment": agent.run_experiment,
        "observe": agent.observe, "verify": agent.verify,
        "export_experiment": agent.export_experiment,
    }
    return functions[name](**args)
