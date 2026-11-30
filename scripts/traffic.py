"""Build directed vehicle circuits and reserve conflict-free phases on a common clock."""

import bisect
from collections import defaultdict, deque
import math
import random

from madrid import across, cubic
from world_data import BAR, CODES, MAD, MAN, RURAL, bounds, inside

PERIOD = 360
STEP = 0.2
MODEL_ROWS = [
    ("car", "Automóvil", (4.38, 1.82, 1.48), ["#b13e42", "#326681", "#e7b74e", "#e8e6d9"]),
    ("pickup", "Camioneta", (5.35, 2.02, 1.94), ["#49765c", "#b67c47", "#647783"]),
    ("bus", "Autobús", (11.7, 2.48, 3.18), ["#d2a13b", "#597fa8", "#deefe4"]),
    ("truck", "Camión", (9.65, 2.50, 3.60), ["#d0d7d2", "#885e53", "#38628c"]),
    ("motorcycle", "Motocicleta", (2.20, .83, 1.29), ["#c2594e", "#dcac44", "#476c8d"]),
    ("ambulance", "Ambulancia", (5.75, 2.12, 2.57), ["#eaf0ed", "#f0dc62"]),
    ("fire", "Camión de bomberos", (8.20, 2.44, 3.24), ["#be4547", "#d06439"]),
]


def lengths(points):
    distances = [0.0]
    for a, b in zip(points, points[1:]):
        distances.append(distances[-1] + math.dist(a[:3], b[:3]))
    return distances


def position(points, stations, value):
    i = max(0, min(len(points) - 2, bisect.bisect_right(stations, value) - 1))
    return across(points[i], points[i + 1], (value - stations[i]) / (stations[i + 1] - stations[i]))


def unit(a, b):
    size = math.dist(a[:3], b[:3])
    return tuple((b[i] - a[i]) / size for i in range(3))


def angle_delta(a, b):
    return math.atan2(math.sin(b - a), math.cos(b - a))


def pose(route, elapsed):
    t = elapsed % route["duration"]
    times, points = route["times"], route["points"]
    i = max(0, min(len(points) - 2, bisect.bisect_right(times, t) - 1))
    f = (t - times[i]) / (times[i + 1] - times[i])
    a, b = points[i], points[i + 1]
    return (*across(a[:3], b[:3], f), a[3] + angle_delta(a[3], b[3]) * f)


class RoadIndex:
    def __init__(self, world):
        self.roads = {r["id"]: r for r in world.roads}
        self.nodes = {n["id"]: n for n in world.nodes.values()}
        self.adjacent = defaultdict(list)
        for road in world.roads:
            self.adjacent[road["start"]].append((road["end"], road["id"], False))
            if road["direction"] == "both":
                self.adjacent[road["end"]].append((road["start"], road["id"], True))

    def path(self, start, end, region, accept=lambda road: True, exclude=()):
        parent = {start: None}
        queue = deque([start])
        while queue and end not in parent:
            node = queue.popleft()
            for next_node, ident, back in self.adjacent[node]:
                road = self.roads[ident]
                if next_node in parent or ident in exclude or road["region"] != region or not accept(road):
                    continue
                parent[next_node] = (node, (ident, back))
                queue.append(next_node)
        if end not in parent:
            return []
        route = []
        while end != start:
            end, edge = parent[end]
            route.append(edge)
        return route[::-1]

    def portal_loop(self, portal, incoming):
        region = self.nodes[portal]["region"]
        heading = unit(*incoming["geometry"][-2:])
        origin = self.nodes[portal]["coordinates"]
        candidates = [(sum(a * b for a, b in zip(heading, unit(origin, self.nodes[n]["coordinates"]))), n, ident, back)
                      for n, ident, back in self.adjacent[portal] if self.roads[ident]["region"] == region]
        for _, node, ident, back in sorted(candidates, reverse=True):
            tail = self.path(node, portal, region, exclude=(ident,))
            if len(tail) >= 2:
                return [(ident, back), *tail]
        raise ValueError(f"No urban turnaround at {portal}")

    def polygon_loop(self, region, points, straight):
        locations = {tuple(n["coordinates"]): n["id"] for n in self.nodes.values() if n["region"] == region}
        routes = []
        for a, b in zip(points, points[1:] + points[:1]):
            def follow(road):
                if not straight:
                    return True
                axis = 0 if a[0] == b[0] else 1
                return all(p[axis] == a[axis] for p in road["geometry"])
            edges = self.path(locations[a], locations[b], region, follow)
            assert edges, (region, a, b)
            routes.extend(edges)
        return routes


