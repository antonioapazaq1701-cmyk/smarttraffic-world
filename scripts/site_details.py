"""Architectural details and waterfront meshes for the editable landmarks."""

import math

from geography import WATER_Z, oval
from madrid import across
from world_data import bounds, deck, inside, rect, shrink

COLORS = {"Andean Brick": ("#a45d45",.88), "Campus Cream": ("#e4d1a6",.82), "Clinic White": ("#d6e2db",.62),
          "Clinic Teal": ("#538781",.64), "Academic Glass": ("#527884",.38), "Court Clay": ("#bd8263",.84),
          "Shore Sand": ("#c5b88f",.94), "Island Rock": ("#a59678",.95), "Reed Tip": ("#9da260",.83),
          "Shallow Water": ("#6a9a99",.44), "Littoral Water": ("#85a79b",.46), "Lake Ripple": ("#729ca3",.44)}


def band(mesh, lower, upper, material):
    for i in range(len(lower)):
        j=(i+1)%len(lower)
        mesh.face([lower[i],lower[j],upper[j],upper[i]],material)


def tree(mesh,x,y,z,h):
    mesh.volume(oval(x,y,h*.048,h*.048,7),z,z+h*.6,"Trunk","Trunk")
    low=[(a,b,z+h*.45) for a,b in oval(x,y,h*.27,h*.23,8)]
    high=[(a,b,z+h*.73) for a,b in oval(x,y,h*.34,h*.29,8)]
    cap=[(a,b,z+h) for a,b in oval(x,y,h*.09,h*.08,8)]
    band(mesh,low,high,"Canopy 2")
    band(mesh,high,cap,"Canopy 0")
    mesh.surface(cap,"Crown Sun")


def hip_roof(mesh,foot,z,height,material):
    bottom=[(a,b,z) for a,b in foot]
    top=[(a,b,z+height) for a,b in shrink(foot,.70)]
    band(mesh,bottom,top,material)
    mesh.surface(top,material)


def pitched_roof(mesh,foot,z,rise,roof,wall):
    a,b,c,d=[(p[0],p[1],z) for p in foot]
    r0=(*across(a[:2],d[:2],.5),z+rise)
    r1=(*across(b[:2],c[:2],.5),z+rise)
    mesh.face([a,b,r1,r0],roof)
    mesh.face([r0,r1,c,d],roof)
    mesh.face([b,c,r1],wall)
    mesh.face([d,a,r0],wall)


def portico_label(mesh,x,y,z):
    # Bake Blender's bundled vector font into the same exported landmark mesh.
    import bpy
    font=bpy.data.curves.new("Letras del pórtico","FONT")
    font.body="UNA PUNO"
    font.size=2.15
    font.align_x="CENTER"
    font.resolution_u=3
    obj=bpy.data.objects.new("Inscripción",font)
    bpy.context.scene.collection.objects.link(obj)
    evaluated=obj.evaluated_get(bpy.context.evaluated_depsgraph_get())
    letters=evaluated.to_mesh()
    letters.calc_loop_triangles()
    for tri in letters.loop_triangles:
        mesh.face([(x+letters.vertices[i].co.x,y,z+letters.vertices[i].co.y) for i in tri.vertices],"Campus Cream")
    evaluated.to_mesh_clear()
    bpy.data.objects.remove(obj,do_unlink=True)
    bpy.data.curves.remove(font)


