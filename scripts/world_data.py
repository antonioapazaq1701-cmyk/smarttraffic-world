"""Metric geometry shared by the Blender scene, cadastral data and vector map."""

import json
import math
import random
from collections import defaultdict, deque

BAR, MAN, MAD, RURAL = "CITY_BARCELONA", "CITY_MANHATTAN", "CITY_MADRID", "INTERURBAN_ZONE"
CODES = {BAR: "BCN", MAN: "MHT", MAD: "MAD", RURAL: "INT"}
TERRAIN_COLORS = ["#c2cd9e", "#bac698", "#aebd8c", "#a4b584", "#94a679", "#879d70", "#b9c18b", "#8c9671", "#a59c80"]
BAR_COLORS = ["#d4a37d", "#ba8161", "#ddbd92", "#c99577", "#e5cbb0", "#cc9c87", "#c0b5a1"]
MAN_COLORS = ["#7d979a", "#667d87", "#a2aeab", "#c3b7a8", "#9a8e85", "#7e898c", "#9bb4b5"]
MAD_COLORS = ["#c49165", "#c4a47d", "#d8b589", "#a96656", "#d6be9e", "#a49278", "#b5aaa0"]
CITY_COLORS = {BAR: BAR_COLORS, MAN: MAN_COLORS, MAD: MAD_COLORS}


def rect(x0, y0, x1, y1):
    return [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]


def bounds(polygon):
    return min(p[0] for p in polygon), min(p[1] for p in polygon), max(p[0] for p in polygon), max(p[1] for p in polygon)


def area(polygon):
    return sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(polygon, polygon[1:] + polygon[:1])) / 2


def clip(polygon, distance):
    if not polygon:
        return []
    result = []
    for a, b in zip(polygon, polygon[1:] + polygon[:1]):
        da, db = distance(*a), distance(*b)
        if (da < 0) != (db < 0):
            f = da / (da - db)
            result.append((a[0] + f * (b[0] - a[0]), a[1] + f * (b[1] - a[1])))
        if db >= 0:
            result.append(b)
    return result


def cut_rect(polygon, x0, y0, x1, y1):
    for fn in (lambda x, y: x - x0, lambda x, y: y - y0, lambda x, y: x1 - x, lambda x, y: y1 - y):
        polygon = clip(polygon, fn)
    return polygon


def shrink(polygon, factor):
    x, y = (sum(p[i] for p in polygon) / len(polygon) for i in range(2))
    return [(x + (px - x) * factor, y + (py - y) * factor) for px, py in polygon]


def rounded(polygon):
    result = []
    for point in polygon:
        point = tuple(round(n, 3) for n in point)
        if not result or point != result[-1]:
            result.append(point)
    return result[:-1] if len(result) > 1 and result[0] == result[-1] else result


def ease(value):
    t = max(0, min(1, value))
    return t * t * (3 - 2 * t)


def ribbon(points, width):
    """Offset a 3D centerline in its XY plane, retaining the station grade."""
    left, right = [], []
    for i, (x, y, z) in enumerate(points):
        a, b = points[max(0, i - 1)], points[min(i + 1, len(points) - 1)]
        dx, dy = b[0] - a[0], b[1] - a[1]
        s = width / (2 * math.hypot(dx, dy))
        left.append((x - dy * s, y + dx * s, z))
        right.append((x + dy * s, y - dx * s, z))
    return left, right


def offset(points, amount):
    return ribbon(points, 2 * amount)[0]


def deck(points, width):
    left, right = ribbon(points, width)
    return rounded(right + left[::-1])


def distance_segment(p, a, b):
    dx, dy = b[0] - a[0], b[1] - a[1]
    length = dx * dx + dy * dy
    t = max(0, min(1, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / length)) if length else 0
    return math.hypot(p[0] - a[0] - t * dx, p[1] - a[1] - t * dy)


def inside(point, polygon, tolerance=0.0001):
    sign = 1 if area(polygon) > 0 else -1
    x, y = point[:2]
    return all(sign * ((b[0] - a[0]) * (y - a[1]) - (b[1] - a[1]) * (x - a[0])) >= -tolerance
               for a, b in zip(polygon, polygon[1:] + polygon[:1]))


def convex_overlap(a, b):
    if area(b) < 0:
        b = b[::-1]
    for p, q in zip(b, b[1:] + b[:1]):
        a = clip(a, lambda x, y: (q[0] - p[0]) * (y - p[1]) - (q[1] - p[1]) * (x - p[0]))
    return abs(area(a)) > 0.02


