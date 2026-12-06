import json
import math

from mathutils import Vector

from ship_furniture import Frame
from ship_props import LOCAL_FORWARD, ORIGIN

# The freight lift: one car in a shaft through every deck, sent by a button for each deck in the car and called by a
# button at each landing. A deck's landing is gated while the car is elsewhere, so nobody steps into an empty shaft.
LIFT_PIT = (30, 12.5, 34, 16.5)
DECK_FLOORS = (0.0, -3.6, -7.2)
# a closed deck's button stays dark and nothing calls the car there
OPEN_DECKS = (True, True, True)
# the room view zone each deck's gates open into: a rider sees what that landing sees, since the shaft below deck A
# lies in no zone of its own
LANDING_ZONES = ("LiftLobbyZone", "HoldZone", "HoldLowerZone")
# which way a rider faces on arrival at each deck, toward where the car opens (plan direction)
ARRIVAL_FACING = ((0, -1), (1, 0), (1, 0))
# the car's button column stands in its north-east corner; one button per deck, top to bottom
COLUMN = (LIFT_PIT[2] - 0.45, LIFT_PIT[3] - 0.45, LIFT_PIT[2] - 0.2, LIFT_PIT[3] - 0.2, 1.35)
BUTTON_HEIGHTS = (1.22, 1.07, 0.92)
# where each landing's call button stands, on which deck, and the way it faces (plan)
CALLS = (("LiftCallA", 0, (29.5, 12.1), (0, -1)), ("LiftCallB", 1, (34.1 + 0.1, 12.55), (1, 0)),
         ("LiftCallC", 2, (34.1 + 0.1, 12.55), (1, 0)))
# deck A's landing gate rises clear over head height; below it the car opens into the hold, on the catwalk at deck B and
# on the hold's floor at deck C, each landing through this span of the hold's wall with two leaves swinging open into it
GATE_A_RISE = 1.85
HOLD_OPENING = (13.0, 16.0)
LOWER_GATES = ((1, "B"), (2, "C"))
GATE_HEIGHTS = (1.1, 2.4)
CALL_PLATE_BOTTOM, CALL_BUTTON_HEIGHT = 1.15, 1.35


def to_unity(point):
    return [10 - point[1], point[2], point[0]]


def direction_to_unity(direction):
    return [-direction[1], direction[2], direction[0]]


def plan_yaw(direction):
    unity = (-direction[1], direction[0])
    return math.degrees(math.atan2(unity[0], unity[1]))


def button_position(deck):
    x0, y0, x1, y1, _ = COLUMN
    return ((x0 + x1) / 2, y0 - 0.012, BUTTON_HEIGHTS[deck])


def car_colliders():
    x0, y0, x1, y1 = LIFT_PIT
    return [((x0 + 0.05, y0 + 0.05, -0.3), (x1 - 0.05, y1 - 0.05, 0.0)),
            ((x0 + 0.1, y0 + 0.1, 0.0), (x0 + 0.2, y1 - 0.1, 1.0)),
            ((x0 + 0.1, y1 - 0.2, 0.0), (x1 - 0.1, y1 - 0.1, 1.0)),
            ((COLUMN[0], COLUMN[1], 0.0), (COLUMN[2], COLUMN[3], COLUMN[4]))]


def gates():
    x0, y0, x1, y1 = LIFT_PIT
    low, high = HOLD_OPENING
    leaves = [{"part": "LiftGateA", "deck": 0, "pivot": to_unity((x0 + 2.0, y0 - 0.08, 0.0)), "rise": GATE_A_RISE, "swing": 0}]
    for deck, letter in LOWER_GATES:
        leaves += [{"part": f"LiftGate{letter}1", "deck": deck, "pivot": to_unity((x1 + 0.25, low, DECK_FLOORS[deck])), "rise": 0, "swing": 90},
                   {"part": f"LiftGate{letter}2", "deck": deck, "pivot": to_unity((x1 + 0.25, high, DECK_FLOORS[deck])), "rise": 0, "swing": -90}]
    return leaves


def write_lift(path):
    x0, y0, x1, y1 = LIFT_PIT
    center = ((x0 + x1) / 2, (y0 + y1) / 2)
    entry = {
        "platform": "LiftPlatform",
        "decks": [{"floor": floor, "open": is_open, "yaw": plan_yaw(facing), "rider": to_unity((center[0], center[1], floor + 0.02)),
                   "zone": zone}
                  for floor, is_open, facing, zone in zip(DECK_FLOORS, OPEN_DECKS, ARRIVAL_FACING, LANDING_ZONES)],
        "car": {"min": to_unity((x0 + 0.1, y1 - 0.1, 0.05)), "max": to_unity((x1 - 0.1, y0 + 0.1, 2.2))},
        "carColliders": [{"min": to_unity((a[0], b[1], a[2])), "max": to_unity((b[0], a[1], b[2]))} for a, b in car_colliders()],
        "buttons": [{"name": f"LiftButton{'ABC'[deck]}", "deck": deck, "position": to_unity(button_position(deck)), "facing": direction_to_unity((0, -1, 0))}
                    for deck in range(len(DECK_FLOORS)) if OPEN_DECKS[deck]],
        "calls": [{"name": name, "deck": deck, "position": to_unity((x, y, DECK_FLOORS[deck] + CALL_BUTTON_HEIGHT)), "facing": direction_to_unity((fx, fy, 0))}
                  for name, deck, (x, y), (fx, fy) in CALLS],
        "gates": gates(),
    }
    with open(path, "w", encoding="utf-8") as handle:
        json.dump(entry, handle, indent=1)


# A landing's call button: a plate on a short post (deck A) or on the wall beside the gate (deck B).
def call_post(mesh, fixtures):
    frame = Frame(ORIGIN, LOCAL_FORWARD)
    frame.box(mesh, (-0.06, 0.06), (-0.06, 0.06), (0.0, CALL_PLATE_BOTTOM + 0.05), "frame")
    call_plate(mesh, fixtures, frame, 0.06)
    frame.solid(fixtures, (-0.06, 0.06), (-0.06, 0.06), (0.0, CALL_PLATE_BOTTOM + 0.4))


def call_panel(mesh, fixtures):
    call_plate(mesh, fixtures, Frame(ORIGIN, LOCAL_FORWARD), 0.0)


def call_plate(mesh, fixtures, frame, ahead):
    # above the wall's trim line, so the plate never meets it
    frame.box(mesh, (-0.14, 0.14), (ahead, ahead + 0.05), (CALL_PLATE_BOTTOM, CALL_PLATE_BOTTOM + 0.4), "wall_dark")
    frame.box(mesh, (-0.06, 0.06), (ahead + 0.05, ahead + 0.07), (CALL_BUTTON_HEIGHT - 0.06, CALL_BUTTON_HEIGHT + 0.06), "ind_amber")
    frame.box(mesh, (-0.1, 0.1), (ahead + 0.05, ahead + 0.06), (CALL_PLATE_BOTTOM + 0.31, CALL_PLATE_BOTTOM + 0.35), "hazard")
