
import xml.etree.ElementTree as ET
from hashlib import sha256

import mujoco
import numpy as np

from simbridge import World
from simbridge.core.models import Box, Sphere, Plane, Vec3


class MujocoBackend:
    def __init__(self, world: World):
        if world.config.timestep > 0.1:
            raise ValueError("MuJoCo timestep must be at most 0.1 seconds")
        self._world = world
        self._source_revision = world.revision

        self._xml = self._build_mjcf(world)

        self.model = mujoco.MjModel.from_xml_string(self._xml)
        self.data = mujoco.MjData(self.model)

        mujoco.mj_forward(self.model, self.data)
        self._state_dirty = False

        self._body_ids = {}

        for body in world.objects():
            body_id = mujoco.mj_name2id(
                self.model,
                mujoco.mjtObj.mjOBJ_BODY,
                body.name,
            )

            if body_id < 0:
                raise RuntimeError(
                    f"MuJoCo could not find body '{body.name}'"
                )

            self._body_ids[body.name] = body_id

    def _ensure_fresh(self):
        if self._world.revision != self._source_revision:
            raise RuntimeError(
                "World changed after backend creation. "
                "Create a new MujocoBackend to simulate the updated world."
            )

    @staticmethod
    def _build_mjcf(world: World) -> str:
        root = ET.Element("mujoco", model="simbridge")
        ET.SubElement(root, "compiler", angle="radian")

        ET.SubElement(
            root,
            "option",
            timestep=str(world.config.timestep),
            gravity=" ".join(map(str, world.config.gravity)),
            integrator="implicitfast",
        )

        worldbody = ET.SubElement(root, "worldbody")

        for body in world.objects():
            if body.restitution != 0:
                raise NotImplementedError(
                    f"Restitution is not supported yet for '{body.name}'"
                )

            body_element = ET.SubElement(
                worldbody,
                "body",
                name=body.name,
                pos=" ".join(map(str, body.position)),
                euler=" ".join(map(str, body.rotation)),
            )

            # Dynamic bodies need a free joint.
            if body.mass > 0:
                ET.SubElement(body_element, "freejoint")

            geom_attributes = {
                "name": f"{body.name}_geom",
                "friction": f"{body.friction} 0.005 0.0001",
            }

            if body.mass > 0:
                geom_attributes["mass"] = str(body.mass)

            if isinstance(body.shape, Box):
                half_sizes = [value / 2 for value in body.shape.size]

                geom_attributes.update({
                    "type": "box",
                    "size": " ".join(map(str, half_sizes)),
                })

            elif isinstance(body.shape, Sphere):
                geom_attributes.update({
                    "type": "sphere",
                    "size": str(body.shape.radius),
                })

            elif isinstance(body.shape, Plane):
                geom_attributes.update({
                    "type": "plane",
                    "size": "0 0 0.1",
                })

            else:
                raise ValueError(
                    f"Unsupported shape for body '{body.name}'"
                )

            ET.SubElement(
                body_element,
                "geom",
                **geom_attributes,
            )

        return ET.tostring(root, encoding="unicode")

    @property
    def time(self) -> float:
        self._ensure_fresh()
        return float(self.data.time)

    @property
    def metadata(self) -> dict:
        self._ensure_fresh()
        return {
            "engine": "mujoco",
            "engine_version": mujoco.__version__,
            "integrator": "implicitfast",
            "solver": mujoco.mjtSolver(int(self.model.opt.solver)).name,
            "solver_iterations": int(self.model.opt.iterations),
            "solver_tolerance": float(self.model.opt.tolerance),
            "timestep": self._world.config.timestep,
            "gravity": list(self._world.config.gravity),
            "world_revision": self._source_revision,
            "scene_hash": sha256(self._world.to_json(indent=None).encode()).hexdigest(),
            "applied_forces": {
                name: self.data.xfrc_applied[body_id].tolist()
                for name, body_id in self._body_ids.items()
                if self.data.xfrc_applied[body_id].any()
            },
        }

    def step(self, steps: int = 1) -> None:
        self._ensure_fresh()

        if isinstance(steps, bool) or not isinstance(steps, int):
            raise ValueError("steps must be a positive integer")

        if steps <= 0:
            raise ValueError("steps must be a positive integer")

        for _ in range(steps):
            mujoco.mj_step(self.model, self.data)

        self._state_dirty = True

    def _body_id(self, name: str) -> int:
        self._ensure_fresh()
        if name not in self._body_ids:
            raise KeyError(f"Body '{name}' not found")
        if self._state_dirty:
            # MuJoCo integrates after computing derived body state.
            mujoco.mj_forward(self.model, self.data)
            self._state_dirty = False
        return self._body_ids[name]

    def get_position(self, name: str) -> Vec3:
        body_id = self._body_id(name)
        position = self.data.xpos[body_id]

        return (
            float(position[0]),
            float(position[1]),
            float(position[2]),
        )

    def get_orientation(self, name: str) -> tuple[float, float, float, float]:
        body_id = self._body_id(name)
        return tuple(float(value) for value in self.data.xquat[body_id])

    def get_velocity(self, name: str) -> tuple[Vec3, Vec3]:
        body_id = self._body_id(name)
        result = np.zeros(6)
        mujoco.mj_objectVelocity(
            self.model, self.data, mujoco.mjtObj.mjOBJ_BODY, body_id, result, 0
        )
        angular = tuple(float(value) for value in result[:3])
        linear = tuple(float(value) for value in result[3:])
        return linear, angular

    def get_acceleration(self, name: str) -> tuple[Vec3, Vec3]:
        """Return world-frame linear and angular acceleration at the body origin."""
        body_id = self._body_id(name)
        jacp = np.zeros((3, self.model.nv))
        jacr = np.zeros_like(jacp)
        dp = np.zeros_like(jacp)
        dr = np.zeros_like(jacp)
        mujoco.mj_jacBody(self.model, self.data, jacp, jacr, body_id)
        mujoco.mj_jacDot(
            self.model, self.data, dp, dr, self.data.xpos[body_id], body_id
        )
        linear = jacp @ self.data.qacc + dp @ self.data.qvel
        angular = jacr @ self.data.qacc + dr @ self.data.qvel
        return tuple(map(float, linear)), tuple(map(float, angular))

    def get_energy(self) -> tuple[float, float]:
        """Return system (potential, kinetic) energy in joules."""
        self._ensure_fresh()
        if self._state_dirty:
            mujoco.mj_forward(self.model, self.data)
            self._state_dirty = False
        mujoco.mj_energyPos(self.model, self.data)
        mujoco.mj_energyVel(self.model, self.data)
        return tuple(map(float, self.data.energy))

    def _free_joint(self, name: str) -> tuple[int, int]:
        body_id = self._body_id(name)
        joint_id = int(self.model.body_jntadr[body_id])
        if joint_id < 0 or self.model.jnt_type[joint_id] != mujoco.mjtJoint.mjJNT_FREE:
            raise ValueError(f"Body '{name}' is static")
        return int(self.model.jnt_dofadr[joint_id]), body_id

    def set_velocity(self, name: str, linear: Vec3, angular: Vec3 = (0, 0, 0)) -> None:
        """Set world-frame velocities for a dynamic body."""
        from simbridge.core.models import validate_vec3

        linear = validate_vec3(linear, "linear")
        angular = validate_vec3(angular, "angular")
        dof, body_id = self._free_joint(name)
        rotation = self.data.xmat[body_id].reshape(3, 3)
        self.data.qvel[dof:dof + 3] = linear
        self.data.qvel[dof + 3:dof + 6] = rotation.T @ angular
        self._state_dirty = True

    def apply_force(
        self, name: str, force: Vec3, torque: Vec3 = (0, 0, 0)
    ) -> None:
        """Set a world-frame force and torque at the body's center of mass.

        The force persists until replaced, cleared, or reset.
        """
        from simbridge.core.models import validate_vec3

        force = validate_vec3(force, "force")
        torque = validate_vec3(torque, "torque")
        _, body_id = self._free_joint(name)
        self.data.xfrc_applied[body_id] = (*force, *torque)
        self._state_dirty = True

    def clear_forces(self) -> None:
        self._ensure_fresh()
        self.data.xfrc_applied[:] = 0
        self._state_dirty = True

    def has_contact(self, name: str, other: str) -> bool:
        """Check for a detected contact between two named bodies."""
        first = self._body_id(name)
        second = self._body_id(other)
        for contact in self.data.contact[:self.data.ncon]:
            a = int(self.model.geom_bodyid[contact.geom1])
            b = int(self.model.geom_bodyid[contact.geom2])
            if (a == first and b == second) or (a == second and b == first):
                return True
        return False

    def reset(self) -> None:
        self._ensure_fresh()

        mujoco.mj_resetData(self.model, self.data)
        mujoco.mj_forward(self.model, self.data)
        self._state_dirty = False
