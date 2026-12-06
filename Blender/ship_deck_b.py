import math
import random

from mathutils import Vector

from ship_cockpit import rack, seat
from ship_equipment import cable_reel
from ship_fixtures import Fixtures
from ship_furniture import Frame, barrel, crate, prep_table, shelf_unit
from ship_lift import CALLS, call_panel
from ship_props import LOCAL_ALONG, LOCAL_FORWARD, ORIGIN, strobe_group
from ship_soft import UP, cap, hatch, loft, rounded_bar
from ship_terminal import screen_face, terminal

SKIN = 0.1
CEILING = 3.0
# deck B's floor; the hold's bottom (deck C's floor) lies a deck lower
DECK_B, HOLD_BOTTOM = -3.6, -7.2
CONTAINER_SIZE = (6.0, 2.44, 2.6)
# the dock's bow wall, where the bay doors stand, and how far past the shuttle's tail its cradle rails run to reach them
DOCK_BAY_X, SHUTTLE_RAIL_REACH = 85.5 - SKIN, 0.8


# --- builders: each draws one design around ORIGIN facing LOCAL_FORWARD ---------------------------------------------

def upright_tank(mesh, fixtures, radius=0.7, height=2.6):
    mesh.cylinder(ORIGIN, UP * 0.15, radius + 0.1, "wall_dark", sides=20)
    mesh.cylinder(UP * 0.15, UP * height, radius, "pipe", sides=20)
    for z in (0.7, height - 0.5):
        mesh.cylinder(UP * z, UP * (z + 0.06), radius + 0.015, "steel", sides=20)
    mesh.cylinder(UP * height, UP * (height + 0.12), radius * 0.6, "pipe_dark", sides=16)
    mesh.cylinder(UP * (height + 0.12), UP * CEILING, 0.08, "pipe_dark", sides=10)
    gauge = LOCAL_FORWARD * (radius + 0.02) + UP * 1.5
    mesh.cylinder(gauge - LOCAL_FORWARD * 0.03, gauge + LOCAL_FORWARD * 0.02, 0.07, "steel", sides=12)
    mesh.cylinder(gauge + LOCAL_FORWARD * 0.02, gauge + LOCAL_FORWARD * 0.025, 0.055, "ind_amber", sides=12)
    fixtures.solid_cylinder(ORIGIN, radius + 0.1, height)


def pump_unit(mesh, fixtures):
    frame = Frame(ORIGIN, LOCAL_FORWARD)
    frame.box(mesh, (-0.65, 0.65), (-0.4, 0.4), (0.0, 0.25), "wall_dark")
    mesh.cylinder(frame.at(-0.55, 0, 0.58), frame.at(0.15, 0, 0.58), 0.28, "console", sides=16)
    mesh.cylinder(frame.at(0.15, 0, 0.58), frame.at(0.5, 0, 0.58), 0.34, "pipe", sides=16)
    mesh.cylinder(frame.at(0.32, 0, 0.92), frame.at(0.32, 0, CEILING), 0.09, "pipe_dark", sides=10)
    frame.box(mesh, (-0.3, -0.05), (0.27, 0.3), (0.45, 0.7), "hazard")
    frame.solid(fixtures, (-0.65, 0.65), (-0.4, 0.4), (0.0, 0.95))


def workbench(mesh, fixtures, width=2.0):
    frame = Frame(ORIGIN, LOCAL_FORWARD)
    frame.box(mesh, (-width / 2, width / 2), (0.0, 0.75), (0.86, 0.92), "steel")
    for across in (-width / 2 + 0.06, width / 2 - 0.12):
        for ahead in (0.06, 0.63):
            frame.box(mesh, (across, across + 0.06), (ahead, ahead + 0.06), (0.0, 0.86), "wall_dark")
    frame.box(mesh, (-width / 2 + 0.06, width / 2 - 0.06), (0.06, 0.69), (0.2, 0.24), "wall_dark")
    frame.box(mesh, (width / 2 - 0.4, width / 2 - 0.15), (0.55, 0.75), (0.92, 1.05), "key_red")
    frame.box(mesh, (-width / 2 + 0.1, width / 2 - 0.1), (0.0, 0.03), (1.05, 1.85), "panel")
    rng = random.Random(f"bench-{width}")
    # each tool hangs a few millimetres further out than the last, so overlapping outlines never share a plane
    for tool in range(9):
        across, up = rng.uniform(-width / 2 + 0.25, width / 2 - 0.3), rng.uniform(1.15, 1.7)
        frame.box(mesh, (across, across + rng.uniform(0.04, 0.12)), (0.03, 0.05 + 0.004 * tool), (up, up + rng.uniform(0.12, 0.3)), "console")
    frame.solid(fixtures, (-width / 2, width / 2), (0.0, 0.75), (0.92 - 0.05, 0.92))


# A chain-link enclosure, open at the middle of its front: the mesh shows what's inside, the walls still stop you.
def tool_cage(mesh, fixtures, width=4.0, depth=3.0, height=2.2, gap=1.0):
    frame = Frame(ORIGIN, LOCAL_FORWARD)
    half = width / 2
    sides = [((-half, -gap / 2), (0.0, 0.0)), ((gap / 2, half), (0.0, 0.0)), ((-half, half), (depth, depth)),
             ((-half, -half), (0.0, depth)), ((half, half), (0.0, depth))]
    for (a0, a1), (b0, b1) in sides:
        # side panels stop short of the front and back panels, so no two panels overlap at a corner
        inset = 0.02 if a0 == a1 else -0.01
        frame.box(mesh, (min(a0, a1) - 0.01, max(a0, a1) + 0.01), (min(b0, b1) + inset, max(b0, b1) - inset), (0.05, height), "grate")
        frame.solid(fixtures, (min(a0, a1) - 0.03, max(a0, a1) + 0.03), (min(b0, b1) - 0.03, max(b0, b1) + 0.03), (0.0, height))
    for across in (-half, -gap / 2, gap / 2, half):
        frame.box(mesh, (across - 0.04, across + 0.04), (depth - 0.04, depth + 0.04), (0.0, height + 0.05), "rail")
    for across in (-half, half):
        frame.box(mesh, (across - 0.04, across + 0.04), (-0.04, 0.04), (0.0, height + 0.05), "rail")
    frame.box(mesh, (-half, half), (-0.04, depth + 0.04), (height, height + 0.04), "rail")


def washer(mesh, fixtures):
    frame = Frame(ORIGIN, LOCAL_FORWARD)
    rounded_bar(mesh, frame.at(-0.33, 0.0, 0.0), frame.right, 0.66, frame.forward, UP, 0.62, 0.92, "housing", radius=0.05)
    door = frame.at(0, 0.62, 0.48)
    mesh.cylinder(door, door + frame.forward * 0.04, 0.24, "steel", sides=20)
    mesh.cylinder(door + frame.forward * 0.04, door + frame.forward * 0.05, 0.18, "glass", sides=20)
    frame.box(mesh, (-0.3, 0.3), (0.55, 0.625), (0.8, 0.88), "console")
    frame.solid(fixtures, (-0.33, 0.33), (0.0, 0.66), (0.0, 0.92))


def overalls_rail(mesh, fixtures, length=3.0):
    frame = Frame(ORIGIN, LOCAL_FORWARD)
    mesh.cylinder(frame.at(-length / 2, 0.35, 1.9), frame.at(length / 2, 0.35, 1.9), 0.02, "rail", sides=8)
    rng = random.Random("overalls")
    for k in range(int(length / 0.32)):
        across = -length / 2 + 0.2 + k * 0.32
        if rng.random() < 0.25:
            continue
        frame.box(mesh, (across - 0.17, across + 0.17), (0.3, 0.4), (0.75, 1.85), rng.choice(("blanket", "locker", "mattress")))
    frame.solid(fixtures, (-length / 2, length / 2), (0.2, 0.5), (0.75, 1.95))


