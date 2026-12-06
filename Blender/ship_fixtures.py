from mathutils import Vector

DEFAULT_EXIT_BEHIND = 0.95
UPRIGHT = Vector((0, 0, 1))
# a table collides only as a slab matching its top: people can stand on it, and nothing under it needs a collider
TABLE_SLAB = 0.05


# What a prop collides with is a few primitive shapes, never its mesh: boxes and upright cylinders (capsules in Unity) are
# far cheaper for physics to test than a mesh, and only need to be close enough that nobody walks through the prop.
class Fixtures:
    def __init__(self):
        self.shapes = []
        self.seats = []

    # a box with one corner at origin, its sides along u, v and w
    def solid(self, origin, u, v, w, lengths):
        if min(lengths) <= 1e-4:
            return
        self.shapes.append(("box", Vector(origin), Vector(u).normalized(), Vector(v).normalized(), Vector(w).normalized(), tuple(lengths)))

    def solid_box(self, x0, y0, z0, x1, y1, z1):
        self.solid((x0, y0, z0), (1, 0, 0), (0, 1, 0), UPRIGHT, (x1 - x0, y1 - y0, z1 - z0))

    # an upright round solid standing on base
    def solid_cylinder(self, base, radius, height):
        self.shapes.append(("cylinder", Vector(base), radius, height))

    def collider_entries(self, to_unity):
        entries = []
        for shape in self.shapes:
            if shape[0] == "box":
                _, origin, u, v, w, (lu, lv, lw) = shape
                center = origin + u * lu / 2 + v * lv / 2 + w * lw / 2
                axis = lambda direction: to_unity(origin + direction) - to_unity(origin)
                entries.append({"shape": "box", "center": list(to_unity(center)), "size": [lu, lw, lv],
                                "right": list(axis(u)), "up": list(axis(w))})
            else:
                _, base, radius, height = shape
                entries.append({"shape": "cylinder", "center": list(to_unity(base + UPRIGHT * height / 2)), "size": [radius * 2, height, radius * 2],
                                "right": [1, 0, 0], "up": [0, 1, 0]})
        return entries

    def seat(self, name, position, facing, floor_z, exit_point=None):
        position, facing = Vector(position), Vector((facing[0], facing[1], 0)).normalized()
        if exit_point is None:
            exit_point = position - facing * DEFAULT_EXIT_BEHIND
        self.seats.append((name, position, facing, UPRIGHT, Vector((exit_point[0], exit_point[1], floor_z)), "sitting"))

    # A bed to lie in: the seat tipped onto its back, its up toward the head and its forward toward the ceiling, so the
    # seated legs stretch out flat along the bed and the view looks straight up.
    def lying_seat(self, name, pelvis, toward_head, floor_z, exit_point):
        head = Vector((toward_head[0], toward_head[1], 0)).normalized()
        self.seats.append((name, Vector(pelvis), UPRIGHT, head, Vector((exit_point[0], exit_point[1], floor_z)), "lying"))

    # The SDK keeps a seat's exit in the seat's own frame: x to its right, y up, z ahead.
    def seat_entries(self, to_unity):
        entries = []
        for name, position, facing, up, exit_point, pose in self.seats:
            seat_unity = to_unity(position)
            forward = to_unity(position + facing) - seat_unity
            upward = to_unity(position + up) - seat_unity
            right = upward.cross(forward)
            offset = to_unity(exit_point) - seat_unity
            entries.append({"name": name, "position": list(seat_unity), "forward": list(forward), "up": list(upward),
                            "pose": pose, "exit": [offset.dot(right), offset.dot(upward), offset.dot(forward)]})
        return entries
