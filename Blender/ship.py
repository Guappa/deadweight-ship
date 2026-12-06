import colorsys
import math
import os
import random
import sys

import bpy
from mathutils import Matrix, Vector, noise
from mathutils.bvhtree import BVHTree

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ship_cockpit import build_cockpit
from ship_doors import SINGLE_LEAF_ROOMS, DoorSpec, build_door, floor_track, write_doors
from ship_events import CRAWLER_BREAK, DUCT_ENDS, FLICKER_LAMP, FLICKER_LAMP_X, broken_vent, broken_grate, corridor_duct, gaps_over, room_grilles, write_crawler
from ship_ambience import write_ambience
from ship_plans import deck_plans
from ship_brood import write_brood
from ship_pipe_burst import write_pipe_burst
from ship_deck_b import furnish_deck_b
from ship_deck_c import DECK_C, PIT_DEPTH, SEAL_DOOR_X, SEAL_HEADER, SEAL_JAMB, furnish_deck_c
from ship_bow_chase import write_bow_chase
from ship_lift import COLUMN, DECK_FLOORS, GATE_HEIGHTS, HOLD_OPENING, LIFT_PIT, LOWER_GATES, OPEN_DECKS, button_position, write_lift
from ship_interiors import furnish, mess_wall_features
from ship_lighting import EMERGENCY, write_lights
from ship_views import write_spaces
from ship_walls import KICK_DEPTH, KICK_HEIGHT, TRIM_DEPTH, TRIM_HEIGHT, TRIM_Z
from ship_props import LOCAL_FORWARD, ORIGIN, PropLibrary
from ship_rust import rust_puddle, rust_streak
from ship_signs import SignAtlas, blade_sign, hanging_sign
from ship_terminal import screen_face, terminal
from ship_soft import UP, arch_rib, band, cap, cove, hatch, rounded_bar, rounded_doorway
from ship_windows import PORT_STYLES, build_port, port_hole, port_layout

SIGN_NAMES = {
    "Hypersleep": ("HYPERSLEEP", "crew"), "Showers": ("SHOWERS", "crew"), "Galley": ("GALLEY", "crew"), "LiftLobby": ("FREIGHT LIFT", "access"),
    "MessHall": ("MESS HALL", "safe"), "CabinA": ("CABIN 1", "crew"), "CabinB": ("CABIN 2", "crew"), "CabinC": ("CABIN 3", "crew"),
    "CabinD": ("CABIN 4", "crew"), "Lounge": ("LOUNGE", "safe"), "Lockers": ("LOCKERS", "crew"), "StairsAft": ("STAIRS", "access"),
    "Dissection": ("DISSECTION", "science"), "SpecimenHall": ("SPECIMENS", "science"), "Quarantine": ("QUARANTINE", "science"),
    "StairsMid": ("STAIRS", "access"), "Medbay": ("MEDBAY", "medical"), "LadderRoom": ("MAINT. LADDER", "access"),
    "StairsFore": ("STAIRS", "access"), "Comms": ("COMMS", "crew"),
    "CargoAirlock": ("CARGO AIRLOCK", "access"), "PlantFloor": ("PLANT ROOM", "crew"), "Laundry": ("LAUNDRY", "crew"),
    "WaterReclaim": ("WATER RECLAIM", "crew"), "CargoStores": ("CARGO STORES", "access"), "VentJunction": ("VENT JUNCTION", "access"),
    "Spares": ("SPARES", "crew"), "Freezer": ("FREEZER", "crew"), "ServerRoom": ("SERVERS", "science"),
    "ShuttleDock": ("SHUTTLE BAY", "access"), "LadderFoot": ("MAINT. LADDER", "access"), "Hold": ("CARGO HOLD", "access"),
    "GardenVestibule": ("O2 GARDEN", "safe"), "Garden": ("O2 GARDEN", "safe"), "Reactor": ("REACTOR", "medical"),
    "BowCorridor": ("FORWARD ACCESS", "access"),
}
DESTINATIONS = [
    ("AIRLOCK", 0.0, "end"), ("LOCKERS", 9.5, "S"), ("HYPERSLEEP", 8.5, "N"), ("STAIRS", 16.5, "S"), ("SCIENCE", 30.0, "S"),
    ("LIFT", 31.5, "N"), ("MESS HALL", 43.5, "N"), ("STAIRS", 51.0, "S"), ("CABINS", 57.0, "N"), ("MEDBAY", 57.25, "S"),
    ("STAIRS", 68.0, "S"), ("LOUNGE", 70.0, "N"), ("BRIDGE", 80.0, "end"),
]
RUSTING_WALLS = ("wall", "wall_dark")
DEAD_LIGHT_SHARE = 0.33
# a ceiling light panel: four cells in a frame of bars, and half its width
LIGHT_CELL, LIGHT_BAR = 0.42, 0.06
LIGHT_PANEL_HALF = LIGHT_CELL + 1.5 * LIGHT_BAR
WET_FLOORS = [("Showers", 3)]
TERMINALS = [
    ("Comms", (75.9, 4.9), (-1, 0, 0), "comms", ("signin", "sweep")),
    ("Medbay", (53.1, 4.9), (1, 0, 0), "medbay", ("crew", "environment")),
    ("SpecimenHall", (40.9, 4.9), (-1, 0, 0), "containment", ("schematic", "readout")),
    ("Quarantine", (41.1, 4.9), (1, 0, 0), "quarantine", ("environment", "schematic")),
    ("Dissection", (18.6, 4.9), (1, 0, 0), "autopsy", ("containment", "readout")),
]

OUT_DIR = sys.argv[sys.argv.index("--") + 1]
DECK_NAME = "DeckA"
DECK_HEIGHT = 3.6
# where the ladder runs down through deck A's floor and deck B's ceiling
LADDER_HOLE = (62.8, 1.2, 63.8, 2.2)
CORRIDOR_HEIGHT = 3.0
# each deck's corridor is seen from its rooms through the doors' portholes, so the room views always draw them
VIEW_HUBS = ("Corridor", "ColdLine")
CORRIDOR_PIPES = ((10.72, 2.76, 0.07, "pipe"), (10.6, 2.88, 0.05, "pipe_dark"), (9.02, 2.86, 0.045, "pipe_dark"))
PIPE_CLAMP_GAP = 0.012
GRATE_STRIP = (4.2, 9.15, 75.8, 10.35)
SKIN = 0.1
# how far past a door's edge its plate may sit: the cold line's end plates are on a side wall 1.4 m from the door's middle
PANEL_REACH = 0.7
# the bridge door's centre along the aft wall, its width and its height
BRIDGE_DOOR = (9.75, 2.3, 2.5)
COCKPIT_RISE = 0.45
PALETTE_CELL = 4
COVE_RADIUS = 0.3
FRAME_RIB_DEPTH, FRAME_RIB_THICKNESS = 0.12, 0.18
DOOR_BEZEL, DOOR_RADIUS = 0.18, 0.45
# a door's control plate stands this far past the edge of its opening, clear of the doorway's bezel
PANEL_CLEARANCE = DOOR_BEZEL + 0.05
# a blade sign stands this far past its doorway's edge, so the doorway's 12 cm deep bezel can't hide its first letters
BLADE_DOOR_CLEARANCE = 0.42

PALETTE = {
    "wall": ("#c4beb0", None, 0.0), "wall_dark": ("#6b675f", None, 0.0), "panel": ("#aea89a", None, 0.0),
    "floor": ("#3d403c", None, 0.0), "grate": ("#262826", None, 0.0), "ceiling": ("#d2cdc1", None, 0.0),
    "rib": ("#a59f91", None, 0.0), "trim": ("#c0622c", None, 0.0), "kick": ("#4a4640", None, 0.0),
    "hazard": ("#d9a43a", None, 0.0), "hazard_dark": ("#1d1c1a", None, 0.0),
    "pipe": ("#9a5a34", None, 0.0), "pipe_dark": ("#5c4636", None, 0.0), "bracket": ("#3a3936", None, 0.0),
    "frame": ("#9a9486", None, 0.0), "rail": ("#b8b2a6", None, 0.0),
    "light": ("#fff2dc", "#ffe6c4", 0.45), "light_off": ("#46443e", None, 0.0), "door_light": ("#6fe07a", "#6fe07a", 1.0),
    "warn_light": ("#ff4a30", "#ff4a30", 1.0), "screen": ("#8af08a", "#7fe08a", 0.8),
    "ind_red": ("#ff4030", "#ff4030", 1.0), "ind_amber": ("#ffb030", "#ffb030", 1.0), "ind_green": ("#60e070", "#60e070", 1.0),
    "ind_blue": ("#50a8ff", "#50a8ff", 1.0), "ind_white": ("#fff4e0", "#fff4e0", 0.9),
    "crt": ("#7ff0c0", "#5fd8a8", 0.7), "seat": ("#55585a", None, 0.0), "console": ("#4a4c4a", None, 0.0),
    "housing": ("#b9b3a3", None, 0.0), "key": ("#d6d1c4", None, 0.0), "key_red": ("#a8382c", None, 0.0),
    "handle": ("#e8b030", None, 0.0),
    "leather": ("#5c3524", None, 0.0), "leather_dark": ("#3a2419", None, 0.0), "tabletop": ("#bdb7a7", None, 0.0),
    "steel": ("#8c8f8b", None, 0.0), "cabinet": ("#9b978b", None, 0.0), "mattress": ("#6c6b61", None, 0.0),
    "blanket": ("#3e5244", None, 0.0), "pillow": ("#b7b3a5", None, 0.0), "locker": ("#505c64", None, 0.0),
    "crate": ("#5e613f", None, 0.0), "crate_dark": ("#2f3127", None, 0.0), "barrel": ("#7b3e23", None, 0.0),
    "pot": ("#9d9f9a", None, 0.0),
    "mess_wall": ("#b8996e", None, 0.0), "mess_floor": ("#5a3a2a", None, 0.0), "mess_rib": ("#8a6a4a", None, 0.0),
    "mess_light": ("#ffe2b0", "#ffd8a0", 0.4),
    "lab_wall": ("#dfe2dc", None, 0.0), "lab_floor": ("#8f9690", None, 0.0), "lab_rib": ("#b9bfb8", None, 0.0),
    "lab_trim": ("#3f9a92", None, 0.0), "lab_light": ("#eafff8", "#dff7ef", 0.45),
    "sodium_light": ("#ffe0b0", "#ffb060", 0.45), "cold_light": ("#eef6ff", "#c4e2ff", 0.45),
    "container_red": ("#7a3326", None, 0.0), "container_blue": ("#34506a", None, 0.0), "container_green": ("#46593b", None, 0.0),
    "frost": ("#e2edf3", None, 0.0), "wrap": ("#b9b4a6", None, 0.0),
    "bridge_wall": ("#4c4a45", None, 0.0), "bridge_floor": ("#2e2e2b", None, 0.0), "bridge_rib": ("#3c3a36", None, 0.0),
    "danger_light": ("#ff6a50", "#ff6a50", 0.9),
    "panel_face": ("#1a1c1c", None, 0.0), "panel_trim": ("#2c2f30", None, 0.0), "legend": ("#c2bba6", None, 0.0),
    "toggle": ("#cfcac0", None, 0.0), "knob": ("#141414", None, 0.0), "door": ("#4f5b62", None, 0.0),
    "pod": ("#e6e4de", None, 0.0), "pod_pad": ("#b9c6cc", None, 0.0), "pad_tan": ("#b08a5a", None, 0.0),
    "grow_light": ("#ff8adc", "#ff6ad0", 1.0), "core_glow": ("#9fe8ff", "#6fd8ff", 1.0), "algae": ("#4f8a2c", "#5fa030", 0.3),
    "soil": ("#3b2a1e", None, 0.0), "stem": ("#4a6a2a", None, 0.0), "bark": ("#5a4330", None, 0.0),
}
THEMES = {
    "industrial": {"wall": "wall", "floor": "floor", "ceiling": "ceiling", "rib": "rib", "light": "light", "trim": "trim"},
    "dark": {"wall": "wall_dark", "floor": "floor", "ceiling": "ceiling", "rib": "rib", "light": "light", "trim": "trim"},
    "mess": {"wall": "mess_wall", "floor": "mess_floor", "ceiling": "ceiling", "rib": "mess_rib", "light": "mess_light", "trim": "trim"},
    "plant": {"wall": "wall", "floor": "floor", "ceiling": "ceiling", "rib": "rib", "light": "sodium_light", "trim": "trim"},
    "cold": {"wall": "lab_wall", "floor": "floor", "ceiling": "lab_wall", "rib": "lab_rib", "light": "cold_light", "trim": "lab_trim"},
    "messhall": {"wall": "wall", "floor": "lab_floor", "ceiling": "ceiling", "rib": "mess_rib", "light": "mess_light", "trim": "trim"},
    "lab": {"wall": "lab_wall", "floor": "lab_floor", "ceiling": "lab_wall", "rib": "lab_rib", "light": "lab_light", "trim": "lab_trim"},
    "bridge": {"wall": "bridge_wall", "floor": "bridge_floor", "ceiling": "bridge_wall", "rib": "bridge_rib", "light": "screen", "trim": "trim"},
}


