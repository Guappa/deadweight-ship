import math
import random

from mathutils import Vector

from ship_cockpit import console
from ship_deck_b import lying_tank, pump_unit, valve_run, workbench
from ship_furniture import Frame, wall_lamp
from ship_lift import CALLS, call_panel
from ship_lighting import ALGAE_LIGHT, CORE_LIGHT, GROW_LIGHT, PIT_LIGHT, WORK_LAMP
from ship_medical import bubble_column, tapered_tube
from ship_props import LOCAL_ALONG, LOCAL_FORWARD, ORIGIN
from ship_soft import UP, loft
from ship_terminal import screen_face, terminal

SKIN = 0.1
CEILING = 3.0
DECK_C = -7.2
# where the forward corridor's seal door closes, its frame's jambs and the header the door is stowed in
SEAL_DOOR_X, SEAL_JAMB, SEAL_HEADER = 72.0, 0.35, 2.5
# how far the reactor's pit drops below deck C's floor, where its core stands
PIT_DEPTH = 2.4
# a hung lamp's height on the wall, as deck A's bridge lamps hang
LAMP_HEIGHT = 2.45
# the hold belongs to deck B, but its floor is deck C's
HOLD_FLOOR = DECK_C
# the leaf sheet holds four leaf shapes, one per quarter
LEAF_CELLS = ((0.0, 0.0), (0.5, 0.0), (0.0, 0.5), (0.5, 0.5))


def at(room, x, y, z=None):
    return (x, y, room.floor_z if z is None else z)


# --- plants: every leaf a see-through blade cut from the leaf sheet ------------------------------------------------

# With `placed`, a leaf lying almost flat against one already near it is left out (returns False), so dense foliage never
# holds two blades in one plane; placed leaves are recorded there.
def leaf(mesh, base, direction, length, width, cell, placed=None):
    direction = Vector(direction).normalized()
    side = direction.cross(UP)
    side = side.normalized() if side.length > 0.01 else Vector((1, 0, 0))
    if placed is not None:
        center, normal = base + direction * length / 2, side.cross(direction).normalized()
        if any((center - other).length < (length + reach) / 2 and abs(normal.dot(facing)) > 0.98 for other, facing, reach in placed):
            return False
        placed.append((center, normal, length))
    u0, v0 = cell
    corners = [base - side * width / 2, base + side * width / 2, base + side * width / 2 + direction * length,
               base - side * width / 2 + direction * length]
    mesh.add(corners, [(0, 1, 2, 3)], "leaves", uvs=[(u0, v0), (u0 + 0.5, v0), (u0 + 0.5, v0 + 0.5), (u0, v0 + 0.5)])
    return True


# A leaf that rises from its stem and droops toward its tip: two blades sharing the bend, cut from one leaf of the sheet.
# `placed` keeps it from lying flat against a leaf already near it, as `leaf` does.
def arched_leaf(mesh, base, out, lift, droop, length, width, cell, placed=None):
    out = Vector((out[0], out[1], 0)).normalized()
    rise = out * math.cos(lift) + UP * math.sin(lift)
    fall = out * math.cos(lift - droop) + UP * math.sin(lift - droop)
    side = out.cross(UP).normalized()
    bend = base + rise * length / 2
    tip = bend + fall * length / 2
    if placed is not None:
        halves = [((base + bend) / 2, side.cross(rise).normalized(), length / 2), ((bend + tip) / 2, side.cross(fall).normalized(), length / 2)]
        if any((center - other).length < (half + reach) / 2 + 0.02 and abs(normal.dot(facing)) > 0.98
               for center, normal, half in halves for other, facing, reach in placed):
            return False
        placed.extend(halves)
    u0, v0 = cell
    corners = [base - side * width / 2, base + side * width / 2, bend + side * width / 2, bend - side * width / 2,
               tip + side * width / 2, tip - side * width / 2]
    uvs = [(u0, v0), (u0 + 0.5, v0), (u0 + 0.5, v0 + 0.25), (u0, v0 + 0.25), (u0 + 0.5, v0 + 0.5), (u0, v0 + 0.5)]
    mesh.add(corners, [(0, 1, 2, 3), (3, 2, 4, 5)], "leaves", uvs=uvs)
    return True


