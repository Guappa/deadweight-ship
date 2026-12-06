import json

from mathutils import Vector

from ship_lift import DECK_FLOORS
from ship_props import LOCAL_FORWARD, ORIGIN
from ship_soft import UP, rounded_bar
from ship_walls import TRIM_HEIGHT, TRIM_Z

DECK_LETTERS = ("A", "B", "C")
DECK_TITLES = ("CREW DECK", "SERVICE DECK", "ENGINEERING")
# Deck plan placards: which deck, the room whose wall carries it, that wall's side and the spot along it. Each spot was
# checked against the scene for a clear, flat stretch of wall (no ribs, plates, signs or props in front).
PLAN_SPOTS = [
    (0, "Corridor", "N", 6.4), (0, "Corridor", "N", 28.0), (0, "Corridor", "S", 47.2),
    (1, "PlantFloor", "S", 20.5), (1, "Hold", "S", 46.5), (1, "ColdLine", "S", 60.5),
    (2, "GardenVestibule", "S", 32.0), (2, "Hold", "S", 44.0),
]
# what a plan calls a space whose door sign says something else, or that has no sign
PLAN_NAMES = {"Corridor": "MAIN CORRIDOR", "LiftLobby": "LIFT LOBBY", "Airlock": "AIRLOCK", "Bridge": "BRIDGE", "ColdLine": "COLD LINE",
              "LiftVestibule": "VESTIBULE", "GardenVestibule": "VESTIBULE"}
ATLAS_SIZE = 2048
CELL_WIDTH, CELL_HEIGHT = 1024, 512
FACE_WIDTH, FACE_HEIGHT = 1.2, 0.6
FRAME_MARGIN, FRAME_DEPTH = 0.06, 0.04
# the face stands proud of the frame by more than the z-fight scan's tolerance
FACE_LIFT = 0.002
WALL_GAP = 0.002
# the frame's foot clears the wall's hand-height trim, so the face centres near eye height
FRAME_BOTTOM = TRIM_Z + TRIM_HEIGHT + 0.04
# the marker stands where someone reading the plan stands, this far out from its wall
READER_DISTANCE = 0.8
# a picture lamp over the frame: its hood's length, height, reach from the wall and gap above the frame
HOOD_LENGTH, HOOD_HEIGHT, HOOD_REACH, HOOD_GAP = 0.5, 0.05, 0.13, 0.05
# warm and short, so it pools on its plan and the wall round it and nowhere else
PLAN_LIGHT = ("ffe2b0", 0.9, 1.6)