class Mesh:
    def __init__(self):
        self.verts, self.faces, self.keys, self.uvs, self.smooth = [], [], [], [], []

    def add(self, verts, faces, key, uvs=None, smooth=False):
        base = len(self.verts)
        self.verts.extend(Vector(v) for v in verts)
        keys = key if isinstance(key, list) else [key] * len(faces)
        for face, face_key in zip(faces, keys):
            self.faces.append(tuple(base + i for i in face))
            self.keys.append(face_key)
            self.uvs.append(uvs)
            self.smooth.append(smooth)

    def obox(self, origin, u, v, w, lengths, key):
        origin, u, v, w = Vector(origin), Vector(u).normalized(), Vector(v).normalized(), Vector(w).normalized()
        lu, lv, lw = lengths
        if min(lu, lv, lw) <= 1e-4:
            return
        if u.cross(v).dot(w) < 0:
            origin, v = origin + v * lv, -v
        corners = [origin + u * lu * i + v * lv * j + w * lw * k for i in (0, 1) for j in (0, 1) for k in (0, 1)]
        index = lambda i, j, k: i * 4 + j * 2 + k
        faces = [
            (index(0, 0, 0), index(0, 1, 0), index(1, 1, 0), index(1, 0, 0)),
            (index(0, 0, 1), index(1, 0, 1), index(1, 1, 1), index(0, 1, 1)),
            (index(0, 0, 0), index(0, 0, 1), index(0, 1, 1), index(0, 1, 0)),
            (index(1, 0, 0), index(1, 1, 0), index(1, 1, 1), index(1, 0, 1)),
            (index(0, 0, 0), index(1, 0, 0), index(1, 0, 1), index(0, 0, 1)),
            (index(0, 1, 0), index(0, 1, 1), index(1, 1, 1), index(1, 1, 0)),
        ]
        self.add(corners, faces, key)

    def box(self, x0, y0, z0, x1, y1, z1, key):
        self.obox((min(x0, x1), min(y0, y1), min(z0, z1)), (1, 0, 0), (0, 1, 0), (0, 0, 1),
                  (abs(x1 - x0), abs(y1 - y0), abs(z1 - z0)), key)

    def prism(self, polygon, z0, z1, key):
        bottom = [Vector((x, y, z0)) for x, y in polygon]
        top = [Vector((x, y, z1)) for x, y in polygon]
        count = len(polygon)
        faces = [tuple(range(count - 1, -1, -1)), tuple(range(count, 2 * count))]
        faces += [(i, (i + 1) % count, count + (i + 1) % count, count + i) for i in range(count)]
        self.add(bottom + top, faces, key)

    def cylinder(self, p0, p1, radius, key, sides=10):
        p0, p1 = Vector(p0), Vector(p1)
        axis = (p1 - p0).normalized()
        reference = Vector((0, 0, 1)) if abs(axis.z) < 0.9 else Vector((1, 0, 0))
        side = axis.cross(reference).normalized()
        up = side.cross(axis).normalized()
        ring = lambda center: [center + (side * math.cos(a) + up * math.sin(a)) * radius
                               for a in (2 * math.pi * k / sides for k in range(sides))]
        band(self, ring(p0), ring(p1), key, lambda point: point - (p0 + axis * (point - p0).dot(axis)))
        cap(self, ring(p0), key, -axis)
        cap(self, ring(p1), key, axis)


def wall(mesh, p0, p1, z0, z1, thickness, key, openings=()):
    p0, p1 = Vector((p0[0], p0[1], 0)), Vector((p1[0], p1[1], 0))
    length = (p1 - p0).length
    u = (p1 - p0).normalized()
    w = Vector((0, 0, 1))
    v = w.cross(u)
    def piece(start, end, bottom, top):
        if end - start > 1e-3 and top - bottom > 1e-3:
            mesh.obox(p0 + u * start - v * thickness / 2 + w * bottom, u, v, w, (end - start, thickness, top - bottom), key)
    # each stretch between opening edges stands from z0 to z1 minus every opening over it, so openings stacked one above
    # another (a door on one deck over an archway on the next) each keep their hole
    edges = sorted({0.0, length} | {edge for start, end, _, _ in openings for edge in (start, end) if 0.0 < edge < length})
    for a, b in zip(edges, edges[1:]):
        holes = sorted((sill, top) for start, end, sill, top in openings if start <= a + 1e-6 and end >= b - 1e-6)
        cursor = z0
        for sill, top in holes:
            piece(a, b, cursor, sill)
            cursor = max(cursor, top)
        piece(a, b, cursor, z1)
    return u, v, length


# The control plate beside a doorway: three status lamps on a dark plate, the whole plate the door's button. Returns
# where the button is and the way it faces.
# A long narrow space's end doors fill its end walls, so their plates on its side sit on the north wall beside them.
def end_door_plates(room):
    x0, _, x1, y1 = room.rect
    for corner_x in (x0 + SKIN + 0.25, x1 - SKIN - 0.37):
        room.door_panels.append(door_panel(room.detail, Vector((corner_x, y1 - SKIN, room.floor_z)), Vector((1, 0, 0)), Vector((0, -1, 0))))


def door_panel(mesh, corner, u, inward):
    mesh.obox(corner + UP * 1.2, u, inward, UP, (0.12, 0.03, 0.36), "bracket")
    for step, key in enumerate(("ind_green", "ind_amber", "ind_red")):
        mesh.obox(corner + u * 0.035 + UP * (1.25 + 0.1 * step), u, inward, UP, (0.05, 0.045, 0.05), key)
    return corner + u * 0.06 + UP * 1.38 + inward * 0.03, inward


def solid_spans(length, blockers, margin=0.0):
    spans, cursor = [], 0.0
    for start, end, _, _ in sorted(blockers):
        if start - margin > cursor:
            spans.append((cursor, start - margin))
        cursor = max(cursor, end + margin)
    if length > cursor:
        spans.append((cursor, length))
    return spans


