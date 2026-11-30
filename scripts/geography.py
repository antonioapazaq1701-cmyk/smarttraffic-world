"""Geographic additions in the same local coordinates as the street network."""

import math
import random
from collections import defaultdict

from madrid import across
from world_data import BAR, MAD, MAN, RURAL, area, bounds, deck, distance_segment, ease, offset, rect, rounded

LEVELS = {BAR: 8, MAN: 16, MAD: 23}
WATER_Z = 13.4


def elevation_offset(world, x, y):
    north = LEVELS[BAR] + (LEVELS[MAN] - LEVELS[BAR]) * ease((x + world.edge) / (2 * world.edge))
    south = ease((-y - world.ymax) / (-world.madrid_y - 1020 - world.ymax))
    return north + (LEVELS[MAD] - north) * south


def enclosed(p, polygon):
    x, y = p[:2]
    return sum((a[1] > y) != (b[1] > y) and x < (b[0]-a[0]) * (y-a[1]) / (b[1]-a[1]) + a[0]
               for a, b in zip(polygon, polygon[1:] + polygon[:1])) % 2 == 1


def oval(x, y, rx, ry, count=48, shape=1.0):
    return rounded([(x + rx * math.copysign(abs(math.cos(i * math.tau / count)) ** shape, math.cos(i * math.tau / count)),
                     y + ry * math.copysign(abs(math.sin(i * math.tau / count)) ** shape, math.sin(i * math.tau / count))) for i in range(count)])


def spline(points, cuts=7):
    result = []
    for i, (p, q) in enumerate(zip(points, points[1:])):
        a, b = points[max(0, i - 1)], points[min(len(points) - 1, i + 2)]
        for s in range(cuts):
            t = s / cuts
            row = [0.5 * ((2 * p[n]) + (q[n] - a[n]) * t + (2*a[n]-5*p[n]+4*q[n]-b[n])*t*t + (3*p[n]-a[n]-3*q[n]+b[n])*t*t*t)
                   for n in range(len(p))]
            if len(p) == 3:
                row[2] = p[2] + (q[2] - p[2]) * t
            result.append(tuple(row))
    return [*result, points[-1]]


def graded(points, profile, cuts=10):
    plan = spline([p[:2] for p in points], cuts)
    distances = [0.]
    for a,b in zip(plan,plan[1:]):
        distances.append(distances[-1] + math.dist(a,b))
    return [(*p, profile(s/distances[-1])) for p,s in zip(plan,distances)]


def add_poi(world, ident, kind, name, polygon, elevation, region=RURAL, **fields):
    poi = {"id": ident, "kind": kind, "name": name, "region": region, "polygon": rounded(polygon),
           "elevation": round(elevation, 3), "area": round(abs(area(polygon)), 2), **fields}
    world.pois.append(poi)
    return poi


def nearest_node(world, region, x, y):
    return min((n for n in world.nodes.values() if n["region"] == region), key=lambda n: math.dist(n["coordinates"][:2], (x, y)))


