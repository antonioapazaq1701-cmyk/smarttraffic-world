"""Static road equipment inspired by Peru's MTC traffic-control manual."""

import math

from catalog_scene import Catalog
from generate_world import MeshBuffer
from world_data import rect

COLORS = {"Metal":"#9ba6a5","Dark":"#222c30","White":"#fbfae9","Red":"#bd302f","Yellow":"#edbc35",
          "Green":"#2c694b","Blue":"#285f89","Orange":"#e57537","Concrete":"#adb0a4","Bike Green":"#548363"}

SIGNALS = [
    ("VERT","Vehicular vertical", "vertical"), ("HOR","Vehicular horizontal","horizontal"),
    ("SUS","Suspendido","suspended"), ("DIR","Con flechas","arrows"),
    ("PED","Peatonal","pedestrian"), ("BICI","Para ciclovía","bicycles"),
    ("INT","Intermitente","flash"), ("TMP","Con temporizador","timer"),
    ("TUN","Para túnel","tunnel"), ("REV","Carril reversible","reversible")]

SIGNS = [
    ("R1","PARE","stop","PARE"),("R2","Ceda el paso","yield","CEDA"),
    ("VEL30","Límite 30 km/h","speed","30"),("VEL60","Límite 60 km/h","speed","60"),
    ("OBL","Sentido obligatorio","mandatory","right"),("NOE","Prohibido el ingreso","noentry",""),
    ("NOG","Giro prohibido","prohibited","left"),("EST","Estacionamiento","parking","E"),
    ("CUR","Curva","warning","curve"),("PEN","Pendiente","warning","grade"),
    ("TUN","Túnel","warning","tunnel"),("PUE","Puente","warning","bridge"),
    ("HOS","Hospital","info","H"),("DES","Destinos interurbanos","guide","MADRID"),
    ("ORI","Orientación interurbana","guide","MANHATTAN")]

MARKS = [
    ("CON","Línea continua"),("DIS","Línea discontinua"),("CEA","Paso peatonal"),("FLE","Flechas direccionales"),
    ("DET","Línea de detención"),("CAR","Delimitación de carriles"),("EST","Estacionamiento"),("CIC","Ciclovía")]

EXTRAS = [("CON","Conos"),("BAR","Barrera de seguridad"),("GUA","Guardavía"),("RED","Reductor de velocidad"),
          ("BOL","Bolardos"),("CIE","Cierre temporal")]


def box(mesh,x,y,z,w,d,h,material):
    mesh.volume(rect(x-w/2,y-d/2,x+w/2,y+d/2),z,z+h,material,material)


def disk(sides,r,angle=0):
    return [(r*math.cos(angle+i*math.tau/sides),r*math.sin(angle+i*math.tau/sides)) for i in range(sides)]


def face(mesh,shape,x,y,z,material,scale=1):
    mesh.face([(x+a*scale,y,z+b*scale) for a,b in shape],material)


def plaque(mesh,shape,x,y,z,depth,material):
    front=[(x+a,y,z+b) for a,b in shape]
    rear=[(a,y+depth,b) for a,_,b in front]
    mesh.face(front,material)
    mesh.face(rear[::-1],material)
    for i in range(len(front)):
        j=(i+1)%len(front)
        mesh.face([front[i],rear[i],rear[j],front[j]],material)


def line(mesh,points,width,x,y,z,material):
    for (a,b),(c,d) in zip(points,points[1:]):
        length=math.hypot(c-a,d-b)
        u,v=(b-d)*width/(2*length),(c-a)*width/(2*length)
        face(mesh,[(a+u,b+v),(c+u,d+v),(c-u,d-v),(a-u,b-v)],x,y,z,material)


ARROW=[(-.11,-.40),(.11,-.40),(.11,.065),(.31,.065),(0,.41),(-.31,.065),(-.11,.065)]


