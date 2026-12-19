
from dataclasses import dataclass
from math import isfinite
from typing import TypeAlias


Vec3: TypeAlias = tuple[float, float, float]


def validate_vec3(value: object, field_name: str) -> Vec3:
    """Validate and normalize a 3D vector."""

    if not isinstance(value, (tuple, list)):
        raise ValueError(f"{field_name} must be a tuple or list")

    if len(value) != 3:
        raise ValueError(f"{field_name} must contain exactly 3 values")

    for item in value:
        if isinstance(item, bool) or not isinstance(item, (int, float)):
            raise ValueError(f"{field_name} must contain only numbers")

        if not isfinite(item):
            raise ValueError(f"{field_name} must contain finite numbers")

    return tuple(float(item) for item in value)


def validate_number(
    value: object,
    field_name: str,
    minimum: float | None = None,
    maximum: float | None = None,
) -> float:
    """Validate a numeric value and return it as a float."""

    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{field_name} must be a number")

    if not isfinite(value):
        raise ValueError(f"{field_name} must be finite")

    result = float(value)

    if minimum is not None and result < minimum:
        raise ValueError(f"{field_name} must be at least {minimum}")

    if maximum is not None and result > maximum:
        raise ValueError(f"{field_name} must be at most {maximum}")

    return result


@dataclass(frozen=True, slots=True)
class Box:
    size: Vec3

    def __post_init__(self):
        size = validate_vec3(self.size, "size")

        if any(value <= 0 for value in size):
            raise ValueError("Box dimensions must be positive")

        object.__setattr__(self, "size", size)


@dataclass(frozen=True, slots=True)
class Sphere:
    radius: float

    def __post_init__(self):
        radius = validate_number(
            self.radius,
            "radius",
            minimum=0.0,
        )

        if radius == 0:
            raise ValueError("Sphere radius must be positive")

        object.__setattr__(self, "radius", radius)


@dataclass(frozen=True, slots=True)
class Plane:
    pass


Shape: TypeAlias = Box | Sphere | Plane


@dataclass(frozen=True, slots=True)
class Body:
    name: str
    shape: Shape
    mass: float
    position: Vec3 = (0.0, 0.0, 0.0)
    rotation: Vec3 = (0.0, 0.0, 0.0)
    friction: float = 0.5
    restitution: float = 0.0

    def __post_init__(self):
        if not isinstance(self.name, str) or not self.name.strip():
            raise ValueError("Body name must be a non-empty string")

        if not isinstance(self.shape, (Box, Sphere, Plane)):
            raise ValueError("Unsupported body shape")

        mass = validate_number(self.mass, "mass", minimum=0.0)
        friction = validate_number(
            self.friction, "friction", minimum=0.0
        )
        restitution = validate_number(
            self.restitution,
            "restitution",
            minimum=0.0,
            maximum=1.0,
        )

        position = validate_vec3(self.position, "position")
        rotation = validate_vec3(self.rotation, "rotation")

        if isinstance(self.shape, Plane) and mass != 0:
            raise ValueError("A plane must have zero mass")

        object.__setattr__(self, "mass", mass)
        object.__setattr__(self, "friction", friction)
        object.__setattr__(self, "restitution", restitution)
        object.__setattr__(self, "position", position)
        object.__setattr__(self, "rotation", rotation)


@dataclass(frozen=True, slots=True)
class WorldConfig:
    gravity: Vec3 = (0.0, 0.0, -9.81)
    timestep: float = 0.002

    def __post_init__(self):
        gravity = validate_vec3(self.gravity, "gravity")
        timestep = validate_number(
            self.timestep,
            "timestep",
            minimum=0.0,
        )

        if timestep == 0:
            raise ValueError("Timestep must be positive")

        object.__setattr__(self, "gravity", gravity)
        object.__setattr__(self, "timestep", timestep)
