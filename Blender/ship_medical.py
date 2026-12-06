import math
import random

from mathutils import Vector

from rust_layout import uv_rect
from ship_furniture import Frame, slab_top
from ship_lighting import SURGICAL_LIGHT, TUBE_LIGHT
from ship_fixtures import TABLE_SLAB
from ship_props import LOCAL_FORWARD, ORIGIN
from ship_rust import DECAL_LIFT, decal
from ship_signs import sign_face
from ship_soft import UP, cap, loft, rounded_bar
from ship_terminal import crt_monitor

BED_LENGTH, BED_HALF_WIDTH, BED_DECK = 2.0, 0.45, 0.62
TUBE_GLASS_RADIUS, TUBE_BOTTOM, TUBE_TOP = 0.45, 0.35, 2.25
PLAQUE_LIFT = 0.0015
LIQUID_RADIUS, LIQUID_TOP = 0.43, 2.15
JAR_FILL = 0.94
# a breached tube breaks just above the 30 % its containment screen reports, keeps the murk below the break and spills
# the rest; the spill sits clear of the floor by the z-fight scan's margin
BREACH_LEVEL, SPILL_LIFT = 0.6, 0.003
# bubble shells: (radius, texture turn), how often the texture wraps round a shell, and the height of one tile
BUBBLE_SHELLS, BUBBLE_WRAPS, BUBBLE_TILE = ((0.3, 0.0), (0.16, 0.37)), 2, 0.6
# the containment screen's colours; activity pulses slowly (blink group 1), a breach chatters (group 2)
TUBE_STATUS_LAMPS = {"stable": ("ind_green", None), "activity": ("ind_amber", 1), "empty": ("ind_red", None),
                     "breach": ("ind_red", 2)}


# A horizontal ring at height z around the center's x and y (its own height is ignored).
def ring(center, radius, z, sides):
    return [Vector((center[0], center[1], z)) + Vector((math.cos(2 * math.pi * k / sides), math.sin(2 * math.pi * k / sides), 0)) * radius
            for k in range(sides)]


def outward_from(center):
    return lambda point: Vector((point.x - center.x, point.y - center.y, 0))


def caster_legs(mesh, frame, corners, top):
    for across, ahead in corners:
        mesh.cylinder(frame.at(across, ahead, 0.08), frame.at(across, ahead, top), 0.022, "steel", sides=8)
        mesh.cylinder(frame.at(across - 0.025, ahead, 0.05), frame.at(across + 0.025, ahead, 0.05), 0.05, "knob", sides=10)