def civic(mesh,poi):
    z=poi["elevation"]
    mesh.surface(poi["polygon"],"Patio",z+.07)
    for path in poi["paths"]:
        mesh.surface(deck(path,4),"Path",strip=True)
    kind=poi["kind"]
    for wing in poi["structures"]:
        a,b,c,d=wing["polygon"]
        def at(u,v):
            return across(across(a,b,u),across(d,c,u),v)
        def quad(u,v,s,t):
            return [at(i,j) for i,j in rect(u,v,s,t)]
        foot=wing["polygon"]
        h=z+wing["height"]
        role=wing["role"]
        if role=="court":
            mesh.surface(foot,"Court Clay",h+.06)
            for u,v,s,t in [(0,.025,1,.04),(0,.96,1,.975),(.02,.03,.03,.97),(.97,.03,.98,.97),(.495,.03,.505,.97)]:
                mesh.surface(quad(u,v,s,t),"Trim",h+.09)
            continue
        clinic=kind=="hospital"
        walls="Clinic White" if clinic else "Andean Brick" if kind in ("university","library","sports") else "Campus Cream"
        trim="Clinic Teal" if clinic else "Campus Cream" if kind!="school" else "Andean Brick"
        levels=max(2,round(wing["height"]/4))
        mesh.volume(foot,z+.09,h,walls,trim)
        for k in range(levels):
            floor=z+wing["height"]*k/levels
            # Ribbon windows are interrupted by regularly spaced load-bearing piers.
            for side in (0,1):
                v=-.003 if side==0 else 1.003
                for j in range(7):
                    x0,y0=at((j+.13)/7,v)
                    x1,y1=at((j+.87)/7,v)
                    face=[(x0,y0,floor+1.1),(x1,y1,floor+1.1),(x1,y1,floor+2.6),(x0,y0,floor+2.6)]
                    mesh.face(face if side==0 else face[::-1],"Academic Glass")
        mesh.volume(shrink(foot,1.025),h-.45,h+.23,trim,trim)
        if role in ("auditorium","gym","classroom","library"):
            hip_roof(mesh,foot,h+.24,3.3 if role!="classroom" else 1.75,"Andean Brick" if kind=="school" else "Stadium Louver")
        else:
            mesh.volume(quad(.19,.61,.55,.84),h+.24,h+2.1,"Infrastructure Edge","Mechanical")
        # Portico opens to the planted court.
        canopy=quad(.30,-.17,.70,.03)
        mesh.volume(canopy,z+3.2,z+3.57,trim,trim)
        for u in (.32,.49,.68):
            mesh.volume(quad(u,-.15,u+.014,-.12),z+.1,z+3.2,walls,trim)
        if role=="emergency":
            mesh.surface(quad(.41,.31,.59,.7),"Clinic White",h+.25)
            mesh.surface(quad(.32,.42,.68,.59),"Clinic White",h+.26)
    parcel=poi["polygon"]
    x0,y0,x1,y1=bounds(parcel)
    cx,cy=poi["center"]
    if "UNA" in poi["id"]:
        # A tree-lined crosswalk links the buildings on each side of the quad.
        for yy in (cy-1,cy+1):
            mesh.surface(rect(x0+6,yy-.42,x1-6,yy+.42),"Path",z+.12)
        for i in range(10):
            for yy in (y0+4.5,y1-4.5):
                xx=x0+(x1-x0)*(i+.55)/10
                if abs(xx-cx)>12:
                    tree(mesh,xx,yy,z+.12,7.4+(i%3))
        if kind=="university":
            gy=y0+4.5
            for xx in (cx-8,cx+8):
                mesh.volume(rect(xx-1.4,gy-1.2,xx+1.4,gy+1.2),z+.1,z+8,"Andean Brick","Campus Cream")
            mesh.volume(rect(cx-10,gy-1.35,cx+10,gy+1.35),z+5.3,z+8.3,"Andean Brick","Campus Cream")
            portico_label(mesh,cx,gy-1.37,z+5.9)
            for xx in (cx-17,cx+17):
                mesh.surface(oval(xx,cy,6,4,18),"Path",z+.13)
                tree(mesh,xx,cy,z+.13,8)
    elif kind in ("hospital","school"):
        for pt in shrink(parcel,.89)[::2]:
            if not any(inside(pt,shrink(w["polygon"],1.14)) for w in poi["structures"]):
                tree(mesh,*pt,z+.12,6)
    a,b,c,d=poi["structures"][0]["polygon"]
    # The main walk joins the street to the entrance, with trees at the sides.
    x,y=across(a,b,.5)
    boundary=min((path[-1] for path in poi["paths"]),key=lambda p: math.dist(p[:2],(x,y)))
    mesh.surface(deck([boundary,(x,y,z+.17)],2.5),"Path",strip=True)


