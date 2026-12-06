from mathutils import Vector

from screen_layout import uv_rect
from ship_soft import UP, band, cap, rounded_bar, rounded_profile


def screen_face(mesh, center, toward_user, half_width, half_height, screen_name):
    right = (-toward_user).cross(UP).normalized()
    corners = [center - right * half_width - UP * half_height, center + right * half_width - UP * half_height,
               center + right * half_width + UP * half_height, center - right * half_width + UP * half_height]
    u0, v0, u1, v1 = uv_rect(screen_name)
    mesh.add(corners, [(0, 1, 2, 3)], "terminal", uvs=[(u0, v0), (u1, v0), (u1, v1), (u0, v1)])


def crt_monitor(mesh, screen_center, toward_user, screen_name, width=0.52, height=0.4, depth=0.42, housing="housing"):
    toward_user = Vector(toward_user).normalized()
    right = (-toward_user).cross(UP).normalized()
    screen_center = Vector(screen_center)

    def ring(ring_width, ring_height, radius, depth_offset, rise=0.0):
        return [screen_center + right * a + UP * (z + rise) + toward_user * depth_offset
                for a, z in rounded_profile(ring_width, ring_height, radius, steps=3)]

    front = ring(width + 0.12, height + 0.12, 0.07, 0.0)
    back = ring((width + 0.12) * 0.62, (height + 0.12) * 0.7, 0.05, -depth, 0.03)
    opening, recess = ring(width, height, 0.05, -0.006), ring(width - 0.01, height - 0.01, 0.05, -0.035)
    outward = lambda point: point - (screen_center + toward_user * (point - screen_center).dot(toward_user))
    band(mesh, front, back, housing, outward, smooth=False)
    cap(mesh, back, housing, -toward_user)
    band(mesh, front, opening, housing, lambda point: toward_user, smooth=False)
    band(mesh, opening, recess, "wall_dark", lambda point: -outward(point))
    screen_face(mesh, screen_center - toward_user * 0.034, toward_user, (width - 0.01) / 2, (height - 0.01) / 2, screen_name)


def key_grid(mesh, origin, along, up_slope, normal, columns, rows, pitch):
    for row in range(rows):
        for column in range(columns):
            key = "key_red" if column in (0, columns - 1) and row < 2 else "key"
            center = origin + along * (column + 0.5) * pitch + up_slope * (row + 0.5) * pitch + normal * 0.008
            corners = [center + (along * su + up_slope * sv) * pitch * 0.38 for su, sv in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
            cap(mesh, corners, key, normal)


def terminal(mesh, fixtures, wall_point, toward_user, main_screen, side_screens=(), width=1.5):
    toward_user = Vector(toward_user).normalized()
    right = (-toward_user).cross(UP).normalized()
    base = Vector(wall_point)
    fixtures.solid(base - right * (width / 2), right, toward_user, UP, (width, 0.66, 0.92))
    rounded_bar(mesh, base, UP, 0.78, right, toward_user, width, 0.66, "console", radius=0.06)
    rounded_bar(mesh, base + UP * 0.78, UP, 0.14, right, toward_user, 0.5, 0.36, "console", radius=0.04)
    deck_front = base + toward_user * 0.64 + UP * 0.78
    slope = (-toward_user * 0.2 + UP * 0.04)
    normal = right.cross(slope).normalized()
    if normal.z < 0:
        normal = -normal
    left_edge = deck_front - right * 0.36
    cap(mesh, [left_edge, left_edge + right * 0.72, left_edge + right * 0.72 + slope, left_edge + slope], "housing", normal)
    cap(mesh, [left_edge, left_edge - UP * 0.02, left_edge - UP * 0.02 + right * 0.72, left_edge + right * 0.72], "housing", toward_user)
    key_grid(mesh, left_edge + right * 0.03 + slope.normalized() * 0.01, right, slope.normalized(), normal, 15, 4, 0.044)
    crt_monitor(mesh, base + toward_user * 0.43 + UP * 1.17, toward_user, main_screen)
    for direction, screen in zip((-1, 1), side_screens):
        panel_center = base + right * direction * (width / 2 - 0.19) + UP * 1.12
        rounded_bar(mesh, panel_center - UP * 0.34, UP, 0.64, right, toward_user, 0.32, 0.3, "console", radius=0.05)
        face = panel_center + toward_user * 0.302
        screen_face(mesh, face + UP * 0.08, toward_user, 0.13, 0.0975, screen)
        for k in range(3):
            lamp = face - UP * 0.15 + right * (k - 1) * 0.07
            target = mesh.blink[(direction + 1) // 2] if k == 1 else mesh
            cap(target, [lamp + (right * su + UP * sv) * 0.022 for su, sv in ((-1, -1), (1, -1), (1, 1), (-1, 1))],
                ("ind_amber", "ind_blue", "ind_amber")[k], toward_user)