def place_arched_leaf(mesh, base, out_of, rng, length, cell, placed, lift=(0.4, 1.1), droop=(0.4, 1.0)):
    for _ in range(LEAF_TRIES):
        out = out_of()
        if arched_leaf(mesh, base, out, rng.uniform(*lift), rng.uniform(*droop), length, length * 0.42, cell, placed):
            return


# A leafy plant: a thin stem with arching leaves spiralling up it, the lower ones longer and flatter, the upper ones
# shorter and more upright.
def leafy_plant(mesh, base, height, spread, rng, count=9, cell=None, placed=None):
    base = Vector(base)
    placed = placed if placed is not None else []
    mesh.cylinder(base, base + UP * height * 0.75, 0.003 + height * 0.004, "stem", sides=5)
    turn = rng.uniform(0, 2 * math.pi)
    for k in range(count):
        share = (k + 0.5) / count
        turn += 2.4 + rng.uniform(-0.3, 0.3)
        length = spread * rng.uniform(0.75, 1.05) * (1.2 - share * 0.5)
        lift = 0.3 + share * 0.7
        place_arched_leaf(mesh, base + UP * height * (0.08 + 0.7 * share), lambda turn=turn: (math.cos(turn + rng.uniform(-0.2, 0.2)), math.sin(turn + rng.uniform(-0.2, 0.2))),
                          rng, length, cell if cell is not None else rng.choice(LEAF_CELLS), placed, (lift, lift + 0.35))


# A low bush: arching leaves fanning out from the soil all round.
def bushy_plant(mesh, base, spread, rng, count=16, placed=None):
    base = Vector(base)
    placed = placed if placed is not None else []
    turn = rng.uniform(0, 2 * math.pi)
    cell = rng.choice(LEAF_CELLS)
    for k in range(count):
        turn += 2.4 + rng.uniform(-0.25, 0.25)
        place_arched_leaf(mesh, base + UP * rng.uniform(0.005, 0.05), lambda turn=turn: (math.cos(turn), math.sin(turn)), rng,
                          spread * rng.uniform(0.6, 1.0), cell, placed, (0.5, 1.25), (0.5, 1.1))


# A small tree for the garden's planter: a curving trunk tapering from a flared foot, branches leaving it at different
# heights and curving up, each carrying a cluster of arching leaves along its outer half, and a crown at the top.
TREE_BRANCHES, BRANCH_LEAVES, CROWN_LEAVES = 7, 48, 60
TREE_LEAF = (0.24, 0.38)


def garden_tree(mesh, base, rng, height=2.3):
    base = Vector(base)
    lean = Vector((rng.uniform(-0.12, 0.12), rng.uniform(-0.12, 0.12), 0))
    trunk = [base + UP * height * 0.75 * t + lean * t * t * height * 0.4 for t in (k / 8 for k in range(9))]
    tapered_tube(mesh, trunk, lambda t: 0.075 * (1 - 0.6 * t) + 0.05 * max(0.0, 1 - t * 7), "bark", sides=10)
    for k in range(4):
        turn = math.pi / 2 * k + rng.uniform(-0.4, 0.4)
        out = Vector((math.cos(turn), math.sin(turn), 0))
        tapered_tube(mesh, [base + UP * 0.1, base + out * 0.14 + UP * 0.03, base + out * 0.24 - UP * 0.01], lambda t: 0.035 * (1 - 0.7 * t), "bark", sides=6)
    placed = []
    for k in range(TREE_BRANCHES):
        share = rng.uniform(0.4, 0.92)
        start = trunk[int(share * 8)].lerp(trunk[min(8, int(share * 8) + 1)], share * 8 % 1)
        turn = 2 * math.pi * k / TREE_BRANCHES + rng.uniform(-0.3, 0.3)
        out = Vector((math.cos(turn), math.sin(turn), 0))
        reach = rng.uniform(0.5, 0.85)
        path = [start + out * reach * s + UP * (0.25 * s + 0.2 * s * s) * reach for s in (j / 5 for j in range(6))]
        tapered_tube(mesh, path, lambda t: 0.035 * (1 - 0.75 * t), "bark", sides=6)
        for _ in range(BRANCH_LEAVES):
            spot = path[rng.randint(2, 5)] + Vector((rng.uniform(-0.25, 0.25), rng.uniform(-0.25, 0.25), rng.uniform(-0.12, 0.18)))
            place_arched_leaf(mesh, spot, lambda: tuple(out + Vector((rng.uniform(-0.9, 0.9), rng.uniform(-0.9, 0.9), 0))), rng,
                              rng.uniform(*TREE_LEAF), rng.choice(LEAF_CELLS[:2]), placed, (0.0, 0.7), (0.4, 1.0))
    top = trunk[-1]
    for _ in range(CROWN_LEAVES):
        spot = top + Vector((rng.uniform(-0.35, 0.35), rng.uniform(-0.35, 0.35), rng.uniform(-0.2, 0.25)))
        place_arched_leaf(mesh, spot, lambda: (rng.uniform(-1, 1), rng.uniform(-1, 1)), rng, rng.uniform(*TREE_LEAF),
                          rng.choice(LEAF_CELLS[:2]), placed, (0.2, 1.0), (0.4, 1.0))


