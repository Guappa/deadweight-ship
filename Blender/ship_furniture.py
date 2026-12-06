import math
import random

from mathutils import Vector

from ship_fixtures import TABLE_SLAB
from ship_lighting import WALL_LAMP
from ship_props import LOCAL_ALONG, LOCAL_FORWARD, ORIGIN
from ship_soft import UP, arc_sweep, cap, loft, rounded_bar, shifted_profile
from ship_terminal import crt_monitor

SEAT_PITCH = 0.7
TABLE_HEIGHT = 0.74
BENCH_HEIGHT = 0.46
# a seated avatar's head reaches about 0.9 m above the lower mattress, so the top bunk starts above that
UPPER_BUNK = 1.6
LAMP_BAR_OFFSET = 0.045
# a booth's curved bench collides as this many straight blocks, none more than 6 cm off the curve
BOOTH_COLLIDER_SEGMENTS = 6


class Frame:
    def __init__(self, origin, forward):
        self.origin = Vector(origin)
        self.forward = Vector((forward[0], forward[1], 0)).normalized()
        self.right = self.forward.cross(UP).normalized()

    def at(self, across=0.0, ahead=0.0, up=0.0):
        return self.origin + self.right * across + self.forward * ahead + UP * up

    def box(self, mesh, across, ahead, up, key):
        mesh.obox(self.at(across[0], ahead[0], up[0]), self.right, self.forward, UP,
                  (across[1] - across[0], ahead[1] - ahead[0], up[1] - up[0]), key)

    def solid(self, fixtures, across, ahead, up):
        fixtures.solid(self.at(across[0], ahead[0], up[0]), self.right, self.forward, UP,
                       (across[1] - across[0], ahead[1] - ahead[0], up[1] - up[0]))

    def quad(self, mesh, across, ahead, up, key, facing):
        corners = [self.at(across[0], ahead[0], up[0]), self.at(across[1], ahead[0], up[0]),
                   self.at(across[1], ahead[1], up[1]), self.at(across[0], ahead[1], up[1])]
        cap(mesh, corners, key, facing)


def slab_top(mesh, frame, width, depth, height, key, ahead=0.0):
    rounded_bar(mesh, frame.at(-width / 2, ahead, height - 0.05), frame.right, width, frame.forward, UP, depth, 0.05, key, radius=0.02)


def bench(mesh, fixtures, name, frame, length, floor_z, seat_count, key="leather"):
    rounded_bar(mesh, frame.at(-length / 2, 0.0, BENCH_HEIGHT - 0.1), frame.right, length, frame.forward, UP, 0.42, 0.1, key, radius=0.04)
    frame.box(mesh, (-length / 2 + 0.15, length / 2 - 0.15), (-0.12, 0.12), (0.0, BENCH_HEIGHT - 0.1), "console")
    frame.solid(fixtures, (-length / 2, length / 2), (-0.21, 0.21), (0.0, BENCH_HEIGHT))
    for index in range(seat_count):
        across = -length / 2 + length * (index + 0.5) / seat_count
        fixtures.seat(f"{name} {index + 1}", frame.at(across, 0.02, BENCH_HEIGHT), frame.forward, floor_z)


def booth(mesh, fixtures, name, center, opening, floor_z):
    center = Vector(center)
    frame = Frame(center, opening)
    mesh.cylinder(center + UP * (TABLE_HEIGHT - 0.04), center + UP * TABLE_HEIGHT, 0.62, "tabletop", sides=20)
    mesh.cylinder(center, center + UP * (TABLE_HEIGHT - 0.04), 0.07, "console", sides=10)
    mesh.cylinder(center, center + UP * 0.03, 0.32, "console", sides=16)
    fixtures.solid_cylinder(center + UP * (TABLE_HEIGHT - TABLE_SLAB), 0.62, TABLE_SLAB)
    back = math.atan2(-frame.forward.y, -frame.forward.x)
    start, end = back - math.radians(100), back + math.radians(100)
    arc_sweep(mesh, center, start, end, 14, shifted_profile(0.4, BENCH_HEIGHT - 0.12, 0.02, 1.02, (BENCH_HEIGHT - 0.12) / 2), "console", smooth=False)
    arc_sweep(mesh, center, start, end, 14, shifted_profile(0.52, 0.12, 0.05, 1.04, BENCH_HEIGHT - 0.06), "pad_tan")
    arc_sweep(mesh, center, start, end, 14, shifted_profile(0.16, 0.62, 0.07, 1.37, BENCH_HEIGHT + 0.29), "pad_tan")
    for step in range(BOOTH_COLLIDER_SEGMENTS):
        a0, a1 = start + (end - start) * step / BOOTH_COLLIDER_SEGMENTS, start + (end - start) * (step + 1) / BOOTH_COLLIDER_SEGMENTS
        middle = (a0 + a1) / 2
        radial = Vector((math.cos(middle), math.sin(middle), 0))
        tangent = Vector((-math.sin(middle), math.cos(middle), 0))
        chord = 2 * 1.45 * math.sin((a1 - a0) / 2)
        fixtures.solid(center + radial * 0.78 - tangent * chord / 2, tangent, radial, UP, (chord, 0.67, BENCH_HEIGHT))
        fixtures.solid(center + radial * 1.29 - tangent * chord / 2 + UP * BENCH_HEIGHT, tangent, radial, UP, (chord, 0.16, 0.62))
    for index, offset in enumerate((-60, 0, 60)):
        angle = back + math.radians(offset)
        radial = Vector((math.cos(angle), math.sin(angle), 0))
        exit_point = frame.at(0.75 * (index - 1), 1.75)
        fixtures.seat(f"{name} {index + 1}", center + radial * 1.0 + UP * BENCH_HEIGHT, -radial, floor_z, exit_point)