# A hospital bed with its head against the wall at the origin: raised backrest, side rails, a vitals monitor on a pole
# beside the head, and optionally restraint straps across it.
def med_bed(mesh, fixtures, straps=False):
    frame = Frame(ORIGIN, LOCAL_FORWARD)
    half = BED_HALF_WIDTH
    caster_legs(mesh, frame, [(across, ahead) for across in (-half + 0.06, half - 0.06) for ahead in (0.15, BED_LENGTH - 0.15)], BED_DECK - 0.07)
    frame.box(mesh, (-half, half), (0.05, BED_LENGTH - 0.05), (BED_DECK - 0.07, BED_DECK), "steel")
    rounded_bar(mesh, frame.at(0.0, 0.7, BED_DECK), frame.forward, BED_LENGTH - 0.75, frame.right, UP, 2 * half - 0.06, 0.13, "pillow", radius=0.05)
    incline = math.radians(55)
    back_axis = -frame.forward * math.cos(incline) + UP * math.sin(incline)
    back_out = frame.forward * math.sin(incline) + UP * math.cos(incline)
    rounded_bar(mesh, frame.at(0.0, 0.7, BED_DECK), back_axis, 0.72, frame.right, back_out, 2 * half - 0.06, 0.13, "pillow", radius=0.05)
    pillow = frame.at(0.0, 0.7, BED_DECK) + back_axis * 0.5 + back_out * 0.13
    rounded_bar(mesh, pillow, back_axis, 0.18, frame.right, back_out, 0.5, 0.08, "pillow", radius=0.035)
    frame.box(mesh, (-half, half), (BED_LENGTH - 0.05, BED_LENGTH), (BED_DECK - 0.1, BED_DECK + 0.35), "console")
    rounded_bar(mesh, frame.at(0.0, BED_LENGTH - 0.45, BED_DECK + 0.13), frame.forward, 0.3, frame.right, UP, 2 * half - 0.1, 0.06, "blanket", radius=0.025)
    for side in (-1, 1):
        across = side * (half + 0.02)
        for ahead in (0.8, 1.5):
            mesh.cylinder(frame.at(across, ahead, BED_DECK), frame.at(across, ahead, BED_DECK + 0.3), 0.012, "steel", sides=6)
        mesh.cylinder(frame.at(across, 0.75, BED_DECK + 0.3), frame.at(across, 1.55, BED_DECK + 0.3), 0.016, "steel", sides=8)
    if straps:
        for ahead in (0.95, 1.45, 1.8):
            frame.box(mesh, (-half - 0.01, half + 0.01), (ahead, ahead + 0.07), (BED_DECK + 0.13, BED_DECK + 0.145), "leather_dark")
    pole = frame.at(half + 0.3, 0.25)
    mesh.cylinder(pole, pole + UP * 0.03, 0.16, "steel", sides=12)
    mesh.cylinder(pole, pole + UP * 1.45, 0.02, "steel", sides=8)
    crt_monitor(mesh, pole + UP * 1.62 + frame.forward * 0.05, frame.forward, "readout", width=0.3, height=0.22, depth=0.25)
    frame.solid(fixtures, (-half - 0.03, half + 0.03), (0.0, BED_LENGTH), (0.0, BED_DECK + 0.13))
    frame.solid(fixtures, (-half, half), (0.0, 0.75), (BED_DECK, BED_DECK + 0.62))
    frame.solid(fixtures, (half + 0.14, half + 0.46), (0.09, 0.41), (0.0, 1.9))


def iv_stand(mesh, fixtures):
    for k in range(5):
        foot = Vector((math.cos(2 * math.pi * k / 5), math.sin(2 * math.pi * k / 5), 0)) * 0.26
        mesh.cylinder(UP * 0.06, foot + UP * 0.03, 0.014, "steel", sides=6)
        mesh.cylinder(foot + UP * 0.03, foot + UP * 0.031, 0.03, "knob", sides=8)
    mesh.cylinder(UP * 0.03, UP * 1.95, 0.014, "steel", sides=8)
    mesh.cylinder(UP * 1.86 + Vector((-0.16, 0, 0)), UP * 1.86 + Vector((0.16, 0, 0)), 0.01, "steel", sides=6)
    for x, height in ((-0.13, 0.22), (0.13, 0.17)):
        top = UP * 1.82 + Vector((x, 0, 0))
        rounded_bar(mesh, top - UP * height, UP, height, Vector((1, 0, 0)), Vector((0, 1, 0)), 0.09, 0.035, "pillow", radius=0.015)
        mesh.cylinder(top - UP * height, top - UP * height - UP * 0.5 + Vector((0, 0.05, 0)), 0.004, "steel", sides=4)
    fixtures.solid(Vector((-0.12, -0.12, 0)), (1, 0, 0), (0, 1, 0), UP, (0.24, 0.24, 1.9))


# A dished lamp on an arm from the ceiling; its light hangs just below the lens, clear of the housing.
def surgical_lamp(mesh, fixtures, ceiling):
    mesh.cylinder(UP * (ceiling + 0.05), UP * (ceiling - 0.04), 0.12, "housing", sides=16)
    mesh.cylinder(UP * (ceiling - 0.04), UP * 2.45, 0.03, "steel", sides=8)
    center = Vector((0, 0, 0))
    dish = [ring(center, 0.06, 2.45, 24), ring(center, 0.2, 2.36, 24), ring(center, 0.34, 2.22, 24), ring(center, 0.34, 2.18, 24)]
    loft(mesh, dish, "housing", lambda point: Vector((point.x, point.y, 0.3)))
    cap(mesh, ring(center, 0.06, 2.45, 24), "housing", UP)
    cap(mesh, ring(center, 0.32, 2.185, 24), "ind_white", -UP)
    for k in range(4):
        angle = math.pi / 4 + k * math.pi / 2
        direction = Vector((math.cos(angle), math.sin(angle), 0))
        mesh.cylinder(direction * 0.24 + UP * 2.18, direction * 0.28 + UP * 2.1, 0.012, "steel", sides=6)
    mesh.lights.append((UP * 2.0, *SURGICAL_LIGHT))


