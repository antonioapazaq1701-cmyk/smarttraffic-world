"""Reusable procedural meshes for sports campuses, waterways and civil works."""

import math

from geography import WATER_Z, oval
import site_details as details
from madrid import across
from world_data import bounds, deck, offset, rect, shrink

PALETTE = {"Lake Water": ("#477f91", .32), "River Water": ("#628d99", .45), "Lake Edge": ("#537f8c", .57),
           "Timber": ("#966c4e", .85), "Reed Gold": ("#ba964c", .83), "Reed Dark": ("#906f3a", .9),
           "Infrastructure Stone": ("#a6a394", .9), "Infrastructure Edge": ("#767b73", .83), "Tunnel Inside": ("#454b4b", .94),
           "Camp Concrete": ("#b2a28d", .84), "Camp Blue": ("#385476", .82), "Camp Garnet": ("#884452", .82),
           "Stadium Steel": ("#b6c2c6", .5), "Stadium Louver": ("#6d828d", .59), "Stadium Deck": ("#78817d", .82),
           "Pitch Grass": ("#6d925b", .82), "Pitch Light": ("#779e62", .85), "Boat Hull": ("#e3dbbf", .45),
           "Boat Blue": ("#386a81", .50), "Boat Red": ("#a85246", .56), "Boat Glass": ("#364e58", .41)}


def ring(mesh, a, b, material):
    for i in range(len(a)):
        j = (i+1) % len(a)
        mesh.face([a[i], a[j], b[j], b[i]], material if isinstance(material, str) else material[i % len(material)])


def ring_at(x,y,rx,ry,z,count=48, shape=1.):
    return [(a,b,z) for a,b in oval(x,y,rx,ry,count,shape)]


def stadium(mesh, feature):
    x,y = feature["center"]
    rx,ry = feature["dimensions"]
    z=feature["elevation"]
    modern = feature["style"] == 'bernabeu'
    shape = .64 if modern else 1.
    mat = "Stadium Steel" if modern else "Camp Concrete"
    mesh.volume(oval(x,y,rx+12,ry+12,shape=shape),z-.2,z+.45,"Stadium Deck","Stadium Deck")
    inner_x, inner_y = min(rx-14,max(58.,rx*.68)), min(41.,ry-9)
    px,py = min(53.,inner_x*.8), min(32.5,inner_y*.8)
    mesh.surface(rect(x-px,y-py,x+px,y+py),"Pitch Grass",z+.55)
    for i in range(6):
        lo=x-px+i*px/3
        mesh.surface(rect(lo,y-py+.2,lo+px*.16,y+py-.2),"Pitch Light",z+.56)
    for mark in [rect(x-px,y-py,x+px,y-py+.32),rect(x-px,y+py-.32,x+px,y+py),
                 rect(x-px,y-py,x-px+.32,y+py),rect(x+px-.32,y-py,x+px,y+py),rect(x-.16,y-py,x+.16,y+py)]:
        mesh.surface(mark,"Trim",z+.59)
    ring(mesh,ring_at(x,y,7.5,7.5,z+.59,28),ring_at(x,y,7.15,7.15,z+.59,28),"Trim")
    for side in (-1,1):
        goalx=x+side*px
        for gy in (y-3.65,y+3.65):
            mesh.volume(rect(goalx-.16,gy-.16,goalx+.16,gy+.16),z+.55,z+3,"Trim","Trim")
        mesh.volume(rect(goalx-.16,y-3.81,goalx+.16,y+3.81),z+2.75,z+3,"Trim","Trim")
    inner = ring_at(x,y,inner_x,inner_y,z+.70,shape=.55)
    bottom = ring_at(x,y,rx*.91,ry*.93,z+.45,shape=shape)
    ring(mesh, bottom, inner, "Stadium Deck")
    last = inner
    height = 31 if modern else 25
    for step in range(1,13):
        t=step/12
        band_x=inner_x+(rx-inner_x)*t*.945
        band_y=inner_y+(ry-inner_y)*t*.935
        level=z+1+t*height*.82
        next_ring = ring_at(x,y,band_x,band_y,level,shape=.55+(shape-.55)*t)
        step_riser = [(a,b,level) for a,b,_ in last]
        ring(mesh,last,step_riser,"Stadium Deck")
        tint = ["Camp Blue","Camp Blue","Stadium Deck","Camp Blue"] if modern else ["Camp Garnet","Camp Blue","Camp Blue","Camp Garnet","Stadium Deck","Camp Garnet"]
        ring(mesh,next_ring,step_riser,tint)
        last=next_ring
    if modern:
        shell = bottom
        for i in range(1,10):
            t=i/9
            rim=ring_at(x,y,rx*(.94+.075*math.sin(t*math.pi)),ry*(.95+.071*math.sin(t*math.pi)),z+t*height,shape=shape)
            ring(mesh,shell,rim,"Stadium Louver" if i in (1,4,7) else mat)
            shell=rim
        cover_inner=ring_at(x,y,inner_x+7,inner_y+5,z+height,shape=.55)
        ring(mesh,shell,cover_inner,mat)
        ring(mesh,cover_inner,[(a,b,z+height-2.0) for a,b,_ in cover_inner],"Stadium Louver")
    else:
        ledge = ring_at(x,y,rx,ry,z+height*.87,shape=shape)
        ring(mesh,bottom,ledge,mat)
        crown=ring_at(x,y,rx*1.02,ry*1.02,z+height,shape=shape)
        ring(mesh,ledge,crown,["Camp Concrete", "Camp Concrete", "Camp Garnet", "Camp Blue"])
        ring(mesh,crown,last,"Camp Concrete")
        for i in range(24):
            theta=i*math.tau/24
            px,py=x+rx*.96*math.cos(theta),y+ry*.98*math.sin(theta)
            mesh.volume(rect(px-1.8,py-1.8,px+1.8,py+1.8),z+.4,z+height*.75,"Camp Concrete","Camp Concrete")
    for sign in (-1,1):
        for j in range(8):
            xx=x-rx*.64+j*rx*.166
            yy=y+sign*(ry+5)
            mesh.surface(rect(xx,yy-2.2,xx+9,yy+2.2),"Infrastructure Stone",z+.475)
    angle=feature["heading"]
    mesh.vertices=[(x+(a-x)*math.cos(angle)-(b-y)*math.sin(angle),y+(a-x)*math.sin(angle)+(b-y)*math.cos(angle),c)
                   for a,b,c in mesh.vertices]
    for path in feature["paths"]:
        mesh.surface(deck(path,7),"Infrastructure Stone",strip=True)