# Soil heaped a little unevenly inside a rim: a grid of gentle rises and hollows, its height returned so plants stand on it.
SOIL_CELL, SOIL_RISE = 0.2, 0.025


def soil_bed(mesh, frame, half_l, half_w, level, seed):
    rng = random.Random(seed)
    waves = [(rng.uniform(2, 6), rng.uniform(2, 6), rng.uniform(0, 2 * math.pi)) for _ in range(3)]
    height = lambda a, b: level + SOIL_RISE * sum(math.sin(a * fx + b * fy + phase) for fx, fy, phase in waves) / len(waves)
    columns, rows = max(2, round(2 * half_l / SOIL_CELL)), max(2, round(2 * half_w / SOIL_CELL))
    points = [frame.at(-half_l + 2 * half_l * i / columns, -half_w + 2 * half_w * j / rows,
                       height(-half_l + 2 * half_l * i / columns, -half_w + 2 * half_w * j / rows))
              for j in range(rows + 1) for i in range(columns + 1)]
    faces = [(j * (columns + 1) + i, j * (columns + 1) + i + 1, (j + 1) * (columns + 1) + i + 1, (j + 1) * (columns + 1) + i)
             for j in range(rows) for i in range(columns)]
    if (points[faces[0][1]] - points[faces[0][0]]).cross(points[faces[0][2]] - points[faces[0][0]]).z < 0:
        faces = [tuple(reversed(face)) for face in faces]
    mesh.add(points, faces, "soil", smooth=True)
    return lambda a, b: height(a, b) - 0.005


# A vine climbing from the trough up a trellis: a wandering stem with leaves along it.
def climbing_vine(mesh, start, along, out, height, rng, placed):
    start, along, out = Vector(start), Vector(along).normalized(), Vector(out).normalized()
    point = start
    # each vine climbs in steps of its own, so leaves on neighbouring vines never come level with each other
    while point.z < start.z + height:
        nxt = point + UP * rng.uniform(0.09, 0.15) + along * rng.uniform(-0.06, 0.06)
        mesh.cylinder(point, nxt, 0.008, "stem", sides=4)
        # the two leaves at a node leave the stem at different heights and clear of it, so neither lies in the other's plane
        for index in range(3):
            size = rng.uniform(0.1, 0.18)
            for _ in range(LEAF_TRIES):
                direction = out * rng.uniform(0.3, 1.0) + along * rng.uniform(-0.8, 0.8) + UP * rng.uniform(-0.6, 0.5)
                if leaf(mesh, nxt - UP * 0.04 * index + out * (0.02 + 0.006 * index), direction, size, size * 0.6,
                        rng.choice(LEAF_CELLS[2:]), placed):
                    break
        point = nxt


# --- the oxygen garden -----------------------------------------------------------------------------------------------