class Room:
    def __init__(self, name, rect, theme, height=3.0, floor_z=0.0, doors=(), windows=(), skip_floor=False,
                 floor_holes=(), wall_bottom=None, own_frames=False, wall_features=(), flicker_at=None, archways=(), ceiling_holes=(),
                 dead_light_share=DEAD_LIGHT_SHARE, light_blockers=(), dark_beyond=None):
        self.name, self.rect, self.theme, self.height = name, rect, THEMES[theme], height
        self.floor_z, self.doors, self.windows, self.own_frames = floor_z, list(doors), list(windows), own_frames
        self.wall_features, self.flicker_at, self.extra = list(wall_features), flicker_at, {}
        # open doorways with no door: (side, center, width, height, sill above the floor)
        self.archways, self.ceiling_holes = list(archways), list(ceiling_holes)
        self.dead_light_share = dead_light_share
        # ceiling spots kept clear of light panels without opening the ceiling (where something rises into it), and the x
        # past which every ceiling light is dead
        self.light_blockers, self.dark_beyond = list(light_blockers), dark_beyond
        self.light_anchors, self.extra_lights, self.door_panels = [], [], []
        # every ceiling light panel's centre and whether it is lit
        self.light_panels = []
        self.skip_floor, self.floor_holes, self.wall_bottom = skip_floor, list(floor_holes), wall_bottom
        self.structure, self.detail, self.glass, self.rust, self.collision = Mesh(), Mesh(), Mesh(), Mesh(), Mesh()

    def side_line(self, side):
        x0, y0, x1, y1 = self.rect
        half = SKIN / 2
        return {
            "S": ((x0, y0 + half), (x1, y0 + half), x0),
            "N": ((x0, y1 - half), (x1, y1 - half), x0),
            "W": ((x0 + half, y0 + SKIN), (x0 + half, y1 - SKIN), y0 + SKIN),
            "E": ((x1 - half, y0 + SKIN), (x1 - half, y1 - SKIN), y0 + SKIN),
        }[side]

    def inward(self, side):
        return {"S": Vector((0, 1, 0)), "N": Vector((0, -1, 0)), "W": Vector((1, 0, 0)), "E": Vector((-1, 0, 0))}[side]

    def door_openings(self, side):
        _, _, start = self.side_line(side)
        return [(center - width / 2 - start, center + width / 2 - start, 0.0, height)
                for door_side, center, width, height in self.doors if door_side == side]

    def feature_spans(self, side):
        _, _, start = self.side_line(side)
        return [(a - start, b - start, 0.0, self.height) for feature_side, a, b in self.wall_features if feature_side == side]

    def openings(self, side):
        _, _, start = self.side_line(side)
        result = self.door_openings(side)
        result += [(center - width / 2 - start, center + width / 2 - start, sill, sill + height)
                   for arch_side, center, width, height, sill in self.archways if arch_side == side]
        for window_side, a, b, style in self.windows:
            if window_side == side:
                for center in port_layout(a - start, b - start, style):
                    result.append(port_hole(center, style))
        return result

    def build_windows(self):
        for side, a, b, style in self.windows:
            p0, p1, start = self.side_line(side)
            origin = Vector((p0[0], p0[1], 0))
            u = (Vector((p1[0], p1[1], 0)) - origin).normalized()
            for center in port_layout(a - start, b - start, style):
                build_port(self.structure, self.detail, self.glass, self.collision, origin, u, self.inward(side), SKIN, center, self.floor_z, style,
                           self.theme["wall"])
                if self.theme["wall"] in RUSTING_WALLS:
                    self.window_rust(origin + u * center + self.inward(side) * (SKIN / 2), self.inward(side), style, f"{side}-{center:.2f}")

    def window_rust(self, face_point, inward, style_name, label):
        rng = random.Random(f"{self.name}-{label}")
        if rng.random() > 0.55:
            return
        style = PORT_STYLES[style_name]
        top_z = self.floor_z + style["center"] - style["height"] / 2 - style["bezel"] * 0.4
        length = min(rng.uniform(0.45, 0.85), top_z - self.floor_z - 0.25)
        if length > 0.25:
            rust_streak(self.rust, rng, face_point + UP * top_z, inward, min(0.6, style["width"] * 0.55), length)

    def build(self):
        x0, y0, x1, y1 = self.rect
        z_floor, z_top = self.floor_z, self.floor_z + self.height
        bottom = self.wall_bottom if self.wall_bottom is not None else z_floor
        theme = self.theme
        if not self.skip_floor:
            floor_tiles(self.structure, self.rect, self.floor_holes, z_floor, theme["floor"])
        floor_tiles(self.structure, self.rect, self.ceiling_holes, z_top + 0.12, theme["ceiling"], thickness=0.12)
        for side in "SNWE":
            p0, p1, start = self.side_line(side)
            lift = lambda spans: [(s, e, sill + z_floor, top + z_floor) for s, e, sill, top in spans]
            openings = lift(self.openings(side))
            u, v, length = wall(self.structure, p0, p1, bottom, z_top, SKIN, theme["wall"], openings)
            face = Vector((p0[0], p0[1], 0)) + self.inward(side) * (SKIN / 2)
            for arch_side, center, width, height, sill in self.archways:
                if arch_side == side:
                    rounded_doorway(self.structure, self.detail, face + u * (center - start) + UP * (z_floor + sill), u, self.inward(side),
                                    width, height, SKIN, DOOR_BEZEL, DOOR_RADIUS, "wall_dark", theme["rib"])
            dressing_blockers = openings + lift(self.feature_spans(side))
            self.dress_wall(side, Vector((p0[0], p0[1], 0)), u, length, dressing_blockers, lift(self.door_openings(side)))
        cove(self.detail, (x0 + SKIN, y0 + SKIN, x1 - SKIN, y1 - SKIN), z_top, COVE_RADIUS, theme["wall"])
        self.dress_ceiling()
        self.build_windows()

    def dress_wall(self, side, p0, u, length, openings, doors):
        inward = self.inward(side)
        face = p0 + inward * (SKIN / 2)
        w = Vector((0, 0, 1))
        z_floor, z_top = self.floor_z, self.floor_z + self.height
        theme = self.theme
        margin = DOOR_BEZEL + 0.03
        kick_blockers = [o for o in openings if o[2] <= z_floor + KICK_HEIGHT]
        trim_z = z_floor + TRIM_Z
        trim_blockers = [(s, e, z_floor, t) for s, e, sill, t in openings if sill <= trim_z + TRIM_HEIGHT and t >= trim_z]
        if side in "NS":
            corner = SKIN + 0.04
            trim_blockers += [(-1.0, corner, z_floor, z_top), (length - corner, length + 1.0, z_floor, z_top)]
            kick_blockers += [(-1.0, corner - margin, z_floor, z_top), (length - corner + margin, length + 1.0, z_floor, z_top)]
        for start, end in solid_spans(length, kick_blockers, margin):
            self.detail.obox(face + u * start + w * z_floor, u, inward, w, (end - start, KICK_DEPTH, KICK_HEIGHT), "kick")
        for start, end in solid_spans(length, trim_blockers, margin + 0.1):
            self.detail.obox(face + u * start + w * trim_z, u, inward, w, (end - start, TRIM_DEPTH, TRIM_HEIGHT), theme["trim"])
        for start, end, sill, top in doors:
            rounded_doorway(self.structure, self.detail, face + u * ((start + end) / 2) + w * sill, u, inward, end - start,
                            top - sill, SKIN, DOOR_BEZEL, DOOR_RADIUS, "wall_dark", theme["rib"])
            light_z = top + DOOR_BEZEL + 0.05
            if light_z + 0.05 < z_top - COVE_RADIUS:
                self.detail.obox(face + u * ((start + end) / 2 - 0.15) + w * light_z, u, inward, w, (0.3, 0.035, 0.05), "door_light")
            if end + margin + 0.14 > length - COVE_RADIUS:
                continue
            self.door_panels.append(door_panel(self.detail, face + u * (end + PANEL_CLEARANCE) + w * z_floor, u, inward))
        if self.own_frames or side in self.long_sides():
            return
        bottom = self.wall_bottom if self.wall_bottom is not None else z_floor
        position = 1.2
        while position < length - 0.6:
            if not any(s - 0.42 < position < e + 0.42 for s, e, _, _ in openings):
                rounded_bar(self.detail, face + u * position + w * bottom, w, z_top - bottom, u, inward, 0.18, 0.09, theme["rib"])
            position += 2.4

    def along_x(self):
        x0, y0, x1, y1 = self.rect
        return (x1 - x0) >= (y1 - y0)

    def long_sides(self):
        return "NS" if self.along_x() else "WE"

    # One rib up a long wall, round the cove, across the ceiling and down the other long wall, where the long walls' ribs
    # stand; skipped wherever either leg would cross a door, window or wall feature, or its span would cross an opening in
    # the ceiling (a ladder's).
    def rib_crosses_ceiling_hole(self, along_value):
        reach = FRAME_RIB_THICKNESS / 2 + 0.1
        axis = 0 if self.along_x() else 1
        return any(hole[axis] - reach < along_value < hole[axis + 2] + reach for hole in self.ceiling_holes)

    def frame_ribs(self):
        x0, y0, x1, y1 = self.rect
        bottom = self.wall_bottom if self.wall_bottom is not None else self.floor_z
        z_top = self.floor_z + self.height
        blocked = [span for side in self.long_sides() for span in self.openings(side) + self.feature_spans(side)]
        _, _, start = self.side_line(self.long_sides()[0])
        p0, p1, _ = self.side_line(self.long_sides()[0])
        length = (Vector(p1) - Vector(p0)).length
        position = 1.2
        while position < length - 0.6:
            if not any(s - 0.42 < position < e + 0.42 for s, e, _, _ in blocked) and not self.rib_crosses_ceiling_hole(start + position):
                if self.along_x():
                    origin, along, across, clear = (start + position, (y0 + y1) / 2, bottom), (1, 0, 0), (0, 1, 0), y1 - y0 - 2 * SKIN
                else:
                    origin, along, across, clear = ((x0 + x1) / 2, start + position, bottom), (0, 1, 0), (1, 0, 0), x1 - x0 - 2 * SKIN
                arch_rib(self.detail, origin, along, across, clear, z_top - bottom, FRAME_RIB_DEPTH, FRAME_RIB_THICKNESS,
                         COVE_RADIUS + FRAME_RIB_DEPTH, self.theme["rib"])
            position += 2.4

    # whether a plan point stands inside this space at the given floor height
    def contains(self, point, floor):
        x0, y0, x1, y1 = self.rect
        bottom = self.floor_z if self.wall_bottom is None else self.wall_bottom
        return x0 < point[0] < x1 and y0 < point[1] < y1 and bottom - 0.01 <= floor < self.floor_z + self.height

    # a light panel and its frame need the ceiling whole and clear under them, away from an opening such as a ladder's and
    # from anything rising into the ceiling
    def blocks_light_panel(self, center, half=LIGHT_PANEL_HALF + 0.05):
        return any(hx0 < center[0] + half and center[0] - half < hx1 and hy0 < center[1] + half and center[1] - half < hy1
                   for hx0, hy0, hx1, hy1 in self.ceiling_holes + self.light_blockers)

    def dress_ceiling(self):
        x0, y0, x1, y1 = self.rect
        z_top = self.floor_z + self.height
        theme = self.theme
        along_x = self.along_x()
        span = (x1 - x0) if along_x else (y1 - y0)
        if not self.own_frames:
            self.frame_ribs()
        position = 2.4
        while position < span - 1.0:
            if along_x:
                center = ((x0 + position), (y0 + y1) / 2)
            else:
                center = ((x0 + x1) / 2, (y0 + position))
            if self.blocks_light_panel(center):
                position += 2.4
                continue
            dead = random.Random(f"{self.name}-light-{position:.1f}").random() < self.dead_light_share \
                or (self.dark_beyond is not None and center[0] > self.dark_beyond)
            flickers = self.flicker_at is not None and abs(center[0] - self.flicker_at) < 0.01
            glow = self.extra.setdefault(FLICKER_LAMP, Mesh()) if flickers else self.detail
            light_grid(self.detail, center, z_top, "light_off" if dead else theme["light"], glow)
            self.light_panels.append((center, not dead))
            if not dead:
                self.light_anchors.append(Vector((center[0], center[1], z_top - 0.35)))
            position += 2.4


def light_grid(mesh, center, z_top, light_key, glow, cell=LIGHT_CELL, bar=LIGHT_BAR):
    cx, cy = center
    half = cell + 1.5 * bar
    edges = [-half, -half + bar, -half + bar + cell, half - bar - cell, half - bar, half]
    for a0, a1 in ((edges[0], edges[1]), (edges[2], edges[3]), (edges[4], edges[5])):
        mesh.box(cx + a0, cy - half, z_top - 0.06, cx + a1, cy + half, z_top, "frame")
        for b0, b1 in ((edges[1], edges[2]), (edges[3], edges[4])):
            mesh.box(cx + b0, cy + a0, z_top - 0.06, cx + b1, cy + a1, z_top, "frame")
    for a0, a1 in ((edges[1], edges[2]), (edges[3], edges[4])):
        for b0, b1 in ((edges[1], edges[2]), (edges[3], edges[4])):
            glow.box(cx + a0, cy + b0, z_top - 0.03, cx + a1, cy + b1, z_top, light_key)


def floor_tiles(mesh, rect, holes, z, key, thickness=0.3):
    x0, y0, x1, y1 = rect
    xs = sorted({x0, x1} | {h[0] for h in holes} | {h[2] for h in holes})
    ys = sorted({y0, y1} | {h[1] for h in holes} | {h[3] for h in holes})
    for ax, bx in zip(xs, xs[1:]):
        for ay, by in zip(ys, ys[1:]):
            cx, cy = (ax + bx) / 2, (ay + by) / 2
            if any(h[0] <= cx <= h[2] and h[1] <= cy <= h[3] for h in holes):
                continue
            mesh.box(ax, ay, z - thickness, bx, by, z, key)


def hazard_line(mesh, ax, ay, bx, by, z, half_width=0.1):
    horizontal = ay == by
    length = abs(bx - ax) if horizontal else abs(by - ay)
    stripes = max(1, int(length / 0.3))
    for k in range(stripes):
        a, b = k * length / stripes, (k + 1) * length / stripes
        key = "hazard" if k % 2 == 0 else "hazard_dark"
        if horizontal:
            mesh.box(min(ax, bx) + a, ay - half_width, z, min(ax, bx) + b, ay + half_width, z + 0.012, key)
        else:
            mesh.box(ax - half_width, min(ay, by) + a, z, ax + half_width, min(ay, by) + b, z + 0.012, key)


def hazard_edge(mesh, x0, y0, x1, y1, z, half_width=0.1):
    hazard_line(mesh, x0 - half_width, y0, x1 + half_width, y0, z, half_width)
    hazard_line(mesh, x0 - half_width, y1, x1 + half_width, y1, z, half_width)
    hazard_line(mesh, x0, y0 + half_width, x0, y1 - half_width, z, half_width)
    hazard_line(mesh, x1, y0 + half_width, x1, y1 - half_width, z, half_width)


def railing(mesh, points, z, height=1.0):
    closed = tuple(points[0]) == tuple(points[-1])
    for index, (a, b) in enumerate(zip(points, points[1:])):
        a3, b3 = Vector((a[0], a[1], z)), Vector((b[0], b[1], z))
        segments = max(1, int((b3 - a3).length / 1.2))
        last = segments - 1 if closed and index == len(points) - 2 else segments
        for k in range(0 if index == 0 else 1, last + 1):
            p = a3.lerp(b3, k / segments)
            mesh.box(p.x - 0.03, p.y - 0.03, z, p.x + 0.03, p.y + 0.03, z + height, "rail")
        mesh.cylinder(a3 + Vector((0, 0, height)), b3 + Vector((0, 0, height)), 0.03, "rail")
        mesh.cylinder(a3 + Vector((0, 0, height * 0.5)), b3 + Vector((0, 0, height * 0.5)), 0.02, "rail")


# A handrail down a flight along one edge (plan x), from (y, z) at its top to (y, z) at its foot: posts standing on the
# steps' slope and a top and middle rail following it.
def sloped_railing(mesh, x, top, foot, height=1.0):
    start, end = Vector((x, top[0], top[1])), Vector((x, foot[0], foot[1]))
    posts = max(1, round((end - start).length / 1.2))
    for k in range(posts + 1):
        point = start.lerp(end, k / posts)
        mesh.box(x - 0.03, point.y - 0.03, point.z, x + 0.03, point.y + 0.03, point.z + height, "rail")
    for share, radius in ((1.0, 0.03), (0.5, 0.02)):
        mesh.cylinder(start + UP * height * share, end + UP * height * share, radius, "rail")


def destinations_ahead(x, direction, count=3):
    seen, items = set(), []
    for label, position, side in sorted(DESTINATIONS, key=lambda d: abs(d[1] - x)):
        if (position - x) * direction <= 1.5 or label in seen:
            continue
        seen.add(label)
        if side == "end":
            arrow = "ahead"
        else:
            arrow = ("left" if direction > 0 else "right") if side == "N" else ("right" if direction > 0 else "left")
        items.append([label, arrow])
    return items[:count]


def corridor_signs(corridor, atlas, signs, rooms_north, rooms_south):
    doors = [(center, width, room.name, 11 - SKIN, -1) for room in rooms_north for side, center, width, _ in room.doors if side == "S"]
    doors += [(center, width, room.name, 8.5 + SKIN, 1) for room in rooms_south for side, center, width, _ in room.doors if side == "N"]
    for number, (center, width, name, wall_y, outward) in enumerate(sorted(doors), start=1):
        label, accent = SIGN_NAMES[name]
        blade_sign(corridor.detail, signs, atlas, (center + width / 2 + BLADE_DOOR_CLEARANCE, wall_y, 0), (0, outward, 0), (1, 0, 0),
                   label, f"A-{number:02d}", accent, 2.12)
    for x in (6.4, 25.6, 47.2, 64.0):
        hanging_sign(corridor.detail, signs, atlas, (x, 9.75, 2.45), (0, 1, 0),
                     [(1, destinations_ahead(x, 1)), (-1, destinations_ahead(x, -1))], "access", ceiling=CORRIDOR_HEIGHT)