def door_seams(mesh, start, along, toward_user, length, bottom, top, depth, pitch=0.6):
    count = max(1, round(length / pitch))
    for index in range(count + 1):
        position = start + along * (length * index / count) + toward_user * (depth + 0.002)
        half = along * 0.006
        cap(mesh, [position - half + UP * bottom, position + half + UP * bottom, position + half + UP * top, position - half + UP * top],
            "wall_dark", toward_user)
    for index in range(count):
        handle = start + along * (length * (index + 0.5) / count - 0.09) + toward_user * depth + UP * (top - 0.08)
        rounded_bar(mesh, handle, along, 0.18, UP, toward_user, 0.02, 0.025, "steel", radius=0.008)


def counter(mesh, fixtures, start, along, length, toward_user, sink_at=None, stove_at=None):
    start, along, toward_user = Vector(start), Vector(along).normalized(), Vector(toward_user).normalized()
    mesh.obox(start + along * 0.01 + toward_user * 0.05, along, toward_user, UP, (length - 0.02, 0.5, 0.1), "wall_dark")
    mesh.obox(start + UP * 0.1, along, toward_user, UP, (length, 0.6, 0.78), "cabinet")
    mesh.obox(start + UP * 0.88, along, toward_user, UP, (length, 0.66, 0.04), "steel")
    door_seams(mesh, start, along, toward_user, length, 0.14, 0.84, 0.6)
    fixtures.solid(start, along, toward_user, UP, (length, 0.66, 0.92))
    if sink_at is not None:
        basin = start + along * (sink_at - 0.3) + toward_user * 0.13 + UP * 0.924
        cap(mesh, [basin, basin + along * 0.6, basin + along * 0.6 + toward_user * 0.4, basin + toward_user * 0.4], "wall_dark", UP)
        tap = start + along * sink_at + toward_user * 0.07
        mesh.cylinder(tap + UP * 0.92, tap + UP * 1.2, 0.018, "steel", sides=8)
        mesh.cylinder(tap + UP * 1.19, tap + UP * 1.19 + toward_user * 0.2, 0.015, "steel", sides=8)
    if stove_at is not None:
        for du in (-0.18, 0.18):
            for dv in (0.2, 0.44):
                burner = start + along * (stove_at + du) + toward_user * dv + UP * 0.92
                mesh.cylinder(burner, burner + UP * 0.012, 0.09, "wall_dark", sides=12)
        for du in (-0.24, -0.08, 0.08, 0.24):
            knob = start + along * (stove_at + du) + toward_user * 0.6 + UP * 0.8
            mesh.cylinder(knob, knob + toward_user * 0.03, 0.02, "steel", sides=8)
        hood = start + along * (stove_at - 0.45) + UP * 1.75
        mesh.obox(hood, along, toward_user, UP, (0.9, 0.5, 0.35), "steel")


def coffee_machine(mesh):
    frame = Frame((0, 0, 0), (0, 1))
    frame.box(mesh, (-0.22, 0.22), (-0.2, 0.15), (0.92, 1.42), "steel")
    frame.box(mesh, (-0.2, 0.2), (0.15, 0.2), (1.2, 1.38), "wall_dark")
    for across in (-0.1, 0.1):
        pot = frame.at(across, 0.05, 0.94)
        mesh.cylinder(pot, pot + UP * 0.18, 0.06, "wall_dark", sides=10)