HYDRO_TIERS = (0.35, 0.95, 1.55)
# the garden's air and water, from one rack: full through the garden, gone by the vestibule
GARDEN_AMBIENCE = ("GardenAmbience.ogg", 0.8, 10.0, 13.5)
HYDRO_TOP, HYDRO_DEPTH, TRAY_DEPTH = 2.1, 0.7, 0.12
PLANT_PITCH = 0.22


# A hydroponic rack: three tiers of growing trays under bars of grow light, seedlings and leafy crops in rows.
def hydro_rack(mesh, fixtures, length, seed, ambience=False):
    rng = random.Random(seed)
    frame = Frame(ORIGIN, LOCAL_FORWARD)
    half, depth = length / 2, HYDRO_DEPTH / 2
    for across in (-half, 0.0, half):
        for ahead in (-depth, depth):
            frame.box(mesh, (across - 0.03, across + 0.03), (ahead - 0.03, ahead + 0.03), (0.0, HYDRO_TOP), "steel")
    lights_above = list(HYDRO_TIERS[1:]) + [HYDRO_TOP]
    placed = []
    for tier, above in zip(HYDRO_TIERS, lights_above):
        frame.box(mesh, (-half + 0.04, half - 0.04), (-depth + 0.04, depth - 0.04), (tier, tier + TRAY_DEPTH), "housing")
        frame.box(mesh, (-half + 0.08, half - 0.08), (-depth + 0.08, depth - 0.08), (tier + TRAY_DEPTH, tier + TRAY_DEPTH + 0.004), "panel_face")
        frame.box(mesh, (-half + 0.1, half - 0.1), (-0.05, 0.05), (above - 0.06, above - 0.03), "grow_light")
        plant_height = (above - 0.08) - (tier + TRAY_DEPTH) - 0.05
        for row in (-0.15, 0.15):
            along = -half + 0.2
            while along < half - 0.15:
                if rng.random() > 0.12:
                    leafy_plant(mesh, frame.at(along + rng.uniform(-0.04, 0.04), row, tier + TRAY_DEPTH + 0.004),
                                plant_height * rng.uniform(0.55, 0.95), 0.2, rng, count=rng.randint(8, 11), placed=placed)
                along += PLANT_PITCH
    frame.box(mesh, (-half - 0.03, half + 0.03), (-depth - 0.03, depth + 0.03), (HYDRO_TOP, HYDRO_TOP + 0.04), "steel")
    mesh.lights.append((frame.at(0, 0, 1.3), *GROW_LIGHT))
    if ambience:
        mesh.sounds.append((frame.at(0, 0, 1.2), *GARDEN_AMBIENCE))
    frame.solid(fixtures, (-half, half), (-depth, depth), (0.0, HYDRO_TOP + 0.04))


# A misting boom hung from the ceiling on two rods, its nozzles pointing down over the plants under it.
MIST_BOOM_HEIGHT = 2.55


def misting_boom(mesh, fixtures, length, nozzles):
    frame = Frame(ORIGIN, LOCAL_FORWARD)
    half = length / 2
    mesh.cylinder(frame.at(-half, 0, MIST_BOOM_HEIGHT), frame.at(half, 0, MIST_BOOM_HEIGHT), 0.025, "steel", sides=8)
    for across in (-half + 0.1, half - 0.1):
        mesh.cylinder(frame.at(across, 0, MIST_BOOM_HEIGHT), frame.at(across, 0, CEILING + 0.02), 0.012, "rail", sides=6)
    for k in range(nozzles):
        head = frame.at(-half + length * (k + 0.5) / nozzles, 0, MIST_BOOM_HEIGHT - 0.025)
        mesh.cylinder(head, head - UP * 0.05, 0.012, "steel", sides=6)
        mesh.cylinder(head - UP * 0.05, head - UP * 0.07, 0.02, "frame", sides=8)
        mesh.sprays.append((head - UP * 0.07, -UP))


# An algae bioreactor: a glass column of green culture on a plinth, piped to the ceiling. The culture is opaque, so it
# drifts slowly upward on the scrolling layer and its bubbles rise in a shell between it and the glass.
ALGAE_GLASS, ALGAE_CULTURE, ALGAE_TOP = 0.34, 0.32, 2.2
ALGAE_BUBBLES = ((0.326, 0.0),)