def symbol(mesh,variant,x,y,z,material,scale=1):
    def stroke(points,width):
        line(mesh,[(a*scale,b*scale) for a,b in points],width*scale,x,y,z,material)
    if variant in ("up","down","left","right"):
        angle={"up":0,"down":math.pi,"left":math.pi/2,"right":-math.pi/2}[variant]
        c,s=math.cos(angle),math.sin(angle)
        face(mesh,[(a*c-b*s,a*s+b*c) for a,b in ARROW],x,y,z,material,scale)
    elif variant=="pedestrian":
        face(mesh,disk(10,.09),x,y,z+.33*scale,material,scale)
        stroke([(-.19,-.34),(0,-.028),(.04,.21),(.20,.05)],.09)
        stroke([(.16,-.32),(.105,-.15),(0,-.028)],.09)
        stroke([(-.15,.055),(.04,.21)],.085)
    elif variant=="bicycle":
        for dx in (-.22,.23):
            ring=disk(12,.155)
            stroke([(a+dx,b-.10) for a,b in [*ring,ring[0]]],.033)
        stroke([(-.22,-.10),(-.075,.10),(.02,-.10),(-.22,-.10)],.04)
        stroke([(-.075,.10),(.15,.10),(.02,-.10)],.039)
        stroke([(.23,-.10),(.13,.225),(.05,.225)],.04)
    elif variant=="curve":
        stroke([(-.02,-.30),(-.02,-.06),(.13,.09),(.13,.28)],.10)
        stroke([(-.04,.14),(.13,.31),(.28,.14)],.075)
    elif variant=="grade":
        face(mesh,[(-.34,-.26),(.37,-.26),(.37,.18)],x,y,z,material,scale)
    elif variant=="bridge":
        stroke([(-.35,.22),(-.17,.22),(-.1,.08),(.1,.08),(.17,.22),(.35,.22)],.075)
        stroke([(-.35,-.20),(-.17,-.20),(-.1,-.06),(.1,-.06),(.17,-.20),(.35,-.20)],.075)
    elif variant=="tunnel":
        stroke([(-.31,-.28),(-.31,0),(-.268,.155),(-.155,.268),(0,.31),(.155,.268),(.268,.155),(.31,0),(.31,-.28)],.09)
        stroke([(0,-.29),(0,-.08)],.055)
    elif variant=="cross":
        stroke([(-.30,-.30),(.30,.30)],.12)
        stroke([(-.30,.30),(.30,-.30)],.12)


def lens(catalog,col,root,code,x,z,color,icon="",depth=-.19):
    key=f"{root.name} | Lente {code}"
    bpy=catalog.bpy
    source=catalog.materials[color]
    mat=source.copy()
    mat.name=key
    shader=mat.node_tree.nodes["Principled BSDF"]
    lens_colors = {"Red": (1,.012,.015,1), "Yellow": (1,.57,.025,1), "Green": (.025,.85,.16,1)}
    shader.inputs["Emission Color"].default_value=lens_colors[color]
    shader.inputs["Emission Strength"].default_value=.65
    catalog.materials[key]=mat
    buf=MeshBuffer()
    plaque(buf,disk(20,.198),0,0,0,.10,key if not icon else "Dark")
    if icon:
        # Glyph and lens share a parent object and the independently editable emission material.
        symbol(buf,icon,0,-.008,0,key,.42)
    obj=catalog.mesh(col,key,buf,root)
    obj.location=(x,depth,z)
    obj["component"]="signal_light"
    obj["color"]=color


def signal(catalog,col,root,kind):
    mesh=MeshBuffer()
    horizontal=kind in ("horizontal","suspended","tunnel","reversible")
    lower=kind in ("pedestrian","bicycles")
    height=4.55 if kind=="suspended" else (2.23 if lower else 2.82)
    count=1 if kind=="flash" else (2 if lower or kind in ("reversible","tunnel") else 3)
    width=.56+(count-1)*.47 if horizontal else .56
    h=.59 if horizontal else .59+.43*(count-1)
    center=.57 if kind=="suspended" else 0
    pole=-2.1 if kind=="suspended" else 0
    if kind=="tunnel":
        height=3.83
        for x in (-2.15,2.15):
            box(mesh,x,.30,0,.31,.32,height+.17,"Concrete")
        box(mesh,0,.30,height-.01,4.61,.31,.34,"Concrete")
    else:
        box(mesh,pole,.30,0,.32,.32,.13,"Concrete")
        box(mesh,pole,.30,.13,.13,.13,height-.13,"Metal")
    if kind=="suspended":
        box(mesh,(pole+center)/2,.30,height-.10,center-pole+.2,.16,.16,"Metal")
    box(mesh,center,.025,height-h/2,width,.34,h,"Dark")
    for i in range(count):
        x=center+(i-(count-1)/2)*.47 if horizontal else center
        z=height if horizontal else height+(.5*(count-1)-i)*.43
        facecolors=["Red","Yellow","Green"] if count==3 else (["Red","Green"] if count==2 else ["Yellow"])
        icon=({"arrows":["left","up","right"],"pedestrian":["pedestrian","pedestrian"],"bicycles":["bicycle","bicycle"],
               "tunnel":["cross","down"],"reversible":["cross","down"]}.get(kind) or [""]*count)[i]
        lens(catalog,col,root,str(i+1),x,z,facecolors[i],icon)
        box(mesh,x,-.222,z+.175,.35,.16,.062,"Dark")
    if kind=="timer":
        box(mesh,.64,-.002,height-.32,.63,.34,.64,"Dark")
        catalog.text(col,root.name+" | Indicador","25",.30,(.64,-.183,height-.115),"Yellow",parent=root,upright=True)
    catalog.mesh(col,root.name+" | Soporte y carcasa",mesh,root)


