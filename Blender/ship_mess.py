import math
import random

from mathutils import Vector

from ship_cockpit import POD_RING_TOP, pod_downlight, screen_ring
from ship_fixtures import TABLE_SLAB
from ship_furniture import BENCH_HEIGHT, TABLE_HEIGHT, door_seams
from ship_props import LOCAL_ALONG, LOCAL_FORWARD, ORIGIN
from ship_soft import UP, arc_sweep, rounded_bar, shifted_profile

TABLE_RADIUS = 1.2
# the bench ring's radii: plinth, cushion, backrest and the seated hips, matching a booth's proportions at a larger size
PLINTH_RADIUS, CUSHION_RADIUS, BACK_RADIUS, SITTING_RADIUS = 1.62, 1.64, 1.97, 1.6
BENCH_OUTER = BACK_RADIUS + 0.08
# the gap in the ring that faces the door, wide enough to walk in two abreast
BENCH_GAP_DEGREES = 70
SEAT_PITCH = 0.72
# the bench collides as this many straight blocks, none more than 5 cm off the curve
BENCH_COLLIDER_SEGMENTS = 12
MESS_SCREENS = ("crew", "environment", "power", "cargo")
HANGER_RADIUS = 0.45
FLOOR_RINGS = ((2.35, 0.09), (2.62, 0.05), (2.86, 0.09))
FLOOR_PAINT_LIFT = 0.003
MUG_KEYS = ("housing", "key_red", "wall_dark", "steel", "housing", "tabletop")


def radial(angle):
    return Vector((math.cos(angle), math.sin(angle), 0))


def bench_arc():
    opening = math.atan2(LOCAL_FORWARD.y, LOCAL_FORWARD.x)
    half_gap = math.radians(BENCH_GAP_DEGREES) / 2
    return opening + half_gap, opening + 2 * math.pi - half_gap


# The crew's one big table: a round top with a raised tan rim on a pedestal, ringed by a padded bench open toward the door.
def round_mess_table(mesh, fixtures, name, floor_z):
    mesh.cylinder(UP * (TABLE_HEIGHT - 0.05), UP * TABLE_HEIGHT, TABLE_RADIUS, "tabletop", sides=40)
    for half in (0, math.pi):
        arc_sweep(mesh, ORIGIN, half, half + math.pi, 20, shifted_profile(0.07, 0.06, 0.025, TABLE_RADIUS, TABLE_HEIGHT - 0.02), "pad_tan")
    mesh.cylinder(ORIGIN, UP * (TABLE_HEIGHT - 0.05), 0.16, "console", sides=12)
    mesh.cylinder(ORIGIN, UP * 0.03, 0.6, "console", sides=24)
    fixtures.solid_cylinder(UP * (TABLE_HEIGHT - TABLE_SLAB), TABLE_RADIUS, TABLE_SLAB)
    start, end = bench_arc()
    steps = 36
    arc_sweep(mesh, ORIGIN, start, end, steps, shifted_profile(0.4, BENCH_HEIGHT - 0.12, 0.02, PLINTH_RADIUS, (BENCH_HEIGHT - 0.12) / 2), "pod",
              smooth=False)
    arc_sweep(mesh, ORIGIN, start, end, steps, shifted_profile(0.52, 0.12, 0.05, CUSHION_RADIUS, BENCH_HEIGHT - 0.06), "pad_tan")
    arc_sweep(mesh, ORIGIN, start, end, steps, shifted_profile(0.16, 0.62, 0.07, BACK_RADIUS, BENCH_HEIGHT + 0.29), "pad_tan")
    segments = BENCH_COLLIDER_SEGMENTS
    for step in range(segments):
        a0, a1 = start + (end - start) * step / segments, start + (end - start) * (step + 1) / segments
        middle = (a0 + a1) / 2
        outward, tangent = radial(middle), radial(middle + math.pi / 2)
        chord = 2 * BENCH_OUTER * math.sin((a1 - a0) / 2)
        fixtures.solid(outward * (CUSHION_RADIUS - 0.26) - tangent * chord / 2, tangent, outward, UP, (chord, BENCH_OUTER - CUSHION_RADIUS + 0.26, BENCH_HEIGHT))
        fixtures.solid(outward * (BACK_RADIUS - 0.08) - tangent * chord / 2 + UP * BENCH_HEIGHT, tangent, outward, UP, (chord, 0.16, 0.62))
    count = int((end - start) * SITTING_RADIUS / SEAT_PITCH)
    for index in range(count):
        angle = start + (end - start) * (index + 0.5) / count
        fixtures.seat(f"{name} {index + 1}", radial(angle) * SITTING_RADIUS + UP * BENCH_HEIGHT, -radial(angle), floor_z)