def exam_table(mesh, fixtures):
    frame = Frame(ORIGIN, LOCAL_FORWARD)
    frame.box(mesh, (-0.7, 0.7), (-0.22, 0.22), (0.0, 0.66), "cabinet")
    frame.box(mesh, (-0.85, 0.85), (-0.3, 0.3), (0.66, 0.72), "steel")
    rounded_bar(mesh, frame.at(-0.95, 0.0, 0.72), frame.right, 1.9, frame.forward, UP, 0.62, 0.1, "leather_dark", radius=0.04)
    rounded_bar(mesh, frame.at(0.62, 0.0, 0.82), frame.right, 0.3, frame.forward, UP, 0.4, 0.06, "pillow", radius=0.025)
    frame.solid(fixtures, (-0.95, 0.95), (-0.31, 0.31), (0.82 - TABLE_SLAB, 0.82))


def instrument_tray(mesh, fixtures):
    frame = Frame(ORIGIN, LOCAL_FORWARD)
    for across, ahead in ((-0.2, -0.14), (0.2, -0.14), (-0.2, 0.14), (0.2, 0.14)):
        mesh.cylinder(frame.at(across, ahead, 0.04), frame.at(across, ahead, 0.86), 0.012, "steel", sides=6)
        mesh.cylinder(frame.at(across - 0.02, ahead, 0.035), frame.at(across + 0.02, ahead, 0.035), 0.035, "knob", sides=8)
    frame.box(mesh, (-0.26, 0.26), (-0.18, 0.18), (0.86, 0.88), "steel")
    for across, ahead in ((-0.26, -0.18), (-0.26, 0.17)):
        frame.box(mesh, (across, -across), (ahead, ahead + 0.01), (0.88, 0.91), "steel")
    rng = random.Random("instruments")
    for index in range(6):
        across = -0.2 + index * 0.075
        length = rng.uniform(0.12, 0.2)
        frame.box(mesh, (across, across + 0.012), (-length / 2, length / 2), (0.88, 0.888), "key")
    frame.box(mesh, (-0.26, 0.26), (-0.18, 0.18), (0.3, 0.31), "steel")
    frame.solid(fixtures, (-0.26, 0.26), (-0.18, 0.18), (0.91 - TABLE_SLAB, 0.91))


def open_cabinet(mesh, frame, width, depth, height, key):
    frame.box(mesh, (-width / 2, width / 2), (0.0, 0.02), (0.0, height), key)
    for side in (-1, 1):
        frame.box(mesh, (side * width / 2 - 0.02, side * width / 2 + 0.02), (0.02, depth), (0.0, height), key)
    frame.box(mesh, (-width / 2 + 0.02, width / 2 - 0.02), (0.02, depth), (0.0, 0.08), key)
    frame.box(mesh, (-width / 2 + 0.02, width / 2 - 0.02), (0.02, depth), (height - 0.03, height), key)


