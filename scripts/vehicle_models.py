"""Reusable metric vehicle meshes."""

import math

BODY, GLASS, TIRE, METAL = "Vehicle Body", "Vehicle Glass", "Vehicle Tire", "Vehicle Metal"
LIGHT, REAR, SIGNAL, ROOF = "Vehicle Lamp", "Vehicle Rear", "Vehicle Service", "Vehicle Roof"


def footprint(x0, x1, w, bevel=.10):
    clip = min(w * .19, (x1 - x0) * .18, bevel)
    y = w / 2
    return [(x0 + clip, -y), (x1 - clip, -y), (x1, -y + clip), (x1, y - clip),
            (x1 - clip, y), (x0 + clip, y), (x0, y - clip), (x0, -y + clip)]


def volume(mesh, x0, x1, w, z0, z1, mat=BODY, y=0):
    plan = [(x, a + y) for x, a in footprint(x0, x1, w)]
    mesh.volume(plan, z0, z1, mat, mat)
    mesh.face([(x, a, z0) for x, a in plan[::-1]], mat)


def loft(mesh, lower, upper, low_z, high_z, wall, cap):
    base, top = [[(x, y, z) for x, y in poly] for poly, z in [(lower, low_z), (upper, high_z)]]
    for i in range(len(base)):
        j = (i + 1) % len(base)
        mesh.face([base[i], base[j], top[j], top[i]], wall)
    mesh.face(top, cap)


def cylinder(mesh, x, y, z, r, thickness, material, sides=12):
    a, b = [[(x + r * math.cos(math.tau * i / sides), yy, z + r * math.sin(math.tau * i / sides)) for i in range(sides)]
            for yy in (y - thickness / 2, y + thickness / 2)]
    for i in range(sides):
        j = (i + 1) % sides
        mesh.face([a[i], b[i], b[j], a[j]], material)
    mesh.face(a, material)
    mesh.face(b[::-1], material)


def bands(mesh, x0, x1, width, z0, z1, mat):
    for side in (-1, 1):
        volume(mesh, x0, x1, .026, z0, z1, mat, side * (width / 2 + .007))


def cab(mesh, x0, x1, w, bottom, top):
    loft(mesh, footprint(x0, x1, w), footprint(x0 + .08, x1 - .18, w * .82), bottom, top, GLASS, BODY)
    volume(mesh, x0 + .08, x1 - .18, w * .84, top - .035, top, BODY)