# The screen ring over the mess table, hung on four rods from the ceiling so it clears the light panels either side.
def mess_screen_unit(mesh, fixtures, ceiling):
    screen_ring(mesh, MESS_SCREENS)
    for k in range(4):
        foot = radial(math.pi / 4 + k * math.pi / 2) * HANGER_RADIUS
        mesh.cylinder(foot + UP * (POD_RING_TOP - 0.01), foot + UP * (ceiling + 0.01), 0.018, "steel", sides=8)
        mesh.cylinder(foot + UP * (ceiling - 0.03), foot + UP * (ceiling + 0.02), 0.06, "panel_trim", sides=12)
    pod_downlight(mesh)


# Dark rings painted on the floor around the table.
def floor_rings(mesh, fixtures):
    sides = 72
    for radius, width in FLOOR_RINGS:
        inner = [radial(2 * math.pi * k / sides) * (radius - width / 2) + UP * FLOOR_PAINT_LIFT for k in range(sides)]
        outer = [radial(2 * math.pi * k / sides) * (radius + width / 2) + UP * FLOOR_PAINT_LIFT for k in range(sides)]
        for k in range(sides):
            following = (k + 1) % sides
            mesh.add([inner[k], outer[k], outer[following], inner[following]], [(0, 1, 2, 3)], "wall_dark")


# A galley run in the mess: white cabinets under a cream worktop, its front edge a tan padded bumper.
def galley_counter(mesh, fixtures, length):
    mesh.obox(LOCAL_ALONG * 0.01 + LOCAL_FORWARD * 0.05, LOCAL_ALONG, LOCAL_FORWARD, UP, (length - 0.02, 0.5, 0.1), "wall_dark")
    mesh.obox(UP * 0.1, LOCAL_ALONG, LOCAL_FORWARD, UP, (length, 0.6, 0.72), "pod")
    mesh.obox(UP * 0.82, LOCAL_ALONG, LOCAL_FORWARD, UP, (length, 0.66, 0.1), "tabletop")
    rounded_bar(mesh, LOCAL_FORWARD * 0.63 + UP * 0.83 - LOCAL_ALONG * 0.01, LOCAL_ALONG, length + 0.02, LOCAL_FORWARD, UP, 0.1, 0.105, "pad_tan",
                radius=0.035)
    door_seams(mesh, ORIGIN, LOCAL_ALONG, LOCAL_FORWARD, length, 0.14, 0.78, 0.6)
    fixtures.solid(ORIGIN, LOCAL_ALONG, LOCAL_FORWARD, UP, (length, 0.68, 0.935))


# Two wall shelves of mismatched mugs above a galley run, on steel brackets.
def mug_shelf(mesh, fixtures, length, seed):
    rng = random.Random(seed)
    for height in (1.42, 1.76):
        mesh.obox(UP * height, LOCAL_ALONG, LOCAL_FORWARD, UP, (length, 0.2, 0.025), "pod")
        bracket_count = max(2, round(length / 1.2) + 1)
        for index in range(bracket_count):
            along = 0.05 + (length - 0.1) * index / (bracket_count - 1)
            mesh.obox(LOCAL_ALONG * (along - 0.01) + UP * (height - 0.12), LOCAL_ALONG, LOCAL_FORWARD, UP, (0.02, 0.17, 0.12), "steel")
        top = height + 0.025 + 0.002
        along = 0.08
        while along < length - 0.08:
            if rng.random() > 0.2:
                center = LOCAL_ALONG * along + LOCAL_FORWARD * 0.1
                mug_height = rng.choice((0.09, 0.1, 0.11))
                key = rng.choice(MUG_KEYS)
                mesh.cylinder(center + UP * top, center + UP * (top + mug_height), 0.04, key, sides=10)
                handle = center + LOCAL_ALONG * 0.038 + UP * (top + mug_height * 0.3)
                mesh.obox(handle - LOCAL_FORWARD * 0.007, LOCAL_ALONG, LOCAL_FORWARD, UP, (0.025, 0.014, mug_height * 0.45), key)
            along += 0.12