def arch(mesh, track):
    profiles = []
    for left,right,p in zip(offset(track,4.9),offset(track,-4.9),track):
        nx,ny=(left[0]-p[0])/4.9,(left[1]-p[1])/4.9
        def sample(radius, start, peak):
            rim=[(p[0]+nx*radius*math.cos(t),p[1]+ny*radius*math.cos(t),p[2]+start+peak*math.sin(t)) for t in (i*math.pi/16 for i in range(17))]
            return [(p[0]+nx*radius,p[1]+ny*radius,p[2]-.5),*rim,(p[0]-nx*radius,p[1]-ny*radius,p[2]-.5)]
        profiles.append((sample(4.67,1.72,4.9),sample(5.46,1.72,5.7)))
    for (ain,aout),(bin,bout) in zip(profiles,profiles[1:]):
        for i in range(len(ain)-1):
            mesh.face([ain[i+1],ain[i],bin[i],bin[i+1]],"Tunnel Inside")
            mesh.face([aout[i],aout[i+1],bout[i+1],bout[i]],"Infrastructure Stone")
    for i in (0,-1):
        inner,outer=profiles[i]
        for a,b,c,d in zip(inner,inner[1:],outer,outer[1:]):
            f=[a,b,d,c]
            mesh.face(f if i==0 else f[::-1],"Infrastructure Edge")