def algae_column(mesh, fixtures):
    mesh.cylinder(ORIGIN, UP * 0.35, 0.46, "tank_base", sides=20)
    mesh.scroll.cylinder(UP * 0.35, UP * ALGAE_TOP, ALGAE_CULTURE, "algae", sides=20)
    ring = lambda radius, z: [Vector((math.cos(2 * math.pi * k / 20) * radius, math.sin(2 * math.pi * k / 20) * radius, z)) for k in range(20)]
    loft(mesh, [ring(ALGAE_GLASS, 0.35), ring(ALGAE_GLASS, ALGAE_TOP + 0.1)], "glass", lambda point: Vector((point.x, point.y, 0)))
    bubble_column(mesh.scroll, ALGAE_TOP - 0.05, shells=ALGAE_BUBBLES)
    mesh.cylinder(UP * (ALGAE_TOP + 0.1), UP * (ALGAE_TOP + 0.35), 0.46, "tank_base", sides=20)
    # the bands sit clear of the base's and cap's ends, so none of their faces lies in one of those
    for z in (0.28, ALGAE_TOP + 0.16):
        mesh.cylinder(UP * z, UP * (z + 0.03), 0.47, "steel", sides=20)
    for offset in (Vector((0.2, 0.08, 0)), Vector((-0.16, -0.14, 0))):
        mesh.cylinder(offset + UP * (ALGAE_TOP + 0.35), offset + UP * (CEILING + 0.05), 0.045, "pipe_dark", sides=8)
    mesh.lights.append((LOCAL_FORWARD * 0.7 + UP * 1.2, *ALGAE_LIGHT))
    fixtures.solid_cylinder(ORIGIN, 0.46, ALGAE_TOP + 0.35)


# The garden's oxygen scrubber: a tall housing with two intake fans behind grilles, its readout and ducts into the ceiling.
def o2_scrubber(mesh, fixtures, width=2.6, depth=0.9, height=2.3):
    frame = Frame(ORIGIN, LOCAL_FORWARD)
    frame.box(mesh, (-width / 2, width / 2), (0.0, depth), (0.0, height), "housing")
    frame.box(mesh, (-width / 2 - 0.03, width / 2 + 0.03), (-0.01, depth + 0.03), (0.0, 0.12), "wall_dark")
    for across in (-0.62, 0.62):
        hub = frame.at(across, depth, 1.45)
        mesh.cylinder(hub, hub + frame.forward * 0.05, 0.5, "bracket", sides=24)
        mesh.cylinder(hub + frame.forward * 0.05, hub + frame.forward * 0.055, 0.44, "grate", sides=24)
        mesh.cylinder(hub + frame.forward * 0.02, hub + frame.forward * 0.06, 0.08, "steel", sides=12)
    frame.box(mesh, (-width / 2 + 0.1, width / 2 - 0.1), (depth, depth + 0.01), (0.55, 0.6), "hazard")
    screen_face(mesh, frame.at(0.0, depth + 0.003, 0.82), frame.forward, 0.3, 0.2, "environment")
    for across in (-0.8, 0.0, 0.8):
        mesh.cylinder(frame.at(across, depth * 0.5, height), frame.at(across, depth * 0.5, CEILING + 0.05), 0.12, "duct", sides=12)
    frame.solid(fixtures, (-width / 2, width / 2), (0.0, depth), (0.0, height))


