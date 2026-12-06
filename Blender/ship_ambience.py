import json

from mathutils import Vector

from ship_events import DUCT_Y, DUCT_Z
from ship_lift import DECK_FLOORS
from ship_props import plan_to_unity

# just under deck B's ceiling, where ducts and frames run
DECK_B_OVERHEAD = DECK_FLOORS[1] + 2.7
DUCT_MIDDLE = ((DUCT_Y[0] + DUCT_Y[1]) / 2, (DUCT_Z[0] + DUCT_Z[1]) / 2)

# Sounds the page plays now and then from one of their spots, chosen at random for each player. The hull's creak is the
# frame settling, so it carries through the decks and mostly ignores direction; the skitter is something small moving
# through the ducts, heard only by whoever happens to be under it.
AMBIENT_SOUNDS = (
    {"kind": "HullCreak", "clip": "HullCreak.ogg", "volume": 0.45, "range": 30.0, "spatial": 0.6, "gap": (50, 120),
     "spots": ((10, 9.75, 2.6), (40, 9.75, 2.6), (70, 9.75, 2.6), (3, 10, DECK_B_OVERHEAD), (44, 14, DECK_B_OVERHEAD),
               (66, 10, DECK_B_OVERHEAD), (81, 10, DECK_B_OVERHEAD))},
    {"kind": "DuctSkitter", "clip": "DuctSkitter.ogg", "volume": 1.0, "range": 12.0, "spatial": 1.0, "gap": (35, 90),
     "spots": ((22, DUCT_MIDDLE[0], DUCT_MIDDLE[1]), (47, DUCT_MIDDLE[0], DUCT_MIDDLE[1]), (63, DUCT_MIDDLE[0], DUCT_MIDDLE[1]),
               (10, 4, DECK_B_OVERHEAD), (18, 14, DECK_B_OVERHEAD), (57, 4, DECK_B_OVERHEAD), (62, 10, DECK_B_OVERHEAD),
               (71, 15, DECK_B_OVERHEAD))},
)


def write_ambience(path):
    sounds = [{"kind": sound["kind"], "clip": sound["clip"], "volume": sound["volume"], "range": sound["range"],
               "spatial": sound["spatial"], "minGap": sound["gap"][0], "maxGap": sound["gap"][1],
               "spots": [{"position": list(plan_to_unity(Vector(spot)))} for spot in sound["spots"]]}
              for sound in AMBIENT_SOUNDS]
    with open(path, "w", encoding="utf-8") as handle:
        json.dump({"sounds": sounds}, handle, indent=1)