def bridge(mesh, line):
    slab=[(x,y,z-.12) for x,y,z in line]
    top=deck(slab, 19.8)
    mesh.surface(top,"Infrastructure Stone",strip=True)
    lower=[(x,y,z-1.55) for x,y,z in top]
    ring(mesh,lower,top,"Infrastructure Edge")
    for edge in (-9.3,9.3):
        railing=offset(slab,edge)
        rail=[(x,y,z+.76) for x,y,z in railing]
        mesh.surface(deck(rail,.65),"Infrastructure Edge",strip=True)
        for j in range(14):
            u=(j+.5)/14
            x,y,z=[a+(b-a)*u for a,b in zip(railing[0],railing[-1])]
            mesh.volume(rect(x-.45,y-.45,x+.45,y+.45),z-.12,z+.76,"Infrastructure Edge","Infrastructure Stone")
    for t in (.17,.43,.69,.87):
        x,y,z=[a+(b-a)*t for a,b in zip(line[0],line[-1])]
        mesh.volume(oval(x,y,3.5,6.2,12),6,z-1.4,"Infrastructure Edge","Infrastructure Stone")


def add_landmarks(project, Buffer):
    for name,(color,roughness) in (PALETTE | details.COLORS).items():
        project.mat(name,color,roughness=roughness)
    for poi in project.world.pois:
        kind,poly,z=poi["kind"],poi["polygon"],poi["elevation"]
        if kind == 'mountain':
            continue
        mesh=Buffer()
        if kind == 'stadium':
            stadium(mesh,poi)
        elif kind == 'lake':
            details.lake(mesh,poi)
        elif kind == 'island':
            details.rocky_island(mesh,poi)
        elif "structures" in poi:
            details.civic(mesh,poi)
        elif kind == 'river':
            mesh.surface(deck(poi["geometry"],poi["width"]),"River Water",strip=True)
        elif kind == 'bridge':
            bridge(mesh,poi["geometry"])
        elif kind == 'tunnel':
            for track in poi["tracks"]:
                arch(mesh,track)
        elif kind == 'lookout':
            mesh.volume(poly,z-4,z+.42,"Infrastructure Stone","Lawn")
            x,y=poi["center"]
            mesh.surface(oval(x,y,65,13,28,.62),"Path",z+.5)
            mesh.surface(oval(x+14,y,15,46,28,.68),"Infrastructure Stone",z+.52)
            for start,end in [(.22,1.43),(4.35,5.98)]:
                walk=[(x+69*math.cos(t),y+52*math.sin(t),z+1.08) for t in (start+(end-start)*i/18 for i in range(19))]
                mesh.surface(deck(walk,2.5),"Infrastructure Edge",strip=True)
                for a,b,c in walk[::3]:
                    mesh.volume(rect(a-.5,b-.5,a+.5,b+.5),z+.37,c,"Infrastructure Stone","Infrastructure Stone")
            for px,py in [(-40,-24),(-52,-12),(-38,21),(28,27),(34,-29),(8,-37)]:
                details.tree(mesh,x+px,y+py,z+.43,7.5)
            details.hip_roof(mesh,rect(x+36,y-6,x+49,y+4),z+4.65,2.2,"Timber")
            for a,b in rect(x+37,y-5,x+48,y+3):
                mesh.volume(rect(a-.3,b-.3,a+.3,b+.3),z+.42,z+4.65,"Timber","Timber")
        elif kind == 'pier':
            details.pier(mesh,poi)
        elif kind == 'islands':
            details.reed_village(mesh,poi)
        elif kind == 'boat':
            x,y=poi["center"]
            length,width=poi["dimensions"]
            t=poi["heading"]
            def plan(scale):
                hull=[(-.48,-.41),(.19,-.49),(.39,-.31),(.51,0),(.39,.31),(.19,.49),(-.48,.41)]
                return [(x+scale*(a*length*math.cos(t)-b*width*math.sin(t)),y+scale*(a*length*math.sin(t)+b*width*math.cos(t))) for a,b in hull]
            around=plan(1)
            ring(mesh,[(a,b,z-.29) for a,b in plan(.74)],[(a,b,z+.73) for a,b in around],"Boat Red" if poi["id"].endswith(('2','4')) else "Boat Blue")
            mesh.surface(around,"Boat Hull",z+.73)
            mesh.volume(oval(x-.44,y,1.15,.68,12,.54),z+.73,z+1.51,"Boat Glass","Boat Hull")
        x0,y0,x1,y1=bounds(poly)
        project.add(poi["id"], "Landmarks", mesh, poi["region"], "landmarks", ((x0+x1)/2,(y0+y1)/2,0),
                    details={"landmark_name": poi["name"], "landmark_type": kind})