def build_corridor(rooms_north, rooms_south, atlas, signs):
    corridor = Room("Corridor", (4, 8.5, 76, 11), "industrial", height=CORRIDOR_HEIGHT, own_frames=True, floor_holes=[GRATE_STRIP],
                    flicker_at=FLICKER_LAMP_X)
    for room in rooms_north:
        corridor.doors += [("N", c, w, h) for s, c, w, h in room.doors if s == "S"]
    for room in rooms_south:
        corridor.doors += [("S", c, w, h) for s, c, w, h in room.doors if s == "N"]
    corridor.doors += [("W", 9.75, 2.0, 2.4), ("E", 9.75, 2.3, 2.5)]
    corridor.build()
    corridor_signs(corridor, atlas, signs, rooms_north, rooms_south)
    detail = corridor.detail
    clear_width = 11 - 8.5 - 2 * SKIN
    for x in [4 + 1.2 + 2.4 * k for k in range(30)]:
        if x > 75.4 or any(abs(x - center) < width / 2 + 0.45 for side, center, width, _ in corridor.doors if side in "NS"):
            continue
        arch_rib(detail, (x, 9.75, 0.0), (1, 0, 0), (0, 1, 0), clear_width, CORRIDOR_HEIGHT, 0.14, 0.22, 0.6, "frame")
    end_door_plates(corridor)
    grate_trench(corridor)
    broken_grate(corridor, GRATE_STRIP)
    corridor_duct(corridor.detail, DUCT_ENDS[0], DUCT_ENDS[1])
    broken_vent(corridor.detail)
    # each pipe hangs from the ceiling on its own clamp ring and rod, rather than running through a block
    for y, z, radius, key in CORRIDOR_PIPES:
        detail.cylinder((4.2, y, z), (75.8, y, z), radius, key)
        for x in [4 + 2.4 * k for k in range(1, 31) if 4 + 2.4 * k < 75.5]:
            detail.cylinder((x - 0.02, y, z), (x + 0.02, y, z), radius + PIPE_CLAMP_GAP, "bracket", sides=12)
            detail.cylinder((x, y, z + radius + PIPE_CLAMP_GAP - 0.005), (x, y, CORRIDOR_HEIGHT + 0.02), 0.008, "rail", sides=6)
    corridor_rust(corridor)
    return corridor


# The walkway grating sits flush in a slot over a shallow service trench, so its holes show pipes below rather than
# reading as a mat laid on the floor; it is structure, so players walk on it.
def grate_trench(corridor):
    x0, y0, x1, y1 = GRATE_STRIP
    corridor.structure.box(x0, y0, -0.3, x1, y1, -0.28, "wall_dark")
    for start, end in gaps_over(x0, x1, [CRAWLER_BREAK]):
        corridor.structure.box(start, y0, -0.02, end, y1, 0.0, "grate")
    for x in [x0 + 0.3 + 0.6 * k for k in range(int((x1 - x0) / 0.6))]:
        if CRAWLER_BREAK[0] - 0.05 < x < CRAWLER_BREAK[1] + 0.05:
            continue
        corridor.detail.box(x - 0.025, y0 + 0.002, -0.07, x + 0.025, y1 - 0.002, -0.022, "wall_dark")
    for y, z, radius, key in ((y0 + 0.3, -0.17, 0.06, "pipe"), (y0 + 0.62, -0.19, 0.045, "pipe_dark"), (y1 - 0.28, -0.2, 0.035, "rail")):
        corridor.detail.cylinder((x0 + 0.01, y, z), (x1 - 0.01, y, z), radius, key)


def corridor_rust(corridor):
    doors = {side: [(center, width) for door_side, center, width, _ in corridor.doors if door_side == side] for side in "NS"}
    clear_of = lambda x, side: all(abs(x - center) > width / 2 + DOOR_BEZEL + 0.4 for center, width in doors[side])
    for x in [4 + 2.4 * k for k in range(1, 31) if 4 + 2.4 * k < 75.5]:
        rng = random.Random(f"corridor-north-{x:.1f}")
        if clear_of(x, "N") and rng.random() < 0.6:
            rust_streak(corridor.rust, rng, (x, 11 - SKIN, 2.66), (0, -1, 0), 0.38, rng.uniform(1.2, 2.2))
            if rng.random() < 0.5:
                rust_puddle(corridor.rust, rng, (x + rng.uniform(-0.1, 0.1), 10.62, 0.0), rng.uniform(0.2, 0.3))
        rng = random.Random(f"corridor-south-{x:.1f}")
        if clear_of(x, "S") and rng.random() < 0.3:
            rust_streak(corridor.rust, rng, (x, 8.5 + SKIN, 2.78), (0, 1, 0), 0.32, rng.uniform(0.8, 1.8))


def door_specs(room):
    x0, y0, x1, y1 = room.rect
    specs = []
    for side, center, width, height in room.doors:
        if side in "NS":
            position, along = (center, y1 if side == "N" else y0, room.floor_z), (1, 0, 0)
        else:
            position, along = (x1 if side == "E" else x0, center, room.floor_z), (0, 1, 0)
        specs.append(DoorSpec("Door" + room.name, position, along, width, height))
    return specs


def wet_floor(room, count):
    x0, y0, x1, y1 = room.rect
    rng = random.Random(room.name)
    for _ in range(count):
        center = (rng.uniform(x0 + 0.7, x1 - 0.7), y1 - SKIN - rng.uniform(0.4, 0.9), room.floor_z)
        rust_puddle(room.rust, rng, center, rng.uniform(0.3, 0.45))


def stairwell(name, x0, x1):
    room = Room(name, (x0, 0, x1, 8.5), "dark", height=3.0, doors=[("N", (x0 + x1) / 2, 1.6, 2.3)],
                windows=[("S", (x0 + x1) / 2 - 1.0, (x0 + x1) / 2 + 1.0, "porthole_low")], skip_floor=True,
                wall_bottom=-DECK_HEIGHT, archways=[("N", (x0 + x1) / 2, 1.6, 2.3, -DECK_HEIGHT)])
    room.build()
    s = room.structure
    width = x1 - x0 - 2 * SKIN
    west0, mid, east1 = x0 + SKIN, x0 + SKIN + width / 2, x1 - SKIN
    s.box(west0, 7.0, -0.3, east1, 8.5 - SKIN, 0, "floor")
    for k in range(9):
        y_top, y_bottom = 7.0 - 0.25 * k, 7.0 - 0.25 * (k + 1)
        room.detail.box(west0, y_bottom, -0.2 * (k + 1) - 0.2, mid - 0.05, y_top, -0.2 * (k + 1), "floor")
    s.box(west0, SKIN, -1.8 - 0.3, east1, 4.75, -1.8, "floor")
    # the lower flight's ninth step would sit level with the bottom floor, which already covers it
    for k in range(8):
        y_a, y_b = 4.75 + 0.25 * k, 4.75 + 0.25 * (k + 1)
        room.detail.box(mid + 0.05, y_a, -1.8 - 0.2 * (k + 1) - 0.2, east1, y_b, -1.8 - 0.2 * (k + 1), "floor")
    # the bottom floor runs under the landing and the lower flight too, or the space under the stairs opens onto the hull's underside
    s.box(west0, SKIN, -DECK_HEIGHT - 0.3, east1, 8.5 - SKIN, -DECK_HEIGHT, "floor")
    # the flights are open to each other, each with a handrail on its inside edge; an unseen wall between them keeps
    # anyone from stepping off the upper flight onto the lower one
    sloped_railing(room.detail, mid - 0.1, (7.0, 0.0), (4.75, -1.8))
    sloped_railing(room.detail, mid + 0.1, (4.75, -1.8), (7.0, -DECK_HEIGHT))
    room.collision.box(mid - 0.05, 4.75, -DECK_HEIGHT, mid + 0.05, 7.0, 1.0, "collider")
    hazard_line(room.detail, west0, 7.1, east1, 7.1, 0.0)
    railing(room.detail, [(mid + 0.1, 7.0), (east1 - 0.05, 7.0)], 0.0)
    room.extra_lights.append((Vector(((x0 + x1) / 2, 2.5, -1.2)), EMERGENCY[0], 0.45, 5.0))
    stair_ramps(room.collision, [
        [Vector((west0, 7.0, 0.0)), Vector((mid - 0.05, 7.0, 0.0)), Vector((mid - 0.05, 4.75, -1.8)), Vector((west0, 4.75, -1.8))],
        [Vector((mid + 0.05, 4.75, -1.8)), Vector((east1, 4.75, -1.8)), Vector((east1, 7.0, -DECK_HEIGHT)), Vector((mid + 0.05, 7.0, -DECK_HEIGHT))]])
    rng = random.Random(name)
    rust_puddle(room.rust, rng, ((x0 + x1) / 2 + rng.uniform(-0.6, 0.6), 7.75, -DECK_HEIGHT), rng.uniform(0.3, 0.4))
    return room


# Players walk a stair flight as one smooth slope through the step edges, from landing to landing; the steps themselves
# are only seen, so feet never catch on a riser. Each flight is a quad given corner by corner.
def stair_ramps(collision, flights):
    for corners in flights:
        cap(collision, corners, "collider", UP)


def lift_lobby():
    pit = LIFT_PIT
    room = Room("LiftLobby", (27, 11, 36, 20), "industrial", doors=[("S", 31.5, 3.2, 2.6)], floor_holes=[pit])
    room.build()
    hazard_edge(room.detail, *pit, 0.0)
    x0, y0, x1, y1 = pit
    shaft = room.structure
    # the shaft runs down past deck C's landing to a floor under the car where it stands there
    bottom = DECK_FLOORS[-1] - 0.6
    for side_line in (((x0 - 0.05, y0), (x0 - 0.05, y1)), ((x0, y0 - 0.05), (x1, y0 - 0.05)), ((x0, y1 + 0.05), (x1, y1 + 0.05))):
        wall(shaft, side_line[0], side_line[1], bottom, -0.3, 0.1, "wall_dark")
    shaft.box(x0, y0, bottom - 0.3, x1, y1, bottom, "wall_dark")
    low, high = HOLD_OPENING
    wall(shaft, (x1 + 0.05, y0), (x1 + 0.05, y1), bottom, -0.3, 0.1, "wall_dark",
         [(low - y0, high - y0, DECK_FLOORS[deck], DECK_FLOORS[deck] + GATE_HEIGHTS[1]) for deck, _ in LOWER_GATES])
    # deck A's pit is railed on three sides; the gate closes the fourth while the car is away
    rail = [(x0 - 0.1, y0 - 0.08), (x0 - 0.1, y1 + 0.1), (x1 + 0.1, y1 + 0.1), (x1 + 0.1, y0 - 0.08)]
    railing(room.detail, rail, 0.0, GATE_HEIGHTS[0])
    for (ax, ay), (bx, by) in zip(rail, rail[1:]):
        room.collision.box(min(ax, bx) - 0.03, min(ay, by) - 0.03, 0.0, max(ax, bx) + 0.03, max(ay, by) + 0.03, GATE_HEIGHTS[0], "collider")
    gate_a = Mesh()
    gate_leaf(gate_a, (x0 - 0.1, y0 - 0.08), (x1 + 0.1, y0 - 0.08), 0.0, GATE_HEIGHTS[0])
    leaves = {"LiftGateA": gate_a}
    for deck, letter in LOWER_GATES:
        first, second = leaves.setdefault(f"LiftGate{letter}1", Mesh()), leaves.setdefault(f"LiftGate{letter}2", Mesh())
        gate_leaf(first, (x1 + 0.25, low), (x1 + 0.25, (low + high) / 2 - 0.01), DECK_FLOORS[deck], GATE_HEIGHTS[1])
        gate_leaf(second, (x1 + 0.25, (low + high) / 2 + 0.01), (x1 + 0.25, high), DECK_FLOORS[deck], GATE_HEIGHTS[1])
    platform = Mesh()
    platform.box(x0 + 0.05, y0 + 0.05, -0.12, x1 - 0.05, y1 - 0.05, 0.0, "grate")
    platform.box(x0 + 0.05, y0 + 0.05, -0.3, x1 - 0.05, y1 - 0.05, -0.12, "wall_dark")
    # railed on the two sides that never face a landing
    railing(platform, [(x0 + 0.15, y0 + 0.15), (x0 + 0.15, y1 - 0.15), (x1 - 0.15, y1 - 0.15)], 0.0)
    cx0, cy0, cx1, cy1, column_top = COLUMN
    platform.box(cx0, cy0, 0.0, cx1, cy1, column_top, "frame")
    for deck in range(len(DECK_FLOORS)):
        bx, by, bz = button_position(deck)
        platform.box(bx - 0.05, by, bz - 0.04, bx + 0.05, cy0, bz + 0.04, "ind_green" if OPEN_DECKS[deck] else "light_off")
    room.extra = {"LiftPlatform": platform, **leaves}
    return room


