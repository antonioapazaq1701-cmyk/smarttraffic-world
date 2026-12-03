"""Build metric pedestrian circuits from sidewalks, paths and public spaces."""

from bisect import bisect_right
from collections import Counter, defaultdict
import math
import random

from geography import enclosed, oval
from madrid import across, inset
from pedestrian_rig import APPEARANCES, FOOT_LIFT, HIP_HEIGHT, STEP_LENGTH, body_parts
from world_data import BAR, MAD, MAN, RURAL, area, bounds, distance_segment, offset, rect, rounded, shrink

POPULATION = {("sidewalk",BAR):405, ("sidewalk",MAN):345, ("sidewalk",MAD):330,
              ("park",None):360, ("civic",None):195, ("landscape",None):165}
LOOP_SECONDS = 7200
LAP_DURATIONS = tuple(n for n in range(4,LOOP_SECONDS+1) if LOOP_SECONDS % n == 0)
WALK_FPS = 24
SAMPLE_STEP = .68
CLEARANCE = .55
TRACK_GAP = 1.06


def edges(points):
    return zip(points, [*points[1:],points[0]])


def flat(points,z):
    return [(*p[:2],z) for p in points]


def centroid(points):
    return tuple(sum(p[i] for p in points)/len(points) for i in (0,1))


def outward_outline(points,margin):
    """Offset each convex block edge by a constant distance into the sidewalk."""
    ccw = points if area(points)>0 else points[::-1]
    outline = []
    for i,b in enumerate(ccw):
        a,c = ccw[i-1],ccw[(i+1)%len(ccw)]
        previous,following = math.dist(a,b),math.dist(b,c)
        u = ((b[1]-a[1])/previous,(a[0]-b[0])/previous)
        v = ((c[1]-b[1])/following,(b[0]-c[0])/following)
        miter = min(2.7,1/max(.06,1+u[0]*v[0]+u[1]*v[1]))
        outline.append(tuple(b[j]+(u[j]+v[j])*miter*margin for j in (0,1)))
    return outline


def profile(path):
    stations = [0.]
    for a,b in edges(path):
        stations.append(stations[-1]+math.dist(a,b))
    return stations


def smooth_corners(path):
    clean = []
    for point in rounded(path):
        if not clean or math.dist(point,clean[-1]) > .025:
            clean.append(point)
    path = clean
    if len(path) > 2 and math.dist(path[0],path[-1]) < .025:
        path = path[:-1]
    result = []
    for i,point in enumerate(path):
        a,b = path[i-1],path[(i+1)%len(path)]
        before, after = math.dist(a,point),math.dist(point,b)
        cosine = sum((p-q)*(r-p) for q,p,r in zip(a,point,b))/(before*after)
        if cosine > .985:
            result.append(point)
            continue
        taper = min(1.85,before*.43,after*.43)
        start,end = across(point,a,taper/before),across(point,b,taper/after)
        for step in range(7):
            t = step/6
            result.append(across(across(start,point,t),across(point,end,t),t))
    return rounded(result)


def lane_strip(path, side):
    """Opposing lanes with rounded turns inside the ends of a real walkway."""
    return [*offset(path,side),*offset(path,-side)[::-1]]


class Grid:
    def __init__(self,size):
        self.size = size
        self.cells = defaultdict(list)

    def at(self,p):
        return self.cells.get(tuple(math.floor(v/self.size) for v in p[:2]),())

    def add(self,box,value):
        a,b,c,d = (math.floor(v/self.size) for v in box)
        for i in range(a,c+1):
            for j in range(b,d+1):
                self.cells[i,j].append(value)


def padded(box,r):
    a,b,c,d = box
    return (a-r,b-r,c+r,d+r)