def rocky_island(mesh,poi):
    shore=poi["polygon"]
    top=poi["elevation"]
    profile=[(1.02,WATER_Z-.9),(1,WATER_Z+.18),(.92,WATER_Z+1.55),(.81,WATER_Z+4),(.70,WATER_Z+6.15),(.60,top)]
    rings=[[(a,b,h) for a,b in shrink(shore,k)] for k,h in profile]
    for a,b,mat in zip(rings,rings[1:],["Shore Sand","Shore Sand","Island Rock","Meadow 6","Canopy 1"]):
        band(mesh,a,b,mat)
    mesh.surface(rings[-1],"Lawn")
    x,y=poi["center"]
    mesh.surface(oval(x-2,y,13,13,28),"Infrastructure Stone",top+.33)
    # The inhabited east terrace meets the roadway. A broken rocky ridge rises to its west.
    center=(x-34,y+1)
    ridge=[]
    for i in range(21):
        angle=i*math.tau/21
        k=1+.11*math.sin(3*angle+.7)+.06*math.sin(7*angle)
        ridge.append((center[0]+k*26*math.cos(angle),center[1]+k*27*math.sin(angle)))
    previous=[(*p,top+.02) for p in ridge]
    for radius,h,dx,dy,mat in [(.84,3,-1,1,"Meadow 6"),(.67,6,-2,1,"Island Rock"),(.48,10,-2,2,"Meadow 4"),(.27,14,-1,3,"Island Rock")]:
        rim=[(a+dx,b+dy,top+h+1.2*math.sin(i*.9)) for i,(a,b) in enumerate(shrink(ridge,radius))]
        band(mesh,previous,rim,mat)
        previous=rim
    mesh.surface(previous,"Meadow 6")
    for dx,dy,h in [(0,32,8),(10,28,9),(20,23,6),(13,-23,9),(28,-17,7),(-7,-27,8),(-15,28,7),(-11,-31,5)]:
        tree(mesh,x+dx,y+dy,top,h)
    for i in range(23):
        theta=math.tau*i/23
        if abs(math.sin(theta))<.25 and math.cos(theta)>0:
            continue
        a,b=shore[round(i*len(shore)/23)%len(shore)]
        px=x+(a-x)*.92
        py=y+(b-y)*.92
        rock=oval(px,py,2.7+i%3,2.2,7)
        band(mesh,[(*p,WATER_Z+.7) for p in rock],[(*p,WATER_Z+2.8+i%3) for p in shrink(rock,.53)],"Island Rock")
        mesh.surface(shrink(rock,.53),"Shore Sand",WATER_Z+2.8+i%3)
    trail=[(x-8,y,top+.15),(x-13,y-11,top+.15),(x-9,y-18,top+.15),(x+11,y-18,top+.15),(x+16,y-10,top+.15)]
    mesh.surface(deck(trail,2.1),"Path",strip=True)


def pier(mesh,poi):
    start,end=poi["geometry"]
    z=end[2]
    mesh.surface(deck([start,end],9),"Timber",strip=True)
    for finger in poi["fingers"]:
        mesh.surface(deck(finger,3.4),"Timber",strip=True)
        x,y,_=finger[-1]
        mesh.volume(oval(x,y,.37,.37,8),WATER_Z-2,z+.78,"Timber","Campus Cream")
    x,y,_=end
    mesh.volume(oval(x,y,10,8,16,.6),z-.70,z+.12,"Reed Dark","Timber")
    for a,b in rect(x-4.2,y-3,x+4.2,y+3):
        mesh.volume(rect(a-.21,b-.21,a+.21,b+.21),z,z+3.1,"Timber","Timber")
    hip_roof(mesh,rect(x-4.9,y-3.7,x+4.9,y+3.7),z+3.1,1.45,"Reed Gold")
    dx,dy=end[0]-start[0],end[1]-start[1]
    length=math.hypot(dx,dy)
    nx,ny=-dy/length,dx/length
    for i in range(1,26):
        a,b,h=across(start,end,i/26)
        mesh.surface(deck([(a-4.4*nx,b-4.4*ny,h+.018),(a+4.4*nx,b+4.4*ny,h+.018)],.11),"Reed Dark",strip=True)
        if i%3==0:
            for s in (-1,1):
                px,py=a+s*nx*4.25,b+s*ny*4.25
                mesh.volume(oval(px,py,.34,.34,8),min(WATER_Z-2,h-2),h+.84,"Timber","Campus Cream")