def fit_turns(index, route):
    segments = []
    for ident, reverse in route:
        road = index.roads[ident]
        assert not reverse or road["direction"] == "both"
        points = road["geometry"][::-1] if reverse else road["geometry"]
        kind = road["type"]
        offset = 1.75 if road["region"] == RURAL else 1.0 if kind == "roundabout" else 2.3
        limit = {"highway": 22, "connector": 13, "avenue": 11, "street": 9.5, "roundabout": 7.2}[kind]
        segments.append((points, lengths(points), offset, limit))

    trim = []
    for i, (p, stations, _, _) in enumerate(segments):
        q, next_stations, _, _ = segments[(i + 1) % len(segments)]
        assert p[-1] == q[0], (route[i], route[(i + 1) % len(route)])
        cosine = sum(a * b for a, b in zip(unit(p[-2], p[-1]), unit(q[0], q[1])))
        trim.append(min(15.0, stations[-1] * 0.33, next_stations[-1] * 0.33) if cosine < 0.94 else 0)

    curve, properties = [], []
    for i, (points, stations, lane, limit) in enumerate(segments):
        start, end = trim[i - 1], stations[-1] - trim[i]
        a = position(points, stations, start)
        b = position(points, stations, end)
        for p in [a, *(p for p, s in zip(points, stations) if start < s < end), b]:
            if curve and math.dist(p[:3], curve[-1]) < 1e-5:
                continue
            curve.append(p)
            properties.append((lane, limit))
        if trim[i]:
            following, following_stations, next_lane, next_limit = segments[(i + 1) % len(segments)]
            d = position(following, following_stations, trim[i])
            hb = unit(position(points, stations, end - 0.25), b)
            hd = unit(d, position(following, following_stations, trim[i] + 0.25))
            handle = trim[i] * .57
            c0 = tuple(v + h * handle for v, h in zip(b, hb))
            c1 = tuple(v - h * handle for v, h in zip(d, hd))
            for j in range(1, 13):
                t = j / 13
                curve.append(cubic(b, c0, c1, d, t))
                properties.append((lane + (next_lane - lane) * t, min(limit, next_limit, 7.2)))

    if math.dist(curve[0], curve[-1]) < 1e-5:
        curve.pop()
        properties.pop()
    shifted = []
    for i, (x, y, z) in enumerate(curve):
        ahead = curve[(i + 1) % len(curve)]
        previous = curve[i - 1]
        d = unit(previous, ahead)
        lane, limit = properties[i]
        shifted.append((x + d[1] * lane, y - d[0] * lane, z + .012, limit))

    source = [*shifted, shifted[0]]
    stations = lengths(source)
    count = max(5, math.ceil(stations[-1] / 1.9))
    points = [position(source, stations, stations[-1] * j / count) for j in range(count)]
    speeds, headings = [], []
    for i, (x, y, _, limit) in enumerate(points):
        a, b = points[i - 1], points[(i + 1) % count]
        approach = math.atan2(y - a[1], x - a[0])
        depart = math.atan2(b[1] - y, b[0] - x)
        curvature = abs(angle_delta(approach, depart)) / max(1e-5, math.dist(a[:3], b[:3]) / 2)
        speeds.append(min(limit, math.sqrt(2.0 / max(.0001, curvature))))
        headings.append(approach + angle_delta(approach, depart) / 2)
    ds = lengths([*points, points[0]])
    for i in list(range(count)) * 2:
        j = (i + 1) % count
        speeds[j] = min(speeds[j], math.sqrt(speeds[i] ** 2 + 2 * 1.55 * (ds[i + 1] - ds[i])))
    for i in list(range(count - 1, -1, -1)) * 2:
        j = (i + 1) % count
        speeds[i] = min(speeds[i], math.sqrt(speeds[j] ** 2 + 2 * 2.0 * (ds[i + 1] - ds[i])))
    times = [0.0]
    vertices = [tuple(round(v, 4) for v in (*p[:3], h)) for p, h in zip(points, headings)]
    for i in range(count):
        times.append(times[-1] + 2 * (ds[i + 1] - ds[i]) / (speeds[i] + speeds[(i + 1) % count]))
    return [*vertices, vertices[0]], times, ds[-1]