def sign(catalog,col,root,kind,value):
    mesh=MeshBuffer()
    base=2.06
    xposts=(-.85,.85) if kind=="guide" else (0,)
    for x in xposts:
        box(mesh,x,.14,0,.26,.26,.11,"Concrete")
        box(mesh,x,.14,.10,.085,.085,base,"Metal")
    shape={"stop":disk(8,.65,math.pi/8),"yield":disk(3,.762,-math.pi/2),"warning":disk(4,.76),
           "info":rect(-.53,-.53,.53,.53),"parking":rect(-.52,-.58,.52,.58),"guide":rect(-1.27,-.48,1.27,.48)}.get(kind,disk(32,.59))
    border={"stop":"Red","yield":"Red","warning":"Yellow","info":"Blue","parking":"Blue","guide":"Green","mandatory":"Blue"}.get(kind,"Red")
    plaque(mesh,shape,0,-.04,base,.09,border)
    inset=.88 if kind in ("stop","guide","info","warning","parking","mandatory") else .73
    if kind in ("stop","guide","warning","info","parking"):
        face(mesh,shape,0,-.043,base,"Dark" if kind=="warning" else "White",.94)
        face(mesh,shape,0,-.045,base,border,inset)
    elif kind in ("yield","speed","prohibited"):
        face(mesh,shape,0,-.045,base,"White",inset)
    text={"stop":("PARE",.29,"White"),"yield":("CEDA",.19,"Dark"),"speed":(value,.37,"Dark"),
          "info":(value,.48,"White"),"parking":(value,.47,"White"),"guide":(value,.25,"White")}.get(kind)
    if text:
        word,size,color=text
        z=base+(-.11 if kind=="yield" else -.13)
        catalog.text(col,root.name+" | Leyenda",word,size,(-.25 if kind=="guide" else 0,-.075,z),color,parent=root,upright=True)
        if kind=="speed":
            catalog.text(col,root.name+" | Unidad","km/h",.105,(0,-.066,base-.28),"Dark",parent=root,upright=True)
        if kind=="guide":
            symbol(mesh,"up",.90,-.065,base,"White",.77)
    if kind in ("warning","mandatory","prohibited"):
        symbol(mesh,value,0,-.060,base,"White" if kind=="mandatory" else "Dark",.9)
    if kind=="noentry":
        face(mesh,rect(-.38,-.10,.38,.10),0,-.060,base,"White")
    if kind=="prohibited":
        line(mesh,[(-.39,.39),(.39,-.39)],.12,0,-.069,base,"Red")
    catalog.mesh(col,root.name+" | Panel y poste",mesh,root)


def marking(mesh,key):
    box(mesh,0,.12,.011,5.55,3.72,.042,"Pavement")
    z=.059
    def stripe(x,y,w,h,color="White"):
        mesh.surface(rect(x-w/2,y-h/2,x+w/2,y+h/2),color,z)
    if key=="CON":
        stripe(0,.12,5.03,.15,"Yellow")
    elif key=="DIS":
        for x in (-1.92,-.64,.64,1.92):
            stripe(x,.12,.86,.15)
    elif key=="CEA":
        for x in (-1.89,-1.26,-.63,0,.63,1.26,1.89):
            stripe(x,.12,.29,2.53)
    elif key=="DET":
        stripe(.82,.12,.28,3.4)
        stripe(-.86,.12,1.65,.13,"Yellow")
    elif key=="FLE":
        for x,y,angle in [(-1.5,.13,-.5),(0,.13,0),(1.5,.13,.5)]:
            c,s=math.cos(angle),math.sin(angle)
            mesh.surface([(x+a*c-b*s,y+a*s+b*c) for a,b in [(u*1.25,v*2.43) for u,v in ARROW]],"White",z)
    elif key=="CAR":
        for y in (-1.37,1.62):
            stripe(0,y,5.15,.13)
        for x in (-1.73,0,1.73):
            stripe(x,.12,1.06,.13,"Yellow")
    elif key=="EST":
        stripe(0,-.92,5.05,.13)
        for x in (-2.45,-.82,.82,2.45):
            stripe(x,.15,.12,2.15)
    else:
        stripe(0,.12,5.30,2.9,"Bike Green")
        buf=MeshBuffer()
        symbol(buf,"bicycle",0,0,0,"White",3.5)
        for vertices,mat in zip(buf.faces,buf.materials):
            mesh.face([(buf.vertices[i][0],buf.vertices[i][2],z+.018) for i in vertices][::-1],mat)