def build_geography(world):
    world.pois = []
    world.levels = LEVELS
    north_shift = (world.args.width - 2500) / 2
    lake_y = -1170 - north_shift * .45
    outline = [(-.49,.97),(-.34,.91),(-.18,.96),(-.05,.83),(.15,.83),(.29,.70),(.50,.74),(.67,.59),(.67,.47),(.87,.39),(.78,.19),(.96,.09),(.83,-.06),
               (.64,-.03),(.52,-.18),(.28,-.16),(.21,-.26),(.49,-.31),(.71,-.49),(.58,-.73),(.42,-.77),(.38,-.95),(.16,-1.0),(.09,-.79),
               (-.14,-.72),(-.22,-.53),(-.44,-.43),(-.58,-.26),(-.75,-.23),(-.90,-.06),(-.82,.10),(-1,.32),(-.91,.55),(-.72,.55),(-.61,.75)]
    # A concave silhouette with two basins, a narrow connection and several headlands.
    lake = rounded(list(reversed(spline([(x * 575, lake_y + y * 470) for x, y in [*outline, outline[0]]], 3)[:-1])))
    world.lake_y = lake_y
    lake_bounds = bounds(lake)
    junctions = {r["id"]: r for r in world.roads if r.get("corridor")}
    western_exit = junctions["INT-BM-S03"]["geometry"][-1]
    eastern_exit = junctions["INT-MM-S02"]["geometry"][-1]
    for code,outward,opposite in [("BM","INT-BM-S03","INT-BM-N03"),("MM","INT-MM-S02","INT-MM-N04")]:
        first, last = junctions[outward],junctions[opposite]
        world.road(RURAL,[first["geometry"][-1],last["geometry"][-1]],13,2,"connector","Enlace con el ramal del mirador" if code=="BM" else "Enlace con el ramal de la isla",
                   start=first["end"],end=last["end"],ident=f"GEO-V-ENLACE-{code}")
    ox, oy = western_exit[0] - 610, western_exit[1] - 222
    tunnel_a, tunnel_b = world.edge * .28, world.edge * .79
    tx = (tunnel_a + tunnel_b) / 2
    ty = world.axis(tx)[1] + 43
    river = spline([(tx + 44, ty - 65, WATER_Z + 111), (570, -248, WATER_Z + 52), (681, -366, WATER_Z + 26),
                    (609, -499, WATER_Z + 13), (613, -670 - north_shift * .35, WATER_Z + 5.9),
                    (521, -733 - north_shift * .35, WATER_Z + 3.6), (355, -773 - north_shift * .45, WATER_Z + .9),
                    (205, lake_y + 327, WATER_Z + .06)], 7)
    river_width = 17
    bridge_y = -650 - north_shift * .35
    road_id = "GEO-V-PUENTE"

    def p(x, y, z=0.34):
        return (x, y, z)

    north_mad = nearest_node(world, MAD, 40, world.madrid_y + 930)
    origin = north_mad["coordinates"]
    junction = p(330, lake_y - 563)
    world.road(RURAL, spline([origin, p(138, origin[1] + 24), junction]), 15, 2, "avenue", "Camino al lago", start=north_mad["id"], ident="GEO-V-ACCESO")
    east = p(743, bridge_y, 13.34)
    west = p(510, bridge_y, 13.34)
    landing = p(331, lake_y + 466, -.8)
    fork = p(743, lake_y - 220)
    east_line = spline([junction, p(608, lake_y - 462), fork, p(785, lake_y + 120, 6.0), p(824, bridge_y - 38, 11.9), p(800, bridge_y - .2, 13.1), east])
    world.road(RURAL, east_line[:15], 15, 2, "avenue", "Camino oriental del lago", ident="GEO-V-ORIENTE")
    world.road(RURAL, east_line[14:], 15, 2, "avenue", "Paseo de los embarcaderos", ident="GEO-V-RIBERA")
    world.road(RURAL, graded([eastern_exit,p(eastern_exit[0]-115,eastern_exit[1]+33),p(1040,lake_y-160),fork],
                             lambda t: .34), 14, 2, "street", "Desvío a la Isla del Sol", ident="GEO-V-DESVIO-ISLA")
    def at_height(x,y,z):
        return p(x,y,z-elevation_offset(world,x,y))
    # An independent rocky island rises from the lake bed. The bridge meets its level summit terrace.
    island_x, island_y = 56, lake_y+116
    island_top = WATER_Z+9
    bridge_end = at_height(island_x+50,island_y,island_top+.32)
    bridge_start = at_height(586,island_y,island_top+.32)
    approach = spline([fork,p(668,lake_y-140),p(630,lake_y+22),bridge_start])
    world.road(RURAL,approach,14,2,"street","Camino de la Isla del Sol",ident="GEO-V-ISLA")
    span = [at_height(586+(bridge_end[0]-586)*i/28,island_y,island_top+.32) for i in range(29)]
    world.road(RURAL,span,14,2,"street","Puente de la Isla del Sol",ident="GEO-V-PUENTE-ISLA")
    world.roads[-1]["structureId"] = "GEO-PUENTE-ISLA"
    world.road(RURAL,[bridge_end,at_height(island_x,island_y,island_top+.32)],14,2,"street","Acceso a la plaza de la isla",ident="GEO-V-PLAZA-ISLA")
    world.road(RURAL, [east, west], 16, 2, "avenue", "Puente del río de la Sierra", ident=road_id)
    world.roads[-1]["structureId"] = "GEO-PUENTE"
    world.road(RURAL, graded([west, p(467, bridge_y), p(411, bridge_y - 6), p(371, lake_y + 506), landing], lambda t: west[2]+(landing[2]-west[2])*t),
               15, 2, "street", "Camino a los embarcaderos", ident="GEO-V-MUELLE")
    south_landing = p(254, lake_y - 494)
    world.road(RURAL, [junction, south_landing], 13, 2, "street", "Acceso al embarcadero sur", ident="GEO-V-MUELLE-S")
    summit = p(ox + 42, oy + 30, 117)
    summit_path = [western_exit, p(ox+470,oy+166),p(ox+308,oy+86),p(ox+245,oy-78),p(ox+128,oy-193),
                   p(ox-118,oy-204),p(ox-219,oy-106),p(ox-217,oy+55),p(ox-130,oy+147),p(ox+45,oy+144),p(ox+102,oy+83),summit]
    world.road(RURAL, graded(summit_path, lambda t: .34+(summit[2]-.34)*ease(t)), 14, 2, "avenue", "Carretera al mirador", ident="GEO-V-CUMBRE")
    from civic import civic_sites
    civic_sites(world)

    # Only the original eastern pair enters the twin bore. The road graph remains open in both directions.
    tunnel_axis = [world.axis(tunnel_a + (tunnel_b - tunnel_a) * i / 68) for i in range(69)]
    tunnel_tracks = [offset(tunnel_axis, sign * 6.1) for sign in (-1, 1)]
    tunnel_roads = [r["id"] for r in world.roads if r["id"].startswith(("INT-E-", "INT-W-")) and r["type"] == "highway"
                    and min(p[0] for p in r["geometry"]) < tunnel_b and max(p[0] for p in r["geometry"]) > tunnel_a]
    for road in world.roads:
        if road["id"] in tunnel_roads:
            road["structureId"] = "GEO-TUNEL"

    def lifted(pt):
        x, y, z = pt
        return x, y, z + elevation_offset(world, x, y)

    for node in world.nodes.values():
        node["coordinates"] = rounded([lifted(node["coordinates"])])[0]
    for road in world.roads:
        road["geometry"] = rounded([lifted(p) for p in road["geometry"]])
        road["polygon"] = rounded([lifted(p) for p in road["polygon"]])
        road["length"] = round(sum(math.dist(a, b) for a, b in zip(road["geometry"], road["geometry"][1:])), 3)
    for block in world.buildings:
        block["base"] += LEVELS[block["region"]]
    for park in world.parks:
        park["elevation"] = LEVELS[park["region"]] + .55
        for path in park["paths"]:
            path["geometry"] = rounded([lifted(p) for p in path["geometry"]])
    for feature in world.decor:
        feature["polygon"] = rounded([lifted(p) for p in feature["polygon"]])
    world.madrid_short_loop = [rounded([lifted(p)])[0] for p in world.madrid_short_loop]
    world.madrid_districts = [[rounded([lifted(p)])[0] for p in district] for district in world.madrid_districts]
    tunnel_tracks = [rounded([lifted(p) for p in track]) for track in tunnel_tracks]
    road_index = {e["id"]: e for e in world.roads}

    # Follow the local shore normal through both basins, including the narrow inlet.
    ccw = 1 if area(lake)>0 else -1
    contours = []
    for width in (0,5,15):
        points=[]
        for i,(x,y) in enumerate(lake):
            before,after=lake[i-1],lake[(i+1)%len(lake)]
            dx,dy=after[0]-before[0],after[1]-before[1]
            length=math.hypot(dx,dy)
            w=width*(1+.25*math.sin(i*.27))*ccw
            points.append((x-w*dy/length,y+w*dx/length))
        contours.append(rounded(points)+[rounded(points)[0]])
    shore_bands = [a+b[::-1] for a,b in zip(contours,contours[1:])]
    rng=random.Random(world.args.seed+77)
    ripples=[]
    for _ in range(260):
        x,y=rng.uniform(lake_bounds[0],lake_bounds[2]),rng.uniform(lake_bounds[1],lake_bounds[3])
        w=rng.uniform(3.5,12)
        if all(enclosed((x+k*w,y),lake) for k in (-1,0,1)):
            ripples.append([round(x,2),round(y,2),round(w,2)])
    add_poi(world, "GEO-LAGO", "lake", "Lago Altoandino", lake, WATER_Z, roadIds=["GEO-V-MUELLE","GEO-V-MUELLE-S","GEO-V-PUENTE-ISLA"],
            shoreBands=shore_bands,ripples=ripples,reedBeds=[p for i,p in enumerate(contours[1][:-1]) if i%3==0 and enclosed(p,lake)])
    island = []
    for i in range(64):
        angle = i*math.tau/64
        rough = 1+.075*math.sin(angle*3+.8)+.05*math.cos(angle*5)
        island.append((island_x+114*rough*math.cos(angle),island_y+79*rough*math.sin(angle)))
    add_poi(world,"GEO-ISLA-SOL","island","Isla del Sol",island,island_top,center=[island_x,island_y],
            roadIds=["GEO-V-PLAZA-ISLA","GEO-V-PUENTE-ISLA"],relatedIds=["GEO-LAGO","GEO-PUENTE-ISLA"])
    island_bridge = road_index["GEO-V-PUENTE-ISLA"]
    add_poi(world,"GEO-PUENTE-ISLA","bridge",island_bridge["name"],[p[:2] for p in island_bridge["polygon"]],
            island_top+.32,geometry=island_bridge["geometry"],roadIds=[island_bridge["id"],"GEO-V-ISLA","GEO-V-DESVIO-ISLA"])
    add_poi(world, "GEO-RIO", "river", "Río de la Sierra", [p[:2] for p in deck(river, river_width)], WATER_Z,
            geometry=rounded(river), width=river_width, areaNote="Nacimiento en la Sierra del Túnel")
    add_poi(world, "GEO-PUENTE", "bridge", "Puente del río de la Sierra", [p[:2] for p in road_index[road_id]["polygon"]],
            max(p[2] for p in road_index[road_id]["geometry"]), geometry=road_index[road_id]["geometry"], roadIds=[road_id])
    add_poi(world, "GEO-TUNEL", "tunnel", "Túnel de la Sierra", [p[:2] for p in deck([lifted(p) for p in tunnel_axis], 34)],
            max(p[2] for p in tunnel_tracks[0]), tracks=tunnel_tracks, roadIds=tunnel_roads)
    add_poi(world, "GEO-MON-O", "mountain", "Cerro del Mirador", oval(ox, oy, 310, 265), round(max(p[2] for p in road_index["GEO-V-CUMBRE"]["geometry"])), center=[ox, oy], roadIds=["GEO-V-CUMBRE"])
    add_poi(world, "GEO-MON-E", "mountain", "Sierra del Túnel", oval(tx, ty, (tunnel_b-tunnel_a)*.51, 226), 178, center=[tx, ty], roadIds=tunnel_roads)
    sent = road_index["GEO-V-CUMBRE"]["geometry"][-1]
    lookout_xy = (sent[0] - 13, sent[1] - 55)
    add_poi(world, "GEO-MIRADOR", "lookout", "Parque Mirador del Cerro", oval(*lookout_xy, 75, 59, shape=.72), sent[2] - .52, center=list(lookout_xy), roadIds=["GEO-V-CUMBRE"])
    world.lookout = (*lookout_xy, sent[2] - .52)

    dock_pairs = [((331, lake_y + 466), (165, lake_y + 241), "GEO-V-MUELLE"), ((254, lake_y - 494), (197, lake_y - 316), "GEO-V-MUELLE-S")]
    for i, (start, stop, road) in enumerate(dock_pairs, 1):
        line = [(*start, road_index[road]["geometry"][-1][2]), (*stop, WATER_Z + 1.08)]
        dx,dy=stop[0]-start[0],stop[1]-start[1]
        length=math.hypot(dx,dy)
        fingers=[]
        for j,t in enumerate((.73,.83,.93)):
            a,b,h=across(*line,t)
            for side in (-1,1):
                w=side*(13+j*1.8)/length
                fingers.append([(a,b,h+.04),(a-dy*w,b+dx*w,h+.04)])
        add_poi(world, f"GEO-MUELLE-{i}", "pier", f"Embarcadero {'norte' if i == 1 else 'sur'}", [p[:2] for p in deck(line, 9)], WATER_Z + 1.08,
                geometry=rounded(line),fingers=fingers, roadIds=[road])
    island_center = (-165, lake_y + 74)
    islands = [[island_center[0] + a, island_center[1] + b, rx, ry] for a,b,rx,ry in [(-47,-28,21,16),(7,-38,22,16),(55,9,19,14),(-23,28,23,19),(24,47,18,14),(-75,9,14,12),(-64,48,14,11)]]
    add_poi(world, "GEO-UROS", "islands", "Islas flotantes de totora", oval(*island_center, 105, 76), WATER_Z + .48,
            center=list(island_center), islands=islands,
            walkways=[[(islands[i][0],islands[i][1],WATER_Z+1.01),(islands[j][0],islands[j][1],WATER_Z+1.01)]
                      for i,j in [(0,1),(0,5),(5,6),(6,3),(3,4),(4,2)]], relatedIds=["GEO-LAGO", "GEO-MUELLE-1", "GEO-MUELLE-2"])
    boat_places = [(199, lake_y + 265, .96), (160, lake_y + 280, .9), (190, lake_y - 341, 1.88), (-112, lake_y + 32, -.2), (-264, lake_y + 109, .9)]
    for i, (x,y,heading) in enumerate(boat_places,1):
        length, width = (8.5, 3.1) if i % 2 else (6.3, 2.3)
        poly = [(x + a*math.cos(heading)-b*math.sin(heading), y+a*math.sin(heading)+b*math.cos(heading)) for a,b in rect(-length/2,-width/2,length/2,width/2)]
        add_poi(world, f"GEO-LANCHA-{i}", "boat", f"Lancha {i}", poly, WATER_Z, center=[x,y], dimensions=[length,width], heading=heading,
                relatedIds=["GEO-LAGO", "GEO-UROS"])

    shape_terrain(world, lake, lake_bounds, river, ox, oy, tunnel_a, tunnel_b, road_index)
    world.render_terrain = tunnel_apertures(world.terrain, tunnel_tracks)