def tray_stack(mesh):
    Frame((0, 0, 0), (0, 1)).box(mesh, (-0.25, 0.25), (-0.18, 0.18), (0.92, 1.06), "tabletop")


def wall_cabinets(mesh, start, along, length, toward_user, bottom):
    start, along, toward_user = Vector(start), Vector(along).normalized(), Vector(toward_user).normalized()
    mesh.obox(start + UP * bottom, along, toward_user, UP, (length, 0.34, 0.62), "cabinet")
    door_seams(mesh, start, along, toward_user, length, bottom + 0.04, bottom + 0.58, 0.34, pitch=0.5)


def fridge(mesh, fixtures, wall_point, along, toward_user):
    wall_point, along, toward_user = Vector(wall_point), Vector(along).normalized(), Vector(toward_user).normalized()
    corner = wall_point - along * 0.4
    mesh.obox(corner, along, toward_user, UP, (0.8, 0.7, 1.95), "steel")
    face = corner + toward_user * 0.702
    cap(mesh, [face + UP * 1.28, face + UP * 1.28 + along * 0.8, face + UP * 1.3 + along * 0.8, face + UP * 1.3], "wall_dark", toward_user)
    for bottom, height in ((0.35, 0.7), (1.4, 0.4)):
        rounded_bar(mesh, face + along * 0.7 + UP * bottom - toward_user * 0.002, UP, height, along, toward_user, 0.03, 0.04, "console", radius=0.012)
    fixtures.solid(corner, along, toward_user, UP, (0.8, 0.7, 1.95))


def prep_table(mesh, fixtures, center, along, length, seed):
    frame = Frame(center, along)
    slab_top(mesh, frame, length, 0.8, 0.9, "steel")
    frame.box(mesh, (-length / 2 + 0.05, length / 2 - 0.05), (-0.36, 0.36), (0.28, 0.31), "steel")
    for across in (-length / 2 + 0.06, length / 2 - 0.06):
        for ahead in (-0.34, 0.34):
            mesh.cylinder(frame.at(across, ahead), frame.at(across, ahead, 0.85), 0.025, "steel", sides=8)
    rng = random.Random(seed)
    for index in range(3):
        pot = frame.at(-length / 2 + 0.35 + index * 0.55, rng.uniform(-0.2, 0.2), 0.9)
        radius, height = rng.uniform(0.1, 0.16), rng.uniform(0.1, 0.22)
        mesh.cylinder(pot, pot + UP * height, radius, "pot", sides=12)
    frame.solid(fixtures, (-length / 2, length / 2), (-0.4, 0.4), (0.9 - TABLE_SLAB, 0.9))


def sofa(mesh, fixtures, name, center, facing, seat_count, floor_z, key="leather"):
    frame = Frame(center, facing)
    length = seat_count * SEAT_PITCH
    frame.box(mesh, (-length / 2, length / 2), (-0.36, 0.42), (0.05, 0.26), "leather_dark")
    for index in range(seat_count):
        left = -length / 2 + index * SEAT_PITCH + 0.01
        rounded_bar(mesh, frame.at(left, 0.04, 0.26), frame.right, SEAT_PITCH - 0.02, frame.forward, UP, 0.7, 0.16, key, radius=0.07)
        rounded_bar(mesh, frame.at(left, -0.36, 0.64), frame.right, SEAT_PITCH - 0.02, UP, frame.forward, 0.42, 0.2, key, radius=0.08)
        across = left + SEAT_PITCH / 2
        fixtures.seat(f"{name} {index + 1}", frame.at(across, 0.08, 0.42), frame.forward, floor_z, frame.at(across, 0.85))
    frame.box(mesh, (-length / 2, length / 2), (-0.42, -0.36), (0.05, 0.88), "leather_dark")
    for side in (-1, 1):
        rounded_bar(mesh, frame.at(side * (length / 2 + 0.08), -0.42, 0.05), frame.forward, 0.84, frame.right, UP, 0.16, 0.56, key, radius=0.07)
    frame.solid(fixtures, (-length / 2 - 0.16, length / 2 + 0.16), (-0.42, 0.42), (0.0, 0.42))
    frame.solid(fixtures, (-length / 2 - 0.16, length / 2 + 0.16), (-0.42, -0.2), (0.42, 0.88))