# A barred gate leaf from a to b (plan), standing on the floor at z: bars every 15 cm between a striped top, middle and
# bottom rail.
def gate_leaf(mesh, a, b, z, height):
    a, b = Vector((a[0], a[1], z)), Vector((b[0], b[1], z))
    count = max(2, int((b - a).length / 0.15))
    for k in range(count + 1):
        point = a.lerp(b, k / count)
        mesh.cylinder(point, point + UP * height, 0.015, "rail", sides=6)
    for level in (0.08, height * 0.5, height - 0.05):
        mesh.cylinder(a + UP * level, b + UP * level, 0.035, "hazard", sides=8)


def ladder_room():
    hole = LADDER_HOLE
    room = Room("LadderRoom", (61.5, 0, 66, 8.5), "dark", doors=[("N", 63.75, 1.4, 2.3)], floor_holes=[hole])
    room.build()
    hazard_edge(room.detail, *hole, 0.0)
    x0, y0, x1, y1 = hole
    for start, end in (((x0 - 0.05, y0), (x0 - 0.05, y1)), ((x1 + 0.05, y0), (x1 + 0.05, y1)),
                       ((x0, y0 - 0.05), (x1, y0 - 0.05)), ((x0, y1 + 0.05), (x1, y1 + 0.05))):
        wall(room.structure, start, end, DECK_B + DECK_B_HEIGHT + 0.12, -0.3, 0.1, "wall_dark")
    for z in [-DECK_HEIGHT + 0.3 * k for k in range(1, 13)]:
        room.detail.cylinder((x0 + 0.15, y0 + 0.08, z), (x1 - 0.15, y0 + 0.08, z), 0.02, "rail")
    for x in (x0 + 0.15, x1 - 0.15):
        room.detail.box(x - 0.03, y0 + 0.05, -DECK_HEIGHT, x + 0.03, y0 + 0.11, 1.0, "rail")
    railing(room.detail, [(x0 - 0.1, y1 + 0.1), (x1 + 0.1, y1 + 0.1), (x1 + 0.1, y0 - 0.1)], 0.0)
    return room


def airlock():
    room = Room("Airlock", (0, 7, 4, 13), "industrial", height=2.8, doors=[("E", 9.75, 2.0, 2.4)], wall_features=[("W", 8.85, 11.15)])
    room.build()
    d = room.detail
    face, across, inward = Vector((SKIN, 10.0, 0.0)), Vector((0, 1, 0)), Vector((1, 0, 0))
    hatch(d, face + UP * 1.3, across, inward, 1.6, 1.95, 0.55)
    d.cylinder(face + UP * 1.3 + inward * 0.04, face + UP * 1.3 + inward * 0.13, 0.2, "housing", sides=16)
    d.cylinder(face + UP * 1.3 + inward * 0.13, face + UP * 1.3 + inward * 0.16, 0.08, "handle", sides=12)
    rounded_bar(d, face + UP * 1.3 - across * 0.68 + inward * 0.04, across, 1.36, UP, inward, 0.12, 0.06, "handle")
    for y in (9.2, 10.8):
        d.cylinder(Vector((SKIN, y, 2.4)), Vector((SKIN, y, 2.4)) + inward * 0.1, 0.06, "warn_light", sides=12)
    rounded_bar(d, Vector((SKIN, 11.6, 1.05)), UP, 0.55, across, inward, 0.42, 0.1, "wall_dark")
    rng = random.Random("airlock")
    rust_puddle(room.rust, rng, (0.5, 10.0 + rng.uniform(-0.3, 0.3), 0.0), 0.42)
    screen_face(d, Vector((SKIN + 0.103, 11.6, 1.33)), inward, 0.15, 0.1125, "airlock")
    return room


# Moves the chosen edges of a convex polygon inward by distance, keeping the others where they are; edge k runs from point
# k to point k + 1.
def inset_polygon(points, moved, distance):
    points = [Vector(point) for point in points]
    count = len(points)
    middle = sum(points, Vector((0, 0))) / count
    lines = []
    for k in range(count):
        a, b = points[k], points[(k + 1) % count]
        direction = (b - a).normalized()
        normal = Vector((-direction.y, direction.x))
        if normal.dot(middle - a) < 0:
            normal = -normal
        lines.append((a + normal * (distance if moved[k] else 0.0), direction))
    corners = []
    for k in range(count):
        (p, d), (q, e) = lines[k - 1], lines[k]
        t = ((q - p).x * e.y - (q - p).y * e.x) / (d.x * e.y - d.y * e.x)
        corners.append(tuple(p + d * t))
    return corners


BRIDGE_OUTLINE = [(76, 3), (81, 3), (89, 7.2), (89, 12.8), (81, 17), (76, 17)]


def bridge(props):
    polygon = BRIDGE_OUTLINE
    room = Room("Bridge", (76, 3, 89, 17), "bridge", height=3.2)
    s, d, g = room.structure, room.detail, room.glass
    s.prism(polygon, -0.3, 0.0, "bridge_floor")
    s.prism(polygon, 3.2, 3.32, "bridge_wall")
    # the raised cockpit floor stops at the hull walls' inner faces rather than sharing their outer plane
    cockpit = inset_polygon([(83, 4.05), (89, 7.2), (89, 12.8), (83, 15.95)], (True, True, True, False), SKIN)
    s.prism(cockpit, 0.0, COCKPIT_RISE, "bridge_floor")
    d.box(82.4, 4.4, 0.0, 83.0, 15.6, 0.225, "bridge_floor")
    hazard_edge(d, 82.4, 4.4, 83.0, 15.6, 0.225)
    stair_ramps(room.collision, [[Vector((81.8, 15.6, 0.0)), Vector((81.8, 4.4, 0.0)), Vector((83.0, 4.4, COCKPIT_RISE)),
                                  Vector((83.0, 15.6, COCKPIT_RISE))]])
    door_center, door_width, door_height = BRIDGE_DOOR
    door_south, door_north = door_center - door_width / 2, door_center + door_width / 2
    # the aft wall is one wall with a hole exactly the door's size, so both jambs match and nothing fills in above it
    # the side walls stop at the aft wall's inner face, so the corner holds one wall rather than two ends in one plane
    edges = [((76 + SKIN, 3), (81, 3), None, 0.0, []), ((81, 3), (89, 7.2), "stadium", 0.0, []), ((89, 7.2), (89, 12.8), "canopy", 0.45, []),
             ((89, 12.8), (81, 17), "stadium", 0.0, []), ((81, 17), (76 + SKIN, 17), None, 0.0, []),
             ((76, 17), (76, 3), None, 0.0, [(17 - door_north, 17 - door_south, -0.3, door_height)])]
    inside = Vector((82.5, 10, 0))
    for a, b, style, floor_z, doorways in edges:
        a3, b3 = Vector((a[0], a[1], 0)), Vector((b[0], b[1], 0))
        u = (b3 - a3).normalized()
        v = Vector((0, 0, 1)).cross(u)
        if v.dot(inside - a3) < 0:
            v = -v
        shift = v * (SKIN / 2)
        length = (b3 - a3).length
        centers = port_layout(0.4, length - 0.4, style) if style else []
        openings = list(doorways)
        for center in centers:
            start, end, bottom, top = port_hole(center, style)
            openings.append((start, end, bottom + floor_z, top + floor_z))
        wall(s, (a3 + shift).xy, (b3 + shift).xy, 0.0, 3.2, SKIN, "bridge_wall", openings)
        for center in centers:
            build_port(s, d, g, room.collision, a3 + shift, u, v, SKIN, center, floor_z, style, "bridge_wall")
        position = 1.2
        while position < length - 0.5:
            if not any(s0 - 0.2 < position < e0 + 0.2 for s0, e0, _, _ in openings):
                rounded_bar(d, a3 + shift + v * (SKIN / 2) + u * position, UP, 3.2, u, v, 0.18, 0.09, "bridge_rib")
            position += 2.4
    # the doorway's rounded arch and bezel on the bridge's side, as every room has its own; the corridor's arch only
    # faces the corridor, so without it the square hole's corners show through from the cockpit
    rounded_doorway(s, d, Vector((76 + SKIN, door_center, 0.0)), Vector((0, -1, 0)), Vector((1, 0, 0)), door_width, door_height,
                    SKIN, DOOR_BEZEL, DOOR_RADIUS, "wall_dark", room.theme["rib"])
    build_cockpit(d, props)
    room.door_panels.append(door_panel(d, Vector((76.0 + SKIN, door_north + PANEL_CLEARANCE, 0.0)), Vector((0, 1, 0)), Vector((1, 0, 0))))
    room.light_anchors = [Vector((x, 10.0, 2.85)) for x in (77.2, 81.2, 85.3)]
    for x in (77.2, 81.2, 85.3):
        d.box(x - 0.3, 9.85, 3.17, x + 0.3, 10.15, 3.2, "light")
    return room


# Deck B, cargo and services: no spine of rooms. An open plant floor aft, the hold in the middle (a catwalk ring over a
# drop to deck C, one bridge across it), a short cold-lit service line forward and the shuttle dock in the bow. The
# stairwells, the ladder and the lift from deck A land in it where deck A put them.
DECK_B, DECK_B_HEIGHT = -DECK_HEIGHT, 3.0
# the hold's open drop, as rectangles of the catwalk level with no floor: west of the bridge, and east of it around the
# crane booth's platform in the north-east corner
HOLD_VOIDS = ((37.2, 10.1, 43.9, 18.4), (45.1, 10.1, 53.4, 16.4), (45.1, 16.4, 50.5, 18.4))
HOLD_VOID_OUTLINES = (((37.2, 10.1), (43.9, 10.1), (43.9, 18.4), (37.2, 18.4), (37.2, 10.1)),
                      ((45.1, 10.1), (53.4, 10.1), (53.4, 16.4), (50.5, 16.4), (50.5, 18.4), (45.1, 18.4), (45.1, 10.1)))
RAIL_HEIGHT = 1.1


# Deck B's ceiling panels all work: broken lights belong to the decks above, and the dark here is chosen room by room.
def deck_b_room(name, rect, theme, **options):
    return Room(name, rect, theme, height=DECK_B_HEIGHT, floor_z=DECK_B, dead_light_share=0.0, **options)


def hold_room():
    lift = ((HOLD_OPENING[0] + HOLD_OPENING[1]) / 2, HOLD_OPENING[1] - HOLD_OPENING[0], GATE_HEIGHTS[1])
    room = deck_b_room("Hold", (34.1, 8.5, 55, 20), "dark", skip_floor=True, wall_bottom=DECK_C,
                       doors=[("E", 10.0, 1.6, 2.3)],
                       archways=[("W", 10.4, 2.4, 2.4, 0.0), ("W", *lift, 0.0), ("S", 41.0, 3.0, 2.6, 0.0), ("S", 51.0, 1.6, 2.3, 0.0),
                                 ("W", GARDEN_ARCH_Y, 2.4, 2.4, DECK_C - DECK_B), ("W", *lift, DECK_C - DECK_B),
                                 ("E", REACTOR_ARCH_Y, 2.4, 2.4, DECK_C - DECK_B)])
    # standing on the hold's floor is being on deck C, under the catwalks
    room.lower_zone = (room.rect, DECK_C, DECK_B - 0.35)
    room.build()
    x0, y0, x1, y1 = room.rect
    floor_tiles(room.structure, (x0 + SKIN, y0 + SKIN, x1 - SKIN, y1 - SKIN), HOLD_VOIDS, DECK_B, "grate")
    room.structure.box(x0 + SKIN, y0 + SKIN, DECK_C - 0.3, x1 - SKIN, y1 - SKIN, DECK_C, "floor")
    for outline in HOLD_VOID_OUTLINES:
        railing(room.detail, outline, DECK_B, RAIL_HEIGHT)
        for (ax, ay), (bx, by) in zip(outline, outline[1:]):
            room.collision.box(min(ax, bx) - 0.03, min(ay, by) - 0.03, DECK_B, max(ax, bx) + 0.03, max(ay, by) + 0.03, DECK_B + RAIL_HEIGHT,
                               "collider")
    return room