# A raised planter: a rim round a bed of soil, crops of all sizes in it and, in a big one, a small tree.
def planter_bed(mesh, fixtures, length, width, seed, tree=False):
    rng = random.Random(seed)
    frame = Frame(ORIGIN, LOCAL_FORWARD)
    half_l, half_w, rim, top = length / 2, width / 2, 0.08, 0.5
    for across, ahead in (((-half_l, half_l), (-half_w, -half_w + rim)), ((-half_l, half_l), (half_w - rim, half_w)),
                          ((-half_l, -half_l + rim), (-half_w + rim, half_w - rim)), ((half_l - rim, half_l), (-half_w + rim, half_w - rim))):
        frame.box(mesh, across, ahead, (0.0, top), "planter")
    frame.box(mesh, (-half_l + rim, half_l - rim), (-half_w + rim, half_w - rim), (0.0, top - 0.12), "soil")
    ground = soil_bed(mesh, frame, half_l - rim, half_w - rim, top - 0.08, f"{seed}-soil")
    if tree:
        garden_tree(mesh, frame.at(0.0, 0.0, ground(0.0, 0.0)), rng)
    placed = []
    count = int(length * width * 3)
    for _ in range(count):
        a, b = rng.uniform(-half_l + 0.25, half_l - 0.25), rng.uniform(-half_w + 0.25, half_w - 0.25)
        if tree and math.hypot(a, b) < 0.5:
            continue
        spot = frame.at(a, b, ground(a, b))
        if rng.random() < 0.4:
            bushy_plant(mesh, spot, rng.uniform(0.18, 0.3), rng, count=rng.randint(12, 18), placed=placed)
        else:
            leafy_plant(mesh, spot, rng.uniform(0.35, 1.0), rng.uniform(0.2, 0.32), rng, count=rng.randint(8, 12), placed=placed)
    frame.solid(fixtures, (-half_l, half_l), (-half_w, half_w), (0.0, top))


# A trellis on a wall over a long trough, vines climbing it.
VINE_SPACING, LEAF_TRIES = 0.35, 6


def vine_trellis(mesh, fixtures, length, seed, height=2.6):
    rng = random.Random(seed)
    frame = Frame(ORIGIN, LOCAL_FORWARD)
    half = length / 2
    frame.box(mesh, (-half, half), (0.0, 0.35), (0.0, 0.4), "planter")
    frame.box(mesh, (-half + 0.05, half - 0.05), (0.05, 0.3), (0.0, 0.36), "soil")
    for k in range(int(length / 0.5) + 1):
        across = -half + k * length / int(length / 0.5)
        frame.box(mesh, (across - 0.012, across + 0.012), (0.03, 0.055), (0.4, height), "rail")
    for z in [0.6 + 0.4 * k for k in range(int((height - 0.6) / 0.4) + 1)]:
        frame.box(mesh, (-half, half), (0.055, 0.075), (z - 0.012, z + 0.012), "rail")
    placed = []
    for k in range(int(length / VINE_SPACING)):
        across = -half + VINE_SPACING / 2 + k * VINE_SPACING + rng.uniform(-0.08, 0.08)
        climbing_vine(mesh, frame.at(across, 0.12, 0.36 - rng.uniform(0.0, 0.08)), frame.right, frame.forward, rng.uniform(1.2, height - 0.5),
                      rng, placed)
    frame.solid(fixtures, (-half, half), (0.0, 0.35), (0.0, 0.4))


# --- the reactor -----------------------------------------------------------------------------------------------------

CORE_RADIUS, CORE_WINDOW = 0.85, (0.7, 1.9)
# the core's hum fills the reactor and carries a little way out of it, kept low so the corridor's growl stays over it
REACTOR_HUM = ("ReactorHum.ogg", 0.5, 6.0, 11.0)


