"""Reserve urban parcels and connect civic entrances to the adjoining sidewalks."""

import math

from geography import LEVELS, add_poi, oval
from madrid import across
from world_data import BAR, MAD, MAN, bounds, inside, rect, rounded, shrink


def civic_sites(world):
    blocks = {b["id"]: b for b in world.blocks}

    def clear(ids, outline):
        world.buildings[:] = [b for b in world.buildings if b["blockId"] not in ids]
        world.trees[:] = [t for t in world.trees if not inside(t[1:3], outline)]

    def entrances(city, center, polygon):
        candidates = []
        for road in world.roads:
            if road["region"] != city:
                continue
            for a, b in zip(road["geometry"], road["geometry"][1:]):
                dx, dy = b[0]-a[0], b[1]-a[1]
                u = ((center[0]-a[0])*dx + (center[1]-a[1])*dy) / (dx*dx+dy*dy)
                u = max(.06,min(.94,u))
                axis = across(a[:2], b[:2], u)
                distance = math.dist(axis, center)
                curb = across(axis, center, (road["width"]/2+.25)/distance)
                yaw = math.atan2(curb[1]-center[1], curb[0]-center[0])
                candidates.append((distance, yaw, road["id"], curb))
        paths, angles, ids = [], [], []
        for _, angle, road, curb in sorted(candidates):
            if any(math.cos(angle-other) > .47 for other in angles):
                continue
            lo, hi = 0., 1.
            for _ in range(18):
                t = (lo+hi)/2
                if inside(across(center,curb,t),polygon):
                    lo = t
                else:
                    hi = t
            gate = across(center,curb,lo*.985)
            paths.append([(*gate, LEVELS[city]+.99), (*curb, LEVELS[city]+.55)])
            angles.append(angle)
            ids.append(road)
            if len(paths) == 4:
                break
        return ids, paths

    # Merge four chamfered blocks. Only their internal street segments are pedestrianised.
    ids = [f"BCN-B{i:02d}{j:02d}A" for i in (4,5) for j in (14,15)]
    lo, bot, hi, top = bounds([p for ident in ids for p in blocks[ident]["polygon"]])
    plot = rect(lo, bot, hi, top)
    clear(ids, plot)
    world.blocks[:] = [b for b in world.blocks if b["id"] not in ids]
    world.blocks.append({"id":"BCN-B-CAMP","region":BAR,"polygon":plot})
    world.roads[:] = [r for r in world.roads if r["region"] != BAR or
                      not inside(across(r["geometry"][0][:2],r["geometry"][-1][:2],.5),plot)]
    used = {r[key] for r in world.roads for key in ("start","end")}
    world.nodes = {k:n for k,n in world.nodes.items() if n["id"] in used}
    madrid_plot = blocks["MAD-B0704"]["polygon"]
    clear(["MAD-B0704"], madrid_plot)
    for city, ident, name, style, parcel in [(BAR,"BCN-EST-CAMP","Camp Nou","camp",plot),
                                              (MAD,"MAD-EST-BER","Santiago Bernabéu","bernabeu",madrid_plot)]:
        x,y = (sum(p[i] for p in parcel)/len(parcel) for i in (0,1))
        heading = math.radians(-30) if city == MAD else 0
        factor = 1.
        while True:
            rx,ry = 94*factor,60*factor
            poly = oval(x,y,rx+12,ry+12,shape=.64 if city == MAD else 1)
            poly = rounded([(x+(a-x)*math.cos(heading)-(b-y)*math.sin(heading),
                             y+(a-x)*math.sin(heading)+(b-y)*math.cos(heading)) for a,b in poly])
            if all(inside(pt, parcel) for pt in poly):
                break
            factor *= .97
        roads, paths = entrances(city,(x,y),poly)
        add_poi(world,ident,"stadium",name,poly,LEVELS[city]+.55,city,center=[x,y],dimensions=[rx,ry],
                style=style,heading=heading,roadIds=roads,paths=paths,blockId="BCN-B-CAMP" if city==BAR else "MAD-B0704")

    campuses = [
        (BAR,"BCN-HOSP","Hospital del Eixample","hospital","BCN-B0610A"),
        (MAN,"MHT-HOSP","Hospital Riverside","hospital","MHT-B0704A"),
        (MAD,"MAD-HOSP","Hospital de la Villa","hospital","MAD-B0604"),
        (BAR,"BCN-COL","Escola del Barri","school","BCN-B0309A"),
        (MAN,"MHT-COL","Colegio Hudson","school","MHT-B0305A"),
        (MAD,"MAD-COL","Colegio de la Alameda","school","MAD-B0708"),
        (MAN,"MHT-UNA","Ciudad Universitaria UNA Puno","university","MHT-B0214A"),
        (MAN,"MHT-UNA-BIB","Biblioteca y laboratorios · UNA Puno","library","MHT-B0215A"),
        (MAN,"MHT-UNA-DEP","Complejo deportivo · UNA Puno","sports","MHT-B0216A")]
    layouts = {
        "hospital":[("hospital",.12,.47,.87,.78,19),("ward",.12,.18,.38,.48,13),("emergency",.65,.18,.87,.48,7)],
        "school":[("classroom",.1,.60,.90,.84,10),("classroom",.1,.18,.32,.60,7),("court",.45,.16,.87,.50,.1)],
        "university":[("faculty",.07,.52,.39,.84,14),("faculty",.62,.52,.93,.84,14),("auditorium",.36,.13,.65,.43,11)],
        "library":[("library",.09,.19,.48,.80,14),("laboratory",.60,.22,.91,.72,10)],
        "sports":[("gym",.10,.19,.38,.82,14),("court",.46,.17,.89,.82,.1)]}
    for city, ident, name, kind, block in campuses:
        parcel = blocks[block]["polygon"]
        clear([block],parcel)
        poly = rounded(shrink(parcel,.97))
        if len(parcel)==4:
            a,b,c,d = parcel
        else:
            a,b,c,d = rect(*bounds(parcel))
        def mapped(u,v):
            return across(across(a,b,u),across(d,c,u),v)
        center = mapped(.5,.5)
        parts = []
        for j,(role,u,v,s,t,h) in enumerate(layouts[kind]):
            footprint = rounded([mapped(i,k) for i,k in rect(u,v,s,t)])
            assert all(inside(pt,parcel) for pt in footprint), block
            parts.append({"id":f"{ident}-{j+1}","role":role,"polygon":footprint,"height":h})
        roads, paths = entrances(city,center,poly)
        add_poi(world,ident,kind,name,poly,LEVELS[city]+.55,city,blockId=block,center=list(center),
                structures=parts,roadIds=roads,paths=paths,relatedIds=[s[1] for s in campuses[-3:] if s[1]!=ident] if "UNA" in ident else [])
