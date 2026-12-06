import math

from mathutils import Vector

from ship_cockpit import PRINT_LIFT
from ship_furniture import Frame
from ship_props import LOCAL_FORWARD, ORIGIN
from ship_soft import UP, cap, rounded_bar

STALL_WIDTH, STALL_DEPTH, STALL_HEIGHT = 1.1, 1.2, 1.95
BASIN_PITCH = 0.8


# A row of shower stalls along a wall: partitions, a shower head and valve on the wall in each, a drain in the floor,
# and a curtain rod across the front.
def shower_stalls(mesh, fixtures, count):
    frame = Frame(ORIGIN, LOCAL_FORWARD)
    length = count * STALL_WIDTH
    for index in range(count + 1):
        across = -length / 2 + index * STALL_WIDTH
        frame.box(mesh, (across - 0.025, across + 0.025), (0.0, STALL_DEPTH), (0.15, STALL_HEIGHT), "cabinet")
        frame.box(mesh, (across - 0.03, across + 0.03), (STALL_DEPTH - 0.06, STALL_DEPTH), (0.0, 0.15), "steel")
        frame.solid(fixtures, (across - 0.03, across + 0.03), (0.0, STALL_DEPTH), (0.0, STALL_HEIGHT))
    mesh.cylinder(frame.at(-length / 2, STALL_DEPTH, 2.05), frame.at(length / 2, STALL_DEPTH, 2.05), 0.014, "steel", sides=8)
    for index in range(count):
        middle = -length / 2 + (index + 0.5) * STALL_WIDTH
        mesh.cylinder(frame.at(middle, 0.0, 2.05), frame.at(middle, 0.28, 2.05), 0.016, "steel", sides=8)
        mesh.cylinder(frame.at(middle, 0.28, 2.06), frame.at(middle, 0.3, 1.98), 0.07, "steel", sides=12)
        mesh.cylinder(frame.at(middle, 0.0, 1.2), frame.at(middle, 0.06, 1.2), 0.05, "steel", sides=10)
        mesh.cylinder(frame.at(middle, 0.06, 1.2), frame.at(middle, 0.08, 1.2), 0.012, "steel", sides=6)
        drain = frame.at(middle, STALL_DEPTH * 0.55, 0.003)
        cap(mesh, [drain + Vector((math.cos(2 * math.pi * k / 12), math.sin(2 * math.pi * k / 12), 0)) * 0.07 for k in range(12)], "wall_dark", UP)


# Wall-hung wash basins, each with a tap and a steel mirror above it.
def wash_basins(mesh, fixtures, count):
    frame = Frame(ORIGIN, LOCAL_FORWARD)
    length = count * BASIN_PITCH
    for index in range(count):
        middle = -length / 2 + (index + 0.5) * BASIN_PITCH
        frame.box(mesh, (middle - 0.26, middle + 0.26), (0.0, 0.42), (0.68, 0.8), "steel")
        frame.box(mesh, (middle - 0.21, middle + 0.21), (0.08, 0.36), (0.8, 0.8 + PRINT_LIFT), "wall_dark")
        mesh.cylinder(frame.at(middle, 0.02, 0.8), frame.at(middle, 0.02, 1.0), 0.015, "steel", sides=8)
        mesh.cylinder(frame.at(middle, 0.02, 0.99), frame.at(middle, 0.16, 0.99), 0.012, "steel", sides=8)
        frame.box(mesh, (middle - 0.24, middle + 0.24), (0.0, 0.015), (1.15, 1.8), "steel")
        frame.box(mesh, (middle - 0.27, middle + 0.27), (0.0, 0.01), (1.12, 1.83), "bracket")
        frame.solid(fixtures, (middle - 0.26, middle + 0.26), (0.0, 0.42), (0.6, 0.8))


def towel_rail(mesh, fixtures, length=1.6):
    frame = Frame(ORIGIN, LOCAL_FORWARD)
    for side in (-1, 1):
        mesh.cylinder(frame.at(side * length / 2, 0.0, 1.4), frame.at(side * length / 2, 0.1, 1.4), 0.015, "steel", sides=6)
    mesh.cylinder(frame.at(-length / 2, 0.1, 1.4), frame.at(length / 2, 0.1, 1.4), 0.014, "steel", sides=8)
    for across, drop in ((-0.45, 0.55), (0.1, 0.42), (0.5, 0.6)):
        frame.box(mesh, (across - 0.18, across + 0.18), (0.085, 0.115), (1.4 - drop, 1.415), "blanket")