def lying_tank(mesh, fixtures, length=4.0, radius=0.85):
    frame = Frame(ORIGIN, LOCAL_FORWARD)
    axis_z = radius + 0.35
    mesh.cylinder(frame.at(-length / 2, 0, axis_z), frame.at(length / 2, 0, axis_z), radius, "pipe", sides=22)
    for across in (-length / 2, length / 2):
        mesh.cylinder(frame.at(across, 0, axis_z), frame.at(across + (0.08 if across > 0 else -0.08), 0, axis_z), radius * 0.92, "pipe_dark", sides=22)
    for across in (-length / 2 + 0.7, length / 2 - 0.7):
        frame.box(mesh, (across - 0.15, across + 0.15), (-radius * 0.8, radius * 0.8), (0.0, axis_z - radius * 0.6), "wall_dark")
        mesh.cylinder(frame.at(across, 0, axis_z), frame.at(across + 0.06, 0, axis_z), radius + 0.02, "steel", sides=22)
    mesh.cylinder(frame.at(0, 0, axis_z + radius - 0.05), frame.at(0, 0, CEILING), 0.1, "pipe_dark", sides=10)
    frame.solid(fixtures, (-length / 2 - 0.1, length / 2 + 0.1), (-radius, radius), (0.0, axis_z + radius))


def filter_bank(mesh, fixtures, count=3):
    frame = Frame(ORIGIN, LOCAL_FORWARD)
    for k in range(count):
        base = frame.at((k - (count - 1) / 2) * 0.85, 0, 0)
        mesh.cylinder(base, base + UP * 2.1, 0.33, "steel", sides=16)
        for z in (0.05, 2.05):
            mesh.cylinder(base + UP * z, base + UP * (z + 0.08), 0.36, "wall_dark", sides=16)
        mesh.cylinder(base + UP * 2.13, base + UP * CEILING, 0.06, "pipe_dark", sides=8)
    width = count * 0.85
    frame.solid(fixtures, (-width / 2, width / 2), (-0.38, 0.38), (0.0, 2.15))


def valve_run(mesh, fixtures, length):
    for z, radius, key in ((1.3, 0.07, "pipe"), (1.75, 0.05, "pipe_dark"), (2.2, 0.08, "pipe")):
        mesh.cylinder(ORIGIN + LOCAL_FORWARD * 0.2 + UP * z, ORIGIN + LOCAL_ALONG * length + LOCAL_FORWARD * 0.2 + UP * z, radius, key, sides=10)
    for k in range(int(length / 1.2) + 1):
        point = ORIGIN + LOCAL_ALONG * (0.2 + k * (length - 0.4) / max(1, int(length / 1.2))) + LOCAL_FORWARD * 0.2
        mesh.box(*(point - Vector((0.03, 0.2, 0)) + UP * 1.1), *(point + Vector((0.03, 0.03, 0)) + UP * 2.35), "bracket")
        if k % 2 == 1:
            wheel = point + LOCAL_FORWARD * 0.1 + UP * 1.3
            mesh.cylinder(wheel, wheel + LOCAL_FORWARD * 0.03, 0.14, "key_red", sides=12)


def container(mesh, fixtures, key):
    length, width, height = CONTAINER_SIZE
    frame = Frame(ORIGIN, LOCAL_FORWARD)
    frame.box(mesh, (-length / 2, length / 2), (-width / 2, width / 2), (0.0, height), key)
    for k in range(1, int(length / 0.3)):
        across = -length / 2 + k * 0.3
        for ahead in (-width / 2 - 0.02, width / 2):
            frame.box(mesh, (across - 0.04, across + 0.04), (ahead, ahead + 0.02), (0.1, height - 0.1), key)
    for across in (-length / 2, length / 2):
        frame.box(mesh, (across - 0.02, across + 0.02), (-width / 2 - 0.02, width / 2 + 0.02), (0.0, height + 0.02), "crate_dark")
        for ahead in (-0.4, 0.4):
            mesh.cylinder(frame.at(across + (0.03 if across > 0 else -0.03), ahead, 0.2), frame.at(across + (0.03 if across > 0 else -0.03), ahead, height - 0.2),
                          0.025, "steel", sides=6)


# An amber warning strobe on a wall plate, under the gantry's rails: a lens that flashes over a dark one, so it never
# leaves a hole when off.
STROBE_HEIGHT = 2.2


def wall_strobe(mesh, fixtures):
    frame = Frame(ORIGIN, LOCAL_FORWARD)
    frame.box(mesh, (-0.09, 0.09), (0.0, 0.04), (STROBE_HEIGHT - 0.12, STROBE_HEIGHT + 0.12), "bracket")
    mesh.cylinder(frame.at(0, 0.04, STROBE_HEIGHT), frame.at(0, 0.09, STROBE_HEIGHT), 0.075, "frame", sides=12)
    mesh.cylinder(frame.at(0, 0.09, STROBE_HEIGHT), frame.at(0, 0.21, STROBE_HEIGHT), 0.055, "light_off", sides=12)
    strobe_group(mesh).cylinder(frame.at(0, 0.09, STROBE_HEIGHT), frame.at(0, 0.215, STROBE_HEIGHT), 0.06, "ind_amber", sides=12)


# A gantry crane on rails under the hold's ceiling, its hook hanging down into the drop.
def gantry(mesh, fixtures, length=20.0, span=10.6):
    frame = Frame(ORIGIN, LOCAL_FORWARD)
    for ahead in (-span / 2, span / 2):
        frame.box(mesh, (-length / 2, length / 2), (ahead - 0.12, ahead + 0.12), (CEILING - 0.45, CEILING - 0.2), "hazard_dark")
    beam_x = -2.5
    frame.box(mesh, (beam_x - 0.25, beam_x + 0.25), (-span / 2, span / 2), (CEILING - 0.75, CEILING - 0.45), "hazard")
    frame.box(mesh, (beam_x - 0.4, beam_x + 0.4), (0.4, 1.4), (CEILING - 1.05, CEILING - 0.75), "console")
    mesh.cylinder(frame.at(beam_x, 0.9, CEILING - 1.05), frame.at(beam_x, 0.9, -2.4), 0.02, "rail", sides=6)
    frame.box(mesh, (beam_x - 0.18, beam_x + 0.18), (0.72, 1.08), (-2.75, -2.4), "hazard")
    mesh.cylinder(frame.at(beam_x, 0.9, -2.75), frame.at(beam_x, 0.9, -3.05), 0.05, "steel", sides=8)