# A wall cabinet behind glass doors: shelves of bottles and boxes that show through the panes.
def med_cabinet(mesh, fixtures, seed, width=1.2, depth=0.4, height=1.9):
    frame = Frame(ORIGIN, LOCAL_FORWARD)
    open_cabinet(mesh, frame, width, depth, height, "cabinet")
    rng = random.Random(seed)
    for level in (0.08, 0.5, 0.92, 1.34):
        if level > 0.08:
            frame.box(mesh, (-width / 2 + 0.02, width / 2 - 0.02), (0.02, depth - 0.04), (level, level + 0.02), "steel")
        cursor = -width / 2 + 0.06
        while cursor < width / 2 - 0.12:
            size = rng.uniform(0.04, 0.09)
            base = frame.at(cursor + size, rng.uniform(0.1, depth - 0.12), level + 0.02)
            if rng.random() < 0.6:
                mesh.cylinder(base, base + UP * rng.uniform(0.1, 0.28), size, rng.choice(("pot", "barrel", "pillow", "locker")), sides=10)
            else:
                frame.box(mesh, (cursor, cursor + 2 * size + 0.05), (0.08, depth - 0.1), (level + 0.02, level + 0.02 + rng.uniform(0.08, 0.2)), "tabletop")
            cursor += 2 * size + rng.uniform(0.03, 0.08)
    for side in (-1, 1):
        x0, x1 = (side * width / 2 - side * 0.02, 0.0) if side < 0 else (0.0, width / 2 - 0.02)
        frame.box(mesh, (min(x0, x1), max(x0, x1)), (depth - 0.02, depth), (0.08, 0.12), "console")
        frame.box(mesh, (min(x0, x1), max(x0, x1)), (depth - 0.02, depth), (height - 0.07, height - 0.03), "console")
        pane = (min(x0, x1) + 0.03, max(x0, x1) - 0.03)
        for facing in (frame.forward, -frame.forward):
            frame.quad(mesh, pane, (depth - 0.01, depth - 0.01), (0.12, height - 0.07), "glass", facing)
        rounded_bar(mesh, frame.at(side * 0.06, depth, 0.8), UP, 0.18, frame.right, frame.forward, 0.02, 0.025, "steel", radius=0.008)
    frame.box(mesh, (-0.01, 0.01), (depth - 0.02, depth), (0.08, height - 0.03), "console")
    frame.solid(fixtures, (-width / 2, width / 2), (0.0, depth), (0.0, height))


def autopsy_table(mesh, fixtures):
    frame = Frame(ORIGIN, LOCAL_FORWARD)
    mesh.cylinder(ORIGIN, UP * 0.05, 0.35, "steel", sides=16)
    mesh.cylinder(UP * 0.05, UP * 0.8, 0.12, "steel", sides=12)
    frame.box(mesh, (-1.05, 1.05), (-0.4, 0.4), (0.8, 0.84), "steel")
    for across in (-1.05, 1.01):
        frame.box(mesh, (across, across + 0.04), (-0.4, 0.4), (0.84, 0.88), "steel")
    for ahead in (-0.4, 0.36):
        frame.box(mesh, (-1.01, 1.01), (ahead, ahead + 0.04), (0.84, 0.88), "steel")
    drain = frame.at(0.9, 0.0, 0.8415)
    cap(mesh, ring(drain, 0.035, drain.z, 12), "knob", UP)
    frame.solid(fixtures, (-1.05, 1.05), (-0.4, 0.4), (0.88 - TABLE_SLAB, 0.88))


# A body under a sheet on an autopsy table placed at the same spot: one draped surface following a body's profile from
# the feet to the head (toes tenting the cloth, a dip between the legs, chest, neck, head), falling to the table at its
# edges, with blood soaked through at the chest laid along the cloth.
BODY_STATIONS = ((-0.98, 0.2, 0.0), (-0.9, 0.22, 0.12), (-0.84, 0.22, 0.17), (-0.74, 0.2, 0.09), (-0.45, 0.22, 0.11),
                 (-0.25, 0.24, 0.13), (0.0, 0.26, 0.14), (0.15, 0.27, 0.16), (0.4, 0.28, 0.2), (0.55, 0.29, 0.19),
                 (0.66, 0.13, 0.09), (0.78, 0.14, 0.17), (0.9, 0.12, 0.12), (0.97, 0.1, 0.0))
SHEET_DRAPE, SHEET_TOP, LEG_GAP_END = 0.06, 0.844, -0.05


def body_profile(x):
    for (x0, w0, h0), (x1, w1, h1) in zip(BODY_STATIONS, BODY_STATIONS[1:]):
        if x0 <= x <= x1:
            t = (x - x0) / (x1 - x0)
            t = t * t * (3 - 2 * t)
            return w0 + (w1 - w0) * t, h0 + (h1 - h0) * t
    return BODY_STATIONS[-1][1], 0.0


