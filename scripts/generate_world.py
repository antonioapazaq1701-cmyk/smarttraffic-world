"""Generate the SmartTraffic data, Blender scene, GLBs and reference renders."""

import argparse
import math
from pathlib import Path
import struct
import sys
import zlib
from collections import defaultdict

sys.path.insert(0, str(Path(__file__).resolve().parent))
from world_data import BAR, MAD, MAN, RURAL, CODES, CITY_COLORS, TERRAIN_COLORS, Territory, area, bounds, deck, rect, shrink
from vehicle_models import export_vehicles, make_vehicles, render_fleet
from feature_meshes import add_landmarks


COLLECTIONS = ["Terrain", "Barcelona_Roads", "Barcelona_Sidewalks", "Barcelona_Buildings", "Barcelona_Parks", "Barcelona_Vegetation",
               "Manhattan_Roads", "Manhattan_Sidewalks", "Manhattan_Buildings", "Manhattan_Parks", "Manhattan_Vegetation",
               "Madrid_Roads", "Madrid_Sidewalks", "Madrid_Buildings", "Madrid_Parks", "Madrid_Vegetation",
               "Highway_Eastbound", "Highway_Westbound", "Highway_Median", "Highway_Shoulders", "Highway_Connections",
               "Highway_Southbound", "Highway_Northbound", "Natural_Landscape", "Natural_Vegetation", "Scenic_Roads", "Landmarks", "Vehicles", "Lighting", "Cameras"]
CITY_NAMES = {BAR: "Barcelona", MAN: "Manhattan", MAD: "Madrid"}


def parse_args():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--seed", type=int, default=1701)
    parser.add_argument("--length", type=float, default=6000)
    parser.add_argument("--width", type=float, default=2500)
    parser.add_argument("--gap", type=float, default=2000)
    parser.add_argument("--city-depth", type=float, default=1980)
    parser.add_argument("--density", type=float, default=1)
    parser.add_argument("--bar-min", type=int, default=4)
    parser.add_argument("--bar-max", type=int, default=8)
    parser.add_argument("--tower-max", type=int, default=76)
    parser.add_argument("--data-only", action="store_true")
    parser.add_argument("--skip-renders", action="store_true")
    parser.add_argument("--renders-only", action="store_true")
    parser.add_argument("--render-size", type=int, default=1400)
    parser.add_argument("--engine", choices=("eevee", "cycles"), default="eevee")
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
    args = parser.parse_args(argv)
    if not (3600 <= args.length <= 12000 and 1500 <= args.width <= 4200 and 1500 <= args.gap <= args.length - 3000
            and 1250 <= args.city_depth <= 3300 and 0 <= args.density <= 1 and 2 <= args.bar_min <= args.bar_max <= 20
            and 14 <= args.tower_max <= 125 and args.render_size >= 320):
        parser.error("Invalid layout parameters. Use a gap of at least 1,500 m and leave at least 3,000 m for both cities.")
    args.output = args.output.resolve()
    return args


def srgb(text):
    return tuple(int(text[i:i + 2], 16) / 255 for i in (1, 3, 5))


def linear_color(text):
    return (*(v / 12.92 if v < 0.04045 else ((v + 0.055) / 1.055) ** 2.4 for v in srgb(text)), 1)