def crane_booth(mesh, fixtures, width=2.6, depth=2.2, height=2.3):
    frame = Frame(ORIGIN, LOCAL_FORWARD)
    half = width / 2
    for across in (-half, half):
        for ahead in (0.0, depth):
            frame.box(mesh, (across - 0.05, across + 0.05), (ahead - 0.05, ahead + 0.05), (0.0, height), "frame")
    frame.box(mesh, (-half - 0.08, half + 0.08), (-0.08, depth + 0.08), (height, height + 0.12), "wall_dark")
    frame.box(mesh, (-half, half), (depth - 0.02, depth + 0.02), (0.9, height), "glass")
    frame.box(mesh, (-half, half), (depth - 0.03, depth + 0.03), (0.0, 0.9), "wall_dark")
    frame.box(mesh, (half - 0.02, half + 0.02), (0.05, depth - 0.05), (0.9, height), "glass")
    frame.box(mesh, (half - 0.03, half + 0.03), (0.05, depth - 0.05), (0.0, 0.9), "wall_dark")
    frame.box(mesh, (-half + 0.05, half - 0.05), (-0.03, 0.03), (0.0, height), "wall_dark")
    frame.box(mesh, (-0.9, 0.9), (depth - 0.65, depth - 0.05), (0.0, 0.85), "console")
    screen_face(mesh, frame.at(-0.45, depth - 0.653, 0.62), -frame.forward, 0.22, 0.13, "cargo")
    screen_face(mesh, frame.at(0.45, depth - 0.653, 0.62), -frame.forward, 0.22, 0.13, "readout")
    # facing the window; standing up steps out of the booth's open side onto the platform
    seat(mesh, fixtures, "Crane Booth", frame.at(0.0, depth - 1.25, 0.0), frame.forward, 0.0, exit_point=frame.at(-half - 0.4, depth - 1.25))
    for across, ahead in (((-half, half), (depth - 0.05, depth + 0.05)), ((half - 0.05, half + 0.05), (0.0, depth)), ((-half, half), (-0.05, 0.05))):
        frame.solid(fixtures, across, ahead, (0.0, height))
    frame.solid(fixtures, (-0.9, 0.9), (depth - 0.65, depth - 0.05), (0.0, 0.85))


def freight_sled(mesh, fixtures):
    frame = Frame(ORIGIN, LOCAL_FORWARD)
    for across in (-0.85, 0.85):
        frame.box(mesh, (across - 0.06, across + 0.06), (-0.7, 0.7), (0.0, 0.12), "hazard_dark")
    frame.box(mesh, (-1.0, 1.0), (-0.6, 0.6), (0.12, 0.3), "hazard")
    crate(mesh, Fixtures(), frame.at(-0.4, 0, 0.3), (0.9, 0.9, 0.8), frame.forward)
    crate(mesh, Fixtures(), frame.at(0.5, 0.05, 0.3), (0.7, 0.8, 0.6), frame.forward, stripe=False)
    frame.solid(fixtures, (-1.0, 1.0), (-0.7, 0.7), (0.0, 1.1))


# Pallet racking along a wall, stocked with crates; the whole run collides as one box.
def pallet_rack(mesh, fixtures, length, seed):
    rng = random.Random(seed)
    frame = Frame(ORIGIN, LOCAL_FORWARD)
    bays = max(1, int(length / 2.0))
    for k in range(bays + 1):
        across = -length / 2 + k * length / bays
        for ahead in (0.1, 1.0):
            frame.box(mesh, (across - 0.05, across + 0.05), (ahead - 0.05, ahead + 0.05), (0.0, 2.7), "trim")
    for level in (0.15, 1.35, 2.55):
        # beams sit a little inside the uprights' faces so the two never share a plane
        for ahead in (0.1, 1.0):
            frame.box(mesh, (-length / 2, length / 2), (ahead - 0.04, ahead + 0.04), (level, level + 0.1), "trim")
        if level > 2.5:
            continue
        for k in range(bays):
            if rng.random() < 0.2:
                continue
            middle = -length / 2 + (k + 0.5) * length / bays
            size = (rng.uniform(0.9, 1.5), rng.uniform(0.7, 0.85), rng.uniform(0.5, 0.95))
            crate(mesh, Fixtures(), frame.at(middle, 0.55, level + 0.1), size, frame.forward, stripe=rng.random() < 0.5)
    frame.solid(fixtures, (-length / 2, length / 2), (0.05, 1.05), (0.0, 2.7))


HOOK_SPACING, HOOK_INSET = 0.75, 0.4


def hook_offset(length, hook):
    return -length / 2 + HOOK_INSET + hook * HOOK_SPACING


# A rail under the freezer's ceiling with sides of meat hung from hooks; a hook in `free` is left for a carcass of its own.
def carcass_rail(mesh, fixtures, length, seed, free=()):
    rng = random.Random(seed)
    frame = Frame(ORIGIN, LOCAL_FORWARD)
    frame.box(mesh, (-length / 2, length / 2), (-0.05, 0.05), (CEILING - 0.25, CEILING - 0.15), "steel")
    for k in range(int(length / HOOK_SPACING)):
        across = hook_offset(length, k)
        name = f"{seed}-{k}"
        if (rng.random() < 0.2 and name not in BITTEN) or k in free:
            continue
        hanging_carcass(mesh, frame.at(across, 0, 0), name, BITTEN.get(name, 0))
    frame.solid(fixtures, (-length / 2, length / 2), (-0.35, 0.35), (0.85, CEILING - 0.15))


# A side of frozen beef hung by its shank: the leg bone's knuckle on the hook, the haunch swelling below it, then the
# flat ribbed side widening toward the shoulder and narrowing to the neck. Split down the spine: rounded on its hide side,
# its cut side flat with the ribs standing out across it.
# Rows of (share of the length from the neck up, half width, half depth).
CARCASS_PROFILE = ((0.0, 0.08, 0.05), (0.12, 0.2, 0.09), (0.35, 0.27, 0.1), (0.6, 0.23, 0.11), (0.8, 0.26, 0.15),
                   (0.93, 0.14, 0.1), (1.0, 0.05, 0.05))
HOOK_DROP, BONE_LENGTH, BONE_RADIUS = 0.3, 0.16, 0.03
# the cut side's depth against the hide side's, and the ribs across it: (count, lowest and highest share), thickness
# ribs sit sunk in the cut face, short of its edges, bowed and sloping, unevenly spaced: (count, lowest and highest share)
CUT_FLATNESS, RIBS, RIB_RADIUS, RIB_REACH, RIB_SLOPE = 0.3, (7, 0.1, 0.5), 0.011, 0.6, (0.03, 0.08)
CARCASS_SIDES, CARCASS_STEPS, CARCASS_TWIST = 16, 24, 0.35
# something has fed on two of them: the one nearest the door once, one further along twice. Each bite a ragged hollow
# torn into the cut side by the edge, its flesh raw, the ribs left standing across it.
BITTEN = {"freezer-1-4": 1, "freezer-2-7": 2}
BITE_RADIUS, BITE_DEPTH, BITE_ROWS = (0.13, 0.2), 0.6, (0.3, 0.65)


# no two alike: each side's own build and lumps, and some of them the smaller sides of pork
PORK_SHARE, PORK_SIZE, PORK_BOTTOM = 0.35, (0.65, 0.8), (1.2, 1.45)


def carcass_profile(profile, share):
    for (low, *low_size), (high, *high_size) in zip(profile, profile[1:]):
        if share <= high:
            blend = (share - low) / (high - low)
            return [a + (b - a) * blend for a, b in zip(low_size, high_size)]
    return profile[-1][1:]


def own_profile(rng, pork):
    width = rng.uniform(*PORK_SIZE) if pork else rng.uniform(0.85, 1.15)
    depth = width * rng.uniform(0.85, 1.2)
    shift = rng.uniform(-0.06, 0.06)
    return [(share if share in (0.0, 1.0) else min(0.97, max(0.05, share + shift + rng.uniform(-0.03, 0.03))),
             half_width * width * rng.uniform(0.88, 1.12), half_depth * depth * rng.uniform(0.88, 1.15))
            for share, half_width, half_depth in CARCASS_PROFILE]


def take_bites(rings, rng, count):
    bites = []
    for _ in range(count):
        row = rings[rng.randint(int(BITE_ROWS[0] * CARCASS_STEPS), int(BITE_ROWS[1] * CARCASS_STEPS))]
        column = round(CARCASS_SIDES * rng.choice((0.66, 0.84))) % CARCASS_SIDES
        centre, radius = row[column].copy(), rng.uniform(*BITE_RADIUS)
        for ring in rings:
            axis = sum(ring, Vector()) / len(ring)
            for index, point in enumerate(ring):
                reach = radius * rng.uniform(0.85, 1.15)
                distance = (point - centre).length
                if distance < reach:
                    ring[index] = point + (axis - point) * BITE_DEPTH * (1 - (distance / reach) ** 2)
        bites.append((centre, radius))
    return bites