def sheet_height(x, y):
    half_width, height = body_profile(x)
    reach = half_width + SHEET_DRAPE
    lift = height * max(0.0, 1 - (abs(y) / reach) ** 2) ** 0.6
    if x < LEG_GAP_END:
        lift *= 1 - 0.3 * math.exp(-(y / 0.05) ** 2)
    return SHEET_TOP + lift, reach


def sheeted_body(mesh, fixtures):
    frame = Frame(ORIGIN, LOCAL_FORWARD)
    rings = []
    for step in range(41):
        x = BODY_STATIONS[0][0] + (BODY_STATIONS[-1][0] - BODY_STATIONS[0][0]) * step / 40
        _, reach = sheet_height(x, 0.0)
        across = [reach * (2 * k / 16 - 1) for k in range(17)]
        rings.append([frame.at(x, y, sheet_height(x, y)[0]) for y in across])
    loft(mesh, rings, "sheet", lambda point: UP, closed=False)
    stain_center, stain_half = (0.36, 0.02), (0.13, 0.1)
    uv0, v0, uv1, v1 = uv_rect("blood_pool", 0)
    cells = 4
    for i in range(cells):
        for j in range(cells):
            corners, uvs = [], []
            for di, dj in ((0, 0), (1, 0), (1, 1), (0, 1)):
                fx, fy = (i + di) / cells, (j + dj) / cells
                x = stain_center[0] + stain_half[0] * (2 * fx - 1)
                y = stain_center[1] + stain_half[1] * (2 * fy - 1)
                corners.append(frame.at(x, y, sheet_height(x, y)[0] + DECAL_LIFT))
            decal(mesh.decal, corners, (uv0 + (uv1 - uv0) * i / cells, v0 + (v1 - v0) * j / cells,
                                        uv0 + (uv1 - uv0) * (i + 1) / cells, v0 + (v1 - v0) * (j + 1) / cells))


# Open shelving of specimen jars: each a glass cylinder with a lid, some holding a dark shape.
def jar_shelf(mesh, fixtures, seed, width=1.6, depth=0.4, height=1.8):
    frame = Frame(ORIGIN, LOCAL_FORWARD)
    for side in (-1, 1):
        frame.box(mesh, (side * width / 2 - 0.03, side * width / 2 + 0.03), (0.0, depth), (0.0, height), "steel")
    rng = random.Random(seed)
    levels = [0.1, 0.52, 0.94, 1.36, 1.74]
    for level in levels:
        frame.box(mesh, (-width / 2 + 0.03, width / 2 - 0.03), (0.0, depth), (level, level + 0.03), "steel")
    for level in levels[:-1]:
        cursor = -width / 2 + 0.1
        while cursor < width / 2 - 0.12:
            radius, jar_height = rng.uniform(0.05, 0.09), rng.uniform(0.16, 0.28)
            base = frame.at(cursor + radius, depth / 2, level + 0.03)
            if rng.random() < 0.75:
                glass = [ring(base, radius, base.z, 12), ring(base, radius, base.z + jar_height, 12)]
                loft(mesh, glass, "glass", outward_from(base))
                mesh.cylinder(base + UP * 0.004, base + UP * (jar_height * JAR_FILL), radius - 0.005, "liquid", sides=12)
                mesh.cylinder(base + UP * jar_height, base + UP * (jar_height + 0.03), radius + 0.006, "steel", sides=12)
                if rng.random() < 0.6:
                    mesh.cylinder(base + UP * 0.03, base + UP * (jar_height * rng.uniform(0.4, 0.7)), radius * 0.55, "leather_dark", sides=8)
            cursor += 2 * radius + rng.uniform(0.04, 0.12)
    frame.solid(fixtures, (-width / 2, width / 2), (0.0, depth), (0.0, height))


