"""Shared low-poly body, appearance and gait parameters in Blender's metric axes."""

import math

APPEARANCES = [
    ["#b75242", "#ded3b7", "#a97755", "#322f2e"],
    ["#356d83", "#3e4e5a", "#bd895d", "#383535"],
    ["#dfac4d", "#354c55", "#855638", "#252725"],
    ["#66824f", "#b9a185", "#c39471", "#48362e"],
    ["#86678c", "#434955", "#6c4633", "#262621"],
    ["#d8e3d5", "#405e68", "#d29f78", "#624534"],
    ["#ba7250", "#445e5d", "#8d5d47", "#312a29"],
    ["#4d7372", "#cdbca6", "#b98565", "#40403b"],
    ["#cb7880", "#3f536d", "#995d44", "#392a27"],
    ["#5c6b9a", "#d0be9a", "#dbac87", "#564638"],
]

STEP_LENGTH = 1.23
HIP_HEIGHT = .84
FOOT_LIFT = .065


def body_part(name, color, swing, pivot, sections):
    """Build beveled octagonal sections about the vertical axis."""
    vertices = []
    for x, y, z, depth, width in sections:
        a, b = depth / 2, width / 2
        for u, v in ((1,.63),(.63,1),(-.63,1),(-1,.63),(-1,-.63),(-.63,-1),(.63,-1),(1,-.63)):
            vertices.append([round(x+u*a, 4), round(y+v*b, 4), z])
    faces = [list(range(7,-1,-1)), list(range(len(vertices)-8,len(vertices)))]
    for lower in range(0,len(vertices)-8,8):
        for i in range(8):
            j = (i+1)%8
            faces.append([lower+i, lower+j, lower+8+j, lower+8+i])
    return {"name":name, "color":color, "swing":swing, "pivot":pivot, "vertices":vertices, "faces":faces}


def body_parts():
    part = body_part
    yield part("Torso",0,0,[0,0,0],[(-.015,0,.87,.235,.33),(-.012,0,1.28,.26,.41),(.005,0,1.42,.235,.32)])
    yield part("Cadera",1,0,[0,0,0],[(-.01,0,.80,.235,.29),(-.008,0,.92,.245,.31)])
    yield part("Cabeza",2,0,[0,0,0],[(.01,0,1.38,.10,.10),(.024,0,1.54,.173,.166),(.022,0,1.66,.172,.168)])
    yield part("Cabello",3,0,[0,0,0],[(-.018,0,1.605,.142,.168),(.011,0,1.68,.177,.174),(.006,0,1.735,.133,.13)])
    for side,label in ((1,"izq."),(-1,"der.")):
        thigh_y, shoulder_y = side*.10, side*.21
        yield part(f"Pierna {label}",1,.47*side,[0,thigh_y,HIP_HEIGHT],[
            (.005,thigh_y,.075,.107,.11),(.01,thigh_y,.435,.131,.129),(-.006,thigh_y,.86,.17,.15)])
        yield part(f"Zapato {label}",3,.47*side,[0,thigh_y,HIP_HEIGHT],[
            (.055,thigh_y,.012,.238,.132),(.056,thigh_y,.113,.225,.12)])
        yield part(f"Manga {label}",0,-.36*side,[-.01,shoulder_y,1.325],[
            (.003,shoulder_y+side*.015,1.13,.103,.10),(-.012,shoulder_y,1.34,.134,.116)])
        yield part(f"Brazo {label}",2,-.36*side,[-.01,shoulder_y,1.325],[
            (.035,shoulder_y+side*.019,.885,.082,.078),(.022,shoulder_y+side*.016,1.02,.085,.083),
            (.005,shoulder_y+side*.015,1.153,.096,.096)])


def articulated_vertex(part, vertex, stride):
    """Return one of the alternate gait poses used by the linked Blender meshes."""
    x,y,z = vertex
    px,_,pz = part["pivot"]
    angle = part["swing"]*stride
    sine,cosine = math.sin(angle),math.cos(angle)
    bob = -HIP_HEIGHT*(1-math.cos(.47*stride))
    lift = FOOT_LIFT*max(0.,math.copysign(1.,part["swing"])*stride) if part["name"].startswith(("Pierna","Zapato")) else 0.
    return (px+(x-px)*cosine+(z-pz)*sine, y, pz-(x-px)*sine+(z-pz)*cosine+bob+lift)
