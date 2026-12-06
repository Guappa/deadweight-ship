import json

from mathutils import Vector

# Bakery bakes with physical falloff, which fades much faster than the URP preview lights these were first tuned on
LIGHT_STYLES = {"light": ("ffd2a0", 1.5), "mess_light": ("ffc48a", 2.0), "lab_light": ("cff5ea", 1.3), "sodium_light": ("ffad5c", 1.6),
                "cold_light": ("bcdcff", 1.3)}
# the hold stays near-dark so its drop reads as deep; the dock, lit through its windows, is deck B's brightest place
# the plant floor stays dim, so the brood comes out of shadow
# the reactor is lit mostly by its core, its forward corridor only near the reactor
ROOM_OVERRIDES = {"Airlock": ("ff6a50", 1.6), "Bridge": ("9cc4ff", 1.3), "CargoAirlock": ("ff6a50", 1.8), "Hold": ("ffcf90", 1.3),
                  "ShuttleDock": ("eef3ff", 1.9), "PlantFloor": ("ffad5c", 1.6), "Reactor": ("9cc8ff", 1.0), "BowCorridor": ("ffd2a0", 1.2)}
EMERGENCY = ("ff5a40", 0.9)
WALL_LAMP = ("9cc4ff", 2.2, 4.5)
POD_LIGHT = ("dfe8ff", 1.8, 4.5)
SURGICAL_LIGHT = ("fff4e6", 2.0, 3.5)
TUBE_LIGHT = ("7ff0c0", 0.9, 3.0)
WORK_LAMP = ("ffb860", 2.2, 5.5)
GROW_LIGHT = ("ff7ad8", 0.9, 3.0)
ALGAE_LIGHT = ("8fe070", 0.6, 2.2)
CORE_LIGHT = ("7fd8ff", 1.6, 7.0)
PIT_LIGHT = ("7fd8ff", 1.2, 4.0)
ROOM_LIGHT_COUNTS = {"Bridge": 3, "MessHall": 3, "Lounge": 3, "PlantFloor": 5, "WaterReclaim": 3, "CargoStores": 3, "Hold": 4,
                     "ShuttleDock": 2, "ColdLine": 2, "Garden": 4, "Reactor": 2, "BowCorridor": 1}
# below deck A the rooms are wide and full of tall plant, which leaves their light thinner than deck A's small rooms
LOWER_DECK_BOOST = 1.35
CORRIDOR_SPACING, CORRIDOR_REACH, CORRIDOR_SNAP = 12.0, 7.0, 3.0
LARGE_ROOM_AREA = 60.0


def nearest(anchors, target, axis, taken=()):
    return min((anchor for anchor in anchors if tuple(anchor) not in taken), key=lambda anchor: abs(anchor[axis] - target), default=None)


# Lights spread along the direction the room's working fixtures run, which is not always the room's longer side.
def spread_axis(room):
    anchors = room.light_anchors
    if len(anchors) < 2:
        x0, y0, x1, y1 = room.rect
        return 0 if (x1 - x0) >= (y1 - y0) else 1
    spans = [max(anchor[axis] for anchor in anchors) - min(anchor[axis] for anchor in anchors) for axis in (0, 1)]
    return 0 if spans[0] >= spans[1] else 1


def chosen_anchors(room):
    x0, y0, x1, y1 = room.rect
    axis = spread_axis(room)
    start, end = (x0, x1) if axis == 0 else (y0, y1)
    anchors = room.light_anchors
    if room.name == "Corridor":
        targets = [start + 3.0 + CORRIDOR_SPACING * k for k in range(int((end - start) // CORRIDOR_SPACING) + 1)]
        picks = [nearest(anchors, target, axis) for target in targets]
        return [pick for pick, target in zip(picks, targets) if pick is not None and abs(pick[axis] - target) <= CORRIDOR_SNAP]
    count = ROOM_LIGHT_COUNTS.get(room.name, 2 if (x1 - x0) * (y1 - y0) >= LARGE_ROOM_AREA else 1)
    taken = []
    for target in (start + (end - start) * (k + 0.5) / count for k in range(count)):
        pick = nearest(anchors, target, axis, {tuple(anchor) for anchor in taken})
        if pick is not None:
            taken.append(pick)
    return taken


def room_lights(room):
    x0, y0, x1, y1 = room.rect
    reach = CORRIDOR_REACH if room.name == "Corridor" else min(8.0, max(x1 - x0, y1 - y0) * 0.65)
    color, intensity = ROOM_OVERRIDES.get(room.name, LIGHT_STYLES.get(room.theme["light"], LIGHT_STYLES["light"]))
    if room.floor_z < 0.0:
        intensity *= LOWER_DECK_BOOST
    picks = chosen_anchors(room)
    lights = [(anchor, color, intensity, reach) for anchor in picks]
    if not lights:
        center = Vector(((x0 + x1) / 2, (y0 + y1) / 2, room.floor_z + room.height - 0.5))
        lights.append((center, EMERGENCY[0], EMERGENCY[1], reach))
    return lights + list(room.extra_lights)


def write_lights(rooms, path):
    entries = []
    for room in rooms:
        lights = room_lights(room)
        flickering = [position for position, *_ in lights if room.flicker_at is not None and abs(position.x - room.flicker_at) < 0.01]
        if room.flicker_at is not None and not flickering:
            raise ValueError(f"{room.name}: no lit ceiling light at x {room.flicker_at} to flicker; pick one of "
                             + ", ".join(f"{position.x:.1f}" for position, *_ in lights))
        for position, color, intensity, reach in lights:
            entries.append({"room": room.name, "position": [10 - position.y, position.z, position.x],
                            "color": color, "intensity": intensity, "range": reach, "flicker": position in flickering})
    with open(path, "w", encoding="utf-8") as handle:
        json.dump({"lights": entries}, handle, indent=1)
    return len(entries)
