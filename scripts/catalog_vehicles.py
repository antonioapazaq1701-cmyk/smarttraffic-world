"""Static metric fleet with reusable wheel origins and editable component groups."""

import math

from catalog_scene import Catalog
from generate_world import MeshBuffer
from vehicle_models import BODY, GLASS, LIGHT, METAL, REAR, ROOF, SIGNAL, TIRE, bands, build_mesh, cab, cylinder, footprint, loft, volume
from world_data import rect

ROWS = [
    ("Automóviles", [
        ("sedan","Sedán",4.55,1.83,1.46,"#9b5052"), ("hatch","Hatchback",3.76,1.73,1.56,"#527e8a"),
        ("sport","Deportivo",4.63,1.96,1.23,"#cc713e"), ("suv","SUV",4.86,1.95,1.81,"#627b55"),
        ("taxi","Taxi",4.48,1.83,1.49,"#e4b343")]),
    ("Utilitarios y dos ruedas", [
        ("pickup","Pickup doble cabina",5.38,2.02,1.94,"#5a7789"), ("utility","Camioneta utilitaria",4.61,1.96,2.04,"#8c644b"),
        ("minivan","Miniván",4.87,1.93,1.91,"#856d88"), ("motorcycle","Motocicleta",2.20,.83,1.29,"#b85749"),
        ("bicycle","Bicicleta",1.78,.61,1.05,"#478871")]),
    ("Transporte y emergencia", [
        ("bus","Autobús urbano",10.8,2.52,3.17,"#4c8577"), ("coach","Autobús interprovincial",12.4,2.55,3.67,"#426692"),
        ("ambulance","Ambulancia",5.75,2.12,2.57,"#eae9de"), ("police","Patrullero",4.76,1.9,1.59,"#dde1dd"),
        ("fire","Camión de bomberos",8.2,2.44,3.24,"#aa3435")]),
    ("Carga y embarcaciones", [
        ("truck","Camión de carga",8.9,2.50,3.55,"#74828b"), ("trailer","Tractocamión y tráiler",16.2,2.55,3.95,"#395c75"),
        ("GEO-LANCHA-1","Lancha de pasajeros",8.5,3.1,2.25,"#527c8d"), ("GEO-LANCHA-2","Bote abierto",6.3,2.3,1.2,"#ab6956"),
        ("GEO-LANCHA-3","Lancha cabinada",8.5,3.1,2.7,"#45677b")]),
    ("Embarcaciones ligeras", [
        ("GEO-LANCHA-4","Bote de trabajo",6.3,2.3,1.38,"#557d6c"), ("GEO-LANCHA-5","Lancha recreativa",8.5,3.1,1.68,"#cb874d")]),
]


def frame_member(mesh,a,b,radius,material):
    from mathutils import Vector
    start, end = Vector(a),Vector(b)
    turn = (end-start).to_track_quat('Z','Y')
    loops = [[tuple(center+turn @ Vector((radius*math.cos(t),radius*math.sin(t),0)))
              for t in [i*math.tau/8 for i in range(8)]] for center in (start,end)]
    for i in range(8):
        j=(i+1)%8
        mesh.face([loops[0][i],loops[0][j],loops[1][j],loops[1][i]],material)


def passenger(mesh,key,l,w,h,wheel):
    radius=.295 if key=="sport" else .34
    for x in (-l*.31,l*.31):
        for side in (-1,1):
            wheel(x,side*(w/2-.115),radius,.23,side)
    roof_height=h-(.13 if key in ("taxi","police") else 0)
    sill=h*(.65 if key in ("suv","utility","minivan") else .58)
    shell=w*.942
    low=footprint(-l*.49,l*.49,shell*.92,.24)
    shoulders=footprint(-l*.5,l*.49,shell,.24)
    loft(mesh,low,shoulders,radius*.91,sill,BODY,BODY)
    roofs={"hatch":(-.44,.22,.14,.16),"sport":(-.24,.27,.20,.46),
           "suv":(-.44,.31,.09,.20),"utility":(-.46,.34,.07,.16),
           "minivan":(-.45,.41,.07,.24)}
    lo,hi,rear,front=roofs.get(key,(-.30,.27,.36,.33))
    loft(mesh,footprint(l*lo,l*hi,shell*.95,.23),
         footprint(l*lo+rear,l*hi-front,shell*.77,.19),sill,roof_height-.06,GLASS,BODY)
    volume(mesh,l*lo+rear,l*hi-front,shell*.788,roof_height-.07,roof_height)
    if key in ("suv","utility"):
        bands(mesh,-l*.43,l*.43,shell,radius*.98,radius*1.37,TIRE)
        for side in (-1,1):
            volume(mesh,-l*.32,l*.15,.045,h,h+.03,METAL,side*w*.31)
    if key=="sport":
        volume(mesh,-l*.472,-l*.38,w*.87,sill+.055,sill+.103,BODY)
    for side in (-1,1):
        y=side*shell*.32
        volume(mesh,l*.476,l*.499,shell*.23,sill-.12,sill-.035,LIGHT,y)
        volume(mesh,-l*.504,-l*.48,shell*.22,sill-.14,sill-.03,REAR,y)
        for x in (-l*.17,l*.102):
            volume(mesh,x,x+.14,.032,sill-.13,sill-.105,METAL,side*shell*.48)
    volume(mesh,l*.475,l*.505,w*.4,sill-.29,sill-.15,TIRE)
    if key=="taxi":
        volume(mesh,-.17,.14,.50,roof_height,h,"Taxi Gold")
    if key=="police":
        bands(mesh,-l*.38,l*.38,shell,sill-.18,sill-.04,"Patrol Blue")
        volume(mesh,-.23,-.08,.35,roof_height,h,"Patrol Blue",-.19)
        volume(mesh,-.23,-.08,.35,roof_height,h,SIGNAL,.19)


