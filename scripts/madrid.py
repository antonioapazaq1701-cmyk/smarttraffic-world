"""Southern city, regional roads and the extension of the shared metric terrain."""

import math
from bisect import bisect_right

from world_data import BAR, MAD, MAN, RURAL, area, bounds, clip, deck, distance_segment, ease, offset, ribbon, rounded, shrink


def xy(x, y, z=0.34):
    return tuple(round(v, 3) for v in (x, y, z))


def circle(center, radius, values):
    return [xy(center[0] + radius * math.cos(t), center[1] + radius * math.sin(t)) for t in values]


def roundabout_deck(center, radius, angles, width):
    return circle(center, radius + width / 2, angles) + circle(center, radius - width / 2, angles)[::-1]


def inset(polygon, setbacks):
    polygon = [point[:2] for point in polygon]
    if area(polygon) < 0:
        polygon = polygon[::-1]
        setbacks = setbacks[-2::-1] + setbacks[-1:]
    result = polygon
    for (ax, ay, *_), (bx, by, *_), distance in zip(polygon, polygon[1:] + polygon[:1], setbacks):
        length = math.hypot(bx - ax, by - ay)
        result = clip(result, lambda x, y: ((bx - ax) * (y - ay) - (by - ay) * (x - ax)) / length - distance)
    return rounded(result)


def across(a, b, t):
    return tuple(a[i] + t * (b[i] - a[i]) for i in range(len(a)))