def shape_terrain(world, lake, lake_bounds, river, ox, oy, tunnel_a, tunnel_b, road_index):
    bins = defaultdict(list)
    for r in road_index.values():
        if not r["id"].startswith("GEO-V-"):
            continue
        for a,b in zip(r["geometry"], r["geometry"][1:]):
            for i in range(math.floor((min(a[0],b[0])-128)/100), math.floor((max(a[0],b[0])+128)/100)+1):
                for j in range(math.floor((min(a[1],b[1])-128)/100), math.floor((max(a[1],b[1])+128)/100)+1):
                    bins[i,j].append((a,b,r.get("structureId") in ("GEO-PUENTE","GEO-PUENTE-ISLA") or r["id"]=="GEO-V-PLAZA-ISLA"))
    river_pairs = list(zip(river,river[1:]))
    piers = [p["geometry"] for p in world.pois if p["kind"] == "pier"]
    edges = list(zip(lake,lake[1:]+lake[:1]))
    l,r,s,n = lake_bounds

    def near_profile(x, y, segments):
        best = (float('inf'), 0., False)
        for a,b,*flags in segments:
            dx, dy = b[0]-a[0], b[1]-a[1]
            t = max(0., min(1., ((x-a[0])*dx+(y-a[1])*dy)/(dx*dx+dy*dy)))
            d = (x-a[0]-dx*t)**2+(y-a[1]-dy*t)**2
            if d < best[0]:
                best = d, a[2]+(b[2]-a[2])*t, flags[0] if flags else False
        return math.sqrt(best[0]), best[1], best[2]

    def terrain(x,y,z):
        base = z + elevation_offset(world,x,y)
        if abs(y) <= world.ymax+67 and abs(x) >= world.edge-52:
            return round(base,3)
        mount_o = 132 * math.exp(-((x-ox)/230)**2-((y-oy)/203)**2)
        t = (x-tunnel_a-55)/(tunnel_b-tunnel_a-110)
        mount_e = 157 * math.sin(math.pi*t)**1.65 * math.exp(-((y-world.axis(x)[1]-43)/195)**2) if 0 < t < 1 else 0
        # Shoulder falloffs retain separate peaks, a gently rising access road and a cut around the river.
        out = base + mount_o + mount_e
        if l-100 < x < s+100 and r-100 < y < n+100:
            bank = min(distance_segment((x,y),a,b) for a,b in edges)
            if enclosed((x,y),lake):
                out = min(out, WATER_Z - 5 - min(12, bank*.15))
            else:
                f = ease((bank-30)/76)
                out = (WATER_Z - 4.0)*(1-f) + out*f
        vx,vy,vz = world.lookout
        radius = math.hypot((x-vx)/1.18,y-vy)
        if radius < 105:
            f = ease((radius-57)/48)
            out = (vz - .42)*(1-f) + out*f
        distance_to_road, road_height, bridge = near_profile(x,y,bins[math.floor(x/100),math.floor(y/100)])
        if distance_to_road < 120:
            f = ease((distance_to_road-54)/66)
            ground = min(out, road_height - (8.5 if 555 < x < 695 else 2.5)) if bridge else road_height - 2.5
            out = ground*(1-f) + out*f
        if 100 < x < 840 and world.lake_y + 225 < y < 280:
            d,h,_ = near_profile(x,y,river_pairs)
            if d < 110:
                f = ease((d-41)/69)
                channel = h - 6.8 + 10.2 * ease((d-30)/25)
                out = out*f + channel*(1-f)
                if distance_to_road < 48 and not bridge:
                    out = min(out, road_height - 2.2)
        for a,b in piers:
            if min(a[0],b[0])-48 < x < max(a[0],b[0])+48 and min(a[1],b[1])-48 < y < max(a[1],b[1])+48:
                d,h,_ = near_profile(x,y,[(a,b)])
                t = ease((d-29)/23)
                out = min(out, (h-1.8)*(1-t)+out*t)
        return round(out,3)

    remapped = {}
    faces = []
    for tone, triangle in world.terrain:
        new = []
        for p in triangle:
            if p not in remapped:
                remapped[p] = (p[0], p[1], terrain(*p))
            new.append(remapped[p])
        heights = sum(p[2] for p in new)/3
        color = 8 if heights > 114 else 7 if heights > 65 else tone
        faces.append((color, tuple(new)))
    world.terrain = faces
    lifted_trees = []
    for region,x,y,z,scale,variant in world.trees:
        if region == RURAL:
            if enclosed((x,y),lake) or (110 < x < 800 and world.lake_y + 230 < y < 220 and near_profile(x,y,river_pairs)[0] < 26):
                continue
            if any(distance_segment((x,y), a,b) < 14 + scale*4 for a,b,_ in bins[math.floor(x/100),math.floor(y/100)]):
                continue
            z = world.terrain_height(x,y) - .08
        else:
            z += LEVELS[region]
        lifted_trees.append((region,x,y,round(z,3),scale,variant))
    world.trees = lifted_trees