def hanging_carcass(mesh, top, seed, bites=0):
    top = Vector(top)
    rng = random.Random(seed)
    hook = CEILING - 0.2
    mesh.cylinder(top + UP * (hook - HOOK_DROP), top + UP * hook, 0.012, "steel", sides=5)
    knuckle = hook - HOOK_DROP - 0.02
    mesh.cylinder(top + UP * (knuckle - 0.05), top + UP * (knuckle + 0.03), BONE_RADIUS * 1.6, "bone", sides=8)
    mesh.cylinder(top + UP * (knuckle - BONE_LENGTH), top + UP * knuckle, BONE_RADIUS, "bone", sides=8)
    # hung broad side across the rail, cut faces along it, so neighbours pack without touching; each twisted a little
    turn = rng.choice((0.0, math.pi)) + rng.uniform(-CARCASS_TWIST, CARCASS_TWIST)
    facing = Vector((math.cos(turn), math.sin(turn), 0))
    across = Vector((-facing.y, facing.x, 0))
    wobble = [rng.uniform(0.86, 1.14) for _ in range(CARCASS_SIDES)]
    pork = rng.random() < PORK_SHARE
    profile = own_profile(rng, pork)
    ripple, phase = rng.uniform(13, 24), rng.uniform(0, 2 * math.pi)
    bottom, body_top = rng.uniform(*PORK_BOTTOM) if pork else rng.uniform(0.75, 1.05), knuckle - BONE_LENGTH + 0.04
    rings = []
    for step in range(CARCASS_STEPS + 1):
        share = step / CARCASS_STEPS
        half_width, half_depth = carcass_profile(profile, share)
        ring = []
        for k in range(CARCASS_SIDES):
            angle = 2 * math.pi * k / CARCASS_SIDES
            depth = half_depth * (1 if math.sin(angle) > 0 else CUT_FLATNESS)
            ring.append(top + UP * (bottom + (body_top - bottom) * share)
                        + (across * math.cos(angle) * half_width + facing * math.sin(angle) * depth) * wobble[k] * (1 + 0.05 * math.sin(share * ripple + k + phase)))
        rings.append(ring)
    wounds = take_bites(rings, rng, bites)
    count, low, high = RIBS
    for rib in range(count):
        share = low + (high - low) * (rib + rng.uniform(-0.3, 0.3)) / (count - 1)
        half_width, half_depth = carcass_profile(profile, share)
        height, face, slope = bottom + (body_top - bottom) * share, half_depth * CUT_FLATNESS, rng.uniform(*RIB_SLOPE)
        reach = half_width * RIB_REACH
        ends = [top + UP * (height + slope) - across * reach - facing * face * 0.7,
                top + UP * height - facing * (face + RIB_RADIUS * 0.4),
                top + UP * (height - slope) + across * reach - facing * face * 0.7]
        for start, end in zip(ends, ends[1:]):
            mesh.cylinder(start, end, RIB_RADIUS, "bone", sides=6)
    first = len(mesh.keys)
    loft(mesh, rings, "meat", lambda point: point - Vector((top.x, top.y, point.z)))
    for index in range(first, len(mesh.keys)):
        face = mesh.faces[index]
        middle = sum((mesh.verts[i] for i in face), Vector()) / len(face)
        if any((middle - centre).length < radius for centre, radius in wounds):
            mesh.keys[index] = "flesh"
    cap(mesh, rings[0], "meat", -UP)
    cap(mesh, rings[-1], "meat", UP)


# The one carcass that later swings after you pass; its own design so it can be animated alone.
def swinging_carcass(mesh, fixtures):
    hanging_carcass(mesh.float, ORIGIN, "swinging")


# The deck's air handler, where the ventilation ducts meet: a round galvanised housing hung from the ceiling with its
# intake fan underneath, round ducts with flange rings running off and turning up into the ceiling, and its access hatch
# hanging open.
HOUSING_RADIUS, HOUSING_LOW, DUCT_RADIUS, DUCT_HEIGHT = 0.75, 1.95, 0.27, 2.45
DUCT_BEND_RADIUS, DUCT_SIDES = 0.35, 16


# One round duct running out level from `start`, turning up through a quarter bend and rising into the ceiling at `reach`
# (its riser's centre line): a single tube, so the run and the riser meet without a seam. Its rings keep one sideways
# axis, the bend's own, so they never twist through the turn.
def duct_bend(mesh, start, direction, reach, top, key):
    side = direction.cross(UP).normalized()
    corner = start + direction * (reach - DUCT_BEND_RADIUS)
    pivot = corner + UP * DUCT_BEND_RADIUS
    path = [start, corner]
    path += [pivot + (-UP * math.cos(angle) + direction * math.sin(angle)) * DUCT_BEND_RADIUS
             for angle in (math.pi / 2 * k / 6 for k in range(1, 7))]
    path.append(Vector((path[-1].x, path[-1].y, top)))
    rings = []
    for index, point in enumerate(path):
        tangent = (path[min(index + 1, len(path) - 1)] - path[max(index - 1, 0)]).normalized()
        lift = side.cross(tangent)
        rings.append([point + (side * math.cos(math.tau * k / DUCT_SIDES) + lift * math.sin(math.tau * k / DUCT_SIDES)) * DUCT_RADIUS
                      for k in range(DUCT_SIDES)])
    nearest = lambda point: min(path, key=lambda candidate: (candidate - point).length)
    loft(mesh, rings, key, lambda point: point - nearest(point))


def duct_junction(mesh, fixtures):
    frame = Frame(ORIGIN, LOCAL_FORWARD)
    box_low = HOUSING_LOW
    top = CEILING + 0.02
    mesh.cylinder(UP * box_low, UP * top, HOUSING_RADIUS, "duct", sides=24)
    for low in (box_low + 0.02, box_low + 0.5, CEILING - 0.12):
        mesh.cylinder(UP * low, UP * (low + 0.06), HOUSING_RADIUS + 0.025, "bracket", sides=24)
    fan = UP * (box_low - 0.005)
    mesh.cylinder(fan - UP * 0.06, fan, 0.62, "bracket", sides=24)
    mesh.cylinder(fan - UP * 0.07, fan - UP * 0.066, 0.56, "wall_dark", sides=24)
    # spokes run out from inside the hub rather than crossing at the centre, where they would share faces
    for k in range(16):
        spoke = Vector((math.cos(math.pi * k / 8), math.sin(math.pi * k / 8), 0))
        mesh.cylinder(fan - UP * 0.075 + spoke * 0.07, fan - UP * 0.075 + spoke * 0.56, 0.012, "rail", sides=6)
    for radius in (0.2, 0.4):
        for k in range(16):
            a0, a1 = 2 * math.pi * k / 16, 2 * math.pi * (k + 1) / 16
            mesh.cylinder(fan - UP * 0.075 + Vector((math.cos(a0), math.sin(a0), 0)) * radius,
                          fan - UP * 0.075 + Vector((math.cos(a1), math.sin(a1), 0)) * radius, 0.01, "rail", sides=5)
    mesh.cylinder(fan - UP * 0.11, fan - UP * 0.06, 0.09, "bracket", sides=12)
    # the back run stops short of the ceiling light beyond the housing, so its riser goes up clear of the lamp
    for direction, reach in ((Vector((1, 0, 0)), 2.6), (Vector((-1, 0, 0)), 2.6), (Vector((0, -1, 0)), 1.0)):
        start = direction * (HOUSING_RADIUS - 0.05) + UP * DUCT_HEIGHT
        duct_bend(mesh, start, direction, reach + 0.05 + DUCT_RADIUS, CEILING + 0.02, "duct")
        for k in range(1, int(reach)):
            ring = direction * (HOUSING_RADIUS + k * 1.0) + UP * DUCT_HEIGHT
            mesh.cylinder(ring - direction * 0.025, ring + direction * 0.025, DUCT_RADIUS + 0.03, "bracket", sides=16)
    # the access opening on the housing's front, its hatch hanging open from the bottom hinge
    hole = frame.at(0, HOUSING_RADIUS + 0.004, 2.25)
    frame.box(mesh, (-0.22, 0.22), (HOUSING_RADIUS - 0.03, HOUSING_RADIUS + 0.004), (2.05, 2.45), "wall_dark")
    hinge = frame.at(0, HOUSING_RADIUS + 0.03, 2.05)
    mesh.obox(hinge - frame.right * 0.23, frame.right, -UP * 0.8 + frame.forward * 0.6, frame.forward, (0.46, 0.4, 0.02), "duct")
    frame.solid(fixtures, (-HOUSING_RADIUS - 0.03, HOUSING_RADIUS + 0.03), (-HOUSING_RADIUS - 0.03, HOUSING_RADIUS + 0.03), (box_low - 0.1, CEILING))