def cycle(mesh,wheel,l,w,h):
    back=(-l*.30,0,.345)
    front=(l*.30,0,.345)
    seat=(-.15,0,.82)
    crank=(-.024,0,.30)
    steer=(.37,0,.86)
    wheel(back[0],0,back[2],.052,0)
    wheel(front[0],0,front[2],.052,0)
    for a,b,material in [(back,seat,BODY),(back,crank,BODY),(seat,crank,BODY),(crank,steer,BODY),
                         (seat,steer,BODY),(steer,front,METAL),(steer,(.36,0,1.02),METAL),
                         ((.36,-w/2,1.02),(.36,w/2,1.02),TIRE)]:
        frame_member(mesh,a,b,.024,material)
    volume(mesh,-.27,-.06,.15,.82,.89,TIRE)
    cylinder(mesh,crank[0],0,crank[2],.085,.12,METAL)


def boat(mesh,key,l,w,h):
    plan=[(-.50,-.42),(.17,-.47),(.37,-.33),(.50,0),(.37,.33),(.17,.47),(-.50,.42)]
    deck=[(a*l,b*w) for a,b in plan]
    keel=[(a*l*.88,b*w*.56) for a,b in plan]
    loft(mesh,keel,deck,.03,.70,BODY,"Boat Deck")
    loft(mesh,[(x*.99,y*.99) for x,y in deck],deck,.64,.74,ROOF,"Boat Deck")
    if key.endswith(("1","3")):
        loft(mesh,footprint(-l*.32,l*.15,w*.77,.25),footprint(-l*.28,l*.075,w*.69,.20),.74,h-.15,GLASS,ROOF)
        volume(mesh,-l*.31,l*.10,w*.78,h-.15,h,ROOF)
    else:
        for x in (-.31,-.08,.16):
            volume(mesh,l*x-.15,l*x+.15,w*.71,.79,min(h,1.10),"Boat Seat")
        volume(mesh,.03,.42,.51,.81,min(h,1.34),BODY)
    volume(mesh,-l*.53,-l*.46,.32,.42,1.02,TIRE)