class WalkSpace:
    """Index obstructions and keep separately scheduled tracks physically apart."""
    def __init__(self,world):
        self.obstacles = Grid(32)
        self.trees = Grid(20)
        self.tracks = Grid(18)
        self.roads = {r["id"]:r for r in world.roads}
        self.world = world
        for road in world.roads:
            self.polygon(road["polygon"],"road",road["id"])
        for detail in world.decor:
            if detail["layer"] != "trails":
                self.polygon(detail["polygon"],"road",detail["id"])
        for building in world.buildings:
            self.polygon(building["polygon"],"solid",building["id"])
        for park in world.parks:
            if park["water"]:
                self.polygon(park["water"],"solid",park["id"])
        for poi in world.pois:
            kind = poi["kind"]
            if kind in ("lake","river"):
                self.polygon(poi["polygon"],"water",poi["id"])
            for structure in poi.get("structures",[]):
                self.polygon(structure["polygon"],"solid",structure["id"])
            if kind == "stadium":
                # The concrete promenade extends 12 m beyond the bowl.
                self.polygon(shrink(poi["polygon"],.95),"solid",poi["id"])
            if kind == "lookout":
                x,y = poi["center"]
                self.polygon(rect(x+36,y-6,x+49,y+4),"solid",poi["id"])
                for dx,dy in [(-40,-24),(-52,-12),(-38,21),(28,27),(34,-29),(8,-37)]:
                    self.tree(x+dx,y+dy,.36)
            if kind == "island":
                x,y = poi["center"]
                self.polygon(oval(x-34,y+1,29.5,30.5,24),"solid",poi["id"])
                for dx,dy,h in [(0,32,8),(10,28,9),(20,23,6),(13,-23,9),(28,-17,7),(-7,-27,8),(-15,28,7),(-11,-31,5)]:
                    self.tree(x+dx,y+dy,h*.048)
            if kind == "islands":
                for i,(x,y,rx,ry) in enumerate(poi["islands"]):
                    for j in range(2+i%2):
                        a,b = x-rx*.45+j*rx*.40,y+(-1)**j*ry*.22
                        self.polygon(rect(a-2.6,b-2,a+2.6,b+2),"solid",poi["id"])
                    if i in (2,5):
                        a,b = x+rx*.26,y+ry*.46
                        self.polygon(rect(a-1.7,b-1.55,a+1.7,b+1.55),"solid",poi["id"])
        for _,x,y,_,scale,_ in world.trees:
            self.tree(x,y,.39*scale)

    def polygon(self,points,kind,ident):
        box = padded(bounds(points),CLEARANCE)
        self.obstacles.add(box,(box,points,kind,ident))

    def tree(self,x,y,r):
        r += CLEARANCE
        self.trees.add((x-r,y-r,x+r,y+r),(x,y,r*r))

    def blocked(self,p,allow=(),raised=False):
        x,y = p[:2]
        for a,b,r2 in self.trees.at(p):
            if (x-a)**2+(y-b)**2 < r2:
                return True
        for (a,b,c,d),poly,kind,ident in self.obstacles.at(p):
            if a < x < c and b < y < d and ident not in allow and not (raised and kind=="water"):
                if enclosed(p,poly) or any(distance_segment(p,q,r) < CLEARANCE for q,r in edges(poly)):
                    return True
        return False

    def crossings(self,p,region,unit):
        for _,poly,kind,ident in self.obstacles.at(p):
            road = self.roads.get(ident)
            if kind != "road" or not road or road["region"] != region or road["type"] not in ("street","avenue"):
                continue
            if enclosed(p,poly):
                line = road["geometry"]
                a,b = min(zip(line,line[1:]),key=lambda pair:distance_segment(p,*pair))
                length = math.dist(a[:2],b[:2])
                if abs(sum(unit[i]*(b[i]-a[i])/length for i in (0,1))) < .22:
                    yield ident

    def clear(self,path,allow=(),raised=False,terrain=False,reserve=False):
        if len(path)<3:
            return False
        station = profile(path)
        own = Grid(6)
        candidates = []
        for i,(a,b) in enumerate(edges(path)):
            segment = (a,b,station[i],station[i+1])
            candidates.append(segment)
            own.add(padded(bounds([a,b]),TRACK_GAP),segment)
        for a,b,start,end in candidates:
            length = end-start
            if length < .008 or abs(b[2]-a[2]) > .42*math.dist(a[:2],b[:2]):
                return False
            count = max(1,math.ceil(length/SAMPLE_STEP))
            for step in range(count):
                t = step/count
                p = across(a,b,t)
                if self.blocked(p,allow,raised) or (terrain and p[2] < self.world.terrain_height(*p[:2])-.025):
                    return False
                if any(distance_segment(p,c,d) < TRACK_GAP for c,d in self.tracks.at(p)
                       if max(c[2],d[2])+1.9 > p[2] > min(c[2],d[2])-1.9):
                    return False
                along = start+t*length
                for c,d,lo,hi in own.at(p):
                    if distance_segment(p,c,d) >= TRACK_GAP:
                        continue
                    dx,dy = d[0]-c[0],d[1]-c[1]
                    nearest = max(0.,min(1.,((p[0]-c[0])*dx+(p[1]-c[1])*dy)/(dx*dx+dy*dy)))
                    separation = abs(along-lo-nearest*(hi-lo))
                    if min(separation,station[-1]-separation) > 3.1:
                        return False
        if reserve:
            for a,b,_,_ in candidates:
                self.tracks.add(padded(bounds([a,b]),TRACK_GAP),(a,b))
        return True