# A stubby landing craft on a launch cradle, nose to the bay doors: a lofted hull swelling behind a wraparound canopy,
# swept wing stubs with nav lights, two engine nacelles, a dorsal fin under the dock's ceiling and three landing legs.
SHUTTLE_STATIONS = ((-3.0, 2.1, 1.45, 1.55), (-2.2, 2.8, 1.9, 1.62), (-0.6, 3.0, 2.0, 1.66), (1.0, 2.85, 1.85, 1.64),
                    (2.0, 2.3, 1.45, 1.55), (2.8, 1.4, 0.9, 1.42), (3.25, 0.5, 0.35, 1.32))
SHUTTLE_NOSE, SHUTTLE_RING = 3.25, 20
# the side hatch's span along the hull and up it, forward of the wing root so the wing never crosses it, and how far its
# painted strips stand off the hull
SHUTTLE_HATCH, HATCH_LIFT = (0.45, 1.35, 1.0, 2.3), 0.008


def hull_ring(frame, ahead, width, height, center, scale=1.0):
    points = []
    for k in range(SHUTTLE_RING):
        angle = 2 * math.pi * k / SHUTTLE_RING
        x = math.copysign(abs(math.cos(angle)) ** 0.5, math.cos(angle)) * width / 2 * scale
        z = math.copysign(abs(math.sin(angle)) ** 0.5, math.sin(angle)) * height / 2 * scale
        points.append(frame.at(x, ahead, center + z))
    return points


# The hull's half-width at a point along it and a height, between stations as the loft joins its rings (the superellipse
# solved for the height).
def hull_half_width(ahead, up):
    for (y0, w0, h0, c0), (y1, w1, h1, c1) in zip(SHUTTLE_STATIONS, SHUTTLE_STATIONS[1:]):
        if y0 <= ahead <= y1:
            share = (ahead - y0) / (y1 - y0)
            width, height, center = w0 + (w1 - w0) * share, h0 + (h1 - h0) * share, c0 + (c1 - c0) * share
            rise = min(1.0, (abs(up - center) / (height / 2)) ** 2)
            return width / 2 * (1 - rise * rise) ** 0.25
    raise ValueError(f"{ahead} m is off the shuttle's hull")


# A strip lying on the hull's starboard side, a few millimetres proud of it, following its curve in short steps.
def hull_strip(mesh, frame, ahead, up, key, lift=HATCH_LIFT, step=0.1):
    (a0, a1), (u0, u1) = ahead, up
    rows = max(1, math.ceil((u1 - u0) / step))
    columns = max(1, math.ceil((a1 - a0) / step))
    for row in range(rows):
        for column in range(columns):
            corners = [(a0 + (a1 - a0) * (column + da) / columns, u0 + (u1 - u0) * (row + du) / rows)
                       for da, du in ((0, 0), (1, 0), (1, 1), (0, 1))]
            mesh.add([frame.at(hull_half_width(a, u) + lift, a, u) for a, u in corners], [(0, 1, 2, 3)], key)


# The side hatch, ahead of the wing: a striped frame and a dark seam painted onto the curve of the hull, and its handle.
def side_hatch(mesh, frame):
    a0, a1, u0, u1 = SHUTTLE_HATCH
    band, seam = 0.07, 0.015
    for ahead, up in (((a0, a0 + band), (u0, u1)), ((a1 - band, a1), (u0, u1)),
                      ((a0 + band, a1 - band), (u0, u0 + band)), ((a0 + band, a1 - band), (u1 - band, u1))):
        hull_strip(mesh, frame, ahead, up, "hazard")
    inner = (a0 + band, a1 - band, u0 + band, u1 - band)
    for ahead, up in (((inner[0], inner[0] + seam), (inner[2], inner[3])), ((inner[1] - seam, inner[1]), (inner[2], inner[3])),
                      ((inner[0] + seam, inner[1] - seam), (inner[2], inner[2] + seam)),
                      ((inner[0] + seam, inner[1] - seam), (inner[3] - seam, inner[3]))):
        hull_strip(mesh, frame, ahead, up, "hazard_dark")
    handle_ahead, handle_up = a1 - 0.22, (u0 + u1) / 2
    surface = hull_half_width(handle_ahead, handle_up)
    frame.box(mesh, (surface, surface + 0.03), (handle_ahead - 0.06, handle_ahead + 0.06), (handle_up - 0.025, handle_up + 0.025), "handle")


def canopy_span(span):
    middle = 2 * math.pi * (span + 0.5) / SHUTTLE_RING
    return "console" if math.radians(25) < middle < math.radians(155) else "hull_white"


