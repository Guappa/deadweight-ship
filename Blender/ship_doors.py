import json

from mathutils import Vector

from ship_soft import UP, band, cap, rolled_rim, rounded_bar, rounded_profile

LEAF_THICKNESS = 0.06
JAMB_OVERLAP = 0.05
HEADER_OVERLAP = 0.06
SINGLE_LEAF_ROOMS = {"CabinA", "CabinB", "CabinC", "CabinD", "Medbay", "Comms", "Quarantine"}
WINDOW_SIZE, WINDOW_RADIUS, WINDOW_BEZEL, WINDOW_CENTER = (0.28, 0.36), 0.08, 0.07, 1.55
RIB_HEIGHTS = (0.42, 1.05, 1.95)
HAZARD_BAND = 0.12


class DoorSpec:
    def __init__(self, name, center, along, width, height):
        self.name, self.center, self.width, self.height = name, Vector(center), width, height
        self.along = Vector(along).normalized()
        self.normal = UP.cross(self.along).normalized()

    def point(self, a, z, depth=0.0):
        return self.center + self.along * a + UP * z + self.normal * depth


def slab(mesh, door, a0, a1, z0, z1):
    half = LEAF_THICKNESS / 2
    mesh.obox(door.point(a0, z0, -half), door.along, door.normal, UP, (a1 - a0, LEAF_THICKNESS, z1 - z0), "door")


def leaf_faces(mesh, door, a0, a1, height, meeting_edge):
    half = LEAF_THICKNESS / 2
    for face in (1, -1):
        outward = door.normal * face
        for z in RIB_HEIGHTS:
            if z < height - 0.2:
                rounded_bar(mesh, door.point(a0 + 0.06, z, face * half), door.along, a1 - a0 - 0.12, UP, outward,
                            0.07, 0.025, "rib", radius=0.012)
        mesh.obox(door.point(a0, 0.0, face * half - (0.012 if face < 0 else 0.0)), door.along, door.normal, UP,
                  (a1 - a0, 0.012, 0.16), "kick")
        if meeting_edge is not None:
            stripe_a0 = meeting_edge - 0.07 if meeting_edge > a0 + 0.07 else meeting_edge
            z = 0.2
            while z < height - 0.3:
                key = "hazard" if round((z - 0.2) / HAZARD_BAND) % 2 == 0 else "hazard_dark"
                base = door.point(stripe_a0, z, face * (half + 0.004))
                cap(mesh, [base, base + door.along * 0.07, base + door.along * 0.07 + UP * HAZARD_BAND, base + UP * HAZARD_BAND],
                    key, outward)
                z += HAZARD_BAND


def window_leaf(mesh, door, a0, a1, height):
    center_a = (a0 + a1) / 2
    hole_half = (WINDOW_SIZE[0] / 2 + 0.02, WINDOW_SIZE[1] / 2 + 0.02)
    hole_a0, hole_a1 = center_a - hole_half[0], center_a + hole_half[0]
    hole_z0, hole_z1 = WINDOW_CENTER - hole_half[1], WINDOW_CENTER + hole_half[1]
    slab(mesh, door, a0, hole_a0, 0.0, height)
    slab(mesh, door, hole_a1, a1, 0.0, height)
    slab(mesh, door, hole_a0, hole_a1, 0.0, hole_z0)
    slab(mesh, door, hole_a0, hole_a1, hole_z1, height)
    window_center = door.point(center_a, WINDOW_CENTER)

    def ring(offset, depth):
        return [window_center + door.along * a + UP * z + door.normal * depth for a, z in
                rounded_profile(WINDOW_SIZE[0] + 2 * offset, WINDOW_SIZE[1] + 2 * offset, WINDOW_RADIUS + offset, steps=4)]

    half = LEAF_THICKNESS / 2
    band(mesh, ring(0.0, -half), ring(0.0, half), "frame", lambda point: window_center + door.normal * (point - window_center).dot(door.normal) - point)
    for face in (1, -1):
        rolled_rim(mesh, lambda offset, depth, face=face: ring(offset, face * (half + depth)), WINDOW_BEZEL, 0.03, "frame", door.normal * face,
                   steps=4)
    pane = ring(0.0, 0.0)
    cap(mesh, pane, "glass", door.normal)
    cap(mesh, list(pane), "glass", -door.normal)


def build_door(door, mesh_type, single):
    height = door.height + HEADER_OVERLAP
    half_span = door.width / 2 + JAMB_OVERLAP
    leaves = []
    if single:
        leaf = mesh_type()
        window_leaf(leaf, door, -half_span, half_span, height)
        leaf_faces(leaf, door, -half_span, half_span, height, None)
        leaves.append(("Leaf", leaf, -(door.width + JAMB_OVERLAP)))
        return leaves
    for suffix, a0, a1, direction in (("LeafA", -half_span, 0.0, -1), ("LeafB", 0.0, half_span, 1)):
        leaf = mesh_type()
        slab(leaf, door, a0, a1, 0.0, height)
        leaf_faces(leaf, door, a0, a1, height, 0.0)
        leaves.append((suffix, leaf, direction * (door.width / 2 + 0.02)))
    return leaves


def floor_track(mesh, door):
    length = door.width + 0.5
    mesh.obox(door.point(-length / 2, 0.0, -0.09), door.along, door.normal, UP, (length, 0.18, 0.01), "frame")
    mesh.obox(door.point(-length / 2 + 0.02, 0.002, -0.015), door.along, door.normal, UP, (length - 0.04, 0.03, 0.01), "wall_dark")


def write_doors(doors, path):
    entries = []
    for door, leaves in doors:
        slide = lambda distance: [-door.along.y * distance, 0.0, door.along.x * distance]
        entries.append({"name": door.name, "leaves": [{"object": f"{door.name}_{suffix}", "slide": slide(distance)}
                                                      for suffix, _, distance in leaves],
                        "panels": [{"position": [10 - position.y, position.z, position.x], "facing": [-facing.y, facing.z, facing.x]}
                                   for position, facing in door.panels]})
    with open(path, "w", encoding="utf-8") as handle:
        json.dump({"doors": entries}, handle, indent=1)
