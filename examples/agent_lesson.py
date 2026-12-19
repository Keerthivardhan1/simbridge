"""Print a narrated 3D lesson for loading in Mechanics Studio."""
import json

from simbridge import export_experiment, simulate
from simbridge.camera import camera_keyframe, camera_plan, orbit_camera
from simbridge.narration import narration_cue, narration_script

camera = camera_plan([
    camera_keyframe(0, (3, -5, 2), (0, 0, 0), focus="body"),
    *orbit_camera(0.6, 1.2, radius=5, azimuth_start=-1.5, azimuth_end=-0.5, focus="body"),
])
narration = narration_script([
    narration_cue(0, 0.6, "The ball starts with an upward velocity. Gravity slows its rise."),
    narration_cue(0.6, 1.2, "After the highest point, the vertical velocity becomes negative."),
])
result = simulate("projectile", height=10, velocity=[3, 0, 4], duration=1.2,
                  camera=camera, narration=narration)
if not result["ok"]:
    raise SystemExit(result["error"]["message"])
print(json.dumps(export_experiment(result["experiment"], format="viewer")["data"], indent=2))