def lay_city(world):
    cy = world.madrid_y
    angles = [0, 21, 45, 66, 88, 116, 139, 159, 180, 204, 228, 250, 270, 292, 313, 337]
    n = len(angles)
    radians = [math.radians(a) for a in angles]
    radii = [175, 295, 418, 545, 665, 803, 952]
    rings = []
    for j, radius in enumerate(radii):
        row = []
        for i, t in enumerate(radians):
            r = radius * (1 + 0.046 * math.sin(t * 3 + 0.41 * j) + 0.034 * math.cos(t * 5 - 0.23 * j))
            angle = t + 0.045 * math.sin(i * 1.6 + j * 0.81)
            row.append(xy(math.cos(angle) * r, cy + math.sin(angle) * r))
        rings.append(row)
    urban = [(x * 1.055, cy + (y - cy) * 1.055) for x, y, _ in rings[-1]]
    region_polygon = [(x * 1.16, cy + (y - cy) * 1.16) for x, y, _ in rings[-1]]
    world.regions.append({"id": MAD, "name": "Madrid", "bounds": bounds(region_polygon), "polygon": rounded(region_polygon),
                          "urbanBounds": bounds(urban), "urbanPolygon": rounded(urban)})
    avenues = {0: "Calle de Alcalá", 2: "Paseo de Recoletos", 4: "Paseo de la Castellana", 6: "Avenida de Moncloa",
               8: "Cuesta de San Vicente", 12: "Paseo de las Delicias"}
    radial_width = lambda i: 24 if i in avenues else 16
    ring_width = lambda j: 23 if j in (1, 3, 6) else 16
    reserved = {14, 15}
    inner = circle((0, cy), 47, radians)
    world.madrid_circle = []
    world.madrid_short_loop = [rings[1][8], rings[1][9], rings[2][9], rings[2][8]]
    world.madrid_districts = [[rings[a][b], rings[a][d], rings[c][d], rings[c][b]]
                              for a,b,c,d in [(3,1,4,2),(4,8,5,9),(5,11,6,12),(3,4,4,5)]]
    for i in range(n):
        k = (i + 1) % n
        theta0, theta1 = radians[i], radians[k] if k else math.tau
        arc_angles = [theta0 + (theta1 - theta0) * s / 9 for s in range(10)]
        arc = circle((0, cy), 47, arc_angles)
        world.road(MAD, arc, 11, 2, "roundabout", "Glorieta de la Villa", "counterclockwise", ident=f"MAD-G-C{i + 1:02d}")
        world.roads[-1]["polygon"] = roundabout_deck((0, cy), 47, arc_angles, 11)
        world.madrid_circle.append(world.roads[-1]["id"])
        world.road(MAD, [inner[i], rings[0][i]], radial_width(i), 4 if i in avenues else 2, "avenue" if i in avenues else "street",
                   avenues.get(i, f"Calle del Barrio {i + 1:02d}"))
        for j, row in enumerate(rings):
            if not (j in (4, 5) and i in reserved):
                world.road(MAD, [row[i], row[k]], ring_width(j), 2, "avenue" if ring_width(j) > 20 else "street", f"Ronda {j + 1:02d}")
            if j < len(rings) - 1 and not (i == 15 and j >= 3):
                world.road(MAD, [row[i], rings[j + 1][i]], radial_width(i), 4 if i in avenues else 2,
                           "avenue" if i in avenues else "street", avenues.get(i, f"Calle del Barrio {i + 1:02d}"))

    # Three sides of the reserved eastern sector surround the garden. Its southern edge stays inside the street grid.
    park_corners = [rings[3][14], rings[6][14], rings[6][0], rings[3][0]]
    retiro = inset(park_corners, [17, 19, 17, 75])
    world.blocks.append({"id": "MAD-B-RETIRO", "region": MAD, "polygon": retiro})
    world.park(MAD, retiro, "retreat", "Parque del Retiro", "MAD-B-RETIRO")

    for j, row in enumerate([inner, *rings[:-1]]):
        outer = rings[j]
        for i in range(n):
            if j >= 4 and i in reserved:
                continue
            k = (i + 1) % n
            setbacks = [radial_width(i) / 2 + 3.4, ring_width(j) / 2 + 3.4, radial_width(k) / 2 + 3.4,
                        (14 if j == 0 else ring_width(j - 1) / 2 + 3.4)]
            polygon = inset([row[i], outer[i], outer[k], row[k]], setbacks)
            if abs(area(polygon)) < 650:
                continue
            ident = f"MAD-B{j + 1:02d}{i + 1:02d}"
            world.blocks.append({"id": ident, "region": MAD, "polygon": polygon})
            if (j == 0 and i in (0, 4, 8, 11)) or (j * 9 + i * 5) % 23 == 6:
                plazas = {(0, 0): "Plaza Mayor", (0, 4): "Plaza de Oriente", (0, 8): "Plaza de España", (0, 11): "Plaza de Lavapiés"}
                world.park(MAD, rounded(shrink(polygon, 0.92)), "plaza" if j < 3 else "park", plazas.get((j, i), f"Jardín de la Ronda {i + 1:02d}"), ident)
                continue
            develop_block(world, polygon, ident, i, j)

    # The two outer portals are true one-way rotary roads, with a separate urban spur.
    world.madrid_portals = {}
    for region, index, suffix in [(BAR, 6, "O"), (MAN, 2, "E")]:
        urban_end = rings[-1][index]
        angle = math.atan2(urban_end[1] - cy, urban_end[0])
        center = (urban_end[0] + 82 * math.cos(angle), urban_end[1] + 82 * math.sin(angle))
        points = circle(center, 30, [angle + math.tau * j / 64 for j in range(64)])
        portal = world.node(MAD, points[0], "urban_access")
        loop = []
        for j in range(4):
            chain = [points[s % 64] for s in range(j * 16, j * 16 + 17)]
            ident = f"MAD-G-{suffix}{j + 1}"
            world.road(MAD, chain, 12, 2, "roundabout", f"Glorieta {'de Moncloa' if region == BAR else 'de Alcalá'}", "counterclockwise", ident=ident)
            world.roads[-1]["polygon"] = roundabout_deck(center, 30, [angle + math.tau * s / 64 for s in range(j * 16, j * 16 + 17)], 12)
            loop.append(ident)
        world.road(MAD, [points[32], urban_end], 24, 4, "avenue", f"Acceso {'Moncloa' if region == BAR else 'Alcalá'}")
        world.madrid_portals[region] = (portal, points[0], angle, loop)

    for index, (center, radius) in enumerate([((0, cy), 38), *[((p[1][0] - 30 * math.cos(p[2]), p[1][1] - 30 * math.sin(p[2])), 22) for p in world.madrid_portals.values()]]):
        ident = f"MAD-PLAZA-GLORIETA-{index + 1}"
        polygon = [(x, y) for x, y, _ in circle(center, radius, [math.tau * j / 28 for j in range(28)])]
        world.parks.append({"id": ident, "region": MAD, "type": "plaza", "name": "Plaza ajardinada", "polygon": polygon,
                            "area": round(abs(area(polygon)), 1), "paths": [], "water": [], "blockId": ident})
        world.blocks.append({"id": ident + "-B", "region": MAD, "polygon": polygon})
        world.parks[-1]["blockId"] = ident + "-B"


