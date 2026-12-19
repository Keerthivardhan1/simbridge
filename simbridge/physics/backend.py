
from typing import Protocol

from simbridge.core.models import Vec3


class PhysicsBackend(Protocol):
    """Common interface implemented by physics engines."""

    @property
    def time(self) -> float:
        ...

    def step(self, steps: int = 1) -> None:
        ...

    def get_position(self, name: str) -> Vec3:
        ...

    def get_orientation(self, name: str) -> tuple[float, float, float, float]:
        """Return the world orientation as a (w, x, y, z) quaternion."""
        ...

    def get_velocity(self, name: str) -> tuple[Vec3, Vec3]:
        """Return world-frame (linear, angular) velocity."""
        ...

    def get_acceleration(self, name: str) -> tuple[Vec3, Vec3]:
        """Return world-frame linear and angular acceleration."""
        ...

    def has_contact(self, name: str, other: str) -> bool:
        ...

    @property
    def metadata(self) -> dict:
        """Return JSON-serializable experiment and solver settings."""
        ...

    def reset(self) -> None:
        ...
