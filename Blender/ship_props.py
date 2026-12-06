import json
import math

from mathutils import Matrix, Vector

from ship_fixtures import Fixtures

BLINK_GROUPS = 3
# a design's strobe lamps blink in a group of their own after the three ordinary ones, with a sharp double flash
STROBE_GROUP = BLINK_GROUPS


def strobe_group(mesh):
    while len(mesh.blink) <= STROBE_GROUP:
        mesh.blink.append(type(mesh)())
    return mesh.blink[STROBE_GROUP]
ORIGIN = Vector((0, 0, 0))
LOCAL_FORWARD = Vector((0, 1, 0))
# every wall-run builder (counters, lockers, consoles) pairs its run direction with the way it faces like this
LOCAL_ALONG = Vector((-1, 0, 0))


def plan_to_unity(point):
    return Vector((10 - point.y, point.z, point.x))


def local_to_unity(point):
    return Vector((-point.y, point.z, point.x))


class PropLibrary:
    def __init__(self, mesh_factory):
        self.mesh_factory = mesh_factory
        self.designs = {}
        self.placements = []

    # build(mesh, fixtures) draws the design around ORIGIN facing LOCAL_FORWARD; each design is built once, however
    # many copies are placed.
    def place(self, room, instance, design, position, facing, build):
        if design not in self.designs:
            mesh = self.mesh_factory()
            mesh.blink = [self.mesh_factory() for _ in range(BLINK_GROUPS)]
            mesh.lights = []
            # looping sounds heard only near the design: (position, clip, volume, full-volume reach, range)
            mesh.sounds = []
            # water sprayers, each a nozzle's tip and the way it sprays, which Unity fills with a pulsing mist of droplets
            mesh.sprays = []
            mesh.decal = self.mesh_factory()
            # what drifts in a tube (bobbing in Unity), and layers whose texture scrolls in Unity: bubbles rising through
            # a tube's liquid, mist creeping over a cold floor
            mesh.float, mesh.scroll = self.mesh_factory(), self.mesh_factory()
            fixtures = Fixtures()
            build(mesh, fixtures)
            self.designs[design] = (mesh, fixtures)
        facing = Vector((facing[0], facing[1], 0)).normalized()
        self.placements.append((room, instance, design, Vector(position), facing))

    # A wall run given as start, run direction and facing; a run that turns the other way starts from its far end.
    def place_run(self, room, instance, design, start, along, length, toward_user, build):
        start, along, toward = Vector(start), Vector(along).normalized(), Vector(toward_user).normalized()
        if along.cross(toward).z * LOCAL_ALONG.cross(LOCAL_FORWARD).z < 0:
            start = start + along * length
        self.place(room, instance, design, start, toward, build)

    @staticmethod
    def turn(facing):
        return math.atan2(facing.y, facing.x) - math.pi / 2

    def placed_meshes(self):
        for room, instance, design, position, facing in self.placements:
            matrix = Matrix.Translation(position) @ Matrix.Rotation(self.turn(facing), 4, "Z")
            yield room, instance, self.designs[design][0], matrix

    def write(self, path):
        designs = []
        for name, (mesh, fixtures) in sorted(self.designs.items()):
            designs.append({"name": name, "seats": fixtures.seat_entries(local_to_unity), "colliders": fixtures.collider_entries(local_to_unity),
                            "blinkGroups": [index for index, group in enumerate(mesh.blink) if group.faces],
                            "lights": [{"position": list(local_to_unity(position)), "color": color, "intensity": intensity,
                                        "range": reach} for position, color, intensity, reach in mesh.lights],
                            "sounds": [{"position": list(local_to_unity(position)), "clip": clip, "volume": volume, "near": near, "range": reach}
                                       for position, clip, volume, near, reach in mesh.sounds],
                            "sprays": [{"position": list(local_to_unity(position)), "direction": list(local_to_unity(direction))}
                                       for position, direction in mesh.sprays]})
        placements = [{"name": instance, "design": design, "room": room, "position": list(plan_to_unity(position)),
                       "yaw": -math.degrees(self.turn(facing))}
                      for room, instance, design, position, facing in self.placements]
        with open(path, "w", encoding="utf-8") as handle:
            json.dump({"designs": designs, "placements": placements}, handle, indent=1)