def develop_block(world, polygon, ident, sector, ring):
    # Inset quadrilaterals generate continuous classical blocks with planted patios.
    if len(polygon) != 4:
        footprint = shrink(polygon, 0.73)
        world.building(MAD, ident + "-E1", footprint, ident, 4, 3.65, "Residencial clásico madrileño", sector % 7)
        return
    garden = shrink(polygon, 0.48)
    modern = ring >= 4 and sector in (3, 4, 5, 10, 11) and (sector + ring) % 3 != 0
    for i in range(4):
        if world.rng.random() > world.args.density:
            continue
        j = (i + 1) % 4
        a, b, c, d = [polygon[i], polygon[j], garden[j], garden[i]]
        width = math.dist(a, b)
        slots = 2 if width > 70 else 1
        for slot in range(slots):
            t, u = (slot + 0.025) / slots, (slot + 0.975) / slots
            lot = shrink([across(a, b, t), across(a, b, u), across(d, c, u), across(d, c, t)], 0.87 if modern else 0.95)
            if modern:
                lot = shrink(lot, 0.81)
            floors = world.rng.randint(7, 17) if modern else world.rng.randint(3, 7)
            label = "Oficinas contemporáneas de Madrid" if modern else "Residencial clásico madrileño"
            world.building(MAD, f"{ident}-E{i + 1}{chr(65 + slot)}", lot, ident, floors, 3.65, label, world.rng.randrange(7))
    for t in (0.28, 0.72):
        x, y = across(across(garden[0], garden[1], t), across(garden[3], garden[2], t), 0.50)
        world.tree(MAD, x, y, 0.53, world.rng.uniform(0.68, 0.92))


def cubic(a, b, c, d, t):
    return tuple((1 - t) ** 3 * a[k] + 3 * (1 - t) ** 2 * t * b[k] + 3 * (1 - t) * t * t * c[k] + t ** 3 * d[k] for k in range(3))


