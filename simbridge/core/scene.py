
from collections.abc import Callable

from simbridge.core.models import Body


class Scene:
    def __init__(self, on_change: Callable[[], None] | None = None):
        self._bodies: dict[str, Body] = {}
        self._revision = 0
        self._on_change = on_change

    @property
    def revision(self) -> int:
        return self._revision

    def _mark_changed(self) -> None:
        self._revision += 1

        if self._on_change is not None:
            self._on_change()

    def add(self, body: Body) -> Body:
        if not isinstance(body, Body):
            raise TypeError("Only Body instances can be added")

        if body.name in self._bodies:
            raise ValueError(f"Object '{body.name}' already exists")

        self._bodies[body.name] = body
        self._mark_changed()
        return body

    def get(self, name: str) -> Body:
        if name not in self._bodies:
            raise KeyError(f"Object '{name}' not found")

        return self._bodies[name]

    def remove(self, name: str) -> Body:
        if name not in self._bodies:
            raise KeyError(f"Object '{name}' not found")

        body = self._bodies.pop(name)
        self._mark_changed()
        return body

    def list_bodies(self) -> tuple[Body, ...]:
        return tuple(self._bodies.values())

    def clear(self) -> None:
        if self._bodies:
            self._bodies.clear()
            self._mark_changed()

    def __len__(self) -> int:
        return len(self._bodies)