def low_table(mesh, fixtures, center, facing, width, depth):
    frame = Frame(center, facing)
    slab_top(mesh, frame, width, depth, 0.42, "tabletop")
    frame.box(mesh, (-width / 2 + 0.12, width / 2 - 0.12), (-depth / 2 + 0.1, depth / 2 - 0.1), (0.0, 0.37), "console")
    for across in (-width / 4, width / 5):
        mug = frame.at(across, 0.05, 0.42)
        mesh.cylinder(mug, mug + UP * 0.09, 0.04, "pot", sides=10)
    frame.solid(fixtures, (-width / 2, width / 2), (-depth / 2, depth / 2), (0.42 - TABLE_SLAB, 0.42))


def shelf_unit(mesh, fixtures, wall_point, toward_user, width, height, seed):
    frame = Frame(wall_point, toward_user)
    rng = random.Random(seed)
    for side in (-1, 1):
        frame.box(mesh, (side * width / 2 - 0.03, side * width / 2 + 0.03), (0.0, 0.42), (0.0, height), "console")
    levels = [0.08 + (height - 0.15) * k / 4 for k in range(5)]
    for level in levels:
        frame.box(mesh, (-width / 2 + 0.03, width / 2 - 0.03), (0.0, 0.4), (level, level + 0.03), "console")
    for level in levels[:-1]:
        cursor = -width / 2 + 0.06
        while cursor < width / 2 - 0.2:
            item_width = rng.uniform(0.12, 0.32)
            item_height = rng.uniform(0.1, (height - 0.15) / 4 - 0.06)
            if rng.random() < 0.7:
                key = rng.choice(("crate", "cabinet", "locker", "steel", "barrel"))
                if rng.random() < 0.4:
                    can = frame.at(cursor + item_width / 2, 0.2, level + 0.03)
                    mesh.cylinder(can, can + UP * item_height, min(item_width, 0.24) / 2, key, sides=10)
                else:
                    frame.box(mesh, (cursor, cursor + item_width), (0.05, 0.36), (level + 0.03, level + 0.03 + item_height), key)
            cursor += item_width + rng.uniform(0.02, 0.1)
    frame.solid(fixtures, (-width / 2, width / 2), (0.0, 0.42), (0.0, height))


def chair(mesh, fixtures, name, position, facing, floor_z):
    frame = Frame(position, facing)
    base = frame.at()
    mesh.cylinder(base + UP * 0.05, base + UP * 0.37, 0.04, "console", sides=10)
    frame.box(mesh, (-0.03, 0.03), (-0.3, 0.3), (0.0, 0.05), "console")
    frame.box(mesh, (-0.3, 0.3), (-0.03, 0.03), (0.0, 0.05), "console")
    rounded_bar(mesh, frame.at(-0.24, 0.0, 0.37), frame.right, 0.48, frame.forward, UP, 0.48, 0.09, "seat", radius=0.04)
    rounded_bar(mesh, frame.at(-0.22, -0.26, 0.72), frame.right, 0.44, UP, frame.forward, 0.42, 0.08, "seat", radius=0.04)
    frame.box(mesh, (-0.03, 0.03), (-0.3, -0.24), (0.37, 0.55), "console")
    frame.solid(fixtures, (-0.25, 0.25), (-0.3, 0.25), (0.0, 0.46))
    fixtures.seat(name, frame.at(0.0, 0.03, 0.46), frame.forward, floor_z)


def desk_with_chair(mesh, fixtures, name, wall_point, toward_user, floor_z, screen, width=1.4):
    frame = Frame(wall_point, toward_user)
    slab_top(mesh, frame, width, 0.6, TABLE_HEIGHT, "tabletop", ahead=0.3)
    for side in (-1, 1):
        frame.box(mesh, (side * (width / 2 - 0.03) - 0.02, side * (width / 2 - 0.03) + 0.02), (0.02, 0.58), (0.0, TABLE_HEIGHT - 0.05), "cabinet")
    frame.box(mesh, (width / 2 - 0.47, width / 2 - 0.07), (0.05, 0.55), (0.1, TABLE_HEIGHT - 0.05), "cabinet")
    crt_monitor(mesh, frame.at(width / 2 - 0.35, 0.42, TABLE_HEIGHT + 0.2), frame.forward, screen, width=0.3, height=0.23, depth=0.3)
    lamp = frame.at(-width / 2 + 0.2, 0.15, TABLE_HEIGHT)
    mesh.cylinder(lamp, lamp + UP * 0.02, 0.07, "steel", sides=10)
    mesh.cylinder(lamp, lamp + UP * 0.38 + frame.forward * 0.12, 0.012, "steel", sides=6)
    mesh.cylinder(lamp + UP * 0.38 + frame.forward * 0.12, lamp + UP * 0.32 + frame.forward * 0.2, 0.06, "steel", sides=10)
    frame.solid(fixtures, (-width / 2, width / 2), (0.0, 0.6), (TABLE_HEIGHT - TABLE_SLAB, TABLE_HEIGHT))
    chair(mesh, fixtures, name, frame.at(0.0, 0.95), -frame.forward, floor_z)