def build_mesh(mesh, kind, length, width, height, wheel=None):
    l, w, h = length, width, height
    def add_wheel(x, y, radius, width, side):
        if wheel:
            wheel(x,y,radius,width,side)
        else:
            cylinder(mesh,x,y,radius,radius,width,TIRE)
            cylinder(mesh,x,y+side*width*.433,radius,radius*.54,width*.14,METAL,10)
    if kind == "motorcycle":
        radius = .29
        for x in (-l * .35, l * .35):
            add_wheel(x,0,radius,.16,0)
        volume(mesh, -l * .3, l * .29, .43, .27, .68, METAL)
        loft(mesh, footprint(-l * .02, l * .36, .54), footprint(l * .035, l * .24, .39), .60, 1.08, BODY, BODY)
        volume(mesh, -l * .34, .02, .40, .65, .84, TIRE)
        volume(mesh, l * .10, l * .21, w, 1.02, 1.145, METAL)
        volume(mesh, l * .24, l * .29, .32, 1.035, h, GLASS)
        volume(mesh, l * .348, l * .385, .25, .77, .94, LIGHT)
        volume(mesh, -l * .477, -l * .435, .27, .64, .73, REAR)
        return

    heavy = kind in ("bus", "coach", "truck", "fire")
    radius = .32 if kind == "car" else .41 if not heavy else .51
    tire_width = .32 if heavy else .23
    axles = [-l * .30, l * .31]
    if kind in ("truck", "fire"):
        axles.insert(1, -l * .15)
    for x in axles:
        for side in (-1, 1):
            y = side * (w / 2 - tire_width / 2)
            add_wheel(x,y,radius,tire_width,side)

    shell = w * (.91 if kind == "car" else .94)
    volume(mesh, -l * .49, l * .49, shell * .94, radius * .63, radius * 1.08, METAL)
    if kind == "car":
        volume(mesh, -l * .49, l * .49, shell, radius, h * .58)
        cab(mesh, -l * .28, l * .25, shell * .91, h * .56, h)
    elif kind == "pickup":
        volume(mesh, -l * .488, l * .49, shell, radius, h * .54)
        cab(mesh, -l * .045, l * .31, shell * .97, h * .52, h)
        volume(mesh, -l * .49, -l * .045, shell * .84, h * .535, h * .551, TIRE)
        for side in (-1, 1):
            volume(mesh, -l * .49, -l * .045, .11, h * .55, h * .65, BODY, side * (shell / 2 - .055))
        volume(mesh, -l * .49, -l * .463, shell, h * .55, h * .65)
    elif kind in ("bus", "coach"):
        volume(mesh, -l * .49, l * .49, shell, radius * .81, h * .91)
        if kind == "coach":
            loft(mesh,footprint(-l*.49,l*.49,shell,.27),
                 footprint(-l*.48,l*.445,shell*.92,.28), h*.91,h*.995,BODY,ROOF)
            bands(mesh,-l*.46,l*.45,shell,h*.31,h*.44,"Patrol Blue")
        else:
            volume(mesh,-l*.49,l*.49,shell*.93,h*.90,h*.945)
        for j in range(7):
            x0 = l * (-.43 + j * .123)
            bands(mesh, x0, x0 + l * .112, shell, h * .51, h * .815, GLASS)
        volume(mesh, l * .477, l * .497, shell * .83, h * .50, h * .837, GLASS)
        bands(mesh, -l * .46, l * .46, shell, h * .23, h * .275, ROOF)
        if kind == "bus":
            volume(mesh, -l * .18, l * .17, shell * .65, h * .94, h, ROOF)
    else:
        rear = l * (.04 if kind == "fire" else .12)
        volume(mesh, -l * .49, rear, shell, radius * 1.03, h * (.96 if kind == "truck" else .87), BODY)
        volume(mesh, rear - .075, l * .49, shell * .95, radius, h * .56)
        cab(mesh, rear - .035, l * .48, shell * .92, h * .53, h * .805)
        if kind == "truck":
            for j in range(5):
                z = h * (.34 + j * .11)
                bands(mesh, -l * .475, rear - .125, shell, z, z + .027, ROOF)
        else:
            bands(mesh, -l * .47, rear - .04, shell, h * .35, h * .405, SIGNAL if kind == "ambulance" else ROOF)
            volume(mesh, rear + .30, rear + .53, shell * .76, h * .80, h * .885, SIGNAL)
            if kind == "ambulance":
                bands(mesh, -l * .29, -l * .13, shell, h * .55, h * .72, GLASS)
                volume(mesh, -l * .46, -l * .04, shell * .81, h * .866, h * .94, ROOF)
            else:
                for side in (-1, 1):
                    volume(mesh, -l * .43, rear - .10, .10, h * .87, h * .96, METAL, side * .34)
                for j in range(10):
                    x0 = -l * .41 + j * (rear + l * .37) / 10
                    volume(mesh, x0, x0 + .085, .76, h * .882, h * .94, METAL)
    band = min(.23, h * .12)
    for side in (-1, 1):
        y = side * shell * .30
        volume(mesh, l * .478, l * .50, shell * .205, radius * 1.4, radius * 1.4 + band, LIGHT, y)
        volume(mesh, -l * .50, -l * .477, shell * .17, radius * 1.4, radius * 1.4 + band, REAR, y)