def shuttle(mesh, fixtures):
    frame = Frame(ORIGIN, LOCAL_FORWARD)
    rings = [hull_ring(frame, *station) for station in SHUTTLE_STATIONS]
    outward = lambda point: point - frame.at(0, (point - ORIGIN).dot(frame.forward), 1.6)
    loft(mesh, rings[:4], "hull_white", outward)
    loft(mesh, rings[3:5], "hull_white", outward)
    loft(mesh, rings[4:6], canopy_span, outward)
    loft(mesh, rings[5:], "hull_white", outward)
    cap(mesh, rings[0], "hull_white", -frame.forward)
    cap(mesh, rings[-1], "hull_white", frame.forward)
    stripe = [hull_ring(frame, ahead, 2.99, 1.99, 1.66, 1.012) for ahead in (-1.0, -0.75)]
    loft(mesh, stripe, "hull_red", outward)
    for side in (-1, 1):
        root = [frame.at(side * 1.25, -2.4, 1.15), frame.at(side * 1.25, 0.4, 1.15), frame.at(side * 1.25, 0.4, 1.32), frame.at(side * 1.25, -2.4, 1.32)]
        tip = [frame.at(side * 2.55, -2.25, 1.2), frame.at(side * 2.55, -1.15, 1.2), frame.at(side * 2.55, -1.15, 1.28), frame.at(side * 2.55, -2.25, 1.28)]
        loft(mesh, [root, tip], "hull_white", lambda point, side=side: frame.right * side + UP * 0.01 * (point - ORIGIN).dot(UP), smooth=False)
        cap(mesh, tip, "hull_white", frame.right * side)
        frame.box(mesh, (side * 2.55 - 0.04, side * 2.55 + 0.04), (-1.3, -1.15), (1.18, 1.3), "ind_green" if side > 0 else "ind_red")
        nacelle = frame.at(side * 1.42, 0, 1.28)
        mesh.cylinder(nacelle + frame.forward * -3.2, nacelle + frame.forward * -1.7, 0.3, "hull_white", sides=16)
        mesh.cylinder(nacelle + frame.forward * -1.7, nacelle + frame.forward * -1.55, 0.22, "hull_white", sides=16)
        mesh.cylinder(nacelle + frame.forward * -3.45, nacelle + frame.forward * -3.2, 0.26, "frame", sides=16)
        mesh.cylinder(nacelle + frame.forward * -3.47, nacelle + frame.forward * -3.42, 0.19, "ind_blue", sides=16)
    fin_base = [frame.at(-0.05, -2.9, 2.25), frame.at(-0.05, -1.3, 2.4), frame.at(0.05, -1.3, 2.4), frame.at(0.05, -2.9, 2.25)]
    fin_top = [frame.at(-0.03, -2.85, 2.9), frame.at(-0.03, -2.35, 2.9), frame.at(0.03, -2.35, 2.9), frame.at(0.03, -2.85, 2.9)]
    loft(mesh, [fin_base, fin_top], "hull_white", lambda point: frame.right * (point - frame.at(0, 0, 0)).dot(frame.right), smooth=False)
    cap(mesh, fin_top, "hull_red", UP)
    side_hatch(mesh, frame)
    for across, ahead in ((0.0, 2.0), (-0.9, -1.7), (0.9, -1.7)):
        foot = frame.at(across, ahead, 0.32)
        mesh.cylinder(foot + UP * 0.02, frame.at(across * 0.8, ahead, 0.95), 0.07, "wall_dark", sides=8)
        mesh.cylinder(foot, foot + UP * 0.05, 0.22, "wall_dark", sides=12)
        frame.box(mesh, (across - 0.3, across + 0.3), (ahead - 0.3, ahead + 0.3), (0.06, 0.32), "hazard")
    for across in (-0.9, 0.9):
        frame.box(mesh, (across - 0.07, across + 0.07), (-3.4, SHUTTLE_NOSE + SHUTTLE_RAIL_REACH), (0.0, 0.06), "frame")
    frame.solid(fixtures, (-1.5, 1.5), (-3.6, SHUTTLE_NOSE), (0.0, 2.65))
    frame.solid(fixtures, (-2.6, 2.6), (-2.4, 0.4), (1.1, 1.35))


# The bay doors the shuttle flies out through: two armoured leaves in a striped frame, beacons over them.
def bay_doors(mesh, fixtures, width=5.0, height=2.7):
    frame = Frame(ORIGIN, LOCAL_FORWARD)
    half = width / 2
    frame.box(mesh, (-half - 0.3, half + 0.3), (0.0, 0.12), (0.0, height + 0.2), "wall_dark")
    frame.box(mesh, (-half - 0.18, half + 0.18), (0.12, 0.14), (0.05, height + 0.1), "hazard")
    for side in (-1, 1):
        leaf = (min(0.0, side * half) + (0.01 if side > 0 else 0.0), max(0.0, side * half) - (0.01 if side < 0 else 0.0))
        frame.box(mesh, leaf, (0.14, 0.24), (0.1, height), "door")
        for z in (0.6, 1.3, 2.0):
            frame.box(mesh, (leaf[0] + 0.1, leaf[1] - 0.1), (0.24, 0.29), (z, z + 0.12), "steel")
        beacon = frame.at(side * (half + 0.12), 0.18, height + 0.12)
        mesh.cylinder(beacon, beacon + UP * 0.12, 0.07, "warn_light", sides=10)
    frame.solid(fixtures, (-half - 0.3, half + 0.3), (0.0, 0.3), (0.0, height + 0.2))


def cargo_hatch(mesh, fixtures):
    hatch(mesh, ORIGIN + UP * 1.4 + LOCAL_FORWARD * 0.02, LOCAL_ALONG, LOCAL_FORWARD, 3.2, 2.4, 0.5)


# Frost-covered pipes run under the cold line's ceiling along a wall.
def frost_pipes(mesh, fixtures, length):
    for z, radius, key in ((2.55, 0.07, "frost"), (2.72, 0.05, "pipe_dark"), (2.4, 0.045, "frost")):
        mesh.cylinder(ORIGIN + LOCAL_FORWARD * 0.18 + UP * z, ORIGIN + LOCAL_ALONG * length + LOCAL_FORWARD * 0.18 + UP * z, radius, key, sides=10)
    for k in range(int(length / 1.5) + 1):
        point = ORIGIN + LOCAL_ALONG * min(length - 0.05, 0.05 + k * 1.5) + LOCAL_FORWARD * 0.18
        mesh.box(*(point - Vector((0.025, 0.18, 0)) + UP * 2.32), *(point + Vector((0.025, 0.02, 0)) + UP * 2.8), "bracket")


# --- layouts: plan coordinates, each room's floor height ---------------------------------------------------------------

def at(room, x, y, z=None):
    return (x, y, room.floor_z if z is None else z)


def cargo_airlock(room, props):
    name = room.name
    props.place(name, "CargoAirlock Hatch", "CargoHatch", at(room, SKIN, 10.0), (1, 0), cargo_hatch)
    props.place(name, "CargoAirlock Sled", "FreightSled", at(room, 3.2, 12.0), (1, 0), freight_sled)


def plant_floor(room, props):
    name = room.name
    for number, x in enumerate((10.0, 12.4, 14.8), start=1):
        props.place(name, f"PlantFloor Tank {number}", "UprightTank", at(room, x, 16.8), (0, -1), upright_tank)
    for number, x in enumerate((19.0, 21.4), start=1):
        props.place(name, f"PlantFloor Pump {number}", "PumpUnit", at(room, x, 16.9), (0, -1), pump_unit)
    for number, x in enumerate((24.6, 26.8), start=1):
        props.place(name, f"PlantFloor Bench {number}", "Workbench", at(room, x, 20 - SKIN), (0, -1), workbench)
    props.place(name, "PlantFloor Tool Cage", "ToolCage", at(room, 24.5, 11.4), (0, 1), tool_cage)
    props.place(name, "PlantFloor Tool Shelf", "ToolCageShelf", at(room, 24.5, 14.3), (0, -1),
                lambda mesh, fixtures: shelf_unit(mesh, fixtures, ORIGIN, LOCAL_FORWARD, 2.0, 1.9, "tool-cage"))
    props.place_run(name, "PlantFloor Pipe Run", "PlantPipeRun", (6 + SKIN, 20 - SKIN, room.floor_z), (1, 0, 0), 16.0, (0, -1, 0),
                    lambda mesh, fixtures: valve_run(mesh, fixtures, 16.0))
    props.place(name, "PlantFloor Barrels", "Barrel", at(room, 8.0, 18.9), (0, -1),
                lambda mesh, fixtures: barrel(mesh, fixtures, ORIGIN))


def laundry(room, props):
    name = room.name
    for number, x in enumerate((7.0, 7.75, 8.5, 9.25), start=1):
        props.place(name, f"Laundry Washer {number}", "Washer", at(room, x, SKIN), (0, 1), washer)
    props.place(name, "Laundry Folding Table", "FoldingTable", at(room, 10.8, 4.6), (0, 1),
                lambda mesh, fixtures: prep_table(mesh, fixtures, ORIGIN, LOCAL_FORWARD, 1.8, "laundry"))
    props.place(name, "Laundry Overalls", "OverallsRail", at(room, 14.5 - SKIN, 3.8), (-1, 0), overalls_rail)