def hardware(mesh,key):
    def round_base(x,y,r,top,height,material):
        mesh.volume([(x+a,y+b) for a,b in disk(12,r)],top,top+height,material,material)
    if key in ("CON","BOL"):
        for x in (-1.55,0,1.55):
            round_base(x,0,.34 if key=="CON" else .23,0,.092,"Dark")
            if key=="BOL":
                round_base(x,0,.12,.09,1.02,"Yellow")
                round_base(x,0,.124,.82,.14,"Dark")
            else:
                for a,b,h0,h1,color in [(.245,.168,.09,.43,"Orange"),(.168,.122,.43,.61,"White"),(.122,.045,.61,.88,"Orange")]:
                    lower=[(x+u,v,h0) for u,v in disk(12,a)]
                    upper=[(x+u,v,h1) for u,v in disk(12,b)]
                    for i in range(12):
                        j=(i+1)%12
                        mesh.face([lower[i],lower[j],upper[j],upper[i]],color)
                    mesh.surface(upper,color)
    elif key=="BAR":
        for width,z,h in [(.73,0,.15),(.48,.151,.23),(.29,.382,.43)]:
            box(mesh,0,0,z,4.8,width,h,"Concrete")
        for x in (-2.03,-1.35,-.67,0,.67,1.35,2.03):
            box(mesh,x,-.248,.30,.29,.022,.13,"Yellow")
    elif key=="GUA":
        for x in (-2.37,-.8,.8,2.37):
            box(mesh,x,.1,0,.095,.15,1.07,"Metal")
        for z,y in [(.76,-.09),(.86,-.15),(.95,-.09),(1.04,-.15)]:
            box(mesh,0,y,z,5.25,.07,.077,"Metal")
    elif key=="RED":
        for i in range(12):
            box(mesh,(i-5.5)*.4,0,0,.395,1.02,.12,"Yellow" if i%2 else "Dark")
        for y in (-.52,.52):
            face(mesh,rect(-2.4,0,2.4,.12),0,y,0,"Dark")
    else:
        for x in (-2.2,2.2):
            box(mesh,x,0,0,.095,1.2,.095,"Metal")
            box(mesh,x,0,.095,.095,.12,1.31,"Metal")
        for h in (.49,.98):
            box(mesh,0,0,h,4.7,.125,.21,"White")
            for x in (-1.85,-.9,0,.9,1.85):
                box(mesh,x,-.068,h+.015,.44,.018,.187,"Red")


def create_catalog(bpy,output):
    catalog=Catalog(bpy,"SmartTraffic_RoadEquipment",COLORS)
    stage=catalog.stage(58,72)
    groups=[
        ("Semáforos",[SIGNALS[:5],SIGNALS[5:]],signal),
        ("Señalización vertical",[SIGNS[i:i+5] for i in range(0,len(SIGNS),5)],sign),
        ("Señalización horizontal",[MARKS[:5],MARKS[5:]],marking),
        ("Equipamiento vial",[EXTRAS],hardware)]
    y=30
    for number,(category,rows,build) in enumerate(groups,1):
        col=catalog.collection(category)
        catalog.text(stage,category+" | Categoría",category,.88,(-11.6,y+4.35,-.10),"Paper")
        for entries in rows:
            for i,(code,label,*params) in enumerate(entries):
                x=(i-(len(entries)-1)/2)*min(9,51/len(entries))
                ident=f"VIAL-{number}-{code}"
                catalog.bay(stage,ident,label,x,y,8.1,6.08,.46)
                root=catalog.root(ident,label,col,x,y+.24)
                if number in (1,2):
                    build(catalog,col,root,*params)
                else:
                    buf=MeshBuffer()
                    build(buf,code)
                    catalog.mesh(col,ident+" | Pieza",buf,root)
            y-=8.3
    catalog.save(output,82)
    catalog.export(output,"road_equipment")
    return catalog