class PlanAtlas:
    def __init__(self):
        self.entries = []

    def add(self, entry):
        columns, rows = ATLAS_SIZE // CELL_WIDTH, ATLAS_SIZE // CELL_HEIGHT
        index = len(self.entries)
        if index >= columns * rows:
            raise ValueError(f"deck plan atlas holds {columns * rows} plans; PLAN_SPOTS lists more")
        x, y = (index % columns) * CELL_WIDTH, (index // columns) * CELL_HEIGHT
        self.entries.append({**entry, "x": x, "y": y, "width": CELL_WIDTH, "height": CELL_HEIGHT})
        return x / ATLAS_SIZE, 1 - (y + CELL_HEIGHT) / ATLAS_SIZE, (x + CELL_WIDTH) / ATLAS_SIZE, 1 - y / ATLAS_SIZE

    def write(self, path):
        with open(path, "w", encoding="utf-8") as handle:
            json.dump({"size": ATLAS_SIZE, "plans": self.entries}, handle, indent=1)


def plan_label(name, sign_names):
    return PLAN_NAMES.get(name) or sign_names.get(name, (name.upper(),))[0]


# Every doorway and archway on the deck's floor, as a segment along its wall.
def openings_on(space, floor):
    x0, y0, x1, y1 = space.rect
    openings = [(side, center, width) for side, center, width, _ in space.doors if abs(space.floor_z - floor) < 0.01]
    openings += [(side, center, width) for side, center, width, _, sill in space.archways if abs(space.floor_z + sill - floor) < 0.01]
    for side, center, width in openings:
        if side in "NS":
            y = y1 if side == "N" else y0
            yield [center - width / 2, y, center + width / 2, y]
        else:
            x = x1 if side == "E" else x0
            yield [x, center - width / 2, x, center + width / 2]


def outline_of(space, shapes):
    if space.name in shapes:
        return [list(point) for point in shapes[space.name]]
    x0, y0, x1, y1 = space.rect
    return [[x0, y0], [x1, y0], [x1, y1], [x0, y1]]


def plan_entry(spaces, deck, here, marker, north_up, sign_names, marks, shapes, hull, code):
    floor = DECK_FLOORS[deck]
    center = lambda space: ((space.rect[0] + space.rect[2]) / 2, (space.rect[1] + space.rect[3]) / 2)
    on_deck = [space for space in spaces if space.contains(center(space), floor)]
    return {
        "deck": DECK_LETTERS[deck], "decks": list(DECK_LETTERS), "title": DECK_TITLES[deck], "code": code,
        "here": plan_label(here.name, sign_names), "northUp": north_up, "marker": list(marker), "hull": [list(point) for point in hull],
        "spaces": [{"label": plan_label(space.name, sign_names), "outline": outline_of(space, shapes), "here": space is here}
                   for space in on_deck],
        "openings": [segment for space in on_deck for segment in openings_on(space, floor)],
        "marks": [{"kind": kind, "rect": list(rect)} for kind, rect, decks in marks if deck in decks],
    }


# A placard on the wall, built around the wall point at floor height facing LOCAL_FORWARD: a rounded dark frame with the
# printed plan on its face, and a picture lamp over it whose glowing underside carries the light that keeps it readable.
def plan_placard(mesh, uv_rect):
    right = (-LOCAL_FORWARD).cross(UP).normalized()
    width, height = FACE_WIDTH + 2 * FRAME_MARGIN, FACE_HEIGHT + 2 * FRAME_MARGIN
    rounded_bar(mesh, ORIGIN + UP * FRAME_BOTTOM + LOCAL_FORWARD * WALL_GAP, UP, height, right, LOCAL_FORWARD, width, FRAME_DEPTH,
                "panel_trim", radius=0.02)
    middle = ORIGIN + UP * (FRAME_BOTTOM + height / 2) + LOCAL_FORWARD * (WALL_GAP + FRAME_DEPTH + FACE_LIFT)
    u0, v0, u1, v1 = uv_rect
    corners = [middle - right * FACE_WIDTH / 2 - UP * FACE_HEIGHT / 2, middle + right * FACE_WIDTH / 2 - UP * FACE_HEIGHT / 2,
               middle + right * FACE_WIDTH / 2 + UP * FACE_HEIGHT / 2, middle - right * FACE_WIDTH / 2 + UP * FACE_HEIGHT / 2]
    mesh.add(corners, [(0, 1, 2, 3)], "plan", uvs=[(u0, v0), (u1, v0), (u1, v1), (u0, v1)])
    hood_bottom = FRAME_BOTTOM + height + HOOD_GAP
    rounded_bar(mesh, ORIGIN - right * HOOD_LENGTH / 2 + UP * hood_bottom + LOCAL_FORWARD * WALL_GAP, right, HOOD_LENGTH, UP,
                LOCAL_FORWARD, HOOD_HEIGHT, HOOD_REACH, "panel_trim", radius=0.02)
    strip_z = hood_bottom - FACE_LIFT
    near, far = LOCAL_FORWARD * 0.03, LOCAL_FORWARD * (HOOD_REACH - 0.025)
    half = right * (HOOD_LENGTH / 2 - 0.04)
    strip = [ORIGIN + UP * strip_z + near - half, ORIGIN + UP * strip_z + near + half,
             ORIGIN + UP * strip_z + far + half, ORIGIN + UP * strip_z + far - half]
    mesh.add(strip if (strip[1] - strip[0]).cross(strip[2] - strip[0]).z < 0 else list(reversed(strip)), [(0, 1, 2, 3)], "light")
    mesh.lights.append((ORIGIN + UP * (hood_bottom - 0.08) + LOCAL_FORWARD * (HOOD_REACH * 0.8), *PLAN_LIGHT))


# Each spot gets a plan of its deck turned so the way its reader faces is up, marking the room it hangs in.
def deck_plans(spaces, props, sign_names, marks, shapes, hull, skin):
    atlas = PlanAtlas()
    numbers = {}
    for deck, room_name, side, along in PLAN_SPOTS:
        room = next(space for space in spaces if space.name == room_name)
        wall_y = room.rect[3] - skin if side == "N" else room.rect[1] + skin
        toward_reader = Vector((0, -1 if side == "N" else 1, 0))
        wall_point = Vector((along, wall_y, DECK_FLOORS[deck]))
        marker = wall_point + toward_reader * READER_DISTANCE
        numbers[deck] = numbers.get(deck, 0) + 1
        code = f"{DECK_LETTERS[deck]}-P{numbers[deck]}"
        uv_rect = atlas.add(plan_entry(spaces, deck, room, (marker.x, marker.y), side == "N", sign_names, marks, shapes, hull, code))
        props.place(room_name, f"{room_name} Deck Plan {code}", "DeckPlan" + code.replace("-", ""), wall_point, toward_reader,
                    lambda mesh, fixtures, uv_rect=uv_rect: plan_placard(mesh, uv_rect))
    return atlas
