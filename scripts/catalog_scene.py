"""Editable metric stages for the two independent SmartTraffic catalogs."""

import math
from pathlib import Path

from mathutils import Vector
from generate_world import MeshBuffer, linear_color
from world_data import rect


class Catalog:
    def __init__(self, bpy, name, materials):
        bpy.ops.wm.read_factory_settings(use_empty=True)
        self.bpy = bpy
        self.name = name
        self.scene = bpy.context.scene
        self.scene.name = name
        self.scene.unit_settings.system = "METRIC"
        self.scene.unit_settings.length_unit = "METERS"
        self.scene["coordinates"] = "+X forward, +Z up, meters for vehicle roots"
        self.materials = {}
        common = {"Base": "#566b60", "Bay": "#deddd0", "Aisle": "#879a8e",
                  "Ink": "#203d32", "Paper": "#f2f0dc", "Pavement": "#414b4e"}
        for key, color in (common | materials).items():
            mat = bpy.data.materials.new(key)
            mat.diffuse_color = linear_color(color)
            mat.use_nodes = True
            shader = mat.node_tree.nodes["Principled BSDF"]
            shader.inputs["Base Color"].default_value = mat.diffuse_color
            shader.inputs["Roughness"].default_value = .72
            self.materials[key] = mat
        world = bpy.data.worlds.new("Luz ambiente")
        world.use_nodes = True
        world.node_tree.nodes["Background"].inputs[0].default_value = (.62,.73,.78,1)
        world.node_tree.nodes["Background"].inputs[1].default_value = .55
        self.scene.world = world
        lighting = self.collection("Iluminación")
        for name, rot, strength in [("Principal", (.51,-.43,-.3),2.3),("Relleno",(.36,.53,1.25),.55)]:
            lamp = bpy.data.lights.new(name,"SUN")
            lamp.energy = strength
            lamp.angle = .25
            light = bpy.data.objects.new(name,lamp)
            light.rotation_euler = rot
            lighting.objects.link(light)

    def collection(self, name):
        col = self.bpy.data.collections.new(name)
        self.scene.collection.children.link(col)
        return col

    def root(self, ident, name, col, x, y):
        root = self.bpy.data.objects.new(ident, None)
        root.empty_display_type = "PLAIN_AXES"
        root.empty_display_size = .22
        root.location = (x,y,0)
        root["asset_id"], root["label"] = ident, name
        col.objects.link(root)
        return root

    def mesh(self, col, name, buf, parent=None, pivot=(0,0,0)):
        obj = self.bpy.data.objects.new(name,buf.create_mesh(self.bpy,name,self.materials,pivot))
        obj.parent = parent
        obj.location = pivot
        col.objects.link(obj)
        return obj

    def text(self, col, name, value, size, pos, material, *, parent=None, upright=False):
        bpy = self.bpy
        data = bpy.data.curves.new(name, "FONT")
        data.body, data.size, data.align_x, data.resolution_u = value,size,"CENTER",4
        data.materials.append(self.materials[material])
        obj = bpy.data.objects.new(name,data)
        col.objects.link(obj)
        obj.parent = parent
        obj.location = pos
        if upright:
            obj.rotation_euler.x = math.pi / 2
        bpy.context.view_layer.update()
        evaluated = obj.evaluated_get(bpy.context.evaluated_depsgraph_get())
        mesh = bpy.data.meshes.new_from_object(evaluated)
        result = bpy.data.objects.new(name+" | Malla",mesh)
        result.parent, result.location, result.rotation_euler = parent, pos, obj.rotation_euler
        bpy.data.objects.remove(obj,do_unlink=True)
        result.name = name
        col.objects.link(result)
        bpy.data.curves.remove(data)
        return result

    def stage(self, width, depth):
        col = self.collection("Exposición")
        floor = MeshBuffer()
        floor.volume(rect(-width/2,-depth/2,width/2,depth/2),-.47,-.13,"Base","Aisle")
        self.mesh(col,"Plataforma del catálogo",floor)
        return col

    def bay(self, col, key, label, x,y,w,d, size=.58):
        buf = MeshBuffer()
        buf.volume(rect(x-w/2,y-d/2,x+w/2,y+d/2),-.15,0,"Base","Bay")
        self.mesh(col,key+" | Base",buf)
        self.text(col,key+" | Rótulo",label,size,(x,y-d/2+.48,.01),"Ink")

    def save(self, output, span):
        bpy = self.bpy
        for screen in bpy.data.screens:
            for area in screen.areas:
                if area.type == "VIEW_3D":
                    space = area.spaces.active
                    space.clip_end = 5000
                    space.shading.color_type = "MATERIAL"
                    space.overlay.show_floor = False
                    space.overlay.show_axis_x = space.overlay.show_axis_y = False
                    space.region_3d.view_distance = span
                    space.region_3d.view_location = (0,0,1)
                    space.region_3d.view_rotation = Vector((.12,-1,.95)).to_track_quat('Z','Y')
                    space.region_3d.view_perspective = "ORTHO"
        bpy.context.preferences.filepaths.save_version = 0
        bpy.ops.wm.save_as_mainfile(filepath=str(output / "blender" / f"{self.name}.blend"),compress=True)

    def export(self, output, filename):
        self.bpy.ops.export_scene.gltf(filepath=str(output / "assets" / "models" / f"{filename}.glb"),
                                      export_extras=True, export_animations=False, export_format="GLB",
                                      export_meshopt_compression_enable=True, export_loglevel=-1)


def preview(bpy, path, width, engine="eevee"):
    """Render with a temporary camera after saving the editable scene."""
    scene = bpy.context.scene
    points = [obj.matrix_world @ Vector(p) for obj in scene.objects if obj.type == "MESH" for p in obj.bound_box]
    low = Vector(tuple(min(p[i] for p in points) for i in range(3)))
    high = Vector(tuple(max(p[i] for p in points) for i in range(3)))
    center = (low+high)/2
    size = max(high.x-low.x,high.y-low.y)
    view = bpy.data.cameras.new("Vista de verificación")
    view.type = "ORTHO"
    view.clip_end = size*8
    view.ortho_scale = max(high.x-low.x, (high.y-low.y)*1.10)*1.1
    camera = bpy.data.objects.new(view.name,view)
    scene.collection.objects.link(camera)
    camera.location = center + size*Vector((.11,-.63,.95))
    camera.rotation_euler = (center-camera.location).to_track_quat('-Z','Y').to_euler()
    scene.camera = camera
    scene.render.engine = "CYCLES" if engine=="cycles" else "BLENDER_EEVEE"
    if engine=="cycles":
        scene.cycles.samples = 12
        scene.cycles.use_denoising = True
    else:
        scene.eevee.taa_render_samples = 16
    scene.render.resolution_x, scene.render.resolution_y = width, round(width*.75)
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    path.parent.mkdir(parents=True,exist_ok=True)
    scene.render.filepath = str(path)
    bpy.ops.render.render(write_still=True)
    bpy.data.objects.remove(camera,do_unlink=True)
