"""Compare the phase-shifted Blender curves with the common traffic data."""

import json
import math
from pathlib import Path
import sys

import bpy

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root / 'scripts'))
from traffic import angle_delta, pose

with (root / 'data' / 'traffic.json').open(encoding='utf-8') as handle:
    traffic = json.load(handle)
routes = {route['id']: route for route in traffic['routes']}
scene = bpy.context.scene
assert scene.unit_settings.scale_length == 1
assert scene.frame_end == traffic['cycleSeconds'] * scene.render.fps
assert len(bpy.data.collections['Vehicles'].objects) == len(traffic['vehicles'])
maximum = 0.
for time in (0., .12, 13.37, 176.95, 325.21, 359.9, 360.):
    frame = 1 + time * scene.render.fps
    scene.frame_set(int(frame), subframe=frame % 1)
    for spec in traffic['vehicles']:
        shape = bpy.data.objects[spec['id']]
        expected = pose(routes[spec['routeId']], time + spec['phase'])
        error = math.dist(shape.location, expected[:3])
        maximum = max(maximum, error)
        assert error < .008, (time, spec['id'], error)
        assert abs(angle_delta(shape.rotation_euler.z, expected[3])) < .004, (time, spec['id'])
print(f"{len(traffic['vehicles'])} vehículos y cierre del bucle verificados. Error máximo {maximum:.6f} m.")
