"""Check the editable scenes and component origins using Blender."""

import json
import math
from pathlib import Path
import sys

import bpy

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"scripts"))
from pedestrians import WALK_FPS, sample

crowd = json.loads((ROOT/"data"/"pedestrians.json").read_text(encoding="utf-8"))
for name in ("World", "Vehicles", "RoadEquipment"):
    bpy.ops.wm.open_mainfile(filepath=str(ROOT / "blender" / f"SmartTraffic_{name}.blend"))
    scene = bpy.context.scene
    objects = list(scene.objects)
    assert len(bpy.data.scenes) == 1 and scene.camera is None
    assert scene.unit_settings.system == "METRIC" and scene.unit_settings.scale_length == 1
    assert all(obj.type != "CAMERA" for obj in objects),name
    if name != "World":
        assert all(obj.animation_data is None for obj in objects),name
    if name == "World":
        assert all(obj.get("layer") != "vehicles" and obj.get("landmark_type") != "boat" for obj in objects)
        assert {"BCN-EST-CAMP","MAD-EST-BER","GEO-ISLA-SOL","MHT-UNA","INT-E-02"} <= {obj.name for obj in objects}
        walkers = {obj for obj in objects if "route_id" in obj}
        assert len(walkers)==crowd["count"]==scene["pedestrians"]
        assert all(obj in walkers or obj.animation_data is None for obj in objects)
        assert all(obj.animation_data.action and obj.data.shape_keys.animation_data.action for obj in walkers)
        assert len({obj.data for obj in walkers}) < len(walkers)/4
        right = scene.frame_end
        assert scene.render.fps==WALK_FPS and right==crowd["loopSeconds"]*WALK_FPS
        max_error = 0.
        for seconds in (0.,.375,11.87,49.16,302.51,crowd["loopSeconds"]):
            frame = 1+seconds*WALK_FPS
            scene.frame_set(int(frame),subframe=frame-int(frame))
            for route in crowd["routes"]:
                for ident,phase,*_ in route["people"]:
                    obj = bpy.data.objects[ident]
                    target = sample(route,seconds+phase)
                    max_error = max(max_error,math.dist(obj.location,target[:3]))
                    assert abs(math.remainder(obj.rotation_euler.z-target[-1],math.tau))<.080,ident
        assert max_error < .045,max_error
        print(f"{len(walkers)} peatones, desviación máxima respecto al recorrido web: {max_error:.4f} m")
    elif name == "Vehicles":
        roots = [obj for obj in objects if "dimensions_m" in obj]
        wheels = [obj for obj in objects if " | Rueda " in obj.name]
        propellers = [obj for obj in objects if " | Hélice" in obj.name]
        assert len(roots) == 22 and len(propellers) == 5
        assert all(obj.parent and obj["rotation_axis"] == "Y" and obj.location.z > 0 for obj in wheels)
        for obj in wheels:
            for axis in (0, 2):
                lo = min(vertex.co[axis] for vertex in obj.data.vertices)
                hi = max(vertex.co[axis] for vertex in obj.data.vertices)
                assert abs(lo+hi) < .002, obj.name
        assert all(obj.parent is not None for obj in propellers)
        print(f"{len(wheels)} ruedas y {len(propellers)} hélices independientes")
    else:
        lenses = [obj for obj in objects if obj.get("component") == "signal_light"]
        assert len(lenses) == 24 and len({obj.parent for obj in lenses}) == 10
        materials = [obj.data.materials[obj.data.materials.find(obj.name)] for obj in lenses]
        assert len(set(materials)) == len(lenses)
        assert all(mat.node_tree.nodes["Principled BSDF"].inputs["Emission Strength"].default_value > 0 for mat in materials)
    print(f"SmartTraffic_{name}: {len(objects)} objetos en una escena métrica")
