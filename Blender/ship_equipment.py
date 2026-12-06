import math

from mathutils import Vector

from ship_cockpit import PRINT_LIFT, lamp_panel
from ship_furniture import Frame
from ship_props import LOCAL_FORWARD, ORIGIN
from ship_soft import UP, cap, rounded_bar


def dial(mesh, center, right, normal, radius, needle_turn):
    mesh.cylinder(center, center + normal * 0.02, radius + 0.012, "panel_trim", sides=16)
    face = center + normal * (0.02 + PRINT_LIFT)
    cap(mesh, [face + (right * math.cos(2 * math.pi * k / 16) + UP * math.sin(2 * math.pi * k / 16)) * radius for k in range(16)], "legend", normal)
    pointer = right * math.sin(needle_turn) + UP * math.cos(needle_turn)
    tip = face + normal * PRINT_LIFT
    cap(mesh, [tip - pointer.cross(normal) * 0.003, tip + pointer.cross(normal) * 0.003,
               tip + pointer * radius * 0.85 + pointer.cross(normal) * 0.003, tip + pointer * radius * 0.85 - pointer.cross(normal) * 0.003],
        "key_red", normal)


# A transmitter cabinet: a lamp board up top, a row of analogue meters, tuning knobs and a vented lower door.
def radio_cabinet(mesh, fixtures, seed, width=1.0, depth=0.55, height=1.9):
    frame = Frame(ORIGIN, LOCAL_FORWARD)
    frame.box(mesh, (-width / 2, width / 2), (0.0, depth), (0.0, height), "console")
    face = depth
    lamp_panel(mesh, frame.at(-width / 2 + 0.05, face + 0.001, 1.3), frame.right, UP, frame.forward, width - 0.1, 0.5, seed)
    meters = 3
    for index in range(meters):
        across = -width / 2 + width * (index + 0.5) / meters
        dial(mesh, frame.at(across, face, 1.08), frame.right, frame.forward, 0.09, -0.6 + 0.5 * index)
    for index in range(4):
        knob = frame.at(-width / 2 + 0.15 + index * (width - 0.3) / 3, face, 0.84)
        mesh.cylinder(knob, knob + frame.forward * 0.03, 0.03, "knob", sides=10)
    for slot in range(8):
        z = 0.15 + slot * 0.06
        frame.quad(mesh, (-width / 2 + 0.12, width / 2 - 0.12), (face + PRINT_LIFT, face + PRINT_LIFT), (z, z + 0.025), "panel_face", frame.forward)
    frame.solid(fixtures, (-width / 2, width / 2), (0.0, depth), (0.0, height))


def cable_reel(mesh, fixtures):
    axis_start, axis_end = Vector((-0.22, 0, 0.42)), Vector((0.22, 0, 0.42))
    for end in (axis_start, axis_end):
        direction = (axis_end - axis_start).normalized() * (0.02 if end == axis_end else -0.02)
        mesh.cylinder(end, end + direction, 0.42, "crate", sides=18)
    mesh.cylinder(axis_start, axis_end, 0.3, "key_red", sides=16)
    mesh.cylinder(Vector((0.0, -0.3, 0.42)), Vector((0.05, -0.65, 0.02)), 0.018, "key_red", sides=6)
    mesh.cylinder(Vector((0.05, -0.65, 0.02)), Vector((0.4, -1.2, 0.02)), 0.018, "key_red", sides=6)
    fixtures.solid(Vector((-0.24, -0.42, 0)), (1, 0, 0), (0, 1, 0), UP, (0.48, 0.84, 0.84))


# Oxygen bottles strapped upright in a wall rack.
def tank_rack(mesh, fixtures, count=4, width=1.2):
    frame = Frame(ORIGIN, LOCAL_FORWARD)
    frame.box(mesh, (-width / 2, width / 2), (0.0, 0.32), (0.0, 0.05), "bracket")
    for z in (0.5, 1.15):
        frame.box(mesh, (-width / 2, width / 2), (0.0, 0.03), (z, z + 0.06), "bracket")
        rounded_bar(mesh, frame.at(-width / 2, 0.3, z), frame.right, width, frame.forward, UP, 0.03, 0.05, "hazard", radius=0.01)
    for index in range(count):
        across = -width / 2 + width * (index + 0.5) / count
        base = frame.at(across, 0.16, 0.05)
        mesh.cylinder(base, base + UP * 1.25, 0.11, "barrel", sides=14)
        mesh.cylinder(base + UP * 1.25, base + UP * 1.33, 0.06, "barrel", sides=12)
        mesh.cylinder(base + UP * 1.33, base + UP * 1.4, 0.03, "steel", sides=8)
        mesh.cylinder(base + UP * 1.37, base + UP * 1.37 + frame.right * 0.07, 0.012, "steel", sides=6)
    frame.solid(fixtures, (-width / 2, width / 2), (0.0, 0.32), (0.0, 1.4))