# A floor-to-ceiling specimen tube: plinth, glass column with glowing bands top and bottom, a cap piped into the ceiling,
# and on the plinth's front a numbered plaque and a status lamp in the containment screen's colours. Its state follows
# that screen: stable and activity tubes are lit and full of murk with something floating in it, empty is drained and
# dark, and a seal breach is a jagged glass stump with shards on the floor.
def lumpy_body(mesh, center, bottom, top, radius_at, seed, key, sides=14, steps=14):
    rng = random.Random(seed)
    wobble = [rng.uniform(0.85, 1.15) for _ in range(sides)]
    rings = []
    for step in range(steps + 1):
        t = step / steps
        radius = max(0.015, radius_at(t))
        z = bottom + (top - bottom) * t
        rings.append([center + Vector((math.cos(2 * math.pi * k / sides), math.sin(2 * math.pi * k / sides), 0)) * radius * wobble[k]
                      * (1 + 0.05 * math.sin(t * 23 + k)) + UP * z for k in range(sides)])
    axis = lambda point: point - Vector((center.x, center.y, point.z))
    loft(mesh, rings, key, axis)
    cap(mesh, rings[0], key, -UP)
    cap(mesh, rings[-1], key, UP)


def tapered_tube(mesh, points, radius_at, key, sides=8):
    rings = []
    count = len(points) - 1
    for index, point in enumerate(points):
        tangent = (points[min(index + 1, count)] - points[max(index - 1, 0)]).normalized()
        side = tangent.cross(UP if abs(tangent.z) < 0.95 else Vector((1, 0, 0))).normalized()
        lift = side.cross(tangent)
        radius = radius_at(index / count)
        rings.append([point + (side * math.cos(2 * math.pi * k / sides) + lift * math.sin(2 * math.pi * k / sides)) * radius for k in range(sides)])
    nearest = lambda point: min(points, key=lambda candidate: (candidate - point).length)
    loft(mesh, rings, key, lambda point: point - nearest(point))
    cap(mesh, rings[0], key, points[0] - points[1])
    cap(mesh, rings[-1], key, points[-1] - points[-2])


# What floats in a tube's murk, made to be hard to read through it: a ribbed cocoon hung from a strand, a lone segmented
# tail curling up the column, or a hunched mass with claws pressed toward the glass.
def tube_contents(mesh, kind, seed):
    middle = Vector((0, 0, 0))
    if kind == "cocoon":
        lumpy_body(mesh, middle, 0.62, 1.78, lambda t: 0.27 * math.sin(math.pi * t) ** 0.6 * (1 + 0.1 * math.sin(t * math.pi * 7)), seed, "leather_dark")
        mesh.cylinder(UP * 1.76, UP * (TUBE_TOP + 0.05), 0.012, "knob", sides=5)
    elif kind == "tail":
        path = [Vector((math.cos(2.5 * math.pi * t) * 0.17 * (1 - 0.4 * t), math.sin(2.5 * math.pi * t) * 0.17 * (1 - 0.4 * t), 0.6 + 1.25 * t))
                for t in (step / 40 for step in range(41))]
        tapered_tube(mesh, path, lambda t: 0.055 * (1 - 0.8 * t) * (1 + 0.3 * max(0.0, math.sin(t * 44))), "leather_dark")
    elif kind == "mass":
        body = LOCAL_FORWARD * 0.08
        lumpy_body(mesh, body, 0.75, 1.55, lambda t: 0.26 * math.sin(math.pi * t) ** 0.5, seed, "leather_dark")
        side = UP.cross(LOCAL_FORWARD)
        for offset, height in ((-0.12, 1.32), (0.0, 1.4), (0.13, 1.28)):
            start = body + side * offset + UP * height
            reach = LOCAL_FORWARD * 0.28 + side * offset * 0.4
            tapered_tube(mesh, [start + reach * (k / 6) + UP * (0.08 * math.sin(k / 6 * math.pi)) for k in range(7)],
                         lambda t: 0.035 * (1 - 0.85 * t), "knob")


def murk(mesh, top=LIQUID_TOP):
    column = [ring(Vector((0, 0, 0)), LIQUID_RADIUS, TUBE_BOTTOM + 0.003, 20), ring(Vector((0, 0, 0)), LIQUID_RADIUS, top, 20)]
    loft(mesh, column, "liquid", outward_from(Vector((0, 0, 0))))
    cap(mesh, column[-1], "liquid", UP)


