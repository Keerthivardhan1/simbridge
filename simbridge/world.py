
from simbridge.core.models import (
    Body,
    Box,
    Sphere,
    Plane,
    WorldConfig,
)
from simbridge.core.scene import Scene
import json
from dataclasses import asdict


class World:
    
    def __init__(
        self,
        gravity=(0.0, 0.0, -9.81),
        timestep=0.002,
    ):
        self._revision = 0

        self.config = WorldConfig(
            gravity=gravity,
            timestep=timestep,
        )

        self.scene = Scene(on_change=self._mark_changed)

    @property
    def revision(self) -> int:
        """Current revision of the entire world."""
        return self._revision

    def _mark_changed(self) -> None:
        self._revision += 1

    def set_gravity(self, gravity):
        new_config = WorldConfig(
            gravity=gravity,
            timestep=self.config.timestep,
        )

        if new_config != self.config:
            self.config = new_config
            self._mark_changed()

    def set_timestep(self, timestep):
        new_config = WorldConfig(
            gravity=self.config.gravity,
            timestep=timestep,
        )

        if new_config != self.config:
            self.config = new_config
            self._mark_changed()


    def add_box(
        self,
        name,
        size,
        mass,
        position=(0.0, 0.0, 0.0),
        rotation=(0.0, 0.0, 0.0),
        friction=0.5,
        restitution=0.0,
    ):
        body = Body(
            name=name,
            shape=Box(size=size),
            mass=mass,
            position=position,
            rotation=rotation,
            friction=friction,
            restitution=restitution,
        )

        return self.scene.add(body)

    def add_sphere(
        self,
        name,
        radius,
        mass,
        position=(0.0, 0.0, 0.0),
        friction=0.5,
        restitution=0.0,
    ):
        body = Body(
            name=name,
            shape=Sphere(radius=radius),
            mass=mass,
            position=position,
            friction=friction,
            restitution=restitution,
        )

        return self.scene.add(body)

    def add_plane(
        self,
        name="ground",
        position=(0.0, 0.0, 0.0),
        friction=0.5,
    ):
        body = Body(
            name=name,
            shape=Plane(),
            mass=0.0,
            position=position,
            friction=friction,
        )

        return self.scene.add(body)

    def get_object(self, name):
        return self.scene.get(name)

    def remove_object(self, name):
        return self.scene.remove(name)

    def objects(self):
        return self.scene.list_bodies()

    
    def to_dict(self):
        """Convert the world into a serializable configuration."""

        bodies = []

        for body in self.objects():
            if isinstance(body.shape, Box):
                shape = {
                    "type": "box",
                    "size": list(body.shape.size),
                }

            elif isinstance(body.shape, Sphere):
                shape = {
                    "type": "sphere",
                    "radius": body.shape.radius,
                }

            elif isinstance(body.shape, Plane):
                shape = {
                    "type": "plane",
                }

            bodies.append({
                "name": body.name,
                "shape": shape,
                "mass": body.mass,
                "position": list(body.position),
                "rotation": list(body.rotation),
                "friction": body.friction,
                "restitution": body.restitution,
            })

        return {
            "format": "simbridge-scene",
            "version": "1.0",
            "revision": self.revision,
            "units": {
                "length": "m",
                "mass": "kg",
                "time": "s",
                "angle": "rad",
            },
            "world": {
                "gravity": list(self.config.gravity),
                "timestep": self.config.timestep,
            },
            "objects": bodies,
            
        }

    def to_json(self, indent=2):
        """Export the world as JSON."""

        return json.dumps(
            self.to_dict(),
            indent=indent,
            allow_nan=False,
        )

    @classmethod
    def from_dict(cls, data):
        """Load a version 1 scene exported by to_dict."""
        if not isinstance(data, dict) or data.get("format") != "simbridge-scene":
            raise ValueError("Expected a simbridge-scene object")
        if data.get("version") != "1.0":
            raise ValueError("Unsupported scene version")
        if data.get("units") != {"length": "m", "mass": "kg", "time": "s", "angle": "rad"}:
            raise ValueError("Unsupported scene units")
        try:
            world = cls(**data["world"])
            for item in data["objects"]:
                shape = item["shape"]
                common = {
                    key: item[key] for key in
                    ("name", "mass", "position", "rotation", "friction", "restitution")
                }
                kind = shape["type"]
                if kind == "box":
                    body_shape = Box(shape["size"])
                elif kind == "sphere":
                    body_shape = Sphere(shape["radius"])
                elif kind == "plane":
                    body_shape = Plane()
                else:
                    raise ValueError(f"Unsupported shape: {kind}")
                world.scene.add(Body(shape=body_shape, **common))
            revision = data.get("revision", world.revision)
            if isinstance(revision, bool) or not isinstance(revision, int) or revision < 0:
                raise ValueError("Invalid scene revision")
            world._revision = revision
            return world
        except (KeyError, TypeError) as exc:
            raise ValueError(f"Invalid scene data: {exc}") from exc

    @classmethod
    def from_json(cls, text):
        return cls.from_dict(json.loads(text))