def tunnel_apertures(terrain, tracks):
    """Refine the terrain covering the tunnel mouths and cut the open bore from it."""
    start=min(track[0][0] for track in tracks)
    end=max(track[-1][0] for track in tracks)
    y0=min(p[1] for track in tracks for p in track)-30
    y1=max(p[1] for track in tracks for p in track)+30
    longitudinal = [(a,b) for track in tracks for a,b in zip(track,track[1:])]

    def in_bore(p):
        x,y,z=p
        if not start-1 < x < end+1:
            return False
        for a,b in longitudinal:
            if not min(a[0],b[0])-6 < x < max(a[0],b[0])+6:
                continue
            dx,dy=b[0]-a[0],b[1]-a[1]
            t=max(0.,min(1.,((x-a[0])*dx+(y-a[1])*dy)/(dx*dx+dy*dy)))
            distance=math.hypot(x-a[0]-dx*t,y-a[1]-dy*t)
            floor=a[2]+(b[2]-a[2])*t
            if distance < 4.83 and floor-.35 < z < floor+1.72+4.98*math.sqrt(max(0.,1-(distance/4.83)**2)):
                return True
        return False

    def refine(face, depth):
        a,b,c=face
        if depth == 0:
            center=tuple(sum(q[i] for q in face)/3 for i in range(3))
            if not in_bore(center):
                yield face
            return
        ab,bc,ca=across(a,b,.5),across(b,c,.5),across(c,a,.5)
        for tri in [(a,ab,ca),(ab,b,bc),(ca,bc,c),(ab,bc,ca)]:
            yield from refine(tri,depth-1)

    output=[]
    for tone,face in terrain:
        l,b,r,t=bounds(face)
        low,high=min(v[2] for v in face),max(v[2] for v in face)
        if l<end+42 and r>start-42 and b<y1 and t>y0 and low<32 and high>11:
            output.extend((tone,tri) for tri in refine(face,4))
        else:
            output.append((tone,face))
    return output