# The reactor's core standing in its pit, from the pit floor up into the ceiling: a plinth, a housed column with a glass
# band at eye height over deck C's floor showing the glowing fuel stack and its control rods, flanges, a collar into the
# ceiling and coolant mains running out to the walls under it.
def reactor_core(mesh, fixtures):
    floor = PIT_DEPTH
    top = PIT_DEPTH + CEILING
    window_low, window_high = floor + CORE_WINDOW[0], floor + CORE_WINDOW[1]
    mesh.cylinder(ORIGIN, UP * 0.5, 1.4, "wall_dark", sides=28)
    mesh.cylinder(UP * 0.5, UP * 0.62, 1.2, "steel", sides=28)
    mesh.cylinder(UP * 0.62, UP * window_low, CORE_RADIUS, "housing", sides=28)
    mesh.cylinder(UP * window_high, UP * (top - 0.35), CORE_RADIUS, "housing", sides=28)
    mesh.cylinder(UP * (top - 0.35), UP * top, 1.25, "wall_dark", sides=28)
    # the window's flanges stand just clear of the housing's ends, so no cap of theirs lies in the housing's
    for z in (1.4, floor - 0.2, window_low - 0.1, window_high + 0.02, top - 0.6):
        mesh.cylinder(UP * z, UP * (z + 0.08), CORE_RADIUS + 0.08, "steel", sides=28)
    for z in (1.0, floor + 0.3):
        mesh.cylinder(UP * z, UP * (z + 0.05), CORE_RADIUS + 0.01, "core_glow", sides=28)
    mesh.cylinder(UP * window_low, UP * window_high, 0.5, "core_glow", sides=20)
    for k in range(10):
        angle = 2 * math.pi * k / 10
        rod = Vector((math.cos(angle), math.sin(angle), 0)) * 0.66
        mesh.cylinder(rod + UP * window_low, rod + UP * window_high, 0.045, "steel", sides=6)
    ring = lambda radius, z: [Vector((math.cos(2 * math.pi * k / 28) * radius, math.sin(2 * math.pi * k / 28) * radius, z)) for k in range(28)]
    loft(mesh, [ring(CORE_RADIUS, window_low), ring(CORE_RADIUS, window_high)], "glass", lambda point: Vector((point.x, point.y, 0)))
    mains = top - 0.55
    for direction, reach in (((1, 0), 6.35), ((-1, 0), 6.35), ((0, 1), 7.85), ((0, -1), 7.85)):
        out = Vector((direction[0], direction[1], 0))
        mesh.cylinder(out * (CORE_RADIUS - 0.05) + UP * mains, out * reach + UP * mains, 0.14, "pipe", sides=12)
        for k in range(1, int(reach / 1.5) + 1):
            mesh.cylinder(out * (k * 1.5) + UP * mains, out * (k * 1.5 + 0.08) + UP * mains, 0.18, "steel", sides=12)
    for k in range(4):
        angle = math.pi / 4 + k * math.pi / 2
        mesh.lights.append((Vector((math.cos(angle), math.sin(angle), 0)) * 1.4 + UP * (floor + 1.3), *CORE_LIGHT))
    mesh.lights.append((Vector((1.3, 0, 0)) + UP * 1.2, *PIT_LIGHT))
    mesh.sounds.append((UP * (floor + 1.2), *REACTOR_HUM))
    fixtures.solid_cylinder(ORIGIN, 1.4, top)


def reactor_console(mesh, fixtures):
    console(mesh, fixtures, ORIGIN, LOCAL_ALONG, 4.0, LOCAL_FORWARD, 0.8, 0.72, 0.18, 61, screens=((0.8, "schematic"), (3.2, "power")))


def work_lamp(mesh, fixtures):
    wall_lamp(mesh, fixtures, WORK_LAMP)


# --- rooms -----------------------------------------------------------------------------------------------------------

def garden(room, props):
    name = room.name
    for number, y in enumerate((13.0, 16.0), start=1):
        props.place(name, f"Garden Hydro Rack {number}", f"HydroRack{number}", at(room, 18.0, y), (0, 1),
                    lambda mesh, fixtures, number=number: hydro_rack(mesh, fixtures, 7.0, f"hydro-{number}", ambience=number == 1))
    # booms along the racks, and across the planter over the plants either side of the tree; every drop rod clear of the
    # ceiling's light panels down the room's middle
    for number, y in enumerate((13.0, 16.0), start=1):
        props.place(name, f"Garden Rack Mister {number}", "RackMister", at(room, 18.0, y), (0, 1),
                    lambda mesh, fixtures: misting_boom(mesh, fixtures, 6.6, 5))
    for number, x in enumerate((24.2, 26.8), start=1):
        props.place(name, f"Garden Planter Mister {number}", "PlanterMister", at(room, x, 15.0), (1, 0),
                    lambda mesh, fixtures: misting_boom(mesh, fixtures, 2.8, 3))
    props.place(name, "Garden Planter", "GardenPlanter", at(room, 25.5, 15.0), (0, 1),
                lambda mesh, fixtures: planter_bed(mesh, fixtures, 3.6, 3.0, "garden-planter", tree=True))
    for number, x in enumerate((23.2, 24.6, 26.0, 27.4), start=1):
        props.place(name, f"Garden Algae Column {number}", "AlgaeColumn", at(room, x, 19.3), (0, -1), algae_column)
    props.place(name, "Garden Scrubber", "O2Scrubber", at(room, 12 + SKIN, 15.5), (1, 0), o2_scrubber)
    props.place(name, "Garden Trellis South", "VineTrellisSouth", at(room, 18.5, 8.5 + SKIN), (0, 1),
                lambda mesh, fixtures: vine_trellis(mesh, fixtures, 10.0, "trellis-south"))
    props.place(name, "Garden Trellis North", "VineTrellisNorth", at(room, 16.5, 20 - SKIN), (0, -1),
                lambda mesh, fixtures: vine_trellis(mesh, fixtures, 7.0, "trellis-north"))
    props.place(name, "Garden Potting Bench", "PottingBench", at(room, 26.0, 8.5 + SKIN), (0, 1), workbench)


