import json

from mathutils import Vector

ATLAS_SIZE = 2048
UNIT_WIDTH, UNIT_HEIGHT = 512, 170
COLUMNS, ROWS = ATLAS_SIZE // UNIT_WIDTH, ATLAS_SIZE // UNIT_HEIGHT
ACCENTS = {"safe": "#6fcf8a", "science": "#4fd6c8", "crew": "#d8a040", "access": "#8ab8ff", "medical": "#e05a4a"}
UP = Vector((0, 0, 1))


class SignAtlas:
    def __init__(self):
        self.taken = set()
        self.entries = []

    def allocate(self, width_units, height_units):
        for row in range(ROWS - height_units + 1):
            for column in range(COLUMNS - width_units + 1):
                cells = {(column + dx, row + dy) for dx in range(width_units) for dy in range(height_units)}
                if not cells & self.taken:
                    self.taken |= cells
                    return column, row
        raise ValueError("sign atlas is full")

    def add(self, kind, accent, items, code="", width_units=1):
        column, row = self.allocate(width_units, 1)
        self.entries.append({"kind": kind, "accent": ACCENTS[accent], "items": items, "code": code,
                             "x": column * UNIT_WIDTH, "y": row * UNIT_HEIGHT,
                             "width": width_units * UNIT_WIDTH, "height": UNIT_HEIGHT})
        u0, u1 = column * UNIT_WIDTH / ATLAS_SIZE, (column + width_units) * UNIT_WIDTH / ATLAS_SIZE
        v1 = 1 - row * UNIT_HEIGHT / ATLAS_SIZE
        v0 = 1 - (row + 1) * UNIT_HEIGHT / ATLAS_SIZE
        return u0, v0, u1, v1

    def write(self, path):
        with open(path, "w", encoding="utf-8") as handle:
            json.dump({"size": ATLAS_SIZE, "signs": self.entries}, handle, indent=1)


def sign_face(mesh, center, normal, width, height, uv_rect, key="sign"):
    normal = Vector(normal).normalized()
    right = UP.cross(normal).normalized()
    u0, v0, u1, v1 = uv_rect
    corners = [center - right * width / 2 - UP * height / 2, center + right * width / 2 - UP * height / 2,
               center + right * width / 2 + UP * height / 2, center - right * width / 2 + UP * height / 2]
    mesh.add(corners, [(0, 1, 2, 3)], key, uvs=[(u0, v0), (u1, v0), (u1, v1), (u0, v1)])


def blade_sign(detail, signs, atlas, wall_point, outward, along, label, code, accent, z_center, reach=0.62, height=0.2, key="sign"):
    uv = atlas.add("blade", accent, [[label, ""]], code)
    outward, along = Vector(outward).normalized(), Vector(along).normalized()
    middle = Vector(wall_point) + outward * (reach / 2 + 0.02) + UP * z_center
    half = along * 0.022
    corner = middle - outward * (reach / 2 + 0.02) - along * 0.022 - UP * (height / 2 + 0.02)
    detail.obox(corner, outward, along, UP, (reach + 0.04, 0.044, height + 0.04), "bracket")
    for direction in (1, -1):
        sign_face(signs, middle + half * direction * 1.05, along * direction, reach, height, uv, key)


def hanging_sign(detail, signs, atlas, center, across, items_by_normal, accent, width=1.8, height=0.3, ceiling=2.7):
    across = Vector(across).normalized()
    facing = UP.cross(across).normalized()
    center = Vector(center)
    corner = center - across * (width / 2 + 0.03) - facing * 0.025 - UP * (height / 2 + 0.03)
    detail.obox(corner, across, facing, UP, (width + 0.06, 0.05, height + 0.06), "bracket")
    for offset in (-width * 0.35, width * 0.35):
        rod = center + across * offset + UP * (height / 2 + 0.03)
        detail.box(rod.x - 0.015, rod.y - 0.015, rod.z, rod.x + 0.015, rod.y + 0.015, ceiling, "rail")
    for normal_sign, items in items_by_normal:
        uv = atlas.add("hanging", accent, items, width_units=2)
        sign_face(signs, center + facing * normal_sign * 0.027, facing * normal_sign, width, height, uv)
