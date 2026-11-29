"""Metric Blender meshes and reusable vehicle animation actions."""

import math

from traffic import MODEL_ROWS, angle_delta, pose

BODY, GLASS, TIRE, METAL = "Vehicle Body", "Vehicle Glass", "Vehicle Tire", "Vehicle Metal"
LIGHT, REAR, SIGNAL, ROOF = "Vehicle Lamp", "Vehicle Rear", "Vehicle Service", "Vehicle Roof"


def footprint(x0, x1, w, bevel=.10):
    clip = min(w * .19, (x1 - x0) * .18, bevel)
    y = w / 2
    return [(x0 + clip, -y), (x1 - clip, -y), (x1, -y + clip), (x1, y - clip),
            (x1 - clip, y), (x0 + clip, y), (x0, y - clip), (x0, -y + clip)]


def volume(mesh, x0, x1, w, z0, z1, mat=BODY, y=0):
    plan = [(x, a + y) for x, a in footprint(x0, x1, w)]
    mesh.volume(plan, z0, z1, mat, mat)
    mesh.face([(x, a, z0) for x, a in plan[::-1]], mat)


def loft(mesh, lower, upper, low_z, high_z, wall, cap):
    base, top = [[(x, y, z) for x, y in poly] for poly, z in [(lower, low_z), (upper, high_z)]]
    for i in range(len(base)):
        j = (i + 1) % len(base)
        mesh.face([base[i], base[j], top[j], top[i]], wall)
    mesh.face(top, cap)


def cylinder(mesh, x, y, z, r, thickness, material, sides=12):
    a, b = [[(x + r * math.cos(math.tau * i / sides), yy, z + r * math.sin(math.tau * i / sides)) for i in range(sides)]
            for yy in (y - thickness / 2, y + thickness / 2)]
    for i in range(sides):
        j = (i + 1) % sides
        mesh.face([a[i], b[i], b[j], a[j]], material)
    mesh.face(a, material)
    mesh.face(b[::-1], material)


def bands(mesh, x0, x1, width, z0, z1, mat):
    for side in (-1, 1):
        volume(mesh, x0, x1, .026, z0, z1, mat, side * (width / 2 + .007))


def cab(mesh, x0, x1, w, bottom, top):
    loft(mesh, footprint(x0, x1, w), footprint(x0 + .08, x1 - .18, w * .82), bottom, top, GLASS, BODY)
    volume(mesh, x0 + .08, x1 - .18, w * .84, top - .035, top, BODY)