class SurfaceIndex:
    def __init__(self, world):
        self.paved = defaultdict(list)
        self.buildings = defaultdict(list)
        for road in world.roads:
            self.register_strips(road["polygon"], road["id"])
        for feature in world.decor:
            if feature["layer"] == "connections":
                if feature.get("shape") == "polygon":
                    self.register(self.paved, feature["polygon"], feature["id"])
                else:
                    self.register_strips(feature["polygon"], feature["id"])
        for item in world.buildings:
            self.register(self.buildings, item["polygon"], item["id"])
        for item in world.parks:
            self.register(self.buildings, item["polygon"], item["id"])

    def register_strips(self, points, ident):
        for i in range(len(points) // 2 - 1):
            self.register(self.paved, [points[i], points[i + 1], points[-i - 2], points[-i - 1]], ident)

    @staticmethod
    def register(index, points, ident):
        x0, y0, x1, y1 = bounds(points)
        for x in range(math.floor(x0 / 32), math.floor(x1 / 32) + 1):
            for y in range(math.floor(y0 / 32), math.floor(y1 / 32) + 1):
                index[x, y].append((points, ident))

    def validate_route(self, route, length, width):
        for i, a in enumerate(route["points"][:-1]):
            b = route["points"][i + 1]
            for f in (0, .5):
                x, y, _ = across(a[:3], b[:3], f)
                heading = a[3] + angle_delta(a[3], b[3]) * f
                c, s = math.cos(heading), math.sin(heading)
                for long, side in [(0, 0), (-length/2, -width/2), (-length/2, width/2), (length/2, -width/2), (length/2, width/2)]:
                    p = (x + long * c - side * s, y + long * s + side * c)
                    key = (math.floor(p[0] / 32), math.floor(p[1] / 32))
                    assert any(inside(p, poly) for poly, _ in self.paved[key]), ("Vehicle outside paved road", route["id"], i, p)
                    assert not any(inside(p, poly) for poly, _ in self.buildings[key]), ("Vehicle intersects building or park", route["id"], i, p)


def layout_routes(world):
    index = RoadIndex(world)
    routes = []

    def add(ident, title, region, edges, models):
        points, times, distance = fit_turns(index, edges)
        cycles = [45, 60, 72, 90, 120, 180, 360]
        duration = PERIOD if region == RURAL else next(v for v in cycles if v >= times[-1] * .95)
        scale = duration / times[-1]
        timetable = [round(t * scale, 5) for t in times]
        timetable[-1] = duration
        speed_max = max(math.dist(a[:3], b[:3]) / (v - u) for a, b, u, v in zip(points, points[1:], timetable, timetable[1:]))
        routes.append({"id": ident, "name": title, "region": region, "roadUses": [{"id": r, "reverse": back} for r, back in edges],
                       "length": round(distance, 2), "duration": duration, "maxSpeedMps": round(speed_max + .001, 3),
                       "points": points, "times": timetable, "models": models})

    for corridor, models in zip(world.corridors, [
            ["bus", "car", "pickup", "motorcycle", "car", "truck", "car", "ambulance", "pickup", "car"],
            ["truck", "car", "motorcycle", "pickup", "car", "bus", "car", "pickup"],
            ["bus", "car", "motorcycle", "fire", "pickup", "car", "ambulance", "car"],
    ]):
        f = [(ident, False) for ident in corridor["forward"]]
        r = [(ident, False) for ident in corridor["reverse"]]
        a, b = corridor["portals"]
        turnaround = ([(ident, False) for ident in corridor["southernLoop"]] if "southernLoop" in corridor
                      else index.portal_loop(b, index.roads[f[-1][0]]))
        add(f"RT-{corridor['id']}", corridor["name"], RURAL, f + turnaround + r + index.portal_loop(a, index.roads[r[-1][0]]), models)

    for region, label, left, right, cols, rows, polygons in [
        (BAR, "Barcelona", -world.outer, -world.edge, 16, 16, [(4, 11, 6, 13), (1, 2, 3, 4)]),
        (MAN, "Manhattan", world.edge, world.outer, 8, 18, [(1, 5, 3, 7), (6, 12, 7, 15)]),
    ]:
        for i, (a, b, c, d) in enumerate(polygons, 1):
            def p(x, y):
                return round(left + (right - left) * x / cols, 3), round(-world.ymax + 2 * world.ymax * y / rows, 3), world.levels[region] + .34
            corners = [p(a,b), p(c,b), p(c,d), p(a,d)]
            add(f"RT-{CODES[region]}-U{i}", f"Circuito urbano de {label} {i}", region, index.polygon_loop(region, corners, True),
                ["car", "motorcycle", "pickup", "ambulance", "car"] if i == 1 else ["pickup", "car", "car", "motorcycle"])
    add("RT-MAD-CENTRO", "Glorieta de la Villa", MAD, [(ident, False) for ident in world.madrid_circle], ["car", "motorcycle", "pickup", "car", "ambulance"])
    add("RT-MAD-RONDAS", "Rondas de Madrid", MAD, index.polygon_loop(MAD, world.madrid_short_loop, False), ["car", "motorcycle", "pickup", "car", "car"])
    for region, label, xs, nx, ny, districts in [
        (BAR, "Barcelona", (-world.outer,-world.edge), 16,16, [(1,12,3,15),(8,9,10,11),(11,1,13,3),(11,12,14,15)]),
        (MAN, "Manhattan", (world.edge,world.outer), 8,18, [(1,13,2,16),(5,2,7,4),(2,8,3,10),(6,8,7,10)])]:
        for i,(l,b,r,t) in enumerate(districts,3):
            corners = [(round(xs[0]+(xs[1]-xs[0])*x/nx,3),round(-world.ymax+2*world.ymax*y/ny,3),world.levels[region]+.34)
                       for x,y in [(l,b),(r,b),(r,t),(l,t)]]
            add(f"RT-{CODES[region]}-U{i}", f"Circuito urbano de {label} {i}", region,index.polygon_loop(region,corners,True),
                ["car","pickup","bus","car","motorcycle","car","ambulance","car"])
    for i,district in enumerate(world.madrid_districts,1):
        add(f"RT-MAD-BARRIO{i}",f"Circuito de distrito {i}", MAD,index.polygon_loop(MAD,district,False),
            ["car","pickup","motorcycle","car","ambulance","car","car"])
    return routes


def reserve_fleet(routes, models, seed):
    rng = random.Random(seed + 2209)
    try:
        import numpy as np
    except ImportError:
        np = None
    fleet = []
    frames = round(PERIOD / STEP)
    accepted = []
    min_margin = float("inf")
    # A first pass retains the identities of the original fleet. Infill uses spare phases.
    schedules = [(r,r.pop("models"),False) for r in routes]
    schedules += [(r, (["car","pickup","motorcycle","car"] * (5 if r["region"]==RURAL else 2)), True)
                  for r,_,_ in schedules if r["id"] != "RT-MAD-CENTRO"]
    for route, lineup, infill in schedules:
        if np is not None:
            positions = np.array(route["points"])[:,:2]
            times = np.array(route["times"])
            clock = np.arange(frames)*STEP
        for i, kind in enumerate(lineup):
            model = models[kind]
            radius = math.hypot(model["length"], model["width"]) / 2
            baseline = (i + (.5 if infill else 0)) * route["duration"] / len(lineup)
            phase_choices = [baseline, *(rng.random() * route["duration"] for _ in range(112))]
            for phase in phase_choices:
                phase = round(phase % route["duration"], 4)
                if np is not None:
                    t = (clock+phase) % route["duration"]
                    samples = np.column_stack([np.interp(t,times,positions[:,k]) for k in range(2)])
                    bounds_a = (*samples.min(axis=0),*samples.max(axis=0))
                else:
                    samples = [pose(route, step * STEP + phase)[:2] for step in range(frames)]
                    bounds_a = bounds(samples)
                margin = float("inf")
                for earlier, earlier_radius, max_speed, bounds_b in accepted:
                    safe = radius + earlier_radius + .35 + STEP / 2 * (route["maxSpeedMps"] + max_speed)
                    if bounds_a[0] > bounds_b[2] + safe or bounds_b[0] > bounds_a[2] + safe or bounds_a[1] > bounds_b[3] + safe or bounds_b[1] > bounds_a[3] + safe:
                        continue
                    if np is not None:
                        delta = samples-earlier
                        closest = np.einsum("ij,ij->i",delta,delta).min()
                    else:
                        closest = min((x - a) ** 2 + (y - b) ** 2 for (x, y), (a, b) in zip(samples, earlier))
                    if closest <= safe ** 2:
                        break
                    margin = min(margin, math.sqrt(closest) - safe)
                else:
                    min_margin = min(min_margin, margin)
                    accepted.append((samples, radius, route["maxSpeedMps"], bounds_a))
                    fleet.append({"id": f"VEH-{len(fleet) + 1:03d}", "model": kind, "routeId": route["id"], "phase": phase,
                                  "color": model["colors"][(i + len(fleet) // 2) % len(model["colors"])]})
                    break
            else:
                if infill:
                    continue
                raise ValueError(f"Unable to reserve vehicle {i + 1} of {route['id']}")
    return fleet, min_margin


def build_traffic(world):
    models = {k: {"id": k, "name": name, "length": l, "width": w, "height": h, "colors": colors, "asset": f"vehicle_{k}.glb"}
              for k, name, (l, w, h), colors in MODEL_ROWS}
    routes = layout_routes(world)
    pavement = SurfaceIndex(world)
    for route in routes:
        dimensions = [models[k] for k in route["models"]]
        pavement.validate_route(route, max(v["length"] for v in dimensions), max(v["width"] for v in dimensions))
    fleet, margin = reserve_fleet(routes, models, world.args.seed)
    return {"cycleSeconds": PERIOD, "models": list(models.values()), "routes": routes, "vehicles": fleet,
            "validation": {"directedClosedLoops": len(routes), "pavementAndBuildingChecks": "passed", "conflictSampleSeconds": STEP,
                           "checkedConflictSamples": round(PERIOD / STEP), "minimumReservedMarginM": round(margin, 3)}}