def water_reclaim(room, props):
    name = room.name
    for number, x in enumerate((21.0, 30.0), start=1):
        props.place(name, f"WaterReclaim Tank {number}", "LyingTank", at(room, x, 2.4), (0, 1), lying_tank)
    props.place(name, "WaterReclaim Filters", "FilterBank", at(room, 30.5, 6.2), (0, -1), filter_bank)
    props.place_run(name, "WaterReclaim Valves", "ReclaimValveRun", (34.1 - SKIN, 0.8, room.floor_z), (0, 1, 0), 6.5, (-1, 0, 0),
                    lambda mesh, fixtures: valve_run(mesh, fixtures, 6.5))


def hold(room, props):
    name = room.name
    # a stack two high rises above the catwalks, so it stands wholly inside the drop; single containers sit below them,
    # clear of the aisle the lift opens onto at deck C and of the gantry's hook
    stacks = (("ContainerBlue", 40.55, 11.7, 0), ("ContainerGreen", 40.55, 11.7, 1), ("ContainerRed", 45.5, 15.6, 0),
              ("ContainerRed", 48.5, 12.0, 0), ("ContainerBlue", 48.5, 12.0, 1), ("ContainerGreen", 51.6, 15.8, 0),
              ("ContainerBlue", 45.3, 18.5, 0), ("ContainerGreen", 38.8, 18.5, 0))
    for number, (design, x, y, level) in enumerate(stacks, start=1):
        key = "container_" + design[len("Container"):].lower()
        props.place(name, f"Hold Container {number}", design, (x, y, HOLD_BOTTOM + level * CONTAINER_SIZE[2]), (0, 1),
                    lambda mesh, fixtures, key=key: container(mesh, fixtures, key))
    props.place(name, "Hold Gantry", "Gantry", at(room, 44.55, 14.25), (0, 1), gantry)
    props.place(name, "Hold Crane Booth", "CraneBooth", at(room, 52.7, 20 - SKIN), (0, -1), crane_booth)
    # the sled waits on the hold's floor beside the lift's landing
    props.place(name, "Hold Sled", "FreightSled", (37.5, 16.5, HOLD_BOTTOM), (1, 0), freight_sled)
    # strobes between the wall ribs under the gantry's rails, clear of the crane booth and the south archways
    for number, (x, y, facing) in enumerate([(x, 20 - SKIN, (0, -1)) for x in (36.5, 41.3, 46.1, 50.9)]
                                            + [(x, 8.5 + SKIN, (0, 1)) for x in (38.9, 43.7, 48.5, 53.3)], start=1):
        props.place(name, f"Hold Strobe {number}", "WallStrobe", at(room, x, y), facing, wall_strobe)
    _, _, (x, y), facing = CALLS[1]
    props.place(name, "Hold Lift Call Panel", "LiftCallPanel", at(room, x, y), facing, call_panel)


def cargo_stores(room, props):
    name = room.name
    for number, x in enumerate((37.5, 45.6), start=1):
        props.place(name, f"CargoStores Rack {number}", f"PalletRack{number}", at(room, x, SKIN), (0, 1),
                    lambda mesh, fixtures, number=number: pallet_rack(mesh, fixtures, 6.0, f"stores-{number}"))
    for number, (x, y) in enumerate(((36.5, 5.2), (46.8, 5.6)), start=1):
        props.place(name, f"CargoStores Crates {number}", "CrateStack", at(room, x, y), (0, 1),
                    lambda mesh, fixtures: crate(mesh, fixtures, ORIGIN, (1.2, 1.0, 0.9), LOCAL_FORWARD))


def vent_junction(room, props):
    name = room.name
    # its ducts run across the room, never along the ceiling's centre line, where they would box in the room's lights
    props.place(name, "VentJunction Junction", "DuctJunction", at(room, 57.25, 4.2), (-1, 0), duct_junction)
    props.place(name, "VentJunction Cable Reel", "CableReel", at(room, 54.2, 1.2), (0, 1), cable_reel)


def spares(room, props):
    name = room.name
    for number, (x, facing) in enumerate(((70 + SKIN, (1, 0)), (76 - SKIN, (-1, 0))), start=1):
        props.place(name, f"Spares Shelf {number}", "SparesShelf", at(room, x, 3.0), facing,
                    lambda mesh, fixtures: shelf_unit(mesh, fixtures, ORIGIN, LOCAL_FORWARD, 2.4, 2.2, "spares"))
    props.place(name, "Spares Crates", "CrateStack", at(room, 73.0, 1.4), (0, 1),
                lambda mesh, fixtures: crate(mesh, fixtures, ORIGIN, (1.2, 1.0, 0.9), LOCAL_FORWARD))


# The freezer's cold, built along its own walls from the room's corner: frost grown thick along the foot and the top
# of every wall (not across the door), icicles along the ceiling's edges, ice where the carcasses drip, and mist
# creeping over the floor in drifting layers.
FROST_FOOT, FROST_TOP, FROST_DEPTH = 0.32, 0.26, 0.05
MIST_LAYERS = ((0.07, 2.0), (0.22, 2.9))


def freezer_cold(room):
    x0, y0, x1, y1 = room.rect
    width, depth = x1 - x0, y1 - y0
    door = next((center - x0 - span / 2, center - x0 + span / 2) for side, center, span, _ in room.doors if side == "S")

    def build(mesh, fixtures):
        frame = Frame(ORIGIN, LOCAL_FORWARD)
        rng = random.Random("freezer-cold")
        walls = ((SKIN, (SKIN, depth - SKIN), "x"), (width - SKIN, (SKIN, depth - SKIN), "x"),
                 (SKIN, (SKIN, width - SKIN), "y"), (depth - SKIN, (SKIN, width - SKIN), "y"))
        for index, (at_wall, (start, end), axis) in enumerate(walls):
            inward = 1 if index % 2 == 0 else -1
            face = (at_wall, at_wall + FROST_DEPTH * inward)
            spans = [(start, end)] if not (axis == "y" and index == 2) else [(start, door[0] - 0.2), (door[1] + 0.2, end)]
            for low, high in spans:
                for bottom, top in ((0.004, FROST_FOOT), (CEILING - FROST_TOP, CEILING - 0.004)):
                    if axis == "x":
                        frame.box(mesh, (min(face), max(face)), (low, high), (bottom, top), "frost")
                    else:
                        frame.box(mesh, (low, high), (min(face), max(face)), (bottom, top), "frost")
                offset = at_wall + (FROST_DEPTH + 0.01) * inward
                if axis == "x":
                    place = lambda along, height, offset=offset: frame.at(offset, along, height)
                    room_ward = frame.right * inward
                else:
                    place = lambda along, height, offset=offset: frame.at(along, offset, height)
                    room_ward = frame.forward * inward
                icicle_curtain(mesh, place, low + 0.1, high - 0.1, CEILING - FROST_TOP, room_ward, rng)
        # each sheet a couple of millimetres above the last, so two that overlap never share a plane
        for index in range(10):
            center = frame.at(rng.uniform(1.2, width - 1.2), rng.uniform(2.5, depth - 1.0), 0.004 + 0.002 * index)
            ice_patch(mesh, center, rng.uniform(0.5, 1.0), rng)
        for height, tile in MIST_LAYERS:
            corners = [frame.at(a, b, height) for a, b in ((SKIN, SKIN), (width - SKIN, SKIN), (width - SKIN, depth - SKIN), (SKIN, depth - SKIN))]
            uvs = [(a / tile, b / tile) for a, b in ((0, 0), (width / tile, 0), (width / tile, depth / tile), (0, depth / tile))]
            mesh.scroll.add(corners, [(0, 1, 2, 3)], "mist", uvs=uvs)
    return build


# Icicles along the top of a wall's frost: their tops widen and fuse into one wavy sheet with a ragged bottom, as dripped
# ice freezes together; a row of separate cones reads as pipes.
ICICLE_GAP, ICICLE_SHEET, ICICLE_SINK = (0.05, 0.12), (0.03, 0.08), 0.03