def build_mesh(mesh, kind, length, width, height):
    l, w, h = length, width, height
    if kind == "motorcycle":
        radius = .29
        for x in (-l * .35, l * .35):
            cylinder(mesh, x, 0, radius, radius, .16, TIRE)
            cylinder(mesh, x, 0, radius, radius * .51, .172, METAL, 10)
        volume(mesh, -l * .3, l * .29, .43, .27, .68, METAL)
        loft(mesh, footprint(-l * .02, l * .36, .54), footprint(l * .035, l * .24, .39), .60, 1.08, BODY, BODY)
        volume(mesh, -l * .34, .02, .40, .65, .84, TIRE)
        volume(mesh, l * .10, l * .21, w, 1.02, 1.145, METAL)
        volume(mesh, l * .24, l * .29, .32, 1.035, h, GLASS)
        volume(mesh, l * .348, l * .385, .25, .77, .94, LIGHT)
        volume(mesh, -l * .477, -l * .435, .27, .64, .73, REAR)
        return

    heavy = kind in ("bus", "truck", "fire")
    radius = .32 if kind == "car" else .41 if not heavy else .51
    tire_width = .32 if heavy else .23
    axles = [-l * .30, l * .31]
    if kind in ("truck", "fire"):
        axles.insert(1, -l * .15)
    for x in axles:
        for side in (-1, 1):
            y = side * (w / 2 - tire_width / 2)
            cylinder(mesh, x, y, radius, radius, tire_width, TIRE)
            cylinder(mesh, x, y + side * tire_width * .433, radius, radius * .54, tire_width * .14, METAL, 10)

    shell = w * (.91 if kind == "car" else .94)
    volume(mesh, -l * .49, l * .49, shell * .94, radius * .63, radius * 1.08, METAL)
    if kind == "car":
        volume(mesh, -l * .49, l * .49, shell, radius, h * .58)
        cab(mesh, -l * .28, l * .25, shell * .91, h * .56, h)
    elif kind == "pickup":
        volume(mesh, -l * .488, l * .49, shell, radius, h * .54)
        cab(mesh, -l * .045, l * .31, shell * .97, h * .52, h)
        volume(mesh, -l * .49, -l * .045, shell * .84, h * .535, h * .551, TIRE)
        for side in (-1, 1):
            volume(mesh, -l * .49, -l * .045, .11, h * .55, h * .65, BODY, side * (shell / 2 - .055))
        volume(mesh, -l * .49, -l * .463, shell, h * .55, h * .65)
    elif kind == "bus":
        volume(mesh, -l * .49, l * .49, shell, radius * .81, h * .94)
        for j in range(7):
            x0 = l * (-.43 + j * .123)
            bands(mesh, x0, x0 + l * .112, shell, h * .51, h * .815, GLASS)
        volume(mesh, l * .477, l * .497, shell * .83, h * .50, h * .837, GLASS)
        bands(mesh, -l * .46, l * .46, shell, h * .23, h * .275, ROOF)
        volume(mesh, -l * .18, l * .17, shell * .65, h * .94, h, ROOF)
    else:
        rear = l * (.04 if kind == "fire" else .12)
        volume(mesh, -l * .49, rear, shell, radius * 1.03, h * (.96 if kind == "truck" else .87), BODY)
        volume(mesh, rear - .075, l * .49, shell * .95, radius, h * .56)
        cab(mesh, rear - .035, l * .48, shell * .92, h * .53, h * .805)
        if kind == "truck":
            for j in range(5):
                z = h * (.34 + j * .11)
                bands(mesh, -l * .475, rear - .125, shell, z, z + .027, ROOF)
        else:
            bands(mesh, -l * .47, rear - .04, shell, h * .35, h * .405, SIGNAL if kind == "ambulance" else ROOF)
            volume(mesh, rear + .30, rear + .53, shell * .76, h * .80, h * .885, SIGNAL)
            if kind == "ambulance":
                bands(mesh, -l * .29, -l * .13, shell, h * .55, h * .72, GLASS)
                volume(mesh, -l * .46, -l * .04, shell * .81, h * .866, h * .94, ROOF)
            else:
                for side in (-1, 1):
                    volume(mesh, -l * .43, rear - .10, .10, h * .87, h * .96, METAL, side * .34)
                for j in range(10):
                    x0 = -l * .41 + j * (rear + l * .37) / 10
                    volume(mesh, x0, x0 + .085, .76, h * .882, h * .94, METAL)
    band = min(.23, h * .12)
    for side in (-1, 1):
        y = side * shell * .30
        volume(mesh, l * .478, l * .50, shell * .205, radius * 1.4, radius * 1.4 + band, LIGHT, y)
        volume(mesh, -l * .50, -l * .477, shell * .17, radius * 1.4, radius * 1.4 + band, REAR, y)


def make_vehicles(project, buffer_type):
    bpy, scene = project.bpy, project.scene
    for key, tone, roughness in [(BODY, "#ffffff", .41), (GLASS, "#405762", .3), (TIRE, "#282e32", .82),
                                 (METAL, "#78858a", .45), (LIGHT, "#fff1bf", .35), (REAR, "#e4544f", .4),
                                 (SIGNAL, "#d24b47", .42), (ROOF, "#dce1d9", .62)]:
        project.mat(key, tone, roughness=roughness)
    bank = {}
    for key, label, dimensions, palette in MODEL_ROWS:
        buf = buffer_type()
        build_mesh(buf, key, *dimensions)
        for i, dimension in enumerate(dimensions):
            values = [p[i] for p in buf.vertices]
            limit = dimension / 2 if i < 2 else dimension
            assert max(values) <= limit + .001 and min(values) >= (-limit if i < 2 else 0) - .001, (key, i)
        mesh = buf.create_mesh(bpy, f"Vehicle_{key}", project.materials)
        bank[key] = mesh
        for tint in palette:
            if tint not in project.materials:
                project.mat(tint, tint, roughness=.41)
                project.materials[tint].use_fake_user = True

    fleet = project.world.traffic
    routes = {route["id"]: route for route in fleet["routes"]}
    scene.render.fps = 24
    scene.frame_start, scene.frame_end = 1, fleet["cycleSeconds"] * scene.render.fps
    for spec in fleet["vehicles"]:
        obj = bpy.data.objects.new(spec["id"], bank[spec["model"]])
        project.collections["Vehicles"].objects.link(obj)
        color_body(obj, project.materials[spec["color"]])
        for key, value in spec.items():
            obj[key] = value
        bake(bpy, obj, routes[spec["routeId"]], spec["phase"], scene.render.fps)
    scene.frame_set(1)
    return bank


def color_body(obj, material):
    slot = next(slot for slot in obj.material_slots if slot.material.name == BODY)
    slot.link = "OBJECT"
    slot.material = material