def facade_png(path, tone, preset, variation):
    """A seamless single bay. Geometry sets the bay and floor pitch in meters."""
    base = srgb(tone)
    glaze = srgb("#466168" if preset == "med" else "#698991")
    w, h = 96, 80
    pixels = bytearray()
    for y in range(h):
        pixels.append(0)
        for x in range(w):
            if preset == "glass":
                edge = x < 6 or x > 89 or y < 7 or y > 73
                shade = 0.86 + 0.16 * y / h + 0.10 * math.sin((x + 2 * y) / 31)
                color = tuple(v * shade for v in (base if edge else glaze))
                if y in (28, 29) and not edge:
                    color = tuple(v * 1.24 for v in color)
            else:
                margin = 21 if preset == "med" else 13
                lintel = 10 if preset == "med" else 13
                in_opening = margin <= x < w - margin and lintel <= y < 60
                if in_opening:
                    panel = x in (47, 48, 49) or y in (24, 25)
                    shade = (0.78 + 0.24 * (1 - y / h)) if not panel else 0.58
                    color = tuple(v * shade for v in glaze)
                elif margin - 4 <= x < w - margin + 4 and lintel - 4 <= y < 64:
                    color = tuple(v * (1.17 if x < margin or y < lintel else 0.72) for v in base)
                else:
                    grain = ((x * 717 + y * 367 + 59 * x * y + variation) % 37) / 3700
                    joints = 0.97 if y % 11 == 0 and preset != "med" else 1.0
                    color = tuple(v * (joints + grain) for v in base)
                if preset == "med" and 57 <= y <= 68 and margin - 9 < x < w - margin + 9:
                    shadow = 0.63 if y == 67 or x % 7 in (0, 1) else (0.84 if y < 65 else 1.2)
                    color = tuple(v * shadow for v in base)
            pixels.extend(max(0, min(255, round(v * 255))) for v in color)

    def chunk(kind, data):
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))

    path.write_bytes(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0))
                     + chunk(b"IDAT", zlib.compress(pixels, 9)) + chunk(b"IEND", b""))


class MeshBuffer:
    def __init__(self):
        self.vertices = []
        self.faces = []
        self.materials = []
        self.uvs = []

    def face(self, vertices, material, uv=None):
        start = len(self.vertices)
        self.vertices.extend(vertices)
        self.faces.append(tuple(range(start, start + len(vertices))))
        self.materials.append(material)
        self.uvs.append(uv)

    def extend(self, other):
        start = len(self.vertices)
        self.vertices.extend(other.vertices)
        self.faces.extend(tuple(i + start for i in face) for face in other.faces)
        self.materials.extend(other.materials)
        self.uvs.extend(other.uvs)

    def surface(self, polygon, material, z=None, strip=False):
        points = [(p[0], p[1], p[2] if z is None else z) for p in polygon]
        if strip and len(points) % 2 == 0:
            count = len(points) // 2
            for i in range(count - 1):
                face = [points[i], points[i + 1], points[-i - 2], points[-i - 1]]
                if abs(area(face)) > 1e-6:
                    self.face(face if area(face) > 0 else face[::-1], material)
        else:
            self.face(points if area(points) > 0 else points[::-1], material)

    def volume(self, polygon, z0, z1, side, roof, pitch=4.2, floors=1, top=True):
        if area(polygon) < 0:
            polygon = polygon[::-1]
        if top:
            self.surface(polygon, roof, z1)
        for a, b in zip(polygon, polygon[1:] + polygon[:1]):
            count = max(1, round(math.dist(a[:2], b[:2]) / pitch))
            self.face([(a[0], a[1], z0), (b[0], b[1], z0), (b[0], b[1], z1), (a[0], a[1], z1)], side,
                      [(0, 0), (count, 0), (count, floors), (0, floors)])

    def create_mesh(self, bpy, name, materials, anchor=(0, 0, 0), weld=False):
        coords = [(x - anchor[0], y - anchor[1], z - anchor[2]) for x, y, z in self.vertices]
        faces = self.faces
        if weld:
            unique = {}
            faces = [tuple(unique.setdefault(coords[v], len(unique)) for v in face) for face in self.faces]
            coords = list(unique)
        mesh = bpy.data.meshes.new(name)
        mesh.from_pydata(coords, [], faces)
        slots = {key: i for i, key in enumerate(dict.fromkeys(self.materials))}
        for key in slots:
            mesh.materials.append(materials[key])
        mesh.polygons.foreach_set("material_index", [slots[key] for key in self.materials])
        if any(self.uvs):
            uv_layer = mesh.uv_layers.new(name="Facade")
            values = [coordinate for i, face in enumerate(faces) for uv in (self.uvs[i] or [(0, 0)] * len(face)) for coordinate in uv]
            uv_layer.uv.foreach_set("vector", values)
        if weld:
            mesh.polygons.foreach_set("use_smooth", [True] * len(faces))
        mesh.update()
        return mesh