def icicle_curtain(mesh, place, start, end, top, room_ward, rng):
    stops = [start]
    while stops[-1] < end:
        stops.append(min(end, stops[-1] + rng.uniform(*ICICLE_GAP)))
    drops = [rng.uniform(*ICICLE_SHEET) for _ in stops]
    sheet_top = top + ICICLE_SINK
    for index in range(len(stops) - 1):
        a, b = stops[index], stops[index + 1]
        corners = [place(a, sheet_top), place(b, sheet_top), place(b, top - drops[index + 1]), place(a, top - drops[index])]
        uvs = [(a / 0.3, 1.0), (b / 0.3, 1.0), (b / 0.3, 1 - drops[index + 1] * 2), (a / 0.3, 1 - drops[index] * 2)]
        if (corners[1] - corners[0]).cross(corners[2] - corners[0]).dot(room_ward) < 0:
            corners.reverse()
            uvs.reverse()
        mesh.add(corners, [(0, 1, 2, 3)], "icicle", uvs=uvs)
        hang = top - min(drops[index], drops[index + 1])
        length = 0.05 + 0.35 * rng.random() ** 2
        icicle(mesh, place((a + b) / 2, hang - length), length + ICICLE_SINK, (b - a) * 0.45)


# An icicle: a cone hanging down to its tip, its top sunk into whatever it hangs from, the ice's streaks running down it.
def icicle(mesh, tip, length, radius, sides=6):
    ring = [tip + UP * length + Vector((math.cos(2 * math.pi * k / sides), math.sin(2 * math.pi * k / sides), 0)) * radius
            for k in range(sides + 1)]
    uvs = [(k / sides, 1.0) for k in range(sides + 1)] + [(0.5, 0.0)]
    faces = [(k, k + 1, sides + 1) for k in range(sides)]
    if (ring[1] - ring[0]).cross(tip - ring[0]).dot(ring[0] - (tip + UP * length)) < 0:
        faces = [(b, a, c) for a, b, c in faces]
    mesh.add(ring + [tip], faces, "icicle", uvs=uvs)


# A glaze of ice on the floor: one see-through sheet, turned and stretched its own way, its edge fading into the floor.
def ice_patch(mesh, center, size, rng):
    turn = rng.uniform(0, 2 * math.pi)
    along = Vector((math.cos(turn), math.sin(turn), 0)) * size
    across = Vector((-math.sin(turn), math.cos(turn), 0)) * size * rng.uniform(0.65, 1.0)
    corners = [center - along - across, center + along - across, center + along + across, center - along + across]
    mesh.add(corners, [(0, 1, 2, 3)], "ice", uvs=[(0, 0), (1, 0), (1, 1), (0, 1)])


# the rails' centre line and length; the swinging carcass takes the first rail's last hook
RAIL_X, RAIL_LENGTH, RAIL_ROWS, SWING_HOOK = 60.5, 7.5, (15.0, 17.6), 9


def freezer(room, props):
    name = room.name
    props.place(name, "Freezer Cold", "FreezerCold", at(room, room.rect[0], room.rect[1]), (0, 1), freezer_cold(room))
    for number, y in enumerate(RAIL_ROWS, start=1):
        free = (SWING_HOOK,) if number == 1 else ()
        props.place(name, f"Freezer Rail {number}", f"CarcassRail{number}", at(room, RAIL_X, y), (0, 1),
                    lambda mesh, fixtures, number=number, free=free: carcass_rail(mesh, fixtures, RAIL_LENGTH, f"freezer-{number}", free))
    props.place(name, "Freezer Swinging Carcass", "SwingingCarcass", at(room, RAIL_X + hook_offset(RAIL_LENGTH, SWING_HOOK), RAIL_ROWS[0]), (0, 1),
                swinging_carcass)
    props.place(name, "Freezer Shelf", "FreezerShelf", at(room, 55 + SKIN, 13.4), (1, 0),
                lambda mesh, fixtures: shelf_unit(mesh, fixtures, ORIGIN, LOCAL_FORWARD, 2.2, 2.0, "freezer"))


# the door row's backs stand along this line; the middle row's backs stand just behind them, clear of sharing a plane
SERVER_ROW_Y, SERVER_BACK_GAP = 15.2, 0.02
SERVER_RACK_WIDTH = 1.9
# the racks' hum: full through the aisles, fading out a couple of metres past the door so it is heard just before entering
SERVER_HUM = ("ServerRoom.ogg", 0.55, 4.5, 6.5)
SERVER_HUM_RACK = 2


def middle_rack(mesh, fixtures, seed, hums):
    rack(mesh, fixtures, ORIGIN, LOCAL_FORWARD, SERVER_RACK_WIDTH, seed)
    if hums:
        mesh.sounds.append((ORIGIN - LOCAL_ALONG * SERVER_RACK_WIDTH / 2 + UP * 1.2, *SERVER_HUM))


def server_room(room, props):
    name = room.name
    for number, x in enumerate((67.6, 69.7, 71.8, 73.9), start=1):
        props.place(name, f"ServerRoom Rack South {number}", f"ServerRack{number}", at(room, x, SERVER_ROW_Y), (0, -1),
                    lambda mesh, fixtures, number=number: rack(mesh, fixtures, ORIGIN, LOCAL_FORWARD, SERVER_RACK_WIDTH, 71 + number))
        props.place(name, f"ServerRoom Rack North {number}", f"ServerRack{number + 4}", at(room, x, 20 - SKIN), (0, -1),
                    lambda mesh, fixtures, number=number: rack(mesh, fixtures, ORIGIN, LOCAL_FORWARD, SERVER_RACK_WIDTH, 81 + number))
        # a row back to back with the door row, facing the rear row across the aisle, so no rack shows a bare back
        props.place(name, f"ServerRoom Rack Middle {number}", f"ServerRack{number + 8}", at(room, x, SERVER_ROW_Y + SERVER_BACK_GAP), (0, 1),
                    lambda mesh, fixtures, number=number: middle_rack(mesh, fixtures, 91 + number, number == SERVER_HUM_RACK))


def shuttle_dock(room, props):
    name = room.name
    props.place(name, "ShuttleDock Shuttle", "Shuttle", at(room, DOCK_BAY_X - SHUTTLE_RAIL_REACH - SHUTTLE_NOSE, 10.0), (1, 0), shuttle)
    props.place(name, "ShuttleDock Bay Doors", "BayDoors", at(room, DOCK_BAY_X, 10.0), (-1, 0), bay_doors)
    props.place(name, "ShuttleDock Console", "DockConsole", at(room, 77.6, 15.5 - SKIN), (0, -1),
                lambda mesh, fixtures: terminal(mesh, fixtures, ORIGIN, LOCAL_FORWARD, "power", ("cargo",)))
    props.place(name, "ShuttleDock Sled", "FreightSled", at(room, 84.4, 5.6), (0, 1), freight_sled)


def cold_line(room, props):
    props.place_run(room.name, "ColdLine Frost Pipes", "FrostPipes", (55.2, 11.5 - SKIN, room.floor_z), (1, 0, 0), 20.6, (0, -1, 0),
                    lambda mesh, fixtures: frost_pipes(mesh, fixtures, 20.6))


LAYOUTS = {"CargoAirlock": cargo_airlock, "PlantFloor": plant_floor, "Laundry": laundry, "WaterReclaim": water_reclaim,
           "Hold": hold, "CargoStores": cargo_stores, "VentJunction": vent_junction, "Spares": spares,
           "Freezer": freezer, "ServerRoom": server_room, "ShuttleDock": shuttle_dock, "ColdLine": cold_line}


def furnish_deck_b(rooms_by_name, props):
    for name, layout in LAYOUTS.items():
        layout(rooms_by_name[name], props)