def bake(bpy, obj, route, phase, fps):
    duration = route["duration"]
    times = sorted((t - phase) % duration for t in route["times"][:-1])
    times = [0, *(t for t in times if .0001 < t < duration - .0001), duration]
    poses = [list(pose(route, t + phase)) for t in times]
    for previous, current in zip(poses, poses[1:]):
        current[3] = previous[3] + angle_delta(previous[3], current[3])
    animation = obj.animation_data_create()
    action = bpy.data.actions.new(obj.name + " | Circuito")
    slot = action.slots.new('OBJECT', obj.name)
    channel = action.layers.new('Circuito').strips.new(type='KEYFRAME').channelbag(slot, ensure=True)
    animation.action, animation.action_slot = action, slot
    for i in range(4):
        curve = channel.fcurves.new('location' if i < 3 else 'rotation_euler', index=min(i, 2))
        cycle = curve.modifiers.new('CYCLES')
        if i == 3:
            cycle.mode_before = cycle.mode_after = 'REPEAT_OFFSET'
        points = curve.keyframe_points
        points.add(len(times))
        points.foreach_set('co', [n for time, p in zip(times, poses) for n in (1 + time * fps, p[i])])
        points.foreach_set('interpolation', [1] * len(times))
        curve.update()


def export_vehicles(project, working, target):
    bpy = project.bpy
    options = {"export_extras": True, "export_animations": False, "export_format": "GLB", "use_active_scene": True,
               "export_meshopt_compression_enable": True, "export_loglevel": -1}
    catalog = []
    for i, (key, label, dimensions, _) in enumerate(MODEL_ROWS):
        obj = bpy.data.objects.new(f"vehicle_{key}", project.vehicle_meshes[key])
        obj["model_id"], obj["label"], obj["dimensions_m"] = key, label, dimensions
        working.collection.objects.link(obj)
        bpy.context.view_layer.update()
        bpy.ops.export_scene.gltf(filepath=str(target / f"vehicle_{key}.glb"), **options)
        working.collection.objects.unlink(obj)
        obj.location.y = i * 3.5
        catalog.append(obj)
    for obj in catalog:
        working.collection.objects.link(obj)
    bpy.context.view_layer.update()
    bpy.ops.export_scene.gltf(filepath=str(target / 'vehicles.glb'), **options)
    bpy.data.batch_remove(ids=catalog)


def render_fleet(bpy, folder, size):
    from mathutils import Vector

    previous = bpy.context.scene
    scene = bpy.data.scenes.new('Vehículos | Estudio')
    bpy.context.window.scene = scene
    scene.world = previous.world
    scene.view_settings.view_transform = 'AgX'
    for source in bpy.data.collections['Lighting'].objects:
        scene.collection.objects.link(source)
    items = []
    for (key, label, _, palette), (x, y) in zip(MODEL_ROWS, [(-10, -5), (-2, -5), (10, -5), (-9, 1), (2, 1), (-4, 6), (8, 6)]):
        vehicle = bpy.data.objects.new(label, bpy.data.meshes[f'Vehicle_{key}'])
        scene.collection.objects.link(vehicle)
        vehicle.location = x, y, 0
        color_body(vehicle, bpy.data.materials[palette[0]])
        items.append(vehicle)
    floor = bpy.data.meshes.new('Estudio suelo')
    floor.from_pydata([(-60,-60,-.003), (60,-60,-.003), (60,60,-.003), (-60,60,-.003)], [], [(0,1,2,3)])
    floor.materials.append(bpy.data.materials['Sidewalk Manhattan'])
    plane = bpy.data.objects.new('Suelo', floor)
    scene.collection.objects.link(plane)
    camera_data = bpy.data.cameras.new('Flota')
    camera_data.type, camera_data.ortho_scale = 'ORTHO', 40
    camera = bpy.data.objects.new('Flota', camera_data)
    scene.collection.objects.link(camera)
    camera.location = (16, -21, 29)
    camera.rotation_euler = (Vector((0, .5, .9)) - camera.location).to_track_quat('-Z', 'Y').to_euler()
    scene.camera = camera
    scene.render.engine = 'BLENDER_EEVEE'
    scene.eevee.taa_render_samples = 32
    scene.render.resolution_x, scene.render.resolution_y, scene.render.resolution_percentage = size, round(size * .60), 100
    scene.render.image_settings.file_format = 'PNG'
    scene.render.filepath = str(folder / '13_flota.png')
    bpy.ops.render.render(write_still=True)
    bpy.context.window.scene = previous
    bpy.data.batch_remove(ids=[scene, camera, camera_data, plane, floor, *items])