# Every way into a lower deck's space carries the space's name on the side it is approached from, beside the opening as
# deck A's doors do; an opening onto no walkable space (the lift shaft), or onto a space of the same name, gets none. The
# lower decks share a sheet of their own, since deck A's fills its atlas; each deck's signs are one object with its host.
def deck_signs(spaces, host, atlas, floor_z, mesh_name, letter):
    signs = host.extra.setdefault(mesh_name, Mesh())
    entries = []
    for room in spaces:
        if room.name not in SIGN_NAMES or room.name in VIEW_HUBS:
            continue
        openings = [(side, center, width, room.floor_z) for side, center, width, _ in room.doors]
        openings += [(side, center, width, room.floor_z + sill) for side, center, width, _, sill in room.archways]
        for side, center, width, floor in openings:
            if abs(floor - floor_z) > 0.01:
                continue
            x0, y0, x1, y1 = room.rect
            if side in "NS":
                wall = y1 + SKIN if side == "N" else y0 - SKIN
                outward, along = (0, 1 if side == "N" else -1, 0), (1, 0, 0)
                point, beyond = (center + width / 2 + BLADE_DOOR_CLEARANCE, wall), (center, wall + outward[1])
            else:
                wall = x1 + SKIN if side == "E" else x0 - SKIN
                outward, along = (1 if side == "E" else -1, 0, 0), (0, 1, 0)
                point, beyond = (wall, center + width / 2 + BLADE_DOOR_CLEARANCE), (wall + outward[0], center)
            neighbour = next((other for other in spaces if other is not room and other.contains(beyond, floor)), None)
            if neighbour is None or SIGN_NAMES.get(neighbour.name, ("",))[0] == SIGN_NAMES[room.name][0]:
                continue
            entries.append((room.name, point, floor, outward, along))
    # the lift's landing opens onto the shaft, so its sign stands inside the hold, beside the gate
    hold = next(space for space in spaces if space.name == "Hold")
    entries.append(("LiftLobby", (hold.rect[0] + SKIN, HOLD_OPENING[1] + BLADE_DOOR_CLEARANCE), floor_z, (1, 0, 0), (0, 1, 0)))
    for number, (name, (x, y), floor, outward, along) in enumerate(sorted(entries, key=lambda entry: entry[1]), start=1):
        label, accent = SIGN_NAMES[name]
        blade_sign(host.detail, signs, atlas, (x, y, floor), outward, along, label, f"{letter}-{number:02d}", accent, 2.12, key="sign_b")


def build_deck_b(props, stairs):
    lock = deck_b_room("CargoAirlock", (0, 6, 6, 14), "industrial", doors=[("E", 10.0, 2.0, 2.4)])
    plant = deck_b_room("PlantFloor", (6, 8.5, 29.8, 20), "plant", doors=[("W", 10.0, 2.0, 2.4)],
                        archways=[("S", 10.25, 2.4, 2.4, 0.0), ("S", 16.5, 1.6, 2.3, 0.0), ("S", 24.0, 3.0, 2.6, 0.0),
                                  ("E", 10.4, 2.4, 2.4, 0.0)])
    laundry = deck_b_room("Laundry", (6, 0, 14.5, 8.5), "industrial", archways=[("N", 10.25, 2.4, 2.4, 0.0)])
    reclaim = deck_b_room("WaterReclaim", (18.5, 0, 34.1, 8.5), "plant", archways=[("N", 24.0, 3.0, 2.6, 0.0)])
    vestibule = deck_b_room("LiftVestibule", (29.8, 8.5, 34.1, 12.35), "industrial",
                            archways=[("W", 10.4, 2.4, 2.4, 0.0), ("E", 10.4, 2.4, 2.4, 0.0)])
    stores = deck_b_room("CargoStores", (34.1, 0, 49, 8.5), "industrial", archways=[("N", 41.0, 3.0, 2.6, 0.0)])
    vents = deck_b_room("VentJunction", (53, 0, 61.5, 8.5), "dark", doors=[("N", 57.25, 1.4, 2.2)])
    spares = deck_b_room("Spares", (70, 0, 76, 8.5), "industrial", doors=[("N", 73.0, 1.4, 2.2)])
    freezer = deck_b_room("Freezer", (55, 11.5, 66, 20), "cold", doors=[("S", 60.5, 1.4, 2.2)])
    servers = deck_b_room("ServerRoom", (66, 11.5, 76, 20), "cold", doors=[("S", 71.0, 1.4, 2.2)])
    # inside the bow's taper, so no corner of it pokes out of the hull
    dock = deck_b_room("ShuttleDock", (76, 4.5, 85.5, 15.5), "industrial", doors=[("W", 10.0, 1.6, 2.3)],
                       windows=[("N", 77.5, 84.5, "stadium"), ("S", 77.5, 84.5, "stadium")])
    ladder_foot = deck_b_room("LadderFoot", (61.5, 0, 66, 8.5), "dark", archways=[("N", 63.75, 1.2, 2.2, 0.0)],
                              ceiling_holes=[LADDER_HOLE], floor_holes=[REACTOR_LADDER_HOLE])
    cold_line = deck_b_room("ColdLine", (55, 8.5, 76, 11.5), "cold",
                            archways=[("S", 63.75, 1.2, 2.2, 0.0), ("S", 68.0, 1.6, 2.3, 0.0)])
    # the service line takes the doors that open onto it, the plant floor the cargo airlock's, as deck A's corridor does
    cold_line.doors += [("N", center, width, height) for room in (freezer, servers) for side, center, width, height in room.doors]
    cold_line.doors += [("S", center, width, height) for room in (vents, spares) for side, center, width, height in room.doors]
    cold_line.doors += [("E", 10.0, 1.6, 2.3), ("W", 10.0, 1.6, 2.3)]
    rooms = [lock, plant, laundry, reclaim, vestibule, stores, vents, spares, freezer, servers, dock, ladder_foot, cold_line]
    for room in rooms:
        room.build()
    end_door_plates(cold_line)
    hold = hold_room()
    atlas = SignAtlas()
    deck_signs(rooms + [hold] + stairs, cold_line, atlas, DECK_B, "SignsDeckB", "B")
    furnish_deck_b({room.name: room for room in rooms + [hold]}, props)
    return rooms + [hold], [lock, vents, spares, freezer, servers, dock, hold], atlas


# Deck C, the ship's belly. The lift comes down onto the hold's floor among the containers and the maintenance ladder
# drops into the reactor room. Aft of the hold a vestibule leads to the oxygen garden; forward lies the reactor, its core
# rising out of a railed pit, and past it the forward access corridor runs on into the dark, where the deck's unbuilt rest
# begins behind a seal door and an unseen wall.
DECK_C_HEIGHT = 3.0
GARDEN_ARCH_Y, REACTOR_ARCH_Y, BOW_ARCH_Y = 10.4, 12.0, 10.0
REACTOR_PIT = (59.5, 10.0, 63.5, 14.0)
# the core's collar where it meets the ceiling, kept clear of light panels
REACTOR_CORE_CLEARANCE = (60.2, 10.7, 62.8, 13.3)
# the ladder from deck B's ladder foot drops into the reactor's south-east corner, clear of the walk from the cold line
# to deck A's ladder
REACTOR_LADDER_HOLE = (64.4, 4.6, 65.4, 5.6)
PIT_RAIL_SET_BACK = 0.25


def deck_c_room(name, rect, theme, **options):
    return Room(name, rect, theme, height=DECK_C_HEIGHT, floor_z=DECK_C, dead_light_share=0.0, **options)


# The pit the reactor's core rises from: lined walls under the floor's opening, a solid floor down there, a hazard edge
# round the opening and a railing set back from it.
def reactor_pit(room):
    x0, y0, x1, y1 = REACTOR_PIT
    bottom = DECK_C - PIT_DEPTH
    for start, end in (((x0 - 0.05, y0), (x0 - 0.05, y1)), ((x1 + 0.05, y0), (x1 + 0.05, y1)),
                       ((x0 - 0.1, y0 - 0.05), (x1 + 0.1, y0 - 0.05)), ((x0 - 0.1, y1 + 0.05), (x1 + 0.1, y1 + 0.05))):
        wall(room.structure, start, end, bottom, DECK_C - 0.3, 0.1, "wall_dark")
    room.structure.box(x0, y0, bottom - 0.3, x1, y1, bottom, "floor")
    hazard_edge(room.detail, x0, y0, x1, y1, DECK_C)
    back = PIT_RAIL_SET_BACK
    outline = [(x0 - back, y0 - back), (x1 + back, y0 - back), (x1 + back, y1 + back), (x0 - back, y1 + back), (x0 - back, y0 - back)]
    railing(room.detail, outline, DECK_C, RAIL_HEIGHT)
    for (ax, ay), (bx, by) in zip(outline, outline[1:]):
        room.collision.box(min(ax, bx) - 0.03, min(ay, by) - 0.03, DECK_C, max(ax, bx) + 0.03, max(ay, by) + 0.03, DECK_C + RAIL_HEIGHT, "collider")


# The maintenance ladder on down from deck B's ladder foot to the reactor, built as deck A's is: a lined shaft through
# the floors, rungs on its south side, rails up past the opening and a railing on the two sides nobody steps in from.
def reactor_ladder(ladder_foot):
    x0, y0, x1, y1 = REACTOR_LADDER_HOLE
    room = ladder_foot
    hazard_edge(room.detail, x0, y0, x1, y1, DECK_B)
    for start, end in (((x0 - 0.05, y0), (x0 - 0.05, y1)), ((x1 + 0.05, y0), (x1 + 0.05, y1)),
                       ((x0, y0 - 0.05), (x1, y0 - 0.05)), ((x0, y1 + 0.05), (x1, y1 + 0.05))):
        wall(room.structure, start, end, DECK_C + DECK_C_HEIGHT + 0.12, DECK_B - 0.3, 0.1, "wall_dark")
    for z in [DECK_C + 0.3 * k for k in range(1, 13)]:
        room.detail.cylinder((x0 + 0.15, y0 + 0.08, z), (x1 - 0.15, y0 + 0.08, z), 0.02, "rail")
    for x in (x0 + 0.15, x1 - 0.15):
        room.detail.box(x - 0.03, y0 + 0.05, DECK_C, x + 0.03, y0 + 0.11, DECK_B + 1.0, "rail")
    railing(room.detail, [(x0 - 0.1, y1 + 0.1), (x1 + 0.1, y1 + 0.1), (x1 + 0.1, y0 - 0.1)], DECK_B)


# A heavy bulkhead frame across the forward corridor where its seal door closes, and the unseen wall just short of it;
# the frame stands a few millimetres off the walls and ceiling so no face meets theirs.
def seal_frame(corridor):
    x = SEAL_DOOR_X
    south, north = 8.5 + SKIN + 0.005, 11.5 - SKIN - 0.005
    top = DECK_C + DECK_C_HEIGHT - 0.005
    d = corridor.detail
    d.box(x - 0.2, south, DECK_C, x + 0.2, south + SEAL_JAMB, top, "hazard_dark")
    d.box(x - 0.2, north - SEAL_JAMB, DECK_C, x + 0.2, north, top, "hazard_dark")
    d.box(x - 0.2, south + SEAL_JAMB, DECK_C + SEAL_HEADER, x + 0.2, north - SEAL_JAMB, top, "hazard_dark")
    for k in range(6):
        z = DECK_C + 0.2 + k * 0.4
        for y0, y1 in ((south + SEAL_JAMB + 0.001, south + SEAL_JAMB + 0.005), (north - SEAL_JAMB - 0.005, north - SEAL_JAMB - 0.001)):
            d.box(x - 0.19, y0, z, x + 0.19, y1, z + 0.18, "hazard")
    d.box(x - 0.09, south + SEAL_JAMB, DECK_C, x + 0.09, north - SEAL_JAMB, DECK_C + 0.015, "rail")
    corridor.collision.box(x - 0.55, 8.5 + SKIN, DECK_C, x - 0.5, 11.5 - SKIN, DECK_C + DECK_C_HEIGHT, "collider")


# The forward corridor ends at a shut hatch, deep in the dark past the seal door.
def bow_hatch(corridor):
    x1 = corridor.rect[2]
    face = Vector((x1 - SKIN, (corridor.rect[1] + corridor.rect[3]) / 2, DECK_C))
    hatch(corridor.detail, face + UP * 1.3, Vector((0, 1, 0)), Vector((-1, 0, 0)), 1.6, 1.95, 0.55)