class BlenderWorld:
    def __init__(self, world, bpy):
        self.world = world
        self.bpy = bpy
        self.root = world.args.output
        self.materials = {}
        self.collections = {}
        self.batches = defaultdict(MeshBuffer)
        self.tree_meshes = {}
        self.tree_objects = []
        self.scene = bpy.context.scene

    def mat(self, key, color, texture=None, roughness=0.86):
        mat = self.bpy.data.materials.new(key)
        rgba = linear_color(color)
        mat.diffuse_color = rgba
        mat.roughness = roughness
        mat.use_nodes = True
        nodes = mat.node_tree.nodes
        shader = nodes.get("Principled BSDF")
        shader.inputs["Base Color"].default_value = rgba
        shader.inputs["Roughness"].default_value = roughness
        if texture:
            node = nodes.new("ShaderNodeTexImage")
            node.image = self.bpy.data.images.load(str(texture), check_existing=True)
            node.image.pack()
            mat.node_tree.links.new(node.outputs["Color"], shader.inputs["Base Color"])
        self.materials[key] = mat

    def setup(self):
        bpy = self.bpy
        bpy.ops.wm.read_factory_settings(use_empty=True)
        self.scene = bpy.context.scene
        self.scene.name = "SmartTraffic | Territorio"
        self.scene.unit_settings.system = "METRIC"
        self.scene.unit_settings.length_unit = "METERS"
        self.scene.unit_settings.scale_length = 1
        self.scene["coordinates"] = "X east, Y north, Z up. Meters. Origin between the two cities."
        self.scene["seed"] = self.world.args.seed
        for name in COLLECTIONS:
            self.collections[name] = bpy.data.collections.new(name)
            self.scene.collection.children.link(self.collections[name])
        base = {"Barcelona Soil": "#c6b99c", "Manhattan Soil": "#b2b9af", "Madrid Soil": "#cbb693", "Sidewalk Barcelona": "#e0d3b9", "Sidewalk Manhattan": "#d0d3cb", "Sidewalk Madrid": "#ddc8a6",
                "Patio": "#aac19a", "Urban Asphalt": "#656a6a", "Highway Asphalt": "#474f52", "Shoulder": "#777b78", "Median": "#7e9a5f",
                "Path": "#d3be91", "Lawn": "#8caa71", "Central Lawn": "#86a368", "Plaza": "#d0c1a3", "Water": "#588b92", "Lake Bank": "#a7b486",
                "Trunk": "#6c5d46", "Canopy 0": "#638557", "Canopy 1": "#76955c", "Canopy 2": "#477451", "Canopy 3": "#5f7f54",
                "Crown Sun": "#9bac78", "Roof BCN 0": "#c08970", "Roof BCN 1": "#ab7057", "Roof BCN 2": "#c4b19b",
                "Roof MHT 0": "#a2abaa", "Roof MHT 1": "#879695", "Roof MHT 2": "#c4c9bf", "Roof MAD 0": "#ab785d", "Roof MAD 1": "#765b52",
                "Roof MAD 2": "#b29773", "Trim": "#ddd6c4", "Mechanical": "#909993"}
        for key, color in base.items():
            self.mat(key, color, roughness=0.34 if key == "Water" else 0.86)
        for idx, color in enumerate(TERRAIN_COLORS):
            self.mat(f"Meadow {idx}", color)
        textures = self.root / "assets" / "textures"
        textures.mkdir(exist_ok=True, parents=True)
        for region, styles in [(BAR, ("med", "urban")), (MAN, ("glass", "urban")), (MAD, ("med", "glass"))]:
            prefix, palette = CODES[region], CITY_COLORS[region]
            for i, tone in enumerate(palette):
                for kind in styles:
                    path = textures / f"facade_{prefix.lower()}_{kind}_{i}.png"
                    facade_png(path, tone, kind, i)
                    self.mat(f"{prefix} {kind} {i}", tone, path, 0.54 if kind == "glass" else 0.88)

    def add(self, ident, collection, buf, region, layer, anchor=(0, 0, 0), weld=False, overview=None, details=None):
        mesh = buf.create_mesh(self.bpy, ident, self.materials, anchor, weld)
        obj = self.bpy.data.objects.new(ident, mesh)
        obj.location = anchor
        obj["feature_id"] = ident
        obj["region"] = region
        obj["layer"] = layer
        if details:
            for key, value in details.items():
                obj[key] = value
        self.collections[collection].objects.link(obj)
        tile = (math.floor(anchor[0] / 425), math.floor(anchor[1] / 425))
        lod = "shared" if overview is None else "detailed"
        self.batches[region, layer, tile, lod, weld].extend(buf)
        if overview is not None:
            self.batches[region, layer, tile, "overview", weld].extend(overview)

    def model(self):
        world = self.world
        landscape = defaultdict(MeshBuffer)
        for tone, face in world.render_terrain:
            x, y = (sum(p[i] for p in face) / 3 for i in range(2))
            tile = math.floor(x / 425), math.floor(y / 425)
            landscape[tile].face(face, f"Meadow {tone}")
        for (i, j), mesh in landscape.items():
            self.add(f"Terrain_{i}_{j}", "Terrain", mesh, RURAL, "terrain", (i * 425 + 212, j * 425 + 212, 0), weld=True)

        for region in world.regions:
            if "urbanBounds" not in region:
                continue
            reg = region["id"]
            prefix = region["name"]
            x0, y0, x1, y1 = region["urbanBounds"]
            base = MeshBuffer()
            edge_l, edge_r = (x0 - 10, x1) if reg == BAR else (x0, x1 + 10)
            base.surface(region.get("urbanPolygon", rect(edge_l, y0 - 10, edge_r, y1 + 10)), prefix + " Soil", world.levels[reg] + .16)
            self.add(f"{prefix}_UrbanGround", prefix + "_Sidewalks", base, reg, "sidewalks", ((x0 + x1) / 2, (y0 + y1) / 2 if reg == MAD else 0, 0))

        for r in world.roads:
            reg = r["region"]
            buf = MeshBuffer()
            rural = reg == RURAL
            scenic = r["id"].startswith("GEO-V-")
            surface = "Highway Asphalt" if rural and not scenic else "Urban Asphalt"
            buf.surface(r["polygon"], surface, strip=rural or r["type"] == "roundabout")
            if not rural:
                prefix = CITY_NAMES[reg]
                collection = prefix + "_Roads"
            elif scenic:
                collection = "Scenic_Roads"
            elif r["type"] == "connector":
                collection = "Highway_Connections"
            else:
                collection = "Highway_" + r["direction"].capitalize()
            p = r["geometry"][len(r["geometry"]) // 2]
            self.add(r["id"], collection, buf, reg, "roads", p, details={"road_name": r["name"], "direction": r["direction"], "lanes": r["lanes"]})

        for d in world.decor:
            name, layer = d["id"], d["layer"]
            collection, surface = {"shoulders": ("Highway_Shoulders", "Shoulder"), "median": ("Highway_Median", "Median"),
                                   "connections": ("Highway_Connections", "Highway Asphalt"), "trails": ("Natural_Landscape", "Path")}[layer]
            mesh = MeshBuffer()
            mesh.surface(d["polygon"], surface, strip=d.get("shape") != "polygon")
            self.add(name, collection, mesh, RURAL, "terrain" if layer == "trails" else "roads")

        for block in world.blocks:
            reg, poly = block["region"], block["polygon"]
            prefix = CITY_NAMES[reg]
            surface = "Sidewalk " + prefix
            mesh = MeshBuffer()
            lift = world.levels[reg]
            mesh.volume(poly, lift + .17, lift + .52, surface, surface)
            if reg in (BAR, MAD):
                mesh.surface(shrink(poly, 0.47), "Patio", lift + .535)
            x0, y0, x1, y1 = bounds(poly)
            self.add(block["id"], prefix + "_Sidewalks", mesh, reg, "sidewalks", ((x0 + x1) / 2, (y0 + y1) / 2, 0))

        for park in world.parks:
            reg, poly = park["region"], park["polygon"]
            prefix = CITY_NAMES[reg]
            mesh = MeshBuffer()
            style = park["type"]
            lift = world.levels[reg]
            mesh.surface(poly, {"plaza": "Plaza", "park": "Lawn", "central": "Central Lawn", "retreat": "Central Lawn"}[style], lift + .55)
            for path in park["paths"]:
                mesh.surface(deck(path["geometry"], path["width"]), "Path", strip=True)
            if park["water"]:
                mesh.surface(shrink(park["water"], 1.065), "Lake Bank", lift + .62)
                mesh.surface(park["water"], "Water", lift + .649)
            x0, y0, x1, y1 = bounds(poly)
            self.add(park["id"], prefix + "_Parks", mesh, reg, "parks", ((x0 + x1) / 2, (y0 + y1) / 2, 0), details={"park_name": park["name"]})

        for b in world.buildings:
            self.building(b)
        self.vegetation()
        add_landmarks(self, MeshBuffer)
        self.vehicle_meshes = make_vehicles(self, MeshBuffer)

    def building(self, b):
        polygon, reg = b["polygon"], b["region"]
        x0, y0, x1, y1 = bounds(polygon)
        h, floors, variant = b["height"], b["floors"], b["variant"]
        base, ceiling = b["base"], b["base"] + h
        tall = b["style"] in ("Rascacielos de oficinas", "Torre comercial", "Oficinas contemporáneas de Madrid")
        prefix, code = CITY_NAMES[reg], CODES[reg]
        facade_style = ("med" if variant != 6 else "urban") if reg == BAR else ("glass" if tall else "med" if reg == MAD else "urban")
        facade = f"{code} {facade_style} {variant}"
        roof = f"Roof {code} {variant % 3}"
        mesh, overview = MeshBuffer(), MeshBuffer()
        if tall:
            podium_height = base + min(16, h * 0.23)
            setback = shrink(polygon, 0.87 if variant % 2 == 0 else 0.79)
            mesh.volume(polygon, base, podium_height, facade, roof, floors=3)
            shoulder = ceiling - (min(34, 0.17 * h) if floors >= 36 else 0.7)
            mesh.volume(setback, podium_height, shoulder, facade, roof, floors=max(1, round((shoulder - podium_height) / 3.78)))
            crown = shrink(setback, 0.79) if floors > 35 else setback
            mesh.volume(crown, shoulder, ceiling, facade, roof, floors=max(1, round((ceiling - shoulder) / 3.78)))
            overview.volume(polygon, base, podium_height, roof, roof)
            overview.volume(setback, podium_height, shoulder, roof, roof)
            overview.volume(crown, shoulder, ceiling, roof, roof)
            if floors >= 50:
                mesh.volume(shrink(crown, 0.35), ceiling - 0.002, ceiling + 3.6, "Mechanical", roof)
        else:
            top = ceiling - 0.8
            mesh.volume(polygon, base, top, facade, roof, pitch=4.4 if reg == BAR else 4.05, floors=floors)
            mesh.volume(polygon, top, ceiling, "Trim" if reg in (BAR, MAD) else roof, roof)
            if reg in (BAR, MAD):
                mesh.volume(shrink(polygon, 0.69), ceiling, ceiling + 0.7, roof, roof)
            overview.volume(polygon, base, ceiling, roof, roof)
        self.add(b["id"], prefix + "_Buildings", mesh, reg, "buildings", ((x0 + x1) / 2, (y0 + y1) / 2, 0), overview=overview,
                 details={"block_id": b["blockId"], "floors": floors, "height_m": h, "architectural_type": b["style"]})

    def vegetation(self):
        bpy = self.bpy
        for variant in range(4):
            b = MeshBuffer()
            b.volume([(math.cos(i * math.tau / 5) * 0.39, math.sin(i * math.tau / 5) * 0.39) for i in range(5)], 0, 4.3, "Trunk", "Trunk")
            lobes = [(0, 0, 5.95, 3.0, 3.95)] if variant == 2 else [(0, 0, 5.6, 3.25, 2.46), (-0.7, 0.45, 7.35, 2.06, 1.69)]
            for ox, oy, z, radius, depth in lobes:
                rings = [[(ox + math.cos(th) * radius * coefficient, oy + math.sin(th) * radius * coefficient, z + depth * dz)
                          for th in ((i + phase) * math.tau / 7 for i in range(7))]
                         for coefficient, dz, phase in [(0.61, -0.69, 0), (1, -0.12, 0.19), (0.75, 0.58, 0.06)]]
                for i in range(7):
                    j = (i + 1) % 7
                    for low, high in zip(rings, rings[1:]):
                        b.face([low[i], low[j], high[j], high[i]], f"Canopy {variant}")
                    b.face([rings[-1][i], rings[-1][j], (ox, oy, z + depth)], "Crown Sun" if i < 3 else f"Canopy {variant}")
            self.tree_meshes[variant] = b.create_mesh(bpy, f"Tree_Prototype_{variant}", self.materials)
        for i, (region, x, y, z, scale, variant) in enumerate(self.world.trees):
            prefix = CITY_NAMES.get(region, "Natural")
            obj = bpy.data.objects.new(f"{prefix}_Tree_{i + 1:04d}", self.tree_meshes[variant])
            obj.location = x, y, z
            obj.scale = (scale,) * 3
            obj.rotation_euler.z = i * 2.399963
            obj["region"] = region
            obj["layer"] = "vegetation"
            self.collections[prefix + "_Vegetation"].objects.link(obj)
            self.tree_objects.append((obj, region, math.floor(x / 425), math.floor(y / 425), variant))

    def cameras_and_lighting(self):
        from mathutils import Vector
        bpy, scene, w = self.bpy, self.scene, self.world
        sky = bpy.data.worlds.new("Daylight")
        sky.use_nodes = True
        sky.node_tree.nodes["Background"].inputs[0].default_value = (*linear_color("#c8dcf1")[:3], 1)
        sky.node_tree.nodes["Background"].inputs[1].default_value = 0.76
        scene.world = sky
        light = bpy.data.lights.new("Sun | Late morning", "SUN")
        light.energy = 2.45
        light.angle = math.radians(9)
        light.color = (1, 0.93, 0.82)
        sun = bpy.data.objects.new(light.name, light)
        sun.rotation_euler = (math.radians(32), math.radians(-23), math.radians(-28))
        self.collections["Lighting"].objects.link(sun)
        ambient = bpy.data.lights.new("Sky | Fill", "SUN")
        ambient.energy = 0.54
        ambient.angle = math.radians(32)
        ambient.color = (0.66, 0.77, 1)
        fill = bpy.data.objects.new(ambient.name, ambient)
        fill.rotation_euler = (math.radians(29), math.radians(32), math.radians(18))
        self.collections["Lighting"].objects.link(fill)

        def camera(key, position, target, scale=None, lens=43):
            data = bpy.data.cameras.new(key)
            data.clip_start = 0.15 if scale is None else 1
            data.clip_end = 30000
            data.lens = lens
            if scale:
                data.type, data.ortho_scale = "ORTHO", scale
            obj = bpy.data.objects.new(key, data)
            obj.location = position
            obj.rotation_euler = (Vector(target) - Vector(position)).to_track_quat('-Z', 'Y').to_euler()
            self.collections["Cameras"].objects.link(obj)
            return obj

        length = w.args.length
        mid = (w.outer + w.edge) / 2
        locations = {x["id"]: x["target"] for x in w.metadata()["locations"]}
        px, py, pz = locations["panorama"]
        park = next(p for p in w.parks if p["type"] == "central")
        x0, y0, x1, y1 = bounds(park["polygon"])
        cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
        diag, _, _, _ = w.diagonal
        world_target = w.metadata()["locations"][0]["target"]
        extended = w.metadata()["dimensions"]["width"]
        span = max(length, extended)
        mid_y = world_target[1]
        rx, ry, _ = next(p["target"] for p in w.metadata()["locations"] if p["id"] == "retiro")
        cameras = [
            camera("01_aerea_territorio", (length * .07, mid_y - span * .50, span * .68), world_target, max(length * 1.12, extended * 1.51)),
            camera("02_cenital_ortografica", (0, mid_y - 0.0001, span), world_target, max(length * 1.07, extended * 1.20)),
            camera("03_isometrica_territorio", (.75 * span, mid_y - .75 * span, .75 * span), world_target, (length + extended) / math.sqrt(2) * 1.08),
            camera("04_barcelona", (-mid + 410, -1470, 1120), (-mid, 80, 4), max(1700, w.ymax * 1.87)),
            camera("05_manhattan", (mid - 740, -1690, 1110), (mid + 80, 130, 64), max(2140, w.ymax * 2.12)),
            camera("06_aerea_carretera", (w.edge * .14, -w.edge * .96, w.edge * .53), (0, 30, 0), w.args.gap * 1.10),
            camera("07_panorama_suelo", (px, py - 8, pz + 2.1), (px + 280, w.axis(px + 280)[1] - 7, pz + 7.6), lens=36),
            camera("08_parque_central", (cx - 520, cy - 740, 640), (cx, cy, 17), max(x1 - x0, y1 - y0) * 1.34),
            camera("09_avinguda_diagonal", (-mid - 470, diag(-mid) - 630, 486), (-mid, diag(-mid), 9), 790),
            camera("10_madrid", (-410, w.madrid_y - 1450, 1430), (0, w.madrid_y + 30, 6), 2120),
            camera("11_retiro", (rx - 340, ry - 435, 375), (rx, ry + 35, 7), 720),
            camera("12_glorieta_madrid", (129, w.madrid_y - 161, 128), (0, w.madrid_y, w.levels[MAD]+2), 225),
        ]
        for key, name, dx, dy, eye, width in [
            ("lake","14_lago_y_montanas",-320,-1270,1460,2130), ("islands","15_islas_y_lanchas",120,-174,162,195),
            ("camp","16_camp_nou",155,-245,189,330), ("bernabeu","17_bernabeu",166,-232,211,329),
            ("university","21_ciudad_universitaria",-130,-187,326,465), ("island","22_isla_y_puente",235,-455,315,695),
            ("lookout","18_parque_mirador",-236,-300,260,500), ("bridge","19_puente_del_rio",164,216,194,465),
        ]:
            x,y,z=locations[key]
            cameras.append(camera(name,(x+dx,y+dy,z+eye),(x,y,z),width))
        pier = next(p for p in w.pois if p["id"] == "GEO-MUELLE-1")
        x,y,z = pier["geometry"][-1]
        cameras.append(camera("23_embarcadero_norte",(x-80,y-102,z+81),(x+19,y+20,z+1),158))
        tunnel = next(p for p in w.pois if p["kind"] == "tunnel")
        track = tunnel["tracks"][0]
        a, b = track[0], track[7]
        cameras.append(camera("20_portal_del_tunel", (a[0]-42,a[1]+15,a[2]+9),(b[0],b[1]+5,b[2]+3),lens=45))
        scene.camera = cameras[0]
        return cameras

    def save(self):
        bpy, scene = self.bpy, self.scene
        from mathutils import Quaternion
        scene.render.engine = "BLENDER_EEVEE"
        scene.render.resolution_x, scene.render.resolution_y = 1400, 800
        scene.render.image_settings.file_format = "PNG"
        scene.view_settings.view_transform = "AgX"
        for screen in bpy.data.screens:
            for area in screen.areas:
                if area.type == "VIEW_3D":
                    space = area.spaces.active
                    space.clip_end = 35000
                    space.region_3d.view_location = self.world.metadata()["locations"][0]["target"]
                    space.region_3d.view_distance = max(self.world.args.length, self.world.metadata()["dimensions"]["width"]) * 1.18
                    space.region_3d.view_rotation = Quaternion((0.91, 0.41, 0.026, 0.057)).normalized()
                    space.region_3d.view_perspective = 'ORTHO'
                    space.shading.color_type = 'MATERIAL'
                    space.overlay.show_floor = False
                    space.overlay.show_axis_x = False
                    space.overlay.show_axis_y = False
        bpy.context.preferences.filepaths.save_version = 0
        target = self.root / "blender" / "smarttraffic.blend"
        target.parent.mkdir(exist_ok=True, parents=True)
        bpy.ops.wm.save_as_mainfile(filepath=str(target), compress=True)

    def export(self):
        bpy = self.bpy
        from io_scene_gltf2.io.exp import meshopt

        target = self.root / "assets" / "models"
        target.mkdir(exist_ok=True, parents=True)
        # Export from a separate scene. The source .blend keeps individually editable IDs.
        working = bpy.data.scenes.new("Web export")
        bpy.context.window.scene = working
        instances = defaultdict(list)
        for i, (original, region, tx, ty, variant) in enumerate(self.tree_objects):
            instances[region, tx, ty, variant].append((i, original))
        meshes = {}
        for (region, layer, tile, lod, weld), buffer in self.batches.items():
            geometry = "__surface" if weld else ""
            name = f"{region}__{layer}__{tile[0]}_{tile[1]}__{lod}{geometry}"
            anchor = (tile[0] * 425 + 212, tile[1] * 425 + 212, 0)
            meshes[region, layer, lod, name] = (buffer.create_mesh(bpy, name, self.materials, anchor, weld), anchor)

        def export_one(name, include, overview=False):
            made = []
            for (region, layer, lod, ident), (mesh, anchor) in meshes.items():
                if not include(region, layer) or lod == ("detailed" if overview else "overview"):
                    continue
                obj = bpy.data.objects.new(ident, mesh)
                obj.location = anchor
                obj["layer"], obj["region"] = layer, region
                working.collection.objects.link(obj)
                made.append(obj)
            for (region, tx, ty, variant), items in instances.items():
                if not include(region, "vegetation"):
                    continue
                parent = bpy.data.objects.new(f"{region}__vegetation__{tx}_{ty}_V{variant}", None)
                parent["layer"], parent["region"] = "vegetation", region
                working.collection.objects.link(parent)
                made.append(parent)
                for i, original in items:
                    if overview and i % 2:
                        continue
                    tree = bpy.data.objects.new(original.name, original.data)
                    tree.parent = parent
                    tree.location, tree.scale, tree.rotation_euler = original.location, original.scale, original.rotation_euler
                    working.collection.objects.link(tree)
                    made.append(tree)
            bpy.context.view_layer.update()
            options = {"export_extras": True, "export_gpu_instances": True, "export_animations": False, "export_format": "GLB",
                       "use_active_scene": True, "export_meshopt_compression_enable": True, "export_loglevel": -1}
            bpy.ops.export_scene.gltf(filepath=str(target / f"{name}.glb"), **options)
            bpy.data.batch_remove(ids=made)

        precision = meshopt.EXP_FILTER_BITS
        # The default 12-bit filter shares the exponent between X, Y and Z.
        # Across 425 m tiles it can collapse centimetre offsets between surfaces.
        meshopt.EXP_FILTER_BITS = 20
        try:
            export_one("world", lambda reg, layer: True)
            export_one("world_overview", lambda reg, layer: True, overview=True)
            export_one("barcelona", lambda reg, layer: reg == BAR)
            export_one("manhattan", lambda reg, layer: reg == MAN)
            export_one("madrid", lambda reg, layer: reg == MAD)
            export_one("highway", lambda reg, layer: reg == RURAL and layer == "roads")
            export_one("landscape", lambda reg, layer: reg == RURAL and layer != "roads")
            export_vehicles(self, working, target)
        finally:
            meshopt.EXP_FILTER_BITS = precision
            bpy.context.window.scene = self.scene
            bpy.data.scenes.remove(working)


def render(bpy, args):
    scene = bpy.context.scene
    scene.render.engine = "CYCLES" if args.engine == "cycles" else "BLENDER_EEVEE"
    if args.engine == "cycles":
        scene.cycles.samples = 12
        scene.cycles.use_denoising = True
        scene.cycles.max_bounces = 4
    else:
        scene.eevee.taa_render_samples = 24
    cameras = sorted((o for o in bpy.data.collections["Cameras"].objects if o.type == "CAMERA"), key=lambda o: o.name)
    dest = args.output / "renders"
    dest.mkdir(exist_ok=True, parents=True)
    for camera in cameras:
        scene.camera = camera
        scene.render.resolution_x = args.render_size
        scene.render.resolution_y = round(args.render_size * (0.92 if camera.name.startswith("02") else 0.62))
        scene.render.resolution_percentage = 100
        scene.render.image_settings.file_format = "PNG"
        scene.render.filepath = str(dest / f"{camera.name}.png")
        print(f"Rendering {camera.name}", flush=True)
        bpy.ops.render.render(write_still=True)
    render_fleet(bpy, dest, args.render_size)


def main():
    args = parse_args()
    if args.renders_only:
        import bpy
        bpy.ops.wm.open_mainfile(filepath=str(args.output / "blender" / "smarttraffic.blend"))
        render(bpy, args)
        return
    world = Territory(args)
    world.build()
    world.write(args.output)
    print(f"Validated {len(world.roads)} road edges, {len(world.nodes)} nodes, {len(world.buildings)} buildings, {len(world.parks)} parks.", flush=True)
    if args.data_only:
        return
    import bpy
    project = BlenderWorld(world, bpy)
    project.setup()
    project.model()
    project.cameras_and_lighting()
    project.save()
    project.export()
    if not args.skip_renders:
        render(bpy, args)


if __name__ == "__main__":
    main()