# Two thin shells inside the liquid carrying a tiling bubble texture that Unity scrolls upward; the inner one is turned so
# the two layers never line up.
def bubble_column(mesh, top, sides=16, shells=BUBBLE_SHELLS):
    bottom, height = TUBE_BOTTOM + 0.05, top - 0.04 - (TUBE_BOTTOM + 0.05)
    for radius, turn in shells:
        for k in range(sides):
            a0, a1 = 2 * math.pi * k / sides, 2 * math.pi * (k + 1) / sides
            p0, p1 = Vector((math.cos(a0), math.sin(a0), 0)) * radius, Vector((math.cos(a1), math.sin(a1), 0)) * radius
            u0, u1 = turn + BUBBLE_WRAPS * k / sides, turn + BUBBLE_WRAPS * (k + 1) / sides
            v1 = height / BUBBLE_TILE
            mesh.add([p0 + UP * bottom, p1 + UP * bottom, p1 + UP * (bottom + height), p0 + UP * (bottom + height)], [(0, 1, 2, 3)], "bubbles",
                     uvs=[(u0, 0.0), (u1, 0.0), (u1, v1), (u0, v1)])


# What poured out of a breached tube: a thin, lobed sheet of the murk across the floor around the plinth, fanned from
# the tube's centre so its uneven edge stays a clean outline.
def spill(mesh, rng, sides=40):
    phase, lean = rng.uniform(0, 2 * math.pi), rng.uniform(0, 2 * math.pi)
    edge = []
    for k in range(sides):
        angle = 2 * math.pi * k / sides
        radius = 1.05 + 0.3 * math.sin(3 * angle + phase) + 0.12 * math.sin(7 * angle + 2 * phase) + 0.35 * max(0.0, math.cos(angle - lean))
        edge.append(Vector((math.cos(angle), math.sin(angle), 0)) * radius + UP * SPILL_LIFT)
    center = UP * SPILL_LIFT
    mesh.add([center] + edge, [(0, k + 1, (k + 1) % sides + 1) for k in range(sides)], "liquid")


# a lit tube's culture bubbles, heard only standing at the tube
TUBE_BUBBLING = ("LiquidCylinder.ogg", 0.7, 0.6, 1.8)


def specimen_tube(mesh, fixtures, ceiling, state, plaque_uv, contents=None):
    center = Vector((0, 0, 0))
    outward = outward_from(center)
    lit = state in ("stable", "activity")
    band_key = "crt" if lit else "panel_face"
    mesh.cylinder(center, UP * TUBE_BOTTOM, 0.55, "console", sides=20)
    cap(mesh, ring(center, 0.42, TUBE_BOTTOM + 0.0015, 20), band_key, UP)
    if state == "breach":
        rng = random.Random("breached-tube")
        stump = [Vector((math.cos(2 * math.pi * k / 20), math.sin(2 * math.pi * k / 20), 0)) * TUBE_GLASS_RADIUS for k in range(20)]
        jags = [rng.uniform(BREACH_LEVEL, BREACH_LEVEL + 0.4) for _ in stump]
        loft(mesh, [[point + UP * TUBE_BOTTOM for point in stump], [point + UP * (TUBE_BOTTOM + jag) for point, jag in zip(stump, jags)]],
             "glass", outward)
        murk(mesh, TUBE_BOTTOM + min(jags) - 0.03)
        spill(mesh, rng)
        loft(mesh, [[point + UP * (TUBE_TOP - rng.uniform(0.05, 0.4)) for point in stump], [point + UP * TUBE_TOP for point in stump]],
             "glass", outward)
        for _ in range(9):
            angle, distance = rng.uniform(0, 2 * math.pi), rng.uniform(0.65, 1.3)
            shard = Vector((math.cos(angle), math.sin(angle), 0)) * distance + UP * 0.002
            spin = Vector((math.cos(angle * 3), math.sin(angle * 3), 0))
            mesh.obox(shard, spin, UP.cross(spin), UP, (rng.uniform(0.06, 0.16), rng.uniform(0.04, 0.1), 0.006), "glass")
    else:
        loft(mesh, [ring(center, TUBE_GLASS_RADIUS, TUBE_BOTTOM, 20), ring(center, TUBE_GLASS_RADIUS, TUBE_TOP, 20)], "glass", outward)
    if lit:
        mesh.lights.append((UP * 1.3, *TUBE_LIGHT))
        mesh.sounds.append((UP * 1.2, *TUBE_BUBBLING))
        murk(mesh)
        bubble_column(mesh.scroll, LIQUID_TOP)
    if contents is not None:
        tube_contents(mesh.float, contents, f"tube-{contents}-{plaque_uv[0]:.3f}")
    mesh.cylinder(UP * TUBE_TOP, UP * (TUBE_TOP + 0.3), 0.55, "console", sides=20)
    cap(mesh, ring(center, 0.42, TUBE_TOP - 0.0015, 20), band_key, -UP)
    for offset in (Vector((0.22, 0.1, 0)), Vector((-0.18, -0.16, 0))):
        mesh.cylinder(offset + UP * (TUBE_TOP + 0.3), offset + UP * (ceiling + 0.05), 0.05, "pipe_dark", sides=10)
    front = LOCAL_FORWARD * (0.55 * math.cos(math.pi / 20))
    side = UP.cross(LOCAL_FORWARD)
    mesh.obox(front - side * 0.2 - LOCAL_FORWARD * 0.045 + UP * 0.11, side, LOCAL_FORWARD, UP, (0.4, 0.065, 0.17), "bracket")
    sign_face(mesh, front + LOCAL_FORWARD * (0.02 + PLAQUE_LIFT) - side * 0.04 + UP * 0.195, LOCAL_FORWARD, 0.3, 0.1, plaque_uv)
    lamp_key, blink_group = TUBE_STATUS_LAMPS[state]
    lamp_mesh = mesh if blink_group is None else mesh.blink[blink_group]
    lamp_mesh.obox(front + side * 0.13 + UP * 0.17 + LOCAL_FORWARD * 0.02, side, LOCAL_FORWARD, UP, (0.045, 0.02, 0.05), lamp_key)
    fixtures.solid_cylinder(ORIGIN, 0.55, TUBE_TOP + 0.3)