def motion(path,rng):
    stations = profile(path)
    yaws = []
    targets = []
    speed = rng.uniform(1.04,1.45)
    for i,(a,b) in enumerate(edges(path)):
        before = math.atan2(a[1]-path[i-1][1],a[0]-path[i-1][0])
        after = math.atan2(b[1]-a[1],b[0]-a[0])
        turn = math.remainder(after-before,math.tau)
        yaws.append(round(before+turn/2,5))
        step = (math.dist(path[i-1],a)+math.dist(a,b))/2
        targets.append(min(speed,max(.68,math.sqrt(1.22*step/max(abs(turn),.001)))))
    # Bound the distance needed to decelerate and accelerate near a turn.
    for _ in range(2):
        for i in range(len(path)):
            j = (i+1)%len(path)
            targets[j] = min(targets[j],math.sqrt(targets[i]**2+1.2*(stations[i+1]-stations[i])))
        for i in range(len(path)-1,-1,-1):
            j = (i+1)%len(path)
            targets[i] = min(targets[i],math.sqrt(targets[j]**2+1.2*(stations[i+1]-stations[i])))
    times = [0.]
    for i in range(len(path)):
        dt = 2*(stations[i+1]-stations[i])/(targets[i]+targets[(i+1)%len(path)])
        times.append(times[-1]+dt)
    # Use a common repeat period for Blender's timeline and the browser clock.
    duration = min(LAP_DURATIONS,key=lambda n:abs(math.log(n/times[-1])))
    pace_scale = times[-1]/duration
    return [round(t/pace_scale,5) for t in times],yaws,round(stations[-1],3),min(targets)*pace_scale


