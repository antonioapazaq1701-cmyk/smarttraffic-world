"""Bake the shared pedestrian atlas into editable Blender actions and linked meshes."""

import math

from pedestrians import WALK_FPS, sample
from pedestrian_rig import articulated_vertex

CATEGORIES = {"sidewalk":"Aceras y cruces urbanos","park":"Parques y plazas","civic":"Entornos públicos",
              "landscape":"Senderos, muelles y miradores"}


def channel(bpy,owner,name,kind):
    action = bpy.data.actions.new(name)
    slot = action.slots.new(kind,owner.name)
    curves = action.layers.new(name).strips.new(type="KEYFRAME").channelbag(slot,ensure=True)
    animation = owner.animation_data_create()
    animation.action,animation.action_slot = action,slot
    return curves


def animate(curves,path,index,keys,accumulate=False):
    curve = curves.fcurves.new(path,index=index)
    loop = curve.modifiers.new("CYCLES")
    if accumulate:
        loop.mode_before = loop.mode_after = "REPEAT_OFFSET"
    points = curve.keyframe_points
    points.add(len(keys))
    points.foreach_set("co",[value for key in keys for value in key])
    points.foreach_set("interpolation",[1]*len(keys))
    curve.update()


def bake_walk(bpy,obj,route,phase):
    cycle = route["times"][-1]
    boundaries = sorted((t-phase) % cycle for t in route["times"][:-1])
    before = None
    keys = [[],[],[],[]]
    for elapsed in [0.,*(t for t in boundaries if .002<t<cycle-.002),cycle]:
        x,y,z,heading = sample(route,elapsed+phase)
        if before is not None:
            heading = before+math.remainder(heading-before,math.tau)
        before = heading
        for series,value in zip(keys,(x,y,z,heading)):
            series.append((1+elapsed*WALK_FPS,value))
    curves = channel(bpy,obj,obj.name+" · Recorrido","OBJECT")
    for i,k in enumerate(keys):
        animate(curves,"location" if i<3 else "rotation_euler",i if i<3 else 2,k,accumulate=i==3)


class FigureMeshes:
    """Share appearance and cadence across pedestrians. Each root gets its own route."""
    def __init__(self,project,rig):
        self.bpy = project.bpy
        self.parts = rig["parts"]
        self.store = {}
        self.materials = []
        for i,outfit in enumerate(rig["appearances"]):
            palette = []
            for j,tone in enumerate(outfit):
                key = f"Peatón {i+1:02} · {('Ropa','Pantalones','Piel','Calzado y cabello')[j]}"
                project.mat(key,tone)
                palette.append(project.materials[key])
            self.materials.append(palette)
        self.coords = [tuple(p) for part in self.parts for p in part["vertices"]]
        self.faces,self.colors = [],[]
        start = 0
        for part in self.parts:
            self.faces.extend(tuple(start+i for i in face) for face in part["faces"])
            self.colors.extend([part["color"]]*len(part["faces"]))
            start += len(part["vertices"])
        self.poses = {
            t:[v for part in self.parts for point in part["vertices"] for v in articulated_vertex(part,point,t)]
            for t in (1,-1)
        }

    def new(self,ident,outfit,cadence,phase):
        key = (outfit,cadence,phase)
        if key in self.store:
            return self.bpy.data.objects.new(ident,self.store[key])
        mesh = self.bpy.data.meshes.new(f"Figura peatonal {outfit+1:02} · paso {cadence} / {phase}")
        mesh.from_pydata(self.coords,[],self.faces)
        for material in self.materials[outfit]:
            mesh.materials.append(material)
        mesh.polygons.foreach_set("material_index",self.colors)
        mesh.update()
        obj = self.bpy.data.objects.new(ident,mesh)
        obj.shape_key_add(name="Postura")
        for stride,title in [(1,"Paso izquierdo"),(-1,"Paso derecho")]:
            keyblock = obj.shape_key_add(name=title)
            keyblock.data.foreach_set("co",self.poses[stride])
        shape = mesh.shape_keys
        curves = channel(self.bpy,shape,mesh.name+" · Zancada","KEY")
        for sign,title in [(1,"Paso izquierdo"),(-1,"Paso derecho")]:
            keys = [(1+i*cadence/16,max(0,sign*math.sin(i*math.tau/16+phase*math.tau/3))) for i in range(17)]
            animate(curves,shape.key_blocks[title].path_from_id("value"),0,keys)
        self.store[key] = mesh
        return obj


def add_pedestrians(project,crowd):
    bpy,scene = project.bpy,project.scene
    figures = FigureMeshes(project,crowd["rig"])
    people = bpy.data.collections.new("Peatones")
    scene.collection.children.link(people)
    groups = {}
    for category,title in CATEGORIES.items():
        group = bpy.data.collections.new(title)
        people.children.link(group)
        groups[category] = group
    for route in crowd["routes"]:
        group = groups[route["category"]]
        speed = route["length"]/route["times"][-1]
        for i,(ident,phase,appearance,height) in enumerate(route["people"]):
            step_frames = WALK_FPS*crowd["rig"]["stepLength"]*height/speed
            cadence = min((20,24,25,27,30,32,36),key=lambda n:abs(n-step_frames))
            obj = figures.new(ident,appearance,cadence,i%3)
            group.objects.link(obj)
            obj.scale = (height,)*3
            obj["asset_id"],obj["route_id"],obj["region"] = ident,route["id"],route["region"]
            obj["phase_s"],obj["mean_speed_m_s"] = phase,round(speed,3)
            bake_walk(bpy,obj,route,phase)
    scene.render.fps = WALK_FPS
    scene.frame_end = crowd["loopSeconds"]*WALK_FPS
    scene["pedestrians"] = crowd["count"]
    scene.frame_set(1)