def build_deck_c(props, hold, ladder_foot, atlas):
    vestibule = deck_c_room("GardenVestibule", (29.8, 8.5, 34.1, 12.35), "industrial",
                            archways=[("W", GARDEN_ARCH_Y, 2.4, 2.4, 0.0), ("E", GARDEN_ARCH_Y, 2.4, 2.4, 0.0)])
    garden = deck_c_room("Garden", (12, 8.5, 29.8, 20), "lab", archways=[("E", GARDEN_ARCH_Y, 2.4, 2.4, 0.0)])
    reactor = deck_c_room("Reactor", (55, 4, 68, 20), "dark", archways=[("W", REACTOR_ARCH_Y, 2.4, 2.4, 0.0), ("E", BOW_ARCH_Y, 2.0, 2.4, 0.0)],
                          floor_holes=[REACTOR_PIT], ceiling_holes=[REACTOR_LADDER_HOLE], light_blockers=[REACTOR_CORE_CLEARANCE])
    # past the seal door every light is dead, so from the entrance the corridor runs on into the dark as deck A's does
    corridor = deck_c_room("BowCorridor", (68, 8.5, 88, 11.5), "dark", archways=[("W", BOW_ARCH_Y, 2.0, 2.4, 0.0)],
                           dark_beyond=SEAL_DOOR_X)
    rooms = [vestibule, garden, reactor, corridor]
    for room in rooms:
        room.build()
    reactor_pit(reactor)
    # nobody stands in the pit, but its zone keeps the core rising out of it the reactor's own
    reactor.lower_zone = (REACTOR_PIT, DECK_C - PIT_DEPTH, DECK_C - 0.35)
    reactor_ladder(ladder_foot)
    seal_frame(corridor)
    bow_hatch(corridor)
    deck_signs(rooms + [hold], hold, atlas, DECK_C, "SignsDeckC", "C")
    furnish_deck_c({room.name: room for room in rooms + [hold]}, props)
    return rooms


HULL_FOOTPRINT = [(0, 0), (78, 0), (90, 7), (90, 13), (78, 20), (0, 20)]
# what a deck plan marks besides its spaces, and on which decks (by index): the lift shaft, the ladders' holes and the
# open drops of the hold's catwalks and the reactor's pit
PLAN_MARKS = [("lift", LIFT_PIT, (0, 1, 2)), ("ladder", LADDER_HOLE, (0, 1)), ("ladder", REACTOR_LADDER_HOLE, (1, 2)),
              *[("drop", void, (1,)) for void in HOLD_VOIDS], ("drop", REACTOR_PIT, (2,))]


def build_deck():
    north = [
        Room("Hypersleep", (4, 11, 13, 20), "lab", doors=[("S", 8.5, 1.4, 2.2)], windows=[("N", 5.0, 12.0, "viewport")]),
        Room("Showers", (13, 11, 21, 20), "industrial", doors=[("S", 17, 1.4, 2.2)]),
        Room("Galley", (21, 11, 27, 20), "industrial", doors=[("S", 24, 1.4, 2.2)]),
        Room("MessHall", (36, 11, 51, 20), "messhall", height=3.2, doors=[("S", 43.5, 2.6, 2.5)], windows=[("N", 36.6, 50.4, "stadium")],
             wall_features=mess_wall_features()),
        Room("CabinA", (51, 11, 54.25, 20), "industrial", doors=[("S", 52.6, 1.0, 2.1)], windows=[("N", 51.3, 53.95, "stadium")]),
        Room("CabinB", (54.25, 11, 57.5, 20), "industrial", doors=[("S", 55.9, 1.0, 2.1)], windows=[("N", 54.55, 57.2, "stadium")]),
        Room("CabinC", (57.5, 11, 60.75, 20), "industrial", doors=[("S", 59.1, 1.0, 2.1)], windows=[("N", 57.8, 60.45, "stadium")]),
        Room("CabinD", (60.75, 11, 64, 20), "industrial", doors=[("S", 62.4, 1.0, 2.1)], windows=[("N", 61.05, 63.7, "stadium")]),
        Room("Lounge", (64, 11, 76, 20), "mess", height=3.2, doors=[("S", 70, 2.2, 2.4)], windows=[("N", 64.6, 75.4, "stadium")]),
    ]
    south = [
        Room("Lockers", (4, 0, 14.5, 8.5), "industrial", doors=[("N", 9.5, 1.4, 2.2)]),
        Room("Dissection", (18.5, 0, 27, 8.5), "lab", doors=[("N", 22.75, 1.4, 2.2)]),
        Room("SpecimenHall", (27, 0, 41, 8.5), "lab", height=3.2, doors=[("N", 34, 2.2, 2.4)], windows=[("S", 27.6, 40.4, "stadium")]),
        Room("Quarantine", (41, 0, 49, 8.5), "lab", doors=[("N", 45, 1.4, 2.2)]),
        Room("Medbay", (53, 0, 61.5, 8.5), "industrial", doors=[("N", 57.25, 1.4, 2.2)], windows=[("S", 54.0, 60.5, "viewport")]),
        Room("Comms", (70, 0, 76, 8.5), "industrial", doors=[("N", 73, 1.4, 2.2)], windows=[("S", 70.6, 75.4, "viewport")]),
    ]
    props = PropLibrary(Mesh)
    rooms = []
    for room in north + south:
        room.build()
        rooms.append(room)
    by_name = {room.name: room for room in rooms}
    for room_name, count in WET_FLOORS:
        wet_floor(by_name[room_name], count)
    for room_name, wall_point, toward_user, main_screen, side_screens in TERMINALS:
        props.place(room_name, f"{room_name} Terminal", "Terminal" + main_screen.title(), (wall_point[0], wall_point[1], by_name[room_name].floor_z),
                    toward_user, lambda mesh, fixtures, main_screen=main_screen, side_screens=side_screens:
                    terminal(mesh, fixtures, ORIGIN, LOCAL_FORWARD, main_screen, side_screens))
    stairs = [stairwell("StairsAft", 14.5, 18.5), stairwell("StairsMid", 49, 53), stairwell("StairsFore", 66, 70)]
    lobby, ladder, lock, bridge_room = lift_lobby(), ladder_room(), airlock(), bridge(props)
    atlas, signs = SignAtlas(), Mesh()
    corridor = build_corridor(north + [lobby], south + stairs + [ladder], atlas, signs)
    furnish({**by_name, lobby.name: lobby, lock.name: lock}, props, atlas)
    room_grilles(south, 8.5, [])
    doors = []
    for room in rooms + stairs + [lobby, ladder, lock]:
        for spec in door_specs(room):
            floor_track(room.detail, spec)
            doors.append((spec, build_door(spec, Mesh, room.name in SINGLE_LEAF_ROOMS)))
    bridge_door = DoorSpec("DoorBridge", (76.0 - SKIN / 2, BRIDGE_DOOR[0], 0.0), (0, 1, 0), BRIDGE_DOOR[1], BRIDGE_DOOR[2])
    floor_track(corridor.detail, bridge_door)
    doors.append((bridge_door, build_door(bridge_door, Mesh, False)))
    deck_b, deck_b_door_owners, deck_b_atlas = build_deck_b(props, stairs)
    by_name_b = {room.name: room for room in deck_b}
    deck_c = build_deck_c(props, by_name_b["Hold"], by_name_b["LadderFoot"], deck_b_atlas)
    for room in deck_b_door_owners:
        for spec in door_specs(room):
            floor_track(room.detail, spec)
            doors.append((spec, build_door(spec, Mesh, room.name in SINGLE_LEAF_ROOMS)))
    assign_panels(doors, [panel for room in rooms + stairs + [lobby, ladder, lock, bridge_room, corridor] + deck_b for panel in room.door_panels])
    hull_roof = Mesh()
    hull_roof.prism(HULL_FOOTPRINT, 3.36, 3.5, "wall_dark")
    corridor.extra.update({"Signs": signs, "HullRoof": hull_roof})
    spaces = rooms + stairs + [lobby, ladder, lock, bridge_room, corridor] + deck_b + deck_c
    plans = deck_plans(spaces, props, SIGN_NAMES, PLAN_MARKS, {"Bridge": BRIDGE_OUTLINE}, HULL_FOOTPRINT, SKIN)
    atlases = {DECK_NAME + "Signs": atlas, "DeckBSigns": deck_b_atlas, "DeckPlans": plans}
    return spaces, atlases, props, doors


# Each control plate belongs to the doorway it stands beside; a plate further than that from every door is a build fault.
def assign_panels(doors, panels):
    for spec, _ in doors:
        spec.panels = []
    for position, facing in panels:
        same_deck = [door for door in doors if abs(door[0].center.z - position.z) < DECK_HEIGHT / 2]
        spec, _ = min(same_deck, key=lambda door: ((door[0].center - position) * Vector((1, 1, 0))).length)
        distance = ((spec.center - position) * Vector((1, 1, 0))).length
        if distance > spec.width / 2 + PANEL_REACH:
            raise ValueError(f"a door panel at {tuple(round(c, 2) for c in position)} is {distance:.2f} m from the nearest door ({spec.name})")
        spec.panels.append((position, facing))


def shade_variants(hex_color, count, spread):
    red, green, blue = (int(hex_color[i:i + 2], 16) / 255 for i in (1, 3, 5))
    hue, saturation, value = colorsys.rgb_to_hsv(red, green, blue)
    return [colorsys.hsv_to_rgb((hue + 0.012 * t) % 1.0, min(1.0, saturation), min(1.0, value * (1 + spread * t)))
            for t in (i / (count - 1) * 2 - 1 for i in range(count))]


# A face samples the middle of a pixel inside its cell, never the cell centre: the centre is a pixel boundary, where
# point sampling flips between two pixels and a resized palette has blended its neighbouring cells in.
def palette_coordinate(index, columns):
    return (index * PALETTE_CELL + PALETTE_CELL / 2 - 0.5) / (PALETTE_CELL * columns)


def bake_palette(out_dir, variants=5, spread=0.07, cell=PALETTE_CELL, columns=32):
    size = cell * columns
    color_pixels, glow_pixels = [1.0] * (size * size * 4), [0.0] * (size * size * 4)
    for index in range(3, len(glow_pixels), 4):
        glow_pixels[index] = 1.0
    cells = {}
    for key_index, (key, (hex_color, glow_hex, strength)) in enumerate(sorted(PALETTE.items())):
        glow = [0.0, 0.0, 0.0] if not glow_hex else [int(glow_hex[i:i + 2], 16) / 255 * strength for i in (1, 3, 5)]
        for variant, color in enumerate(shade_variants(hex_color, variants, spread)):
            cell_index = key_index * variants + variant
            cells[(key, variant)] = cell_index
            column, row = cell_index % columns, cell_index // columns
            for y in range(row * cell, (row + 1) * cell):
                for x in range(column * cell, (column + 1) * cell):
                    offset = (y * size + x) * 4
                    color_pixels[offset:offset + 3] = list(color)
                    glow_pixels[offset:offset + 3] = glow
    for suffix, pixels in (("Palette", color_pixels), ("Glow", glow_pixels)):
        image = bpy.data.images.new(DECK_NAME + suffix, size, size)
        image.pixels = pixels
        image.filepath_raw = os.path.join(out_dir, DECK_NAME + suffix + ".png")
        image.file_format = "PNG"
        image.save()
    return cells, variants, columns


def coplanar_overlaps(rooms, props, tolerance=0.0012):
    verts, faces, labels = [], [], []
    layers = [(room.name, layer, mesh, None) for room in rooms for layer, mesh in (("structure", room.structure), ("detail", room.detail))]
    layers += [(room_name, instance, mesh, matrix) for room_name, instance, mesh, matrix in props.placed_meshes()]
    for owner, layer, mesh, matrix in layers:
        base = len(verts)
        verts.extend(mesh.verts if matrix is None else (matrix @ v for v in mesh.verts))
        for face, key in zip(mesh.faces, mesh.keys):
            faces.append(tuple(base + i for i in face))
            labels.append((owner, layer, key))
    tree = BVHTree.FromPolygons(verts, faces)
    normals = []
    for face in faces:
        points = [verts[i] for i in face]
        normal = (points[1] - points[0]).cross(points[2] - points[0])
        normals.append(normal.normalized() if normal.length > 1e-9 else None)
    findings = {}
    for index, face in enumerate(faces):
        normal = normals[index]
        if normal is None:
            continue
        points = [verts[i] for i in face]
        center = sum(points, Vector()) / len(points)
        for sample in [center] + [center.lerp(p, 0.6) for p in points]:
            hits = [(hit_index, normals[hit_index]) for _, _, hit_index, _ in tree.find_nearest_range(sample, tolerance)
                    if hit_index != index and normals[hit_index] is not None]
            if any(other.dot(normal) < -0.995 for _, other in hits):
                continue
            same = [hit_index for hit_index, other in hits if other.dot(normal) > 0.995]
            if same:
                pair = tuple(sorted((labels[index], labels[same[0]])))
                findings.setdefault(pair, sample.copy())
    return findings