def walk_lanes(world):
    space = WalkSpace(world)
    rng = random.Random(world.args.seed+331)
    routes = []
    block_by_id = {b["id"]:b for b in world.blocks}

    def add(ident,category,region,sites,path,*,crossings=(),raised=False,terrain=False,weight=1.):
        path = smooth_corners(path)
        if not space.clear(path,crossings,raised,terrain,reserve=True):
            return False
        if rng.randrange(2):
            path.reverse()
        timing,yaw,length,slowest = motion(path,rng)
        routes.append({"id":ident,"category":category,"region":region,"sites":sites,"geometry":path,
                       "times":timing,"yaw":yaw,"length":length,"crossings":crossings,"raised":raised,"terrain":terrain,
                       "weight":weight,"capacity":max(1,int(timing[-1]*slowest/2.05))})
        return True

    def add_park(park):
        ident,reg,z = park["id"],park["region"],park["elevation"]
        walks = park["paths"]
        if walks:
            for i,walk in enumerate(walks):
                line = walk["geometry"]
                width = walk["width"]
                gap = min(.91,width*.27)
                # Keep branch U-turns away from the busy perimeter walk.
                trim = min(.115,4.6/math.dist(line[0],line[1])) if i else .019
                trim_end = min(.115,4.6/math.dist(line[-1],line[-2])) if i else .019
                line = [across(line[0],line[1],trim),*line[1:-1],across(line[-1],line[-2],trim_end)]
                add(f"{ident}-{i+1}","park",reg,[ident],lane_strip(line,gap),weight=1.65 if park["type"] in ("central","retreat") else .8)
        if not any(ident in route["sites"] for route in routes):
            poly = park["polygon"]
            for part in (.88,.80,.72,.66,.57,.46):
                if add(ident,"park",reg,[ident],flat(shrink(poly,part),z),weight=.68):
                    return
            center = centroid(poly)
            for corner in poly:
                x,y = across(center,corner,.42)
                for radius in (7.5,5.,3.5):
                    path = oval(x,y,radius,radius*.84,18)
                    if all(enclosed(pt,poly) for pt in path) and add(ident,"park",reg,[ident],flat(path,z),weight=.60):
                        return

    for park in sorted(world.parks,key=lambda p:-p["area"]):
        add_park(park)

    for poi in world.pois:
        ident,reg,z,kind = (poi[k] for k in ("id","region","elevation","kind"))
        if kind == "stadium":
            # Outer rim of the raised stadium concourse.
            path = flat(shrink(poi["polygon"],.981),z+.45)
            add(ident,"civic",reg,[ident],path,weight=2.0)
        elif poi.get("structures"):
            for margin in (2.1,1.45,.95):
                path = inset(poi["polygon"],[margin]*len(poi["polygon"]))
                if len(path)>2 and add(ident,"civic",reg,[ident],flat(path,z+.07),weight=1.35):
                    break
        elif kind == "lookout":
            x,y = poi["center"]
            for margin in (.79,.70,.64,.57):
                path = []
                for a,b in shrink(poi["polygon"],margin):
                    surface = z+.52 if enclosed((a,b),oval(x+14,y,15,46,28,.68)) else z+.50 if enclosed((a,b),oval(x,y,65,13,28,.62)) else z+.42
                    path.append((a,b,surface))
                if add(ident,"landscape",reg,[ident],path,terrain=True,weight=1.18):
                    break
        elif kind == "island":
            x,y = poi["center"]
            # In the southern plaza the path stays between the ridge, trees and access road.
            path = [(x-7,y-18,z+.15),(x+11,y-18,z+.15),(x+15,y-12,z+.15)]
            add(ident,"landscape",reg,[ident],lane_strip(path,.67),raised=True,terrain=True,weight=.86)
        elif kind == "islands":
            for i,(x,y,rx,ry) in enumerate(poi["islands"]):
                for margin in (.82,.77,.73,.68):
                    path = flat(oval(x,y,rx*margin,ry*margin,26,.83),z+.43)
                    if add(f"{ident}-{i+1}","landscape",reg,[ident],path,raised=True,weight=.64):
                        break
        elif kind == "pier":
            a,b = poi["geometry"]
            for side in (-1,1):
                # Stop before the pavilion and stay between the pilings.
                track = offset([across(a,b,.105),across(a,b,.955)],side*1.85)
                add(f"{ident}-{side:+}","landscape",reg,[ident],lane_strip(track,.69),raised=True,terrain=True,weight=1.1)
        elif kind == "bridge" and ident == "GEO-PUENTE-ISLA":
            a,b = poi["geometry"][0],poi["geometry"][-1]
            # The slab outside the 14 m carriageway is the pedestrian deck.
            span = [(p[0],p[1],p[2]-.12) for p in [across(a,b,.018),across(a,b,.982)]]
            for side in (-1,1):
                track = offset(span,side*8.16)
                add(f"{ident}-{side:+}","landscape",reg,[ident],lane_strip(track,.58),raised=True,terrain=True,weight=.85)

    for path in (d for d in world.decor if d["layer"] == "trails"):
        middle = len(path["polygon"])//2
        line = [across(a,b,.5) for a,b in zip(path["polygon"][:middle],reversed(path["polygon"][middle:]))]
        runs = [[]]
        for a,b in zip(line,line[1:]):
            for i in range(4):
                x,y,z = across(a,b,i/4)
                height = world.terrain_height(x,y)
                if abs(z-height) < .55 and not space.blocked((x,y,z)):
                    runs[-1].append((x,y,max(z,height+.11)))
                elif runs[-1]:
                    runs.append([])
        for i,run in enumerate(runs):
            if len(run) < 10:
                continue
            # Two uninterrupted lanes, each set back from the end of the usable section.
            track = run[1:-1]
            if not add(f"{path['id']}-{i}","landscape",RURAL,[path["id"]],lane_strip(track,.73),terrain=True,weight=.78):
                for j in range(0,len(track)-10,11):
                    add(f"{path['id']}-{i}-{j}","landscape",RURAL,[path["id"]],
                        lane_strip(track[j:j+10],.73),terrain=True,weight=.58)

    special_blocks = {p["blockId"] for p in [*world.parks,*world.pois] if "blockId" in p}
    street_loops = {}
    for block in world.blocks:
        ident,reg,poly = block["id"],block["region"],block["polygon"]
        if ident in special_blocks:
            continue
        level = world.levels[reg]
        candidates = [flat(inset(poly,[margin]*len(poly)),level+.52) for margin in (1.25,.88,.60)]
        if reg == MAD:
            # Madrid already has a paved 3.4 m setback outside its building parcels.
            candidates.extend(flat(outward_outline(poly,margin),level+.16) for margin in (1.24,1.75))
        for loop in candidates:
            if area(loop)<0:
                loop.reverse()
            if len(loop)>2 and space.clear(smooth_corners(loop),terrain=True):
                street_loops[ident] = loop
                break

    paired = set()
    pair_counts = Counter()
    for first,second,track,permitted in adjacent_blocks(street_loops,block_by_id,space,rng):
        reg = block_by_id[first]["region"]
        if first in paired or second in paired or pair_counts[reg]>=21:
            continue
        if add(f"{first}-{second}","sidewalk",reg,[first,second],track,crossings=permitted,weight=1.14):
            paired.update((first,second))
            pair_counts[reg]+=1
    for ident,loop in street_loops.items():
        if ident not in paired:
            add(ident,"sidewalk",block_by_id[ident]["region"],[ident],loop,terrain=True)
    return routes,rng


