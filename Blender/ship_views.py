import json

# the hull's roof plate is outside every room, the flickering lamp's glow belongs to its own light object, and the lift
# car and gates move between decks
ALWAYS_DRAWN = {"HullRoof", "FlickerLamp", "LiftPlatform", "LiftGateA", "LiftGateB1", "LiftGateB2", "LiftGateC1", "LiftGateC2"}
PART_SUFFIXES = ("Structure", "Detail", "Glass", "Rust")
# the zone stops short of the ceiling so a player in a room isn't counted in the one above
ZONE_CEILING_GAP = 0.05
# a point this far past an archway, at chest height, lands in the zone of the room it opens into
ARCHWAY_REACH, ARCHWAY_PROBE_HEIGHT = 0.6, 1.2


def to_unity(x, y, z):
    return [10 - y, z, x]


def beyond_archway(room, archway):
    side, center, _, _, sill = archway
    x0, y0, x1, y1 = room.rect
    x, y = {"N": (center, y1 + ARCHWAY_REACH), "S": (center, y0 - ARCHWAY_REACH),
            "E": (x1 + ARCHWAY_REACH, center), "W": (x0 - ARCHWAY_REACH, center)}[side]
    return to_unity(x, y, room.floor_z + sill + ARCHWAY_PROBE_HEIGHT)


# Every walkable space with the deck parts that draw it and the box its zone trigger fills (in Unity coordinates), and the
# hubs (each deck's corridor), seen from their rooms through the doors' portholes and so drawn from anywhere on their deck.
# A space reaching below its floor (the hold down to deck C, the reactor's pit) has a second zone down there, so standing
# on the hold's floor counts as deck C and what rises out of the pit belongs to the reactor; a space with an opening in
# its floor looks down into the deck below. Which spaces each zone sees is measured in Unity,
# from where the player stands, never assumed.
def write_spaces(rooms, hubs, skin, path):
    spaces = []
    for room in rooms:
        x0, y0, x1, y1 = room.rect
        parts = [f"{room.name}_{suffix}" for suffix in PART_SUFFIXES if getattr(room, suffix.lower()).faces]
        parts += [name for name, mesh in room.extra.items() if mesh.faces and name not in ALWAYS_DRAWN]
        low = to_unity(x0 + skin, y1 - skin, room.floor_z)
        high = to_unity(x1 - skin, y0 + skin, room.floor_z + room.height - ZONE_CEILING_GAP)
        space = {"name": room.name, "parts": parts,
                 "zoneMin": [min(a, b) for a, b in zip(low, high)], "zoneMax": [max(a, b) for a, b in zip(low, high)],
                 "archways": [{"beyond": beyond_archway(room, archway)} for archway in room.archways],
                 "opensBelow": bool(room.floor_holes)}
        lower = getattr(room, "lower_zone", None)
        if lower is not None:
            (lx0, ly0, lx1, ly1), bottom, top = lower
            lower_low = to_unity(lx0 + skin, ly1 - skin, bottom)
            lower_high = to_unity(lx1 - skin, ly0 + skin, top)
            space["lowerMin"] = [min(a, b) for a, b in zip(lower_low, lower_high)]
            space["lowerMax"] = [max(a, b) for a, b in zip(lower_low, lower_high)]
        spaces.append(space)
    with open(path, "w", encoding="utf-8") as handle:
        json.dump({"spaces": spaces, "hubs": list(hubs)}, handle, indent=1)
    return len(spaces)