def bunk(mesh, fixtures, name, wall_point, toward_room, floor_z, length=2.0, depth=0.92):
    frame = Frame(wall_point, toward_room)
    half = length / 2
    for across in (-half, half - 0.06):
        for ahead in (0.0, depth - 0.06):
            frame.box(mesh, (across, across + 0.06), (ahead, ahead + 0.06), (0.0, UPPER_BUNK + 0.65), "console")
    for z in (0.3, UPPER_BUNK):
        for ahead in (0.0, depth - 0.06):
            frame.box(mesh, (-half + 0.06, half - 0.06), (ahead, ahead + 0.06), (z, z + 0.06), "console")
        rounded_bar(mesh, frame.at(-half + 0.06, depth / 2, z + 0.06), frame.right, length - 0.12, frame.forward, UP, depth - 0.14, 0.16, "mattress", radius=0.06)
        rounded_bar(mesh, frame.at(-half + 0.08, depth / 2, z + 0.2), frame.right, length - 0.6, frame.forward, UP, depth - 0.1, 0.05, "blanket", radius=0.02)
        rounded_bar(mesh, frame.at(half - 0.45, depth / 2, z + 0.22), frame.right, 0.35, frame.forward, UP, 0.55, 0.09, "pillow", radius=0.04)
    ladder_end = -half + 0.6
    frame.box(mesh, (ladder_end, half - 0.06), (depth - 0.06, depth), (UPPER_BUNK + 0.35, UPPER_BUNK + 0.41), "console")
    frame.box(mesh, (ladder_end - 0.06, ladder_end), (depth - 0.06, depth), (UPPER_BUNK + 0.06, UPPER_BUNK + 0.41), "console")
    for across in (-half + 0.08, -half + 0.42):
        frame.box(mesh, (across, across + 0.03), (depth, depth + 0.04), (0.0, UPPER_BUNK + 0.37), "console")
    for z in (0.45, 0.85, 1.25, 1.65):
        mesh.cylinder(frame.at(-half + 0.095, depth + 0.02, z), frame.at(-half + 0.435, depth + 0.02, z), 0.014, "steel", sides=6)
    frame.solid(fixtures, (-half, half), (0.0, depth), (0.0, 0.52))
    frame.solid(fixtures, (-half, half), (0.0, depth), (UPPER_BUNK - 0.05, UPPER_BUNK + 0.27))
    fixtures.seat(name, frame.at(0.2, depth - 0.22, 0.52), frame.forward, floor_z, frame.at(0.2, depth + 0.65))


def locker_bank(mesh, fixtures, wall_start, along, count, toward_user):
    wall_start, along, toward_user = Vector(wall_start), Vector(along).normalized(), Vector(toward_user).normalized()
    length = count * 0.5
    mesh.obox(wall_start + toward_user * 0.03, along, toward_user, UP, (length, 0.44, 0.08), "wall_dark")
    mesh.obox(wall_start + UP * 0.08, along, toward_user, UP, (length, 0.5, 1.84), "locker")
    for index in range(count):
        face = wall_start + along * (index * 0.5) + toward_user * 0.502
        for slot in range(4):
            z = 1.6 + slot * 0.045
            cap(mesh, [face + along * 0.12 + UP * z, face + along * 0.38 + UP * z, face + along * 0.38 + UP * (z + 0.018), face + along * 0.12 + UP * (z + 0.018)],
                "wall_dark", toward_user)
        rounded_bar(mesh, face + along * 0.4 + UP * 0.9 - toward_user * 0.002, UP, 0.16, along, toward_user, 0.025, 0.03, "steel", radius=0.01)
        cap(mesh, [face + along * 0.15 + UP * 1.4, face + along * 0.35 + UP * 1.4, face + along * 0.35 + UP * 1.46, face + along * 0.15 + UP * 1.46],
            "tabletop", toward_user)
    door_seams(mesh, wall_start, along, toward_user, length, 0.1, 1.9, 0.5, pitch=0.5)
    fixtures.solid(wall_start, along, toward_user, UP, (length, 0.5, 1.92))