def lake(mesh,poi):
    z=poi["elevation"]
    mesh.surface(poi["polygon"],"Lake Water",z)
    for i,strip in enumerate(poi["shoreBands"]):
        mesh.surface(strip,"Littoral Water" if i==0 else "Shallow Water",z+.045+i*.012,strip=True)
    for x,y,w in poi["ripples"]:
        mesh.surface([(x-w,y),(x-w*.2,y+.47),(x+w,y+.65),(x+w*.19,y-.35)],"Lake Ripple",z+.085)
    for x,y in poi["reedBeds"]:
        for j in range(18):
            t=j*2.4
            a=x+math.cos(t)*(1+math.sqrt(j)*.72)
            b=y+math.sin(t)*(1+math.sqrt(j)*.52)
            h=1.8+(j%4)*.36
            mesh.face([(a-.19,b,z),(a+.19,b,z),(a+.48,b+.17,z+h)],"Reed Tip")
            mesh.face([(a,b-.13,z),(a-.27,b+.21,z+h*.86),(a,b+.13,z)],"Reed Gold")


def reed_village(mesh,poi):
    z=poi["elevation"]
    for i,(x,y,rx,ry) in enumerate(poi["islands"]):
        outline=[(x+(a-x)*(1+.058*math.sin(j*.71+i)),y+(b-y)*(1+.08*math.cos(j*.83+i))) for j,(a,b) in enumerate(oval(x,y,rx,ry,28,.83))]
        mesh.volume(outline,z-.9,z+.43,"Reed Dark","Reed Gold")
        for j in range(2+i%2):
            cx=x-rx*.45+j*rx*.40
            cy=y+(-1)**j*ry*.22
            foot=rect(cx-2.6,cy-2,cx+2.6,cy+2)
            mesh.volume(foot,z+.43,z+3.15,"Reed Gold","Reed Gold")
            pitched_roof(mesh,rect(cx-3.3,cy-2.75,cx+3.3,cy+2.75),z+3.15,2.8,"Reed Dark","Reed Gold")
            for k in range(6):
                xx=cx-2.7+k
                for side in (-1,1):
                    mesh.face([(xx-.07,cy+2.76*side,z+3.17),(xx+.07,cy+2.76*side,z+3.17),
                               (xx+.07,cy,z+6),(xx-.07,cy,z+6)],"Reed Gold")
            mesh.surface(rect(cx-1.2,cy-3.3,cx+1.2,cy-1.9),"Timber",z+.47)
            mesh.face([(cx-.65,cy-2.02,z+.44),(cx+.65,cy-2.02,z+.44),(cx+.65,cy-2.02,z+2.35),(cx-.65,cy-2.02,z+2.35)],"Timber")
        for a,b in outline[::2]:
            dx,dy=a-x,b-y
            mesh.face([(a-.35,b,z+.43),(a+.35,b,z+.43),(a+dx*.075,b+dy*.075,z-.13)],"Reed Gold")
        if i in (2,5):
            cx,cy=x+rx*.26,y+ry*.46
            for a,b in rect(cx-1.5,cy-1.35,cx+1.5,cy+1.35):
                mesh.volume(rect(a-.20,b-.20,a+.20,b+.20),z+.43,z+7.1,"Timber","Timber")
            mesh.volume(rect(cx-2,cy-1.8,cx+2,cy+1.8),z+4.2,z+4.55,"Timber","Reed Gold")
            pitched_roof(mesh,rect(cx-2.4,cy-2.1,cx+2.4,cy+2.1),z+7.1,1.8,"Reed Gold","Reed Dark")
        for j in range(7):
            yj=y-ry*.72+j*.6
            mesh.surface(deck([(x-rx*.32,yj,z+.47),(x+rx*.32,yj,z+.47)],.25),"Reed Dark",strip=True)
    for line in poi["walkways"]:
        mesh.surface(deck(line,1.6),"Timber",strip=True)