def adjacent_blocks(loops,blocks,space,rng):
    """Find two normal urban crossings between adjacent street-facing sidewalks."""
    index = Grid(32)
    order = [(ident,i,a,b) for ident,loop in loops.items() for i,(a,b) in enumerate(edges(loop))
             if math.dist(a,b)>28]
    rng.shuffle(order)
    for ident,i,a,b in order:
        reg = blocks[ident]["region"]
        length = math.dist(a,b)
        u = tuple((b[k]-a[k])/length for k in (0,1))
        mid = across(a,b,.5)
        for other,j,c,d in index.at(mid):
            if other==ident or blocks[other]["region"]!=reg or abs(c[2]-a[2])>.03:
                continue
            other_length = math.dist(c,d)
            forward = sum(u[k]*(d[k]-c[k])/other_length for k in (0,1))
            if forward > -.998:
                continue
            normal = (u[1],-u[0])
            separation = sum((c[k]-a[k])*normal[k] for k in (0,1))
            if not 9 < separation < 32:
                continue
            q = sum((c[k]-a[k])*u[k] for k in (0,1))
            start = max(0,q+other_length*forward)+3.3
            end = min(length,q)-3.3
            if end-start < 19:
                continue
            aa,bb = (across(a,b,t/length) for t in (start,end))
            cc,dd = (across(c,d,(t-q)/(other_length*forward)) for t in (end,start))
            unit = tuple((dd[k]-aa[k])/math.dist(dd,aa) for k in (0,1))
            near_roads = set(space.crossings(across(aa,dd,.5),reg,unit))
            far_roads = set(space.crossings(across(cc,bb,.5),reg,unit))
            if not near_roads or not far_roads:
                continue
            loop,neighbor = loops[ident],loops[other]
            def around(poly,edge_index):
                cursor = edge_index+1
                return poly[cursor:]+poly[:cursor]
            def cross(p,q):
                # Low curb approach and the 18 cm lower asphalt in the middle.
                size = math.dist(p,q)
                level = space.world.levels[reg]+.344
                return [(*across(p[:2],q[:2],v/size),level) for v in (2.48,size-2.48)]
            path = [bb,*around(loop,i),aa,*cross(aa,dd),dd,*around(neighbor,j),cc,*cross(cc,bb)]
            yield ident,other,path,sorted(near_roads | far_roads)
        index.add(padded(bounds([a,b]),34),(ident,i,a,b))


def population(routes,rng):
    for (category,region),total in POPULATION.items():
        group = [r for r in routes if r["category"]==category and (region is None or r["region"]==region)]
        for route in group:
            route["count"] = 1
        for _ in range(total-len(group)):
            available = [r for r in group if r["count"]<r["capacity"]]
            if not available:
                raise ValueError(f"Insufficient capacity for {category}")
            route = max(available,key=lambda r:math.sqrt(r["length"])*r["weight"]/(r["count"]+.35))
            route["count"] += 1
    for route in routes:
        n = route.pop("count")
        route.pop("capacity")
        route.pop("weight")
        period = route["times"][-1]
        shift = rng.random()*period
        route_id = route["id"]
        route["people"] = [[f"PEAT-{route_id}-{i+1:03}",round((shift+(i+rng.uniform(-.14,.14))*period/n)%period,4),
                            rng.randrange(len(APPEARANCES)),round(rng.uniform(.88,1.10),3)] for i in range(n)]


def generate(world):
    routes,rng = walk_lanes(world)
    population(routes,rng)
    return {"version":1,"loopSeconds":LOOP_SECONDS,"count":sum(len(r["people"]) for r in routes),
            "rig":{"parts":list(body_parts()),"appearances":APPEARANCES,"stepLength":STEP_LENGTH,"hip":HIP_HEIGHT,"lift":FOOT_LIFT},
            "routes":routes}


def sample(route,time):
    timing = route["times"]
    path = route["geometry"]
    yaw = route["yaw"]
    elapsed = time % timing[-1]
    index = min(len(path)-1,bisect_right(timing,elapsed)-1)
    nxt = (index+1)%len(path)
    t = (elapsed-timing[index])/(timing[index+1]-timing[index])
    return (*across(path[index],path[nxt],t),yaw[index]+math.remainder(yaw[nxt]-yaw[index],math.tau)*t)