# A glass wall closing off an isolation cell: framed panes on posts, a glazed door in the middle, a handle and a lamp board.
def isolation_partition(mesh, fixtures, length, door_at, height=2.6):
    frame = Frame(ORIGIN, LOCAL_FORWARD)
    start = -length / 2
    posts = [start + length * k / 6 for k in range(7)]
    door_edges = (door_at - 0.55, door_at + 0.55)
    posts = sorted(set([p for p in posts if not door_edges[0] - 0.25 < p < door_edges[1] + 0.25] + list(door_edges)))
    for across in posts:
        frame.box(mesh, (across - 0.04, across + 0.04), (-0.05, 0.05), (0.12, height - 0.12), "console")
    frame.box(mesh, (start, -start), (-0.05, 0.05), (height - 0.12, height), "console")
    frame.box(mesh, (start, -start), (-0.05, 0.05), (0.0, 0.12), "console")
    for left, right in zip(posts, posts[1:]):
        bottom = 0.12
        for facing, ahead in ((frame.forward, 0.004), (-frame.forward, -0.004)):
            frame.quad(mesh, (left + 0.04, right - 0.04), (ahead, ahead), (bottom, height - 0.12), "glass", facing)
    frame.box(mesh, (door_edges[0] + 0.04, door_edges[1] - 0.04), (-0.03, 0.03), (1.0, 1.06), "console")
    rounded_bar(mesh, frame.at(door_edges[1] - 0.14, 0.05, 1.0), UP, 0.2, frame.right, frame.forward, 0.025, 0.03, "steel", radius=0.01)
    panel = frame.at(door_edges[1] + 0.12, 0.05, 1.25)
    mesh.obox(panel, frame.right, frame.forward, UP, (0.1, 0.02, 0.18), "bracket")
    for step, key in enumerate(("ind_red", "ind_red", "ind_amber")):
        mesh.obox(panel + frame.right * 0.03 + frame.forward * 0.005 + UP * (0.03 + 0.05 * step), frame.right, frame.forward, UP, (0.04, 0.03, 0.03), key)
    frame.solid(fixtures, (start, -start), (-0.06, 0.06), (0.0, height))