def create_catalog(bpy,output):
    colors={BODY:"#ffffff",GLASS:"#395661",TIRE:"#252a2d",METAL:"#929b9c",LIGHT:"#f8e9b0",REAR:"#ae3138",
            SIGNAL:"#bd4248",ROOF:"#dfded3","Taxi Gold":"#e2a33a","Patrol Blue":"#2b4d80",
            "Boat Deck":"#d5c4a1","Boat Seat":"#8d674d","Plate":"#efeee1"}
    colors.update({key:tone for _,row in ROWS for key,_,_,_,_,tone in row})
    catalog=Catalog(bpy,"SmartTraffic_Vehicles",colors)
    catalog.materials[GLASS].node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value=.34
    stage=catalog.stage(94,56)
    for row_index,(category,entries) in enumerate(ROWS):
        col=catalog.collection(category)
        y=21-10.5*row_index
        catalog.text(stage,category+" | Categoría",category,.86,(-29,y+4.32,-.115),"Paper")
        for index,(key,title,l,w,h,_) in enumerate(entries):
            ident=key if key.startswith("GEO-") else "VEH-"+key.upper()
            x=-36+18*index
            catalog.bay(stage,ident,title,x,y,17.35,7.45,.59)
            root=catalog.root(ident,title,col,x,y+.38)
            root["dimensions_m"]=[l,w,h]
            body=MeshBuffer()
            driven=root
            wheel_index=0

            def wheel(px,py,radius,width,side):
                nonlocal wheel_index
                wheel_index+=1
                shape=MeshBuffer()
                cylinder(shape,0,0,0,radius,width,TIRE,16)
                hub=side*width*.47 if side else 0
                cylinder(shape,0,hub,0,radius*.58,width*.2 if side else width*1.07,METAL,12)
                if key=="bicycle":
                    # Thin tire with a spoked wheel instead of a solid automobile rim.
                    shape=MeshBuffer()
                    for i in range(16):
                        t=i*math.tau/16
                        s=(i+1)*math.tau/16
                        frame_member(shape,(radius*math.cos(t),0,radius*math.sin(t)),(radius*math.cos(s),0,radius*math.sin(s)),.016,TIRE)
                        if i%2==0:
                            frame_member(shape,(0,0,0),(radius*math.cos(t),0,radius*math.sin(t)),.005,METAL)
                obj=catalog.mesh(col,f"{ident} | Rueda {wheel_index:02}",shape,driven)
                obj.location=(px,py,radius)
                obj["rotation_axis"]="Y"

            marine=key.startswith("GEO-")
            if marine:
                boat(body,key,l,w,h)
            elif key=="bicycle":
                cycle(body,wheel,l,w,h)
            elif key=="trailer":
                tractor=MeshBuffer()
                build_mesh(tractor,"truck",5.8,w,3.4,wheel)
                # Keep only the tractor's reusable wheels and model a cab on its own root.
                for child in root.children:
                    child.location.x+=5.08
                tractor=MeshBuffer()
                volume(tractor,2.5,8.08,w*.92,.59,.98,METAL)
                volume(tractor,5.2,8.05,w*.94,.98,2.16)
                cab(tractor,5.25,7.97,w*.9,2.15,3.32)
                volume(tractor,8.05,8.13,w*.68,1.16,1.36,METAL)
                catalog.mesh(col,ident+" | Tractor",tractor,root)
                driven=catalog.root(ident+"-CAJA","Semirremolque",col,0,0)
                driven.parent=root
                driven.location=(2.25,0,0)
                driven["rotation_axis"]="Z"
                volume(body,-10.35,.06,w*.99,1.24,h)
                for yy in (-1,1):
                    for i in range(17):
                        volume(body,-10.15+i*.57,-10.11+i*.57,.025,1.39,h-.15,ROOF,yy*w*.499)
                for px in (-8.7,-7.58,-6.46):
                    for side in (-1,1):
                        wheel(px,side*(w/2-.15),.5,.30,side)
                plate=MeshBuffer()
                volume(plate,-10.365,-10.34,.49,.94,1.12,"Plate")
                catalog.mesh(col,ident+" | Soporte posterior",plate,driven)
            elif key in ("pickup","motorcycle","bus","coach","ambulance","fire","truck"):
                build_mesh(body,key,l,w,h,wheel)
                if key in ("bus","coach"):
                    for pos in ([.36,-.17] if key=="bus" else [.37]):
                        volume(body,l*pos-l*.038,l*pos+l*.038,.06,.66,h*.79,TIRE,-w*.475)
                if key=="ambulance":
                    for yside in (-1,1):
                        for a,b,z0,z1 in [(-1.0,-.66,1.54,2.15),(-1.16,-.5,1.73,1.96)]:
                            volume(body,a,b,.04,z0,z1,SIGNAL,yside*w*.476)
            else:
                passenger(body,key,l,w,h,wheel)
            if key=="taxi":
                catalog.text(col,ident+" | Letrero","TAXI",.085,(-.02,-.251,h-.105),"Ink",parent=root,upright=True)
            if key=="police":
                catalog.text(col,ident+" | Leyenda","POLICÍA",.19,(-.29,-w*.478,h*.58-.32),"Paper",parent=root,upright=True)
            body.materials=[key if material==BODY else material for material in body.materials]
            catalog.mesh(col,ident+" | Carrocería" if not marine else ident+" | Casco",body,driven)
            if key not in ("bicycle","trailer") and not marine:
                plates=MeshBuffer()
                for sign in (-1,1):
                    z=.65 if key=="motorcycle" else .48 if h<2 else .85
                    place=sign*l*(.477 if key=="motorcycle" else .505)
                    width=.31 if key=="motorcycle" else .49
                    volume(plates,place-.016,place+.016,width,z,z+.13,"Plate")
                catalog.mesh(col,ident+" | Soportes de placa",plates,root)
            if marine:
                drive=MeshBuffer()
                cylinder(drive,0,0,0,.095,.15,METAL,8)
                volume(drive,-.11,-.05,.048,-.17,.15,METAL)
                obj=catalog.mesh(col,ident+" | Hélice",drive,root)
                obj.location=(-l*.52,0,.24)
                obj.rotation_euler.z=math.pi/2
    catalog.save(output,93)
    catalog.export(output,"vehicles")
    return catalog