def light_leaks(rooms, directions=600):
    verts, faces = [], []
    for room in rooms:
        meshes = [room.structure, room.detail, room.glass] + list(getattr(room, "extra", {}).values())
        for mesh in meshes:
            base = len(verts)
            verts.extend(mesh.verts)
            faces.extend(tuple(base + i for i in face) for face in mesh.faces)
    tree = BVHTree.FromPolygons(verts, faces)
    golden = math.pi * (3 - math.sqrt(5))
    rays = []
    for k in range(directions):
        z = 1 - 2 * (k + 0.5) / directions
        ring = math.sqrt(1 - z * z)
        rays.append(Vector((math.cos(golden * k) * ring, math.sin(golden * k) * ring, z)))
    leaks = []
    for room in rooms:
        x0, y0, x1, y1 = room.rect
        probes = [Vector(((x0 + x1) / 2, (y0 + y1) / 2, room.floor_z + 1.6))]
        if room.name == "Corridor":
            probes = [Vector((x, 9.75, 1.6)) for x in range(6, 76, 6)]
        if room.name.startswith("Stairs"):
            probes.append(Vector(((x0 + x1) / 2, 2.5, -1.8 + 1.6)))
            probes.append(Vector(((x0 + x1) / 2, 7.75, -DECK_HEIGHT + 1.2)))
        for probe in probes:
            for direction in rays:
                if tree.ray_cast(probe, direction, 500.0)[0] is None:
                    leaks.append((room.name, probe, direction))
    return leaks


FAMILIES = {
    "CreamPanel": (("wall", "ceiling", "panel", "rib"), 2.0),
    "DarkMetal": (("wall_dark", "kick", "bracket", "frame", "rail", "bridge_wall", "bridge_rib"), 1.0),
    "Equipment": (("console",), 1.0),
    "FloorPlate": (("floor", "bridge_floor", "mess_floor"), 2.0),
    "DoorPanel": (("door",), 2.3),
    "Grating": (("grate",), 1.0),
    "RustPaint": (("trim", "pipe", "pipe_dark"), 1.0),
    "Hazard": (("hazard", "hazard_dark"), 0.6),
    "TanPanel": (("mess_wall", "mess_rib"), 2.0),
    "LabTile": (("lab_wall", "lab_rib", "lab_floor", "lab_trim"), 1.0),
    "PodShell": (("pod",), 1.2),
    "ShuttleHull": (("hull_white",), 2.0),
    "ShuttleStripe": (("hull_red",), 2.0),
    "Steel": (("steel",), 1.0),
    "CrateDark": (("crate_dark",), 1.0),
    "CratePaint": (("crate",), 1.0),
    "CabinetPaint": (("cabinet",), 1.2),
    "BarrelPaint": (("barrel",), 1.0),
    "LockerDoor": (("locker",), 1.8),
    "ContainerRed": (("container_red",), 2.4),
    "ContainerBlue": (("container_blue",), 2.4),
    "ContainerGreen": (("container_green",), 2.4),
    "ConsoleTrim": (("panel_trim",), 0.8),
    "PanelFace": (("panel_face",), 0.8),
    "Tabletop": (("tabletop",), 1.2),
    "Housing": (("housing",), 1.0),
    "Wrap": (("wrap",), 0.8),
    "Frost": (("frost",), 1.0),
    "FrozenMeat": (("meat",), 0.6),
    "TornFlesh": (("flesh",), 0.4),
    "Soil": (("soil",), 0.6),
    "Bark": (("bark",), 0.5),
    "Planter": (("planter",), 1.0),
    "TankBase": (("tank_base",), 0.8),
    "Algae": (("algae",), 0.8),
    "Bone": (("bone",), 0.3),
    "Leather": (("leather",), 0.6),
    "LeatherDark": (("leather_dark",), 0.6),
    "SeatPadding": (("seat",), 0.6),
    "Mattress": (("mattress",), 0.8),
    "Pillow": (("pillow",), 0.6),
    "Blanket": (("blanket",), 1.0),
    "Linen": (("sheet",), 0.8),
    "DuctMetal": (("duct",), 1.2),
    "Padding": (("pod_pad",), 0.6),
    "TanPadding": (("pad_tan",), 0.6),
}
FAMILY_OF = {key: (family, tile) for family, (keys, tile) in FAMILIES.items() for key in keys}
EXPLICIT_UV_FAMILIES = {"leaves": "Leaves", "mist": "Mist", "ice": "IceSheet", "icicle": "Icicle", "sign_b": "SignsDeckB", "glass": "Glass", "liquid": "Liquid", "bubbles": "Bubbles", "sign": "Signs", "terminal": "Screens", "collider": "Collider", "rust": "Rust", "plan": "DeckPlans"}


def family_for(key):
    if key in EXPLICIT_UV_FAMILIES:
        return EXPLICIT_UV_FAMILIES[key], None
    return FAMILY_OF.get(key, ("Glow", None))


def box_uv(point, normal, tile):
    axis = max(range(3), key=lambda i: abs(normal[i]))
    if axis == 0:
        return point.y / tile, point.z / tile
    if axis == 1:
        return point.x / tile, point.z / tile
    return point.x / tile, point.y / tile


PLAN_TO_UNITY = Matrix(((0, 1, 0, -10), (-1, 0, 0, 0), (0, 0, 1, 0), (0, 0, 0, 1)))
# a prop's own origin stays its pivot: the same axes without the deck's offset
PROP_TO_UNITY = Matrix(((0, 1, 0, 0), (-1, 0, 0, 0), (0, 0, 1, 0), (0, 0, 0, 1)))
PROPS_FOLDER = "Props"


def make_object(name, mesh, cells, variants, columns, collection, palette_only=False, transform=PLAN_TO_UNITY):
    if not mesh.faces:
        return None
    data = bpy.data.meshes.new(name)
    data.from_pydata([tuple(transform @ v) for v in mesh.verts], [], mesh.faces)
    uv = data.uv_layers.new(name="Surface")
    slots = {}
    for polygon, face, key, face_uvs, smooth in zip(data.polygons, mesh.faces, mesh.keys, mesh.uvs, mesh.smooth):
        polygon.use_smooth = smooth
        family, tile = family_for(key)
        if palette_only and family != "Glass":
            family, tile = "Glow", None
        if family not in slots:
            material = bpy.data.materials.get("DW_" + family) or bpy.data.materials.new("DW_" + family)
            data.materials.append(material)
            slots[family] = len(slots)
        polygon.material_index = slots[family]
        if face_uvs is not None:
            for loop_index, face_uv in zip(polygon.loop_indices, face_uvs):
                uv.data[loop_index].uv = face_uv
            continue
        if tile is not None:
            points = [mesh.verts[i] for i in face]
            normal = (points[1] - points[0]).cross(points[2] - points[0])
            for loop_index, point in zip(polygon.loop_indices, points):
                uv.data[loop_index].uv = box_uv(point, normal, tile)
            continue
        if key in EXPLICIT_UV_FAMILIES:
            continue
        center = polygon.center
        variant = int(round((noise.noise(center * 0.9) * 0.6 + ((polygon.index * 2654435761) % 1000) / 1000 - 0.5) * 0.7 * (variants - 1) + (variants - 1) / 2))
        variant = max(0, min(variants - 1, variant))
        cell_index = cells[(key, variant)]
        u = palette_coordinate(cell_index % columns, columns)
        v = palette_coordinate(cell_index // columns, columns)
        for loop_index in polygon.loop_indices:
            uv.data[loop_index].uv = (u, v)
    data.validate()
    obj = bpy.data.objects.new(name, data)
    collection.objects.link(obj)
    return obj


def main():
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj, do_unlink=True)
    os.makedirs(OUT_DIR, exist_ok=True)
    cells, variants, columns = bake_palette(OUT_DIR)
    collection = bpy.context.scene.collection
    rooms, atlases, props, doors = build_deck()
    write_doors(doors, os.path.join(OUT_DIR, DECK_NAME + "Doors.json"))
    write_crawler(os.path.join(OUT_DIR, DECK_NAME + "Crawler.json"))
    write_ambience(os.path.join(OUT_DIR, DECK_NAME + "Ambience.json"))
    print(f"BROOD {write_brood(os.path.join(OUT_DIR, 'DeckBBrood.json'))} hatchlings")
    print(f"PIPE BURST {write_pipe_burst(os.path.join(OUT_DIR, 'DeckBPipeBurst.json'))} triggers")
    corridor_c = next(room for room in rooms if room.name == "BowCorridor")
    print(f"BOW CHASE {write_bow_chase(os.path.join(OUT_DIR, 'DeckCBowChase.json'), corridor_c)} flashing lamps")
    for name, atlas in atlases.items():
        atlas.write(os.path.join(OUT_DIR, name + ".json"))
    props.write(os.path.join(OUT_DIR, DECK_NAME + "Props.json"))
    print(f"LIGHTS {write_lights(rooms, os.path.join(OUT_DIR, DECK_NAME + 'Lights.json'))} preview lights")
    write_lift(os.path.join(OUT_DIR, DECK_NAME + "Lift.json"))
    print(f"SPACES {write_spaces(rooms, VIEW_HUBS, SKIN, os.path.join(OUT_DIR, DECK_NAME + 'Spaces.json'))}")
    findings = coplanar_overlaps(rooms, props)
    print(f"ZFIGHT {len(findings)} overlapping coplanar pairs")
    for (first, second), where in sorted(findings.items())[:60]:
        print(f"ZFIGHT {first[0]}/{first[1]}/{first[2]} vs {second[0]}/{second[1]}/{second[2]} at plan ({where.x:.2f}, {where.y:.2f}, {where.z:.2f})")
    leaks = light_leaks(rooms)
    print(f"LEAK {len(leaks)} rays escape to space")
    for name, probe, direction in leaks[:40]:
        print(f"LEAK from {name} at ({probe.x:.1f}, {probe.y:.1f}, {probe.z:.1f}) toward ({direction.x:.2f}, {direction.y:.2f}, {direction.z:.2f})")
    count = 0
    for room in rooms:
        for suffix, mesh in (("Structure", room.structure), ("Detail", room.detail), ("Glass", room.glass), ("Rust", room.rust),
                             ("Collision", room.collision)):
            if make_object(f"{room.name}_{suffix}", mesh, cells, variants, columns, collection):
                count += 1
        for name, mesh in getattr(room, "extra", {}).items():
            make_object(name, mesh, cells, variants, columns, collection)
            count += 1
    for spec, leaves in doors:
        for suffix, leaf, _ in leaves:
            make_object(f"{spec.name}_{suffix}", leaf, cells, variants, columns, collection)
    triangles = sum(sum(len(p.vertices) - 2 for p in o.data.polygons) for o in bpy.data.objects if o.type == "MESH")
    print(f"DECK {DECK_NAME}: {count} objects, {triangles} triangles")
    export_fbx(os.path.join(OUT_DIR, DECK_NAME + ".fbx"), list(collection.objects))
    export_props(props, cells, variants, columns, collection)


def export_fbx(path, objects):
    bpy.ops.object.select_all(action="DESELECT")
    for obj in objects:
        obj.select_set(True)
    bpy.ops.export_scene.fbx(filepath=path, use_selection=True, object_types={"MESH"}, mesh_smooth_type="FACE",
                             apply_scale_options="FBX_SCALE_ALL", bake_anim=False, axis_forward="Y", axis_up="Z")


# One model per design: the visible mesh, a collider-only mesh and one mesh per blink group.
def export_props(props, cells, variants, columns, collection):
    folder = os.path.join(OUT_DIR, PROPS_FOLDER)
    os.makedirs(folder, exist_ok=True)
    for obj in list(collection.objects):
        bpy.data.objects.remove(obj, do_unlink=True)
    triangles = 0
    for design, (mesh, fixtures) in sorted(props.designs.items()):
        parts = [(design, mesh)]
        parts += [(f"{design}_Blink{index}", group) for index, group in enumerate(mesh.blink)]
        parts += [(design + "_Decal", mesh.decal), (design + "_Float", mesh.float), (design + "_Scroll", mesh.scroll)]
        objects = [make_object(name, part, cells, variants, columns, collection, transform=PROP_TO_UNITY) for name, part in parts]
        objects = [obj for obj in objects if obj is not None]
        triangles += sum(len(p.vertices) - 2 for obj in objects[:1] for p in obj.data.polygons)
        export_fbx(os.path.join(folder, design + ".fbx"), objects)
        for obj in objects:
            bpy.data.objects.remove(obj, do_unlink=True)
    print(f"PROPS {len(props.designs)} designs, {len(props.placements)} placed, {triangles} triangles across the designs")


main()
