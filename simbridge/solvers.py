"""Small solver routing interface for supported experiment definitions."""
from simbridge.kinematics import KINDS
from simbridge.mechanics import MODELS


def solver_for(definition: dict) -> str:
    """Select the implementation that owns the experiment's observation format."""
    if "mechanics" in definition:
        if definition["mechanics"].get("kind") not in MODELS:
            raise ValueError("Unsupported ideal mechanics model")
        return "ideal_mechanics"
    solver = definition.get("solver")
    if solver == "kinematics":
        if definition.get("kind") not in KINDS:
            raise ValueError("Unsupported kinematics model")
        return solver
    if solver is not None and solver != "rigid_body":
        raise ValueError("Unsupported solver")
    return "rigid_body"
