import json
import math

from mathutils import Vector

from ship_soft import UP

# The corridor's overhead duct runs tight along its south wall under the ceiling, clear of the ceiling light frames, and
# is what creatures use to move between rooms unseen.
# its bottom clears the hanging signs' tops (2.63 m)
DUCT_Y, DUCT_Z = (8.6, 8.92), (2.66, 2.92)
DUCT_FLANGE_PITCH, DUCT_HANGER_PITCH = 1.2, 2.4
# it stops short of the end doors' bezels, which reach up to its height in the corners
DUCT_ENDS = (4.6, 75.4)
# Near the bridge end, under the corridor light at x 68.8: a walkway grate panel kicked loose over the service trench and,
# just past it, a panel torn out of the duct's underside against the south wall.
CRAWLER_BREAK = (69.6, 70.2)
# wide enough for the crawler as it climbs in: about 0.75 m across at its scale in the event, its tail curled to one side
CRAWLER_VENT = (69.9, 70.75)
SOUTH_WALL_Y = 8.6
TRENCH_FLOOR = -0.28
# a room's grille on the wall the duct runs behind, kept clear of doors, ribs and the room's corners
ROOM_GRILLE = (0.5, 0.3)

# The crawler's run, in seconds and deck plan coordinates: along the trench under the walkway, up through the broken
# grate, across the floor to the south wall, up the wall and in through the duct's open underside. Each key gives the normal of the
# surface it clings to, which is its up, so it turns onto the wall.
CRAWLER_ROUTE = (
    (0.0, (63.0, 9.62, TRENCH_FLOOR), UP),
    (2.0, (69.6, 9.62, TRENCH_FLOOR), UP),
    (2.35, (69.95, 9.45, -0.04), UP),
    (2.5, (70.08, 9.2, 0.0), UP),
    (2.8, (70.3, 8.74, 0.0), UP),
    (2.95, (70.25, SOUTH_WALL_Y + 0.03, 0.25), Vector((0, 1, 0))),
    (3.75, (70.25, SOUTH_WALL_Y + 0.03, DUCT_Z[0] - 0.1), Vector((0, 1, 0))),
    (4.1, (70.25, SOUTH_WALL_Y + 0.03, 3.3), Vector((0, 1, 0))),
)
CRAWLER_TRIGGER = ((61.5, 8.6, 0.0), (62.5, 10.9, 2.4))
CRAWLER_SURGE_LIGHT = (69.6, 9.4, 2.7)
# the lit ceiling light just aft of the vent flickers all the time, so that stretch feels wrong before anything happens
FLICKER_LAMP, FLICKER_LAMP_X = "FlickerLamp", 68.8
CRAWLER_SECONDS = 4.6


def gaps_over(start, end, gaps):
    spans, cursor = [], start
    for gap_start, gap_end in sorted(gaps):
        if gap_start > cursor:
            spans.append((cursor, gap_start))
        cursor = max(cursor, gap_end)
    if end > cursor:
        spans.append((cursor, end))
    return spans


def corridor_duct(mesh, x_start, x_end):
    y0, y1 = DUCT_Y
    z0, z1 = DUCT_Z
    mesh.box(x_start, y0, z0, x_end, y1, z1, "frame")
    x = x_start + DUCT_FLANGE_PITCH / 2
    while x < x_end:
        if CRAWLER_VENT[0] - 0.05 < x < CRAWLER_VENT[1] + 0.05:
            x += DUCT_FLANGE_PITCH
            continue
        mesh.box(x - 0.03, y0 - 0.015, z0 - 0.015, x + 0.03, y1 + 0.015, z1 - 0.005, "bracket")
        x += DUCT_FLANGE_PITCH
    x = x_start + DUCT_HANGER_PITCH / 2
    while x < x_end:
        for y in (y0 + 0.04, y1 - 0.04):
            mesh.box(x - 0.012, y - 0.012, z1, x + 0.012, y + 0.012, 3.0, "rail")
        x += DUCT_HANGER_PITCH