class Territory:
    def __init__(self, args):
        self.args = args
        self.rng = random.Random(args.seed)
        self.half = args.length / 2
        self.edge = args.gap / 2
        self.outer = self.half - 80
        self.ymax = min(args.city_depth / 2, args.width / 2 - 75)
        self.madrid_y = -args.width / 2 - 1500
        self.south = self.madrid_y - 1240
        self.nodes = {}
        self.roads = []
        self.blocks = []
        self.buildings = []
        self.parks = []
        self.trees = []
        self.decor = []
        self.terrain = []
        self.endpoints = {}
        self.corridors = []
        self.regions = [
            {"id": BAR, "name": "Barcelona", "bounds": [-self.half, -args.width / 2, -self.edge, args.width / 2], "urbanBounds": [-self.outer, -self.ymax, -self.edge, self.ymax]},
            {"id": RURAL, "name": "Corredor interurbano", "bounds": [-self.edge, -args.width / 2, self.edge, args.width / 2]},
            {"id": MAN, "name": "Manhattan", "bounds": [self.edge, -args.width / 2, self.half, args.width / 2], "urbanBounds": [self.edge, -self.ymax, self.outer, self.ymax]},
        ]
        for region in self.regions:
            region["polygon"] = rect(*region["bounds"])

    def grade(self, x):
        t = (x + self.edge) / (2 * self.edge)
        return 8 * math.sin(math.pi * t) ** 2 * (0.72 + 0.28 * math.cos(math.tau * t)) if 0 <= t <= 1 else 0

    def axis(self, x):
        t = (x + self.edge) / (2 * self.edge)
        envelope = ease((t - 0.07) / 0.2) * ease((0.93 - t) / 0.2)
        y = envelope * (103 * math.sin(t * math.tau) + 60 * math.sin(t * math.pi)) * self.edge / 1000
        return x, y, self.grade(x) + 0.34

    def elevation(self, x, y):
        fade = ease((self.edge - abs(x)) / 280)
        clearance = ease((abs(y - self.axis(x)[1]) - 44) / 145)
        phase = x / 189 + y / 271
        relief = (15 + 8 * math.sin(phase) + 6 * math.cos(y / 211 - x / 337))
        for cx, cy, h, spread in [(-0.52, 590, 72, 320), (0.56, -580, 67, 420), (0.44, 810, 46, 350), (-0.64, -830, 48, 330)]:
            relief += h * math.exp(-((x - cx * self.edge) ** 2 + (y - cy) ** 2) / spread ** 2)
        return self.grade(x) + clearance * fade * relief

    def node(self, region, point, kind="intersection"):
        p = tuple(round(n, 3) for n in point)
        key = (region, *p)
        if key not in self.nodes:
            code = CODES[region]
            self.nodes[key] = {"id": f"{code}-N{len(self.nodes) + 1:04d}", "region": region, "coordinates": p, "type": kind}
        elif kind != "intersection":
            self.nodes[key]["type"] = kind
        return self.nodes[key]["id"]

    def road(self, region, points, width, lanes, kind, name, travel="both", start=None, end=None, ident=None):
        points = rounded(points)
        code = CODES[region]
        feature = {"id": ident or f"{code}-V{len(self.roads) + 1:04d}", "region": region,
                   "start": start or self.node(region, points[0]), "end": end or self.node(region, points[-1]),
                   "geometry": points, "polygon": deck(points, width),
                   "length": round(sum(math.dist(a, b) for a, b in zip(points, points[1:])), 3),
                   "width": width, "lanes": lanes, "type": kind, "name": name, "direction": travel}
        self.roads.append(feature)

    def city_roads(self, region):
        bar = region == BAR
        x0, x1 = (-self.outer, -self.edge) if bar else (self.edge, self.outer)
        nx, ny = (16, 16) if bar else (8, 18)
        xs = [round(x0 + (x1 - x0) * i / nx, 3) for i in range(nx + 1)]
        ys = [round(-self.ymax + 2 * self.ymax * j / ny, 3) for j in range(ny + 1)]
        middle = ny // 2
        diag_y0 = -self.ymax * 0.603
        diag_slope = (self.ymax * 0.645 - diag_y0) / (x1 - x0)
        def diag(x):
            return diag_y0 + (x - x0) * diag_slope

        def x_width(i):
            return (24 if i in (4, 8, 12) else 15) if bar else (29 if i in (0, 2, 4, 6, 8) else 23)

        def y_width(j):
            return 26 if j == middle else (22 if j % 4 == 0 else (15 if bar else 14))

        diagonal_knots = set()
        for j, y in enumerate(ys):
            for i, (a, b) in enumerate(zip(xs, xs[1:])):
                if not bar and 3 <= i < 5 and 11 < j < 17:
                    continue
                cross = round(x0 + (y - diag_y0) / diag_slope, 3)
                points = [a, cross, b] if bar and a < cross < b else [a, b]
                if len(points) == 3:
                    diagonal_knots.add((cross, y, 0.34))
                name = ("Passeig del Llevant" if bar else "Avenida Hudson") if j == middle else f"{'Carrer' if bar else 'Calle'} {j + 1:02d}"
                kind = "avenue" if y_width(j) >= 22 else "street"
                for p, q in zip(points, points[1:]):
                    self.road(region, [(p, y, 0.34), (q, y, 0.34)], y_width(j), 4 if j == middle else 2, kind, name)
        for i, x in enumerate(xs):
            for j, (a, b) in enumerate(zip(ys, ys[1:])):
                if not bar and i == 4 and 11 <= j < 17:
                    continue
                cross = round(diag(x), 3)
                points = [a, cross, b] if bar and a < cross < b else [a, b]
                if len(points) == 3:
                    diagonal_knots.add((x, cross, 0.34))
                kind = "avenue" if x_width(i) >= 22 else "street"
                for p, q in zip(points, points[1:]):
                    self.road(region, [(x, p, 0.34), (x, q, 0.34)], x_width(i), 4 if kind == "avenue" else 2, kind,
                              f"{'Via' if bar else 'Avenida'} {i + 1:02d}")
        if bar:
            self.diagonal = (diag, diag_slope, x0, x1)
            points = sorted(diagonal_knots)
            for a, b in zip(points, points[1:]):
                self.road(region, [a, b], 28, 4, "avenue", "Avinguda Diagonal")
        border = x1 if bar else x0
        self.endpoints[region] = self.node(region, (border, 0, 0.34), "urban_access")
        return xs, ys, x_width, y_width

    def highway(self):
        inset = min(124, 0.15 * self.edge)
        lo, hi = -self.edge + inset, self.edge - inset
        axis = [self.axis(lo + (hi - lo) * i / 144) for i in range(145)]
        for direction, sign in (("E", -1), ("W", 1)):
            along = offset(axis, sign * 6.1)
            if direction == "W":
                along.reverse()
            left, right = ribbon(along, 7)
            for k in range(4):
                line = along[k * 36:k * 36 + 37]
                start = self.node(RURAL, line[0], "carriageway_access" if k == 0 else "station")
                end = self.node(RURAL, line[-1], "carriageway_access" if k == 3 else "station")
                self.road(RURAL, line, 7, 2, "highway", "Carretera interurbana", "eastbound" if direction == "E" else "westbound",
                          start, end, f"INT-{direction}-{k + 1:02d}")
                self.roads[-1]["polygon"] = rounded(right[k * 36:k * 36 + 37] + left[k * 36:k * 36 + 37][::-1])
            outside = offset(along, -4.5)
            self.decor.append({"id": f"INT-SHOULDER-{direction}", "layer": "shoulders", "polygon": deck(outside, 2)})
            # A graded taper joins each independent carriageway to the city's arterial.
            for region, target, cx, suffix in [(BAR, along[0 if direction == "E" else -1], -self.edge, "BCN"),
                                               (MAN, along[-1 if direction == "E" else 0], self.edge, "MHT")]:
                samples = []
                for j in range(17):
                    t = j / 16
                    x = cx + (target[0] - cx) * t
                    samples.append((x, target[1] * ease(t), self.grade(x) + 0.34))
                samples[-1] = target
                rural_node = self.node(RURAL, target, "carriageway_access")
                urban_node = self.endpoints[region]
                into_rural = (region == BAR) == (direction == "E")
                travel = "eastbound" if direction == "E" else "westbound"
                self.road(RURAL, samples if into_rural else samples[::-1], 7, 2, "connector", "Acceso " + suffix, travel,
                          urban_node if into_rural else rural_node, rural_node if into_rural else urban_node, f"INT-{direction}-{suffix}")
                # Reuse the carriageway cross-section at the join instead of
                # estimating it again from the taper's first or last chord.
                boundary = 0 if into_rural else -1
                polygon = self.roads[-1]["polygon"]
                if into_rural:
                    seam = len(polygon) // 2
                    polygon[seam - 1:seam + 1] = rounded([right[boundary], left[boundary]])
                else:
                    polygon[0], polygon[-1] = rounded([right[boundary], left[boundary]])
        median = deck(axis, 5.2)
        self.decor.append({"id": "INT-MEDIAN", "layer": "median", "polygon": median})
        # Flare the outer edge of each entrance while preserving the two centerlines.
        for cx, sign in [(-self.edge, 1), (self.edge, -1)]:
            for side in (-1, 1):
                rows = []
                for j in range(17):
                    t = j / 16
                    x = cx + sign * inset * t
                    center = (self.axis(cx + sign * inset)[1] + side * 6.1) * ease(t)
                    rows.append(((x, center + side * 3.4, self.grade(x) + 0.339),
                                 (x, center + side * (3.5 + 9.5 * (1 - t) ** 3), self.grade(x) + 0.339)))
                polygon = [a for a, _ in rows] + [b for _, b in rows][::-1]
                self.decor.append({"id": f"INT-FLARE-{cx:g}-{side}", "layer": "connections", "polygon": polygon})

    def park(self, region, polygon, park_type, name, block_id):
        ident = f"{CODES[region]}-P{len(self.parks) + 1:03d}"
        x0, y0, x1, y1 = bounds(polygon)
        paths, water = [], []
        if park_type in ("central", "retreat"):
            dx, dy = x1 - x0, y1 - y0
            loop = [(0.13, 0.12), (0.33, 0.09), (0.66, 0.12), (0.84, 0.19), (0.85, 0.42), (0.83, 0.63),
                    (0.83, 0.83), (0.66, 0.91), (0.36, 0.89), (0.14, 0.80), (0.15, 0.55), (0.12, 0.28), (0.13, 0.12)]
            cross = [(0.14, 0.8), (0.32, 0.66), (0.54, 0.54), (0.68, 0.48), (0.85, 0.42)]
            fork = [(0.15, 0.55), (0.36, 0.48), (0.52, 0.36), (0.67, 0.24), (0.84, 0.19)]
            def park_point(a, b):
                if park_type == "central":
                    return x0 + a * dx, y0 + b * dy
                from madrid import across
                return across(across(polygon[0], polygon[1], a), across(polygon[-1], polygon[-2], a), b)
            paths = [([(*park_point(a, b), 0.59) for a, b in line], width) for line, width in [(loop, 6), (cross, 4), (fork, 4)]]
            for i in range(30):
                t = math.tau * i / 30
                wobble = 1 + 0.08 * math.sin(3 * t) + 0.06 * math.cos(5 * t)
                water.append(park_point(0.56 + 0.155 * wobble * math.cos(t), 0.72 + 0.111 * wobble * math.sin(t)))
        elif park_type != "plaza":
            paths = [([(x0 + (x1 - x0) * 0.18, (y0 + y1) / 2, 0.59), (x1 - (x1 - x0) * 0.18, (y0 + y1) / 2, 0.59)], 3.2)]
        self.parks.append({"id": ident, "region": region, "blockId": block_id, "type": park_type, "name": name,
                           "polygon": polygon, "area": round(abs(area(polygon)), 1), "paths": [{"geometry": rounded(line), "width": w} for line, w in paths], "water": rounded(water)})
        for _ in range(680 if park_type == "retreat" else 600 if park_type == "central" else (12 if park_type == "plaza" else 32)):
            x, y = self.rng.uniform(x0 + 4, x1 - 4), self.rng.uniform(y0 + 4, y1 - 4)
            p = x, y
            if not inside(p, shrink(polygon, 0.91)) or (water and inside(p, shrink(water, 1.13))):
                continue
            if any(distance_segment(p, a, b) < w / 2 + 2.8 for line, w in paths for a, b in zip(line, line[1:])):
                continue
            if park_type == "central" and (x0 + 0.24 * (x1 - x0) < x < x0 + 0.55 * (x1 - x0)) and y < y0 + 0.39 * (y1 - y0):
                continue
            self.tree(region, x, y, 0.54, self.rng.uniform(0.68, 1.4))

    def tree(self, region, x, y, z, scale):
        self.trees.append((region, round(x, 3), round(y, 3), round(z, 3), round(scale, 3), self.rng.randrange(4)))

    def building(self, region, ident, polygon, block_id, floors, floor_height, style, palette):
        polygon = rounded(polygon)
        if len(polygon) < 3 or abs(area(polygon)) < 65:
            return
        self.buildings.append({"id": ident, "region": region, "blockId": block_id, "polygon": polygon, "floors": floors,
                               "height": round(floors * floor_height + 0.8, 2), "base": 0.52, "style": style,
                               "variant": palette, "color": CITY_COLORS[region][palette],
                               "area": round(abs(area(polygon)), 1)})

    def parcels(self, region, grid):
        bar = region == BAR
        code = "BCN" if bar else "MHT"
        xs, ys, x_width, y_width = grid
        if not bar:
            polygon = rect(xs[3] + 19, ys[11] + 12, xs[5] - 17, ys[17] - 12)
            self.blocks.append({"id": "MHT-B-PARQUE", "region": region, "polygon": polygon})
            self.park(region, shrink(polygon, 0.985), "central", "Parque Central", "MHT-B-PARQUE")
        for i, (a, b) in enumerate(zip(xs, xs[1:])):
            for j, (c, d) in enumerate(zip(ys, ys[1:])):
                if not bar and 3 <= i < 5 and 11 <= j < 17:
                    continue
                l, r, s, n = a + x_width(i) / 2 + 0.7, b - x_width(i + 1) / 2 - 0.7, c + y_width(j) / 2 + 0.7, d - y_width(j + 1) / 2 - 0.7
                ch = 13 if bar else 2
                shell = [(l + ch, s), (r - ch, s), (r, s + ch), (r, n - ch), (r - ch, n), (l + ch, n), (l, n - ch), (l, s + ch)]
                if bar:
                    diag, slope, _, _ = self.diagonal
                    clearance = 14.75 * math.hypot(1, slope)
                    parts = [clip(shell, lambda x, y: y - diag(x) - clearance), clip(shell, lambda x, y: diag(x) - y - clearance)]
                else:
                    parts = [shell]
                for part, polygon in enumerate(parts):
                    if abs(area(polygon)) < 380:
                        continue
                    block_id = f"{code}-B{i + 1:02d}{j + 1:02d}{chr(65 + part)}"
                    self.blocks.append({"id": block_id, "region": region, "polygon": rounded(polygon)})
                    if ((i * 13 + j * 7) % (21 if bar else 19) == 0 or (bar and (i, j) in {(6, 7), (10, 11), (11, 11)})
                            or (not bar and (i, j) in {(4, 6), (2, 11)})) and abs(area(polygon)) > 1050:
                        kind = "plaza" if (i + j) % 3 == 0 else "park"
                        self.park(region, rounded(shrink(polygon, 0.9)), kind, f"{'Plaza' if kind == 'plaza' else 'Jardín'} {i + 1:02d}–{j + 1:02d}", block_id)
                        continue
                    if bar:
                        self.courtyard(polygon, block_id, l, r, s, n)
                    else:
                        self.towers(polygon, block_id, i, j, l, r, s, n)

    def courtyard(self, polygon, block, l, r, s, n):
        xm, ym = (l + r) / 2, (s + n) / 2
        shell = shrink(polygon, 0.91)
        inset = min(21, (n - s) * 0.23, (r - l) * 0.23)
        lots = [(l, s, xm - 0.65, s + inset), (xm + 0.65, s, r, s + inset), (r - inset, s + inset + 1.25, r, n - inset - 1.25),
                (xm + 0.65, n - inset, r, n), (l, n - inset, xm - 0.65, n), (l, s + inset + 1.25, l + inset, n - inset - 1.25)]
        for k, box in enumerate(lots):
            if self.rng.random() > self.args.density:
                continue
            floors = self.rng.randint(self.args.bar_min, self.args.bar_max)
            palette = self.rng.randrange(7)
            style = "Residencial mediterráneo" if palette < 6 else "Residencial contemporáneo"
            self.building(BAR, f"{block}-E{k + 1}", cut_rect(shell, *box), block, floors, 3.35, style, palette)
        for x, y in [(xm - 12, ym - 8), (xm + 11, ym + 10), (l + 7, ym + 5), (xm - 11, s + 4)]:
            if inside((x, y), shrink(polygon, 0.96)):
                self.tree(BAR, x, y, 0.53, self.rng.uniform(0.62, 0.9))

    def towers(self, polygon, block, i, j, l, r, s, n):
        intensity = max(math.exp(-(((i - 4.3) / 2.3) ** 2 + ((j - 7) / 3.3) ** 2)),
                        0.8 * math.exp(-(((i - 5.8) / 2.0) ** 2 + ((j - 2) / 2.3) ** 2)))
        sections = self.rng.choice([3, 4, 4, 5])
        for k in range(sections):
            if self.rng.random() > self.args.density:
                continue
            a, b = l + 6 + (r - l - 12) * k / sections, l + 6 + (r - l - 12) * (k + 1) / sections
            tower = self.rng.random() < 0.20 + intensity * 0.58
            floors = self.rng.randint(4, 13)
            if tower:
                high = min(self.args.tower_max, 22 + round(54 * intensity))
                floors = self.rng.randint(min(14, high), high)
            palette = self.rng.choice([0, 1, 2, 5, 6] if tower else [2, 3, 4, 5])
            width = b - a
            if tower:
                north = self.rng.choice([False, True])
                dep = min((n - s) - 13, self.rng.uniform(36, 61))
                cy = n - dep / 2 - 7 if north else s + dep / 2 + 7
                self.building(MAN, f"{block}-E{k + 1}A", cut_rect(polygon, a + 4, cy - dep / 2, b - 4, cy + dep / 2), block,
                              floors, 3.78, "Torre comercial" if floors < 30 else "Rascacielos de oficinas", palette)
                if n - s - dep > 30 and self.rng.random() < 0.72:
                    other = s + 5 if north else n - 22
                    self.building(MAN, f"{block}-E{k + 1}B", cut_rect(polygon, a + 5, other, a + width - 5, other + 16), block,
                                  self.rng.randint(3, 9), 3.3, "Uso mixto", self.rng.choice([3, 4, 5]))
            else:
                depth = (n - s - 21) * 0.5
                for suffix, y in [("A", s + 6), ("B", n - 6 - depth)]:
                    self.building(MAN, f"{block}-E{k + 1}{suffix}", cut_rect(polygon, a + 2.5, y, b - 2.5, y + depth), block,
                                  max(3, floors + self.rng.randint(-2, 4)), 3.4, "Residencial urbano", palette)
            if k % 2 == 0:
                self.tree(MAN, (a + b) / 2, s + 3.6, 0.52, self.rng.uniform(0.55, 0.86))

    def nature(self):
        nx, ny = 144, 66
        for j in range(ny):
            for i in range(nx):
                a, b = self.half * (2 * i / nx - 1), self.half * (2 * (i + 1) / nx - 1)
                c, d = self.args.width * (j / ny - 0.5), self.args.width * ((j + 1) / ny - 0.5)
                p = [(x, y, round(self.elevation(x, y), 3)) for x, y in rect(a, c, b, d)]
                for tri in ((p[0], p[1], p[2]), (p[0], p[2], p[3])):
                    x, y, z = (sum(v[k] for v in tri) / 3 for k in range(3))
                    tint = (math.sin(x / 244 + y / 201) + math.cos(y / 207 - x / 140)) * 0.56
                    tone = min(6, max(0, round(1.8 + z / 29 + tint)))
                    self.terrain.append((tone, tri))
        woodland = [(-0.62, -740, 145, 163, 385), (-0.61, 490, 145, 234, 350), (0.53, -490, 182, 150, 350),
                    (0.53, 760, 205, 168, 430), (0.04, -895, 123, 156, 224), (0.02, 1030, 135, 115, 180),
                    (0.77, 321, 96, 108, 140), (-0.27, 270, 100, 99, 135)]
        def woodland_tree(x, y):
            if abs(x) >= self.edge - 18 or abs(y) > self.args.width / 2 - 14:
                return
            if abs(y - self.axis(x)[1]) < 49:
                return
            self.tree(RURAL, x, y, self.terrain_height(x, y) - 0.08, self.rng.uniform(0.78, 2.0))

        for fx, cy, rx, ry, count in woodland:
            for _ in range(count):
                theta, radial = self.rng.uniform(0, math.tau), self.rng.random() ** 0.61
                ragged = 1 + 0.17 * math.sin(3 * theta) + 0.14 * math.cos(5 * theta)
                woodland_tree(fx * self.edge + radial * rx * ragged * math.cos(theta), cy + radial * ry * ragged * math.sin(theta))
        for _ in range(190):
            woodland_tree(self.rng.uniform(-self.edge, self.edge), self.rng.uniform(-self.args.width / 2, self.args.width / 2))
        for direction in (-1, 1):
            points = []
            for i in range(60):
                t = i / 59
                x = self.edge * (-0.81 + 1.65 * t)
                y = direction * (315 + 115 * math.sin(t * math.tau + direction) + 130 * t)
                if abs(y - self.axis(x)[1]) < 82:
                    y = self.axis(x)[1] + direction * 82
                points.append((x, y, self.terrain_height(x, y) + 0.17))
            self.decor.append({"id": f"NAT-PATH-{direction:+d}", "layer": "trails", "polygon": deck(points, 3.8)})

    def terrain_height(self, x, y):
        if y < -self.args.width / 2:
            return self.southern_height(x, y)
        nx, ny = 144, 66
        u = (x / (2 * self.half) + 0.5) * nx
        v = (y / self.args.width + 0.5) * ny
        i, j = min(nx - 1, max(0, int(u))), min(ny - 1, max(0, int(v)))
        a, b, c = self.terrain[2 * (nx * j + i)][1] if u - i >= v - j else self.terrain[2 * (nx * j + i) + 1][1]
        if u - i >= v - j:
            return a[2] * (1 - (u - i)) + b[2] * (u - i - (v - j)) + c[2] * (v - j)
        return a[2] * (1 - (v - j)) + b[2] * (u - i) + c[2] * (v - j - (u - i))

    def build(self):
        from geography import build_geography
        from madrid import lay_city, southern_highways, southern_terrain
        from traffic import build_traffic

        grids = {region: self.city_roads(region) for region in (BAR, MAN)}
        self.highway()
        self.corridors.append({"id": "BCN-MHT", "name": "Barcelona–Manhattan", "regions": [BAR, MAN],
                               "portals": [self.endpoints[BAR], self.endpoints[MAN]],
                               "forward": ["INT-E-BCN", *(f"INT-E-{j:02d}" for j in range(1, 5)), "INT-E-MHT"],
                               "reverse": ["INT-W-MHT", *(f"INT-W-{j:02d}" for j in range(1, 5)), "INT-W-BCN"]})
        for region, grid in grids.items():
            self.parcels(region, grid)
        self.nature()
        lay_city(self)
        southern_highways(self, grids)
        southern_terrain(self)
        occupied = defaultdict(list)
        for b in self.buildings:
            x0, y0, x1, y1 = bounds(b["polygon"])
            for i in range(math.floor((x0 - 5) / 100), math.floor((x1 + 5) / 100) + 1):
                for j in range(math.floor((y0 - 5) / 100), math.floor((y1 + 5) / 100) + 1):
                    occupied[i, j].append(b["polygon"])
        self.trees = [tree for tree in self.trees if not any(
            inside(tree[1:3], poly) or min(distance_segment(tree[1:3], a, b) for a, b in zip(poly, poly[1:] + poly[:1])) < tree[4] * 3.7
            for poly in occupied[math.floor(tree[1] / 100), math.floor(tree[2] / 100)])]
        build_geography(self)
        self.validate()
        self.traffic = build_traffic(self)

    def validate(self):
        nodes = {n["id"]: n for n in self.nodes.values()}
        incoming, outgoing, incident = defaultdict(set), defaultdict(set), defaultdict(set)
        for r in self.roads:
            a, b = r["start"], r["end"]
            assert tuple(r["geometry"][0]) == nodes[a]["coordinates"] and tuple(r["geometry"][-1]) == nodes[b]["coordinates"], r["id"]
            assert r["length"] > 0 and a != b, r["id"]
            incident[a].add(r["id"])
            incident[b].add(r["id"])
            incoming[b].add(a)
            outgoing[a].add(b)
            if r["direction"] == "both":
                incoming[a].add(b)
                outgoing[b].add(a)
        def reachable(origin, adjacency):
            found, queue = {origin}, deque([origin])
            while queue:
                nxt = adjacency[queue.popleft()] - found
                found.update(nxt)
                queue.extend(nxt)
            return found

        start, end = self.endpoints[BAR], self.endpoints[MAN]
        assert end in reachable(start, outgoing) and start in reachable(end, outgoing)
        assert len(reachable(start, outgoing)) == len(nodes) == len(reachable(start, incoming)), "Disconnected street nodes"
        edges = {r["id"]: r for r in self.roads}
        for corridor in self.corridors:
            for key, terminals in [("forward", corridor["portals"]), ("reverse", corridor["portals"][::-1])]:
                chain = [edges[item] for item in corridor[key]]
                assert [chain[0]["start"], chain[-1]["end"]] == terminals
                assert all(a["end"] == b["start"] for a, b in zip(chain, chain[1:]))
        for r in self.roads:
            r["connections"] = sorted((incident[r["start"]] | incident[r["end"]]) - {r["id"]})
        identifiers = [f["id"] for f in [*nodes.values(), *self.roads, *self.blocks, *self.buildings, *self.parks, *self.decor, *self.regions, *self.pois]]
        assert len(set(identifiers)) == len(identifiers)
        roads_by_region = defaultdict(list)
        for r in self.roads:
            if r["region"] != RURAL:
                poly = [p[:2] for p in r["polygon"]]
                if r["type"] == "roundabout":
                    strips = [[poly[i], poly[i + 1], poly[-i - 2], poly[-i - 1]] for i in range(len(poly) // 2 - 1)]
                    roads_by_region[MAD].extend((bounds(part), part) for part in strips)
                else:
                    roads_by_region[r["region"]].append((bounds(poly), poly))
        parcels = defaultdict(list)
        for b in self.buildings:
            poly = b["polygon"]
            x0, y0, x1, y1 = bounds(poly)
            for (r0, s0, r1, s1), road in roads_by_region[b["region"]]:
                if x0 < r1 and x1 > r0 and y0 < s1 and y1 > s0:
                    assert not convex_overlap(poly, road), ("Building and road overlap", b["id"])
            for other in parcels[b["blockId"]]:
                assert not convex_overlap(poly, other), ("Overlapping buildings", b["id"])
            parcels[b["blockId"]].append(poly)
        rural = [r for r in self.roads if r["region"] == RURAL]
        rural_segments = [(a, b, r["width"] / 2) for r in rural for a, b in zip(r["geometry"], r["geometry"][1:])]
        tunnel = next(p for p in self.pois if p["kind"] == "tunnel")
        tunnel_extent = (min(p[0] for p in tunnel["polygon"]) - 3, max(p[0] for p in tunnel["polygon"]) + 3)
        exposed = [(p[2] - self.terrain_height(*p[:2]), r["id"], p[:2]) for r in rural for p in [*r["geometry"], *r["polygon"]]
                   if r.get("structureId") != "GEO-TUNEL" or not tunnel_extent[0] <= p[0] <= tunnel_extent[1]]
        minimum_clearance = min(exposed)
        assert minimum_clearance[0] > 0, ("Road surface intersects terrain", minimum_clearance)
        city_clearance = min((p[2] - self.terrain_height(*p[:2]), r["id"], p[:2]) for r in self.roads if r["region"] != RURAL for p in r["geometry"])
        assert city_clearance[0] > 0, ("Urban road is buried", city_clearance)
        max_grade = max(abs(a[2] - b[2]) / math.dist(a[:2], b[:2]) for a, b, _ in rural_segments)
        for corridor in self.corridors:
            for key in ("forward", "reverse"):
                carriageway = [edges[item] for item in corridor[key]]
                assert len(carriageway) == 6 and all(r["lanes"] == 2 and r["width"] == 7 for r in carriageway)
                for a, b in zip(carriageway, carriageway[1:]):
                    seam = len(a["polygon"]) // 2
                    assert a["end"] == b["start"] and a["polygon"][seam - 1:seam + 1] == [b["polygon"][0], b["polygon"][-1]], "Break between carriageway strips"
        for reg, x, y, _, scale, _ in self.trees:
            if reg == RURAL:
                assert all(distance_segment((x, y), a, b) > width + 2 + scale * 4 for a, b, width in rural_segments), ("Roadside tree", x, y)
            else:
                for (r0, s0, r1, s1), road in roads_by_region[reg]:
                    if r0 - 3 < x < r1 + 3 and s0 - 3 < y < s1 + 3:
                        assert not inside((x, y), road), ("Urban tree inside a road", x, y)
        self.validation = {"uniqueIdentifiers": len(identifiers), "roadGraphStronglyConnected": True,
                           "barcelonaManhattanBothDirections": True, "threeCitiesBothDirections": True, "buildingOverlapChecks": "passed",
                           "roadBuildingIntersectionChecks": "passed", "treeCenterAndHighwayClearanceChecks": "passed",
                           "carriagewayStripContinuity": "passed", "minimumRoadTerrainClearanceM": round(minimum_clearance[0], 3),
                           "minimumUrbanRoadTerrainClearanceM": round(city_clearance[0], 3),
                           "maximumInterurbanGradePercent": round(max_grade * 100, 2)}

    def metadata(self):
        from geography import elevation_offset
        diag, _, a, b = self.diagonal
        park = next(f for f in self.parks if f["type"] == "central")
        x0, y0, x1, y1 = bounds(park["polygon"])
        mid_bar, mid_man = -(self.outer + self.edge) / 2, (self.outer + self.edge) / 2
        rx0, ry0, rx1, ry1 = bounds(next(f for f in self.parks if f["type"] == "retreat")["polygon"])
        wide = self.args.width / 2 - self.south
        pov = self.axis(self.edge * .18)
        landmarks = {poi["id"]: poi for poi in self.pois}
        def focus(ident, key, span, center=None):
            site = landmarks[ident]
            a,b,c,d = bounds(site["polygon"])
            return {"id": key, "name": site["name"], "target": [*(center or site.get("center", [(a+c)/2, (b+d)/2])), site["elevation"]], "span": span}

        return {"name": "SmartTraffic", "version": 4, "seed": self.args.seed, "units": "m", "unitScale": 1,
                "bounds": [-self.half, self.south, self.half, self.args.width / 2], "outline": self.outline,
                "cityElevations": self.levels,
                "dimensions": {"length": self.args.length, "width": wide, "northernWidth": self.args.width, "urbanGap": self.args.gap},
                "coordinates": {"type": "local-cartesian", "origin": [0, 0, 0], "x": "east", "y": "north", "z": "up", "gltf": "[x,z,-y]"},
                "highway": {"laneWidth": 3.5, "lanesPerCarriageway": 2, "medianWidth": 5.2, "externalShoulderWidth": 2,
                            "portals": self.endpoints, "corridors": [{k: v for k, v in c.items() if k != "southernLoop"} for c in self.corridors]},
                "traffic": {"vehicles": len(self.traffic["vehicles"]), "routes": len(self.traffic["routes"]), "cycleSeconds": self.traffic["cycleSeconds"]},
                "locations": [
                    {"id": "world", "name": "Territorio completo", "target": [0, (self.south + self.args.width / 2) / 2, 0], "span": self.args.length * 1.025, "verticalSpan": wide * 1.04},
                    {"id": "barcelona", "name": "Barcelona", "target": [mid_bar, 80, self.levels[BAR]], "span": self.ymax * 2.5},
                    {"id": "manhattan", "name": "Manhattan", "target": [mid_man, 0, 15 + self.levels[MAN]], "span": self.ymax * 2.35},
                    {"id": "madrid", "name": "Madrid", "target": [0, self.madrid_y, 9 + self.levels[MAD]], "span": 2330},
                    {"id": "highway", "name": "Red interurbana", "target": [0, self.madrid_y * .39, 0], "span": (self.outer + self.edge) * 1.13, "verticalSpan": -self.madrid_y * .93},
                    {"id": "central-park", "name": "Parque Central", "target": [(x0 + x1) / 2, (y0 + y1) / 2, 1 + self.levels[MAN]], "span": (y1 - y0) * 1.4},
                    {"id": "retiro", "name": "Parque del Retiro", "target": [(rx0 + rx1) / 2, (ry0 + ry1) / 2, 1 + self.levels[MAD]], "span": max(rx1 - rx0, ry1 - ry0) * 1.42},
                    {"id": "glorieta", "name": "Glorieta de la Villa", "target": [0, self.madrid_y, 0.6 + self.levels[MAD]], "span": 205},
                    {"id": "diagonal", "name": "Avinguda Diagonal", "target": [0.5 * (a + b), diag(0.5 * (a + b)), 8+self.levels[BAR]], "span": 765},
                    {"id": "panorama", "name": "Panorámica vial", "target": [*pov[:2], pov[2]+elevation_offset(self,*pov[:2])], "span": 420},
                    focus("GEO-LAGO", "lake", 1770), focus("GEO-UROS", "islands", 285), focus("GEO-PUENTE", "bridge", 495),
                    focus("GEO-MIRADOR", "lookout", 480), focus("GEO-TUNEL", "tunnel", 840),
                    focus("MHT-UNA", "university", 520, landmarks["MHT-UNA-BIB"]["center"]), focus("GEO-ISLA-SOL", "island", 465),
                    focus("BCN-EST-CAMP", "camp", 375), focus("MAD-EST-BER", "bernabeu", 375),
                ], "validation": self.validation}

    def write(self, root):
        data = root / "data"
        data.mkdir(exist_ok=True, parents=True)
        vertices = {}
        terrain = [[tone, *(vertices.setdefault(tuple(round(v, 3) for v in vertex), len(vertices)) for vertex in face)]
                   for tone, face in self.render_terrain]
        files = {"road_network": {"nodes": list(self.nodes.values()), "edges": self.roads}, "buildings": self.buildings,
                 "parks": self.parks, "blocks": self.blocks, "regions": self.regions, "world_metadata": self.metadata(), "traffic": self.traffic, "points_of_interest": self.pois,
                 "landscape": {"terrainVertices": list(vertices), "terrain": terrain, "features": self.decor, "trees": self.trees, "palette": TERRAIN_COLORS}}
        for name, value in files.items():
            (data / f"{name}.json").write_text(json.dumps(value, ensure_ascii=False, separators=(",", ":"), allow_nan=False) + "\n", encoding="utf-8", newline="\n")
        self.svg(root / "assets" / "world_2d.svg")

    def svg(self, target):
        def vertices(points):
            return " ".join(f"{p[0]:.2f},{-p[1]:.2f}" for p in points)

        def polygon(points, color, ident=""):
            out.append(f'<polygon {f"id={chr(34)}{ident}{chr(34)} " if ident else ""}fill="{color}" points="{vertices(points)}"/>')

        v = self.metadata()["dimensions"]
        out = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{-self.half} {-self.args.width / 2} {v["length"]} {v["width"]}" role="img" aria-labelledby="title">',
               '<title id="title">SmartTraffic · Plano catastral</title>', '<g id="terrain">']
        for tone, face in self.render_terrain:
            polygon(face, TERRAIN_COLORS[tone])
        out.extend(['</g>', '<g id="blocks">'])
        for block in self.blocks:
            polygon(block["polygon"], "#e5e5d9", block["id"])
        out.extend(['</g>', '<g id="parks">'])
        for p in self.parks:
            polygon(p["polygon"], "#8eae7e" if p["type"] != "plaza" else "#dbd6bc", p["id"])
            for path in p["paths"]:
                out.append(f'<polyline fill="none" stroke="#e4d9b8" stroke-width="{path["width"]}" points="{vertices(path["geometry"])}"/>')
            if p["water"]:
                polygon(p["water"], "#719ca2")
        out.extend(['</g>', '<g id="buildings">'])
        for b in self.buildings:
            polygon(b["polygon"], b["color"], b["id"])
        out.extend(['</g>', '<g id="vegetation" fill="#577e58" opacity="0.76">'])
        for _, x, y, _, scale, _ in self.trees:
            out.append(f'<circle cx="{x}" cy="{-y}" r="{scale * 3.25:.2f}"/>')
        out.extend(['</g>', '<g id="roads">'])
        for feature in self.pois:
            if feature["kind"] == "island":
                polygon(feature["polygon"], "#899b68", feature["id"])
            if feature["kind"] in ("lake", "river"):
                polygon(feature["polygon"], "#75a2b4" if feature["kind"] == "lake" else "#6695ab", feature["id"])
        for d in self.decor:
            polygon(d["polygon"], {"median": "#86a66d", "shoulders": "#7d827d", "connections": "#565f62", "trails": "#dbc9a2"}[d["layer"]], d["id"])
        for r in self.roads:
            polygon(r["polygon"], "#565f62" if r["region"] == RURAL else "#a0a4a0", r["id"])
        out.extend(['</g>', '<g id="landmarks">'])
        colors = {"stadium":"#899ba3", "mountain":"none", "tunnel":"none", "bridge":"#a4a397", "lookout":"#9fab74",
                  "pier":"#98714e", "islands":"#b79758", "boat":"#f4e5b8", "island":"#899b68", "hospital":"#a6c5bb", "school":"#c6a37c",
                  "university":"#bd9a7a", "library":"#adb1a0", "sports":"#a1b780"}
        for feature in self.pois:
            if feature["kind"] in colors and feature["kind"] != "island":
                polygon(feature["polygon"], "none" if feature["kind"] in ("islands","bridge") else colors[feature["kind"]], feature["id"])
                if feature["kind"] == "islands":
                    from geography import oval
                    for x,y,rx,ry in feature["islands"]:
                        polygon(oval(x,y,rx,ry),"#b79758")
                for wing in feature.get("structures", []):
                    polygon(wing["polygon"], "#71916e" if wing["role"]=="court" else "#8b8276", wing["id"])
        out.extend(['</g>', '</svg>'])
        target.parent.mkdir(exist_ok=True, parents=True)
        target.write_text("\n".join(out) + "\n", encoding="utf-8", newline="\n")