def southern_highways(world, grids):
    world.south_axes = []
    for region, code, title in [(BAR, "BM", "Barcelona–Madrid"), (MAN, "MM", "Manhattan–Madrid")]:
        xs, ys, _, _ = grids[region]
        x = xs[(len(xs) - 1) // 2]
        a = xy(x, ys[0])
        node_a = world.node(region, a, "urban_access")
        node_b, d, angle, loop = world.madrid_portals[region]
        tangent_out = (math.cos(angle), math.sin(angle))
        b = xy(x, a[1] - 625)
        c = xy(d[0] + tangent_out[0] * 420, d[1] + tangent_out[1] * 420)
        axis = [cubic(a, b, c, d, j / 168) for j in range(169)]
        world.south_axes.append(axis)
        directions = {}
        core, connections = axis[12:-12], (axis[:13], axis[-13:])
        for sign, label in ((-1, "S"), (1, "N")):
            along = offset(axis, sign * 6.1)
            segments = []
            for start, stop in [(0, 12), (12, 48), (48, 84), (84, 120), (120, 156), (156, 168)]:
                section = list(along[start:stop + 1])
                if start == 0 or stop == 168:
                    for j in range(len(section)):
                        t = j / 12 if start == 0 else (12 - j) / 12
                        section[j] = across(axis[start + j], section[j], ease(t))
                    section[0 if start == 0 else -1] = a if start == 0 else d
                segments.append(section)
            chain = [*segments[0], *(p for part in segments[1:] for p in part[1:])]
            if label == "N":
                chain.reverse()
            cuts = [0, 12, 48, 84, 120, 156, 168]
            left, right = ribbon(chain, 7)
            identifiers = []
            for j, (start, stop) in enumerate(zip(cuts, cuts[1:])):
                first, last = (node_a, node_b) if label == "S" else (node_b, node_a)
                r_id = f"INT-{code}-{label}{j + 1:02d}"
                kind = "connector" if j in (0, 5) else "highway"
                world.road(RURAL, chain[start:stop + 1], 7, 2, kind, f"Carretera {title}", "southbound" if label == "S" else "northbound",
                           first if j == 0 else None, last if j == 5 else None, r_id)
                road = world.roads[-1]
                road.update(corridor=code, destination=MAD if label == "S" else region, origin=region if label == "S" else MAD)
                road["polygon"] = rounded(right[start:stop + 1] + left[start:stop + 1][::-1])
                identifiers.append(r_id)
            shoulder = offset(chain[12:-12], -4.5)
            world.decor.append({"id": f"INT-{code}-SHOULDER-{label}", "layer": "shoulders", "polygon": deck(shoulder, 2)})
            directions[label] = identifiers
        station = (84 if region == BAR else 48) - 12
        # Open the median at the scenic-road junction while preserving both carriageways.
        for suffix,section in [("", core[:station]),("-SUR",core[station+2:])]:
            world.decor.append({"id": f"INT-{code}-MEDIAN{suffix}", "layer":"median","polygon":deck(section,5.2)})
        portal_disk = [p[:2] for p in circle(d, 19, [math.tau * i / 32 for i in range(32)])]
        portal_apron = [(*p, .337) for p in clip(portal_disk, lambda x, y: (x-d[0]) * tangent_out[0] + (y-d[1]) * tangent_out[1] + 4.5)]
        world.decor.append({"id": f"INT-{code}-ROTARY-APRON", "layer": "connections", "polygon": portal_apron, "shape": "polygon"})
        # Asphalt fans physically join the two branches at each urban portal.
        for j, segment in enumerate(connections):
            for side in (-1, 1):
                inner = offset(segment, side * 3.42)
                outer = offset(segment, side * 12)
                rows = []
                for i in range(len(segment)):
                    t = i / 12 if j == 0 else (12 - i) / 12
                    shift = side * 6.1 * ease(t)
                    middle = offset(axis, shift)[i if j == 0 else 156 + i]
                    dx, dy = middle[0] - segment[i][0], middle[1] - segment[i][1]
                    e = across(inner[i], outer[i], (1 - t) ** 3)
                    rows.append(((inner[i][0] + dx, inner[i][1] + dy, 0.338), (e[0] + dx, e[1] + dy, 0.338)))
                world.decor.append({"id": f"INT-{code}-FAN-{j}-{side:+}", "layer": "connections", "polygon": rounded([v[0] for v in rows] + [v[1] for v in rows[::-1]])})
        world.corridors.append({"id": code, "name": title, "regions": [region, MAD], "portals": [node_a, node_b],
                                "forward": directions["S"], "reverse": directions["N"], "southernLoop": loop})


def southern_terrain(world):
    rows, cols = 76, 144
    north = -world.args.width / 2
    depth = north - world.south
    end_width = min(world.half * 0.88, max(1160, world.half * 0.52))
    y_values = [world.south + depth * j / rows for j in range(rows + 1)]
    widths = [end_width + (world.half - end_width) * j / rows for j in range(rows + 1)]
    segments = [(a, b) for axis in world.south_axes for a, b in zip(axis[::3], axis[3::3])]

    def elevation(x, y):
        if y >= north - 0.0001:
            return world.elevation(x, north)
        ny = abs(y - world.madrid_y)
        city = math.hypot(x, ny)
        shore = ease((north - y) / 210)
        old = world.elevation(x, north) * (1 - shore)
        margin = min(distance_segment((x, y), a, b) for a, b in segments) if -2290 - (world.args.width - 2500) / 2 < y else 260
        separation = ease((margin - 68) / 120) * ease((city - 1150) / 200)
        hills = max(0, 18 + 13 * math.sin(x / 251 + y / 147) + 11 * math.cos(y / 201 - x / 234))
        return old + shore * separation * hills

    def row(j):
        y, width = y_values[j], widths[j]
        return [(x, y, round(elevation(x, y), 3)) for i in range(cols + 1) for x in [width * (2 * i / cols - 1)]]

    low = row(0)
    start = len(world.terrain)
    for j in range(rows):
        high = row(j + 1)
        for i in range(cols):
            a, b, c, d = low[i], low[i + 1], high[i + 1], high[i]
            for face in ((a, b, c), (a, c, d)):
                x, y, z = (sum(v[k] for v in face) / 3 for k in range(3))
                tone = min(6, max(0, round(1.55 + z / 18 + math.sin(x / 240 + y / 200) * 0.7)))
                world.terrain.append((tone, face))
        low = high

    def southern_height(x, y):
        j = max(0, min(rows - 1, bisect_right(y_values, y) - 1))
        fy = (y - y_values[j]) / (y_values[j + 1] - y_values[j])
        width = widths[j] + (widths[j + 1] - widths[j]) * fy
        u = (x / width + 1) * cols / 2
        i = min(cols - 1, max(0, math.floor(u)))
        a, b, c = world.terrain[start + 2 * (cols * j + i)][1]
        d = world.terrain[start + 2 * (cols * j + i) + 1][1][-1]
        if x >= a[0] + (c[0] - a[0]) * fy:
            fx = (x - (a[0] + (c[0] - a[0]) * fy)) / (b[0] - a[0])
            return (1 - fx - fy) * a[2] + fx * b[2] + fy * c[2]
        fx = (x - (a[0] + (d[0] - a[0]) * fy)) / (c[0] - d[0])
        return (1 - fy) * a[2] + fx * c[2] + (fy - fx) * d[2]

    world.southern_height = southern_height
    for cx, oy, rx, ry, count in [(-550, -310, 270, 180, 185), (530, -355, 270, 165, 180),
                                  (-1625, -1000, 270, 185, 230), (1640, -945, 300, 220, 220), (0, -710, 250, 190, 95)]:
        for _ in range(count):
            theta = world.rng.random() * math.tau
            r = world.rng.random() ** 0.6
            x, y = cx + r * rx * math.cos(theta), north + oy + r * ry * math.sin(theta)
            if y < world.south or math.hypot(x, y - world.madrid_y) < 1135:
                continue
            if any(distance_segment((x, y), a, b) < 39 for a, b in segments):
                continue
            world.tree(RURAL, x, y, southern_height(x, y) - 0.07, world.rng.uniform(0.8, 1.85))
    world.outline = [(-world.half, north), (-end_width, world.south), (end_width, world.south), (world.half, north),
                     (world.half, -north), (-world.half, -north)]
    regional = {r["id"]: r for r in world.regions}
    outside = regional[RURAL]
    outside["coverage"] = [{"outer": outside["polygon"], "holes": []}, {"outer": world.outline[:4], "holes": [regional[MAD]["polygon"]]}]