# A panel missing from the duct's underside against the wall: a dark opening with a lip round it, its grille hanging from
# two hinges along the front edge.
def broken_vent(mesh):
    x0, x1 = CRAWLER_VENT
    y0, y1 = DUCT_Y
    z0 = DUCT_Z[0]
    mesh.box(x0 + 0.02, y0, z0 - 0.004, x1 - 0.02, y1 - 0.03, z0 - 0.002, "knob")
    for xa, xb, ya, yb in ((x0, x1, y1 - 0.03, y1), (x0, x0 + 0.02, y0, y1 - 0.03), (x1 - 0.02, x1, y0, y1 - 0.03)):
        mesh.box(xa, ya, z0 - 0.012, xb, yb, z0, "bracket")
    hinge = Vector((x0 + 0.05, y1 - 0.015, z0 - 0.024))
    for x in (x0 + 0.09, x1 - 0.09):
        mesh.cylinder(Vector((x - 0.03, hinge.y, hinge.z)), Vector((x + 0.03, hinge.y, hinge.z)), 0.012, "rail", sides=8)
    hang = Vector((0, 0.35, -1)).normalized()
    across = Vector((1, 0, 0))
    face = hang.cross(across).normalized()
    plate = hinge + hang * 0.018
    mesh.obox(plate, across, face, hang, (x1 - x0 - 0.1, 0.012, y1 - y0 - 0.04), "panel_trim")
    for k in range(5):
        slat = plate + hang * (0.04 + k * 0.05) + face * 0.012
        mesh.obox(slat + across * 0.03, across, face, hang, (x1 - x0 - 0.16, 0.004, 0.012), "knob")


def broken_grate(corridor, strip):
    x0, x1 = CRAWLER_BREAK
    _, y0, _, y1 = strip
    panel = Vector((x1 + 0.08, y0 + 0.05, 0.003))
    along = Vector((math.cos(math.radians(14)), math.sin(math.radians(14)), 0))
    corridor.detail.obox(panel, along, UP.cross(along), UP, (x1 - x0, y1 - y0 - 0.12, 0.02), "grate")
    # the gap still walks flat; only the eye sees the hole
    corridor.collision.box(x0, y0, -0.02, x1, y1, 0.0, "collider")


def room_grilles(rooms, south_wall_y, avoid):
    for room in rooms:
        x0, _, x1, _ = room.rect
        doors = [(center, width) for side, center, width, _ in room.doors if side == "N"]
        ribs = [x0 + 1.2 + 2.4 * k for k in range(int((x1 - x0) / 2.4) + 1)]
        middle = (x0 + x1) / 2
        for offset in [0.0] + [sign * step * 0.4 for step in range(1, 12) for sign in (1, -1)]:
            x = middle + offset
            half = ROOM_GRILLE[0] / 2
            if x - half < x0 + 0.5 or x + half > x1 - 0.5:
                continue
            if any(abs(x - center) < width / 2 + 0.6 + half for center, width in doors):
                continue
            if any(abs(x - rib) < 0.3 + half for rib in ribs) or any(start - half < x < end + half for start, end in avoid):
                continue
            grille(room.detail, x, south_wall_y - 0.1)
            break


def grille(mesh, x, wall_y):
    width, height = ROOM_GRILLE
    z0 = DUCT_Z[0]
    mesh.box(x - width / 2, wall_y - 0.025, z0, x + width / 2, wall_y, z0 + height, "frame")
    mesh.box(x - width / 2 + 0.03, wall_y - 0.027, z0 + 0.03, x + width / 2 - 0.03, wall_y - 0.025, z0 + height - 0.03, "knob")
    for k in range(5):
        z = z0 + 0.05 + k * 0.045
        mesh.box(x - width / 2 + 0.04, wall_y - 0.04, z, x + width / 2 - 0.04, wall_y - 0.027, z + 0.015, "frame")


def to_unity(point):
    return [10 - point[1], point[2], point[0]]


def direction_to_unity(direction):
    return [-direction[1], direction[2], direction[0]]


def write_crawler(path):
    keys = []
    for index, (time, position, surface) in enumerate(CRAWLER_ROUTE):
        ahead = CRAWLER_ROUTE[min(index + 1, len(CRAWLER_ROUTE) - 1)][1]
        behind = CRAWLER_ROUTE[max(index - 1, 0)][1]
        heading = Vector(ahead) - Vector(behind)
        keys.append({"time": time, "position": to_unity(position), "heading": direction_to_unity(heading),
                     "up": direction_to_unity(surface)})
    low, high = CRAWLER_TRIGGER
    trigger_min, trigger_max = to_unity(low), to_unity(high)
    box_min = [min(a, b) for a, b in zip(trigger_min, trigger_max)]
    box_max = [max(a, b) for a, b in zip(trigger_min, trigger_max)]
    with open(path, "w", encoding="utf-8") as handle:
        json.dump({"route": keys, "seconds": CRAWLER_SECONDS, "triggerMin": box_min, "triggerMax": box_max,
                   "surgeLight": to_unity(CRAWLER_SURGE_LIGHT)}, handle, indent=1)