# a crate's corner posts and bands start just above its base, so their undersides never share its bottom's plane
CRATE_TRIM_LIFT = 0.003


def crate(mesh, fixtures, base, size, facing, stripe=True):
    frame = Frame(base, facing)
    width, depth, height = size
    frame.box(mesh, (-width / 2, width / 2), (-depth / 2, depth / 2), (0.0, height), "crate")
    for across in (-width / 2 - 0.01, width / 2 - 0.05):
        for ahead in (-depth / 2 - 0.01, depth / 2 - 0.05):
            frame.box(mesh, (across, across + 0.06), (ahead, ahead + 0.06), (CRATE_TRIM_LIFT, height + 0.01), "crate_dark")
    for z in (CRATE_TRIM_LIFT, height - 0.06):
        frame.box(mesh, (-width / 2 + 0.05, width / 2 - 0.05), (-depth / 2 - 0.01, -depth / 2 + 0.05), (z, z + 0.07), "crate_dark")
        frame.box(mesh, (-width / 2 + 0.05, width / 2 - 0.05), (depth / 2 - 0.05, depth / 2 + 0.01), (z, z + 0.07), "crate_dark")
    if stripe:
        band = height * 0.55
        frame.quad(mesh, (-width / 2 + 0.06, width / 2 - 0.06), (-depth / 2 - 0.003, -depth / 2 - 0.003), (band, band + 0.08), "hazard", -frame.forward)
        frame.quad(mesh, (-width / 2 + 0.06, width / 2 - 0.06), (depth / 2 + 0.003, depth / 2 + 0.003), (band, band + 0.08), "hazard", frame.forward)
    frame.solid(fixtures, (-width / 2, width / 2), (-depth / 2, depth / 2), (0.0, height))


def barrel(mesh, fixtures, base, radius=0.3, height=0.9):
    base = Vector(base)
    mesh.cylinder(base, base + UP * height, radius, "barrel", sides=14)
    for z in (0.08, height / 2, height - 0.1):
        mesh.cylinder(base + UP * z, base + UP * (z + 0.03), radius + 0.012, "crate_dark", sides=14)
    mesh.cylinder(base + UP * height, base + UP * (height + 0.01), radius * 0.85, "crate_dark", sides=14)
    fixtures.solid_cylinder(base, radius, height)


# An oval bulkhead lamp: a rim on the wall, a domed lens and two cage bars across it. Its light sits half a metre out,
# clear of the fixture, so the bake sees the light leave the lens rather than start inside it.
def wall_lamp(mesh, fixtures, light=WALL_LAMP, sides=28):
    across, inward = LOCAL_ALONG, LOCAL_FORWARD
    def ring(depth, half_width, half_height):
        return [ORIGIN + inward * depth + across * half_width * math.cos(angle) + UP * half_height * math.sin(angle)
                for angle in (2 * math.pi * k / sides for k in range(sides))]
    outward = lambda point: point - inward * point.dot(inward)
    rim = [ring(0.0, 0.17, 0.075), ring(0.022, 0.17, 0.075), ring(0.035, 0.155, 0.068)]
    loft(mesh, rim, "housing", outward)
    cap(mesh, rim[-1], "housing", inward)
    lens_rings = ((0.035, 0.13, 0.058), (0.055, 0.124, 0.054), (0.068, 0.104, 0.043))
    lens = [ring(*profile) for profile in lens_rings]
    loft(mesh, lens, "ind_white", outward)
    cap(mesh, lens[-1], "ind_white", inward)
    for offset in (-LAMP_BAR_OFFSET, LAMP_BAR_OFFSET):
        heights = [half_height * math.sqrt(1 - (offset / half_width) ** 2) for _, half_width, half_height in lens_rings]
        path = [(0.03, -heights[0] - 0.004), (0.058, -heights[1] - 0.004), (0.075, -heights[2] * 0.55),
                (0.075, heights[2] * 0.55), (0.058, heights[1] + 0.004), (0.03, heights[0] + 0.004)]
        points = [ORIGIN + across * offset + inward * depth + UP * height for depth, height in path]
        for start_point, end_point in zip(points, points[1:]):
            direction = (end_point - start_point).normalized()
            mesh.cylinder(start_point - direction * 0.003, end_point + direction * 0.003, 0.005, "panel_trim", sides=6)
    mesh.lights.append((ORIGIN + inward * 0.5, *light))