def reactor(room, props):
    name = room.name
    props.place(name, "Reactor Core", "ReactorCore", (61.5, 12.0, room.floor_z - PIT_DEPTH), (0, 1), reactor_core)
    props.place_run(name, "Reactor Console", "ReactorConsole", (59.5, 16.4, room.floor_z), (1, 0, 0), 4.0, (0, 1, 0), reactor_console)
    for number, x in enumerate((58.0, 63.6), start=1):
        props.place(name, f"Reactor Coolant Tank {number}", "CoolantTank", at(room, x, 19.0), (0, 1),
                    lambda mesh, fixtures: lying_tank(mesh, fixtures, 4.0, 0.8))
    for number, x in enumerate((57.4, 60.6), start=1):
        props.place(name, f"Reactor Pump {number}", "ReactorPump", at(room, x, 5.0), (0, 1), pump_unit)
    props.place_run(name, "Reactor Valves", "ReactorValveRun", (55 + SKIN, 4.6, room.floor_z), (0, 1, 0), 5.4, (1, 0, 0),
                    lambda mesh, fixtures: valve_run(mesh, fixtures, 5.4))
    props.place(name, "Reactor Terminal", "TerminalReactor", at(room, 68 - SKIN, 15.0), (-1, 0),
                lambda mesh, fixtures: terminal(mesh, fixtures, ORIGIN, LOCAL_FORWARD, "power", ("schematic", "readout")))
    # never on the wall shared with the hold, where a lamp would stand in both rooms
    for number, (x, y, facing) in enumerate(((60.8, 20 - SKIN, (0, -1)), (68 - SKIN, 6.5, (-1, 0)), (59.0, 4 + SKIN, (0, 1))), start=1):
        props.place(name, f"Reactor Wall Lamp {number}", "WallLamp", (x, y, room.floor_z + LAMP_HEIGHT), facing, wall_lamp)


def hold_floor(room, props):
    name = room.name
    _, _, (x, y), facing = CALLS[2]
    props.place(name, "Hold Lift Call Panel C", "LiftCallPanel", (x, y, HOLD_FLOOR), facing, call_panel)
    for number, (x, y, facing) in enumerate(((34.1 + SKIN, 12.4, (1, 0)), (52.5, 8.5 + SKIN, (0, 1)), (44.5, 8.5 + SKIN, (0, 1)),
                                             (34.1 + SKIN, 17.5, (1, 0))), start=1):
        props.place(name, f"Hold Work Lamp {number}", "WorkLamp", (x, y, HOLD_FLOOR + LAMP_HEIGHT), facing, work_lamp)


def bow_corridor(room, props):
    name = room.name
    props.place_run(name, "BowCorridor Pipes", "BowPipeRun", (68.4, 11.5 - SKIN, room.floor_z), (1, 0, 0), 19.2, (0, -1, 0),
                    lambda mesh, fixtures: valve_run(mesh, fixtures, 19.2))


LAYOUTS = {"Garden": garden, "Reactor": reactor, "Hold": hold_floor, "BowCorridor": bow_corridor}


def furnish_deck_c(rooms_by_name, props):
    for name, layout in LAYOUTS.items():
        layout(rooms_by_name[name], props)
