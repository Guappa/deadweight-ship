import math

from mathutils import Vector

from ship_furniture import wall_lamp
from ship_fixtures import TABLE_SLAB
from ship_lighting import POD_LIGHT
from rust_layout import uv_rect
from ship_props import LOCAL_ALONG, LOCAL_FORWARD, ORIGIN
from ship_rust import DECAL_LIFT, decal
from ship_soft import UP, band, cap, loft, rounded_bar
from ship_terminal import crt_monitor, screen_face

LAMP_KEYS = ("ind_red", "ind_amber", "ind_green", "ind_blue", "ind_white", "ind_amber", "ind_red")
COCKPIT_FLOOR = 0.45
COCKPIT_CEILING = 3.2
SEAT_WIDTH, SEAT_HEIGHT = 0.7, 0.52
SEATS = (("Pilot Starboard", (86.0, 8.6), (1, 0), COCKPIT_FLOOR), ("Pilot Port", (86.0, 11.4), (1, 0), COCKPIT_FLOOR),
         ("Station Starboard Aft", (77.9, 4.7), (0, -1), 0.0), ("Station Starboard Fore", (79.5, 4.7), (0, -1), 0.0),
         ("Station Port Aft", (78.3, 15.3), (0, 1), 0.0), ("Station Port Fore", (79.9, 15.3), (0, 1), 0.0))
PANEL_TRIM, PANEL_RIM = 0.022, 0.012
PLATE_RISE, LAMP_RISE = 0.005, 0.004
# printed marks sit clear of the z-fight scan's 1.2 mm tolerance so they never flicker against what they are printed on
PRINT_LIFT = 0.0015
LAMP_SIZE = (0.032, 0.024)
# about one lamp in nine blinks; the rest hold steady, as a real board mostly does
BLINK_SHARE = 9
CONTROL_SHARE = 5
# a desk monitor's bezel (0.56 m wide, front 0.42 m forward of the slope's back edge) plus a few centimetres of margin
MONITOR_HALF_WIDTH, MONITOR_REACH = 0.31, 0.45
POD_RING_APOTHEM, POD_RING_BOTTOM, POD_RING_TOP = 0.7, 2.15, 2.6
POD_DRUM_RADIUS, POD_DRUM_BOTTOM = 1.05, 2.65
POD_SCREENS = ("sweep", "nav", "schematic", "readout")
HOLO_RADIUS, HOLO_SIDES, HOLO_BODY_TOP, HOLO_TOP = 0.72, 20, 0.885, 0.905
HOLO_SCOPE_RADIUS, HOLO_SCOPE_Z, HOLO_GRID_PITCH = 0.62, 0.8875, 0.16
# the centre of one of the table's facets, so the runs down its side lie flat on it
BLOOD_SPILL_ANGLE = math.radians(-135)


def scramble(*values):
    result = 2166136261
    for value in values:
        result = ((result ^ (value & 0xFFFFFFFF)) * 16777619) & 0xFFFFFFFF
    return result


def quad(mesh, center, u, v, half_u, half_v, key, facing):
    cap(mesh, [center - u * half_u - v * half_v, center + u * half_u - v * half_v,
               center + u * half_u + v * half_v, center - u * half_u + v * half_v], key, facing)


def panel_frame(mesh, origin, u, v, normal, width, height):
    for start, run, length, thickness in ((origin - u * PANEL_TRIM - v * PANEL_TRIM, u, width + 2 * PANEL_TRIM, v),
                                          (origin - u * PANEL_TRIM + v * height, u, width + 2 * PANEL_TRIM, v),
                                          (origin - u * PANEL_TRIM, v, height, u), (origin + u * width, v, height, u)):
        mesh.obox(start, run, thickness, normal, (length, PANEL_TRIM, PANEL_RIM), "panel_trim")


def block_controls(mesh, corner, u, v, normal, block, roll):
    switches = 2 + roll % 4
    for index in range(switches):
        base = corner + u * (0.04 + index * 0.05) + v * (block[1] * 0.42) + normal * PLATE_RISE
        mesh.obox(base - u * 0.012 - v * 0.02, u, v, normal, (0.024, 0.04, 0.003), "panel_trim")
        tilt = v if (roll >> index) & 1 else -v
        mesh.cylinder(base, base + normal * 0.03 + tilt * 0.012, 0.0045, "toggle", sides=6)
    for index in range(2):
        knob = corner + u * (block[0] - 0.05 - index * 0.07) + v * (block[1] * 0.42) + normal * PLATE_RISE
        mesh.cylinder(knob, knob + normal * 0.022, 0.026, "knob", sides=12)
        pointer = knob + normal * (0.022 + PRINT_LIFT)
        quad(mesh, pointer + v * 0.012, u, v, 0.003, 0.011, "legend", normal)


# keep_out lists (u_start, u_end, v_from) spans in panel space where something stands over the board (a monitor's foot);
# nothing is mounted there.
def lamp_panel(mesh, origin, u, v, normal, width, height, seed, block=(0.42, 0.26), pitch=0.07, keep_out=()):
    u, v, normal, origin = Vector(u).normalized(), Vector(v).normalized(), Vector(normal).normalized(), Vector(origin)
    columns, rows = int(width // (block[0] + 0.06)), int(height // (block[1] + 0.06))
    used_width, used_height = columns * (block[0] + 0.06), rows * (block[1] + 0.06)
    centring = (width - used_width) / 2
    origin = origin + u * centring
    covered = lambda local_u, local_v: any(u0 <= local_u + centring <= u1 and local_v >= v0 for u0, u1, v0 in keep_out)
    panel_frame(mesh, origin, u, v, normal, used_width, used_height)
    for block_column in range(columns):
        for block_row in range(rows):
            block_u, block_v = block_column * (block[0] + 0.06) + 0.03, block_row * (block[1] + 0.06) + 0.03
            if covered(block_u + block[0] / 2, block_v + block[1] / 2):
                continue
            corner = origin + u * block_u + v * block_v
            mesh.obox(corner, u, v, normal, (block[0], block[1], PLATE_RISE), "panel_face")
            block_roll = scramble(seed, block_column, block_row)
            legend = block[0] * (0.35 + 0.4 * ((block_roll >> 5) % 5) / 4)
            if not any(covered(block_u + 0.03 + side * legend, block_v + block[1] - 0.025) for side in (0, 1)):
                quad(mesh, corner + u * (0.03 + legend / 2) + v * (block[1] - 0.025) + normal * (PLATE_RISE + PRINT_LIFT), u, v,
                     legend / 2, 0.006, "legend", normal)
            if block_roll % CONTROL_SHARE == 0 and not any(covered(block_u + side * block[0], block_v + block[1] * 0.42)
                                                           for side in (0, 1)):
                block_controls(mesh, corner, u, v, normal, block, block_roll >> 3)
                continue
            dominant = LAMP_KEYS[block_roll % len(LAMP_KEYS)]
            lit_rows = 1 + block_roll % 3
            for j in range(min(lit_rows, int((block[1] - 0.04) // pitch))):
                for i in range(int(block[0] // pitch)):
                    lamp_u, lamp_v = pitch * (i + 0.5) + 0.01, pitch * (j + 0.6) + 0.01
                    if covered(block_u + lamp_u, block_v + lamp_v):
                        continue
                    roll = scramble(seed, block_column, block_row, i, j)
                    key = dominant if roll % 5 else LAMP_KEYS[(roll // 5) % len(LAMP_KEYS)]
                    center = corner + u * lamp_u + v * lamp_v
                    target = mesh.blink[(roll // 7) % len(mesh.blink)] if (roll // 3) % BLINK_SHARE == 0 else mesh
                    target.obox(center - u * LAMP_SIZE[0] / 2 - v * LAMP_SIZE[1] / 2 + normal * PLATE_RISE, u, v, normal,
                                (LAMP_SIZE[0], LAMP_SIZE[1], LAMP_RISE), key)


def wedge(mesh, start, along, length, back, profile, key):
    start, along, back = Vector(start), Vector(along).normalized(), Vector(back).normalized()
    ring = lambda base: [base + back * b + UP * z for b, z in profile]
    near, far = ring(start), ring(start + along * length)
    middle = sum(near, Vector()) / len(near)
    band(mesh, near, far, key, lambda point: point - (middle + along * (point - start).dot(along)), smooth=False)
    cap(mesh, near, key, -along)
    cap(mesh, far, key, along)


def console(mesh, fixtures, front_start, along, length, toward_user, depth, height, rise, seed, screens=()):
    front_start, along, toward_user = Vector(front_start), Vector(along).normalized(), Vector(toward_user).normalized()
    back = -toward_user
    rounded_bar(mesh, front_start + back * (depth / 2), along, length, back, UP, depth, height, "console", radius=0.06)
    profile = [(0.04, height), (depth - 0.04, height), (depth - 0.04, height + rise), (0.04, height + 0.03)]
    wedge(mesh, front_start + along * 0.03, along, length - 0.06, back, profile, "console")
    slope = (back * (depth - 0.08) + UP * (rise - 0.03))
    normal = along.cross(slope).normalized()
    if normal.z < 0:
        normal = -normal
    slope_start = front_start + back * 0.04 + UP * (height + 0.03)
    panel_origin = slope_start + along * 0.08 + slope.normalized() * 0.05 + normal * 0.001
    run = depth - 0.08
    under_monitor = (run - MONITOR_REACH) / run * slope.length - 0.05
    keep_out = [(offset - 0.08 - MONITOR_HALF_WIDTH, offset - 0.08 + MONITOR_HALF_WIDTH, under_monitor) for offset, _ in screens]
    lamp_panel(mesh, panel_origin, along, slope, normal, length - 0.16, slope.length - 0.1, seed, keep_out=keep_out)
    for offset, screen_name in screens:
        base = front_start + along * offset + back * (depth - 0.04) + UP * (height + 0.03)
        rounded_bar(mesh, base, UP, rise + 0.05, along, toward_user, 0.4, 0.3, "console", radius=0.04)
        crt_monitor(mesh, base + toward_user * 0.42 + UP * (rise + 0.27), toward_user, screen_name, width=0.44, height=0.33, depth=0.38)
    fixtures.solid(front_start, along, back, UP, (length, depth, height + rise))


def seat(mesh, fixtures, name, position, facing, floor_z, exit_point=None):
    forward = Vector((facing[0], facing[1], 0)).normalized()
    side = UP.cross(forward).normalized()
    base = Vector((position[0], position[1], floor_z))
    fixtures.seat(name, base + UP * SEAT_HEIGHT, forward, floor_z, exit_point)
    fixtures.solid(base - forward * 0.3 - side * (SEAT_WIDTH / 2 + 0.1), forward, side, UP, (0.58, SEAT_WIDTH + 0.2, SEAT_HEIGHT))
    fixtures.solid(base - forward * 0.42 - side * (SEAT_WIDTH / 2 + 0.02), forward, side, UP, (0.14, SEAT_WIDTH + 0.04, 1.7))
    half = SEAT_WIDTH / 2
    mesh.cylinder(base, base + UP * 0.4, 0.09, "console", sides=12)
    rounded_bar(mesh, base - forward * 0.28 + UP * (SEAT_HEIGHT - 0.14), forward, 0.56, side, UP, SEAT_WIDTH, 0.14, "seat", radius=0.05)
    back_plane = base - forward * 0.3
    rounded_bar(mesh, back_plane + UP * 0.45, UP, 0.98, side, -forward, SEAT_WIDTH + 0.04, 0.1, "seat", radius=0.05)
    rounded_bar(mesh, back_plane + UP * 1.43, UP, 0.28, side, -forward, 0.46, 0.1, "seat", radius=0.05)
    for k in range(4):
        rounded_bar(mesh, back_plane - side * (half - 0.02) + UP * (0.64 + k * 0.23), side, SEAT_WIDTH - 0.04, UP, forward,
                    0.21, 0.13, "seat", radius=0.06)
    rounded_bar(mesh, back_plane - side * 0.21 + UP * 1.56, side, 0.42, UP, forward, 0.24, 0.14, "seat", radius=0.07)
    for direction in (1, -1):
        arm = base + side * direction * (half + 0.06)
        rounded_bar(mesh, arm - forward * 0.3 + UP * 0.68, forward, 0.46, side, UP, 0.08, 0.07, "console", radius=0.03)
        mesh.cylinder(arm + forward * 0.08 + UP * (SEAT_HEIGHT - 0.04), arm + forward * 0.08 + UP * 0.68, 0.025, "console", sides=8)


# Hangs from the ceiling with its low edge at the origin; depth runs along local x (either sign) up to the high edge.
def overhead_panel(mesh, depth, low_z, high_z, width, seed):
    slope = Vector((depth, 0, high_z - low_z))
    across = Vector((0, 1, 0))
    thickness = Vector((-slope.z, 0, slope.x)).normalized()
    if thickness.z < 0:
        thickness = -thickness
    inward = 1 if depth > 0 else -1
    origin = Vector((0, 0, low_z))
    mesh.obox(origin, across, slope, thickness, (width, slope.length, 0.08), "console")
    lamp_panel(mesh, origin + across * 0.1 + slope.normalized() * 0.08 - thickness * 0.002, across, slope, -thickness,
               width - 0.2, slope.length - 0.2, seed)
    for y in (0.15, width - 0.15):
        mesh.cylinder(Vector((inward * 0.05, y, low_z + 0.05)), Vector((inward * 0.05, y, 3.25)), 0.02, "rail", sides=8)
        mesh.cylinder(Vector((inward * 0.25, y - 0.06, low_z + 0.12)), Vector((-inward * 0.35, y - 0.06, 3.25)), 0.028, "pipe_dark", sides=8)
        mesh.cylinder(Vector((inward * 0.35, y + 0.06, low_z + 0.16)), Vector((-inward * 0.2, y + 0.06, 3.25)), 0.022, "pipe", sides=8)


def rack(mesh, fixtures, origin, inward, width, seed):
    origin, inward = Vector(origin), Vector(inward).normalized()
    across = Vector((-inward.y, inward.x, 0))
    rounded_bar(mesh, origin, UP, 2.35, across, inward, width, 0.62, "console", radius=0.08)
    front = origin + inward * 0.623
    for k in range(7):
        quad(mesh, front + UP * (0.25 + k * 0.08), across, UP, width / 2 - 0.15, 0.022, "panel_trim", inward)
    lamp_panel(mesh, front - across * (width / 2 - 0.12) + UP * 0.95 + inward * 0.001, across, UP, inward, width - 0.24, 0.75, seed)
    for offset, screen_name in ((-0.42, "readout"), (0.42, "power")):
        screen_face(mesh, front + across * offset + UP * 1.98 + inward * 0.003, inward, 0.3, 0.225, screen_name)
    fixtures.solid(origin - across * (width / 2), across, inward, UP, (width, 0.62, 2.35))


def holo_ring(radius, z):
    return [radial(2 * math.pi * k / HOLO_SIDES) * radius + UP * z for k in range(HOLO_SIDES)]


def holo_apothem(radius):
    return radius * math.cos(math.pi / HOLO_SIDES)


# A round table with a raised rim around a recessed radar scope: dark glass ruled with a glowing square grid and a few
# contacts on it.
def holotable(mesh, fixtures):
    mesh.cylinder(ORIGIN, UP * HOLO_BODY_TOP, HOLO_RADIUS, "console", sides=HOLO_SIDES)
    cap(mesh, holo_ring(HOLO_SCOPE_RADIUS, HOLO_SCOPE_Z), "panel_face", UP)
    section = [(HOLO_RADIUS, HOLO_BODY_TOP), (HOLO_RADIUS, HOLO_TOP), (HOLO_SCOPE_RADIUS, HOLO_TOP),
               (HOLO_SCOPE_RADIUS, HOLO_BODY_TOP)]
    middle_radius, middle_z = (HOLO_RADIUS + HOLO_SCOPE_RADIUS) / 2, (HOLO_BODY_TOP + HOLO_TOP) / 2
    loft(mesh, [holo_ring(radius, z) for radius, z in section], "console",
         lambda point: point - (Vector((point.x, point.y, 0)).normalized() * middle_radius + UP * middle_z), smooth=False)
    reach = holo_apothem(HOLO_SCOPE_RADIUS) - 0.02
    for index in range(-int(reach // HOLO_GRID_PITCH), int(reach // HOLO_GRID_PITCH) + 1):
        offset = index * HOLO_GRID_PITCH
        half_length = math.sqrt(reach ** 2 - offset ** 2)
        half_width = 0.007 if index == 0 else 0.004
        quad(mesh, Vector((offset, 0, HOLO_SCOPE_Z + PRINT_LIFT)), Vector((1, 0, 0)), Vector((0, 1, 0)), half_width, half_length, "crt", UP)
        quad(mesh, Vector((0, offset, HOLO_SCOPE_Z + 2 * PRINT_LIFT)), Vector((1, 0, 0)), Vector((0, 1, 0)), half_length, half_width, "crt", UP)
    for x, y, key in ((0.21, 0.27, "ind_amber"), (-0.33, 0.12, "ind_green"), (0.09, -0.38, "ind_red")):
        quad(mesh, Vector((x, y, HOLO_SCOPE_Z + 3 * PRINT_LIFT)), Vector((1, 0, 0)), Vector((0, 1, 0)), 0.012, 0.012, key, UP)
    fixtures.solid_cylinder(UP * (HOLO_TOP - TABLE_SLAB), HOLO_RADIUS, TABLE_SLAB)


def facet_decal(mesh, out, apothem, bottom, top, half_width, uv):
    side = UP.cross(out)
    base = out * apothem
    decal(mesh, [base - side * half_width + UP * bottom, base + side * half_width + UP * bottom,
                 base + side * half_width + UP * top, base - side * half_width + UP * top], uv)


def flat_decal(mesh, center, along, half_along, half_across, uv):
    across = UP.cross(along)
    decal(mesh, [center - along * half_along - across * half_across, center + along * half_along - across * half_across,
                 center + along * half_along + across * half_across, center - along * half_along + across * half_across], uv)


def band_uv(kind, index, share=0.12):
    u0, v0, u1, v1 = uv_rect(kind, index)
    return u0, v1 - (v1 - v0) * share, u1, v1


# Blood pooled on the scope, spilled over the rim and run down the table's side into a pool on the floor; laid over a
# holotable placed at the same spot, along one of its facets so the runs lie flat on it.
def holotable_blood(mesh, fixtures):
    out = radial(BLOOD_SPILL_ANGLE)
    stain = mesh.decal
    flat_decal(stain, out * 0.4 + UP * (HOLO_SCOPE_Z + 3 * PRINT_LIFT + DECAL_LIFT), out, 0.3, 0.22, uv_rect("blood_pool", 0))
    facet_decal(stain, -out, -(holo_apothem(HOLO_SCOPE_RADIUS) - DECAL_LIFT), HOLO_SCOPE_Z, HOLO_TOP, 0.06, band_uv("blood_run", 3))
    flat_decal(stain, out * (HOLO_SCOPE_RADIUS + HOLO_RADIUS) / 2 + UP * (HOLO_TOP + DECAL_LIFT), out,
               (HOLO_RADIUS - HOLO_SCOPE_RADIUS) / 2, 0.09, uv_rect("blood_pool", 1))
    facet_decal(stain, out, holo_apothem(HOLO_RADIUS) + DECAL_LIFT, DECAL_LIFT, HOLO_TOP, 0.08, uv_rect("blood_run", 0))
    neighbour = radial(BLOOD_SPILL_ANGLE - 2 * math.pi / HOLO_SIDES)
    facet_decal(stain, neighbour, holo_apothem(HOLO_RADIUS) + DECAL_LIFT, DECAL_LIFT, HOLO_TOP, 0.06, uv_rect("blood_run", 2))
    flat_decal(stain, out * (holo_apothem(HOLO_RADIUS) + 0.32) + UP * DECAL_LIFT, out, 0.42, 0.32, uv_rect("blood_pool", 1))


def radial(angle):
    return Vector((math.cos(angle), math.sin(angle), 0))


def sagging_cable(mesh, start, end, sag_z, key, segments=10):
    control = (start + end) / 2
    control.z = sag_z
    points = [start * (1 - t) ** 2 + control * 2 * t * (1 - t) + end * t ** 2 for t in (k / segments for k in range(segments + 1))]
    rings = []
    for index, point in enumerate(points):
        tangent = (points[min(index + 1, segments)] - points[max(index - 1, 0)]).normalized()
        side = tangent.cross(UP).normalized()
        lift = side.cross(tangent)
        rings.append([point + (side * math.cos(angle) + lift * math.sin(angle)) * 0.014
                      for angle in (2 * math.pi * k / 6 for k in range(6))])
    nearest = lambda point: min(points, key=lambda candidate: (candidate - point).length)
    loft(mesh, rings, key, lambda point: point - nearest(point))
    cap(mesh, rings[0], key, points[0] - points[1])
    cap(mesh, rings[-1], key, points[-1] - points[-2])


# A ring of eight faces hanging over a table, screens alternating with lamp boards, closed top and bottom.
def screen_ring(mesh, screen_names):
    sides, apothem = 8, POD_RING_APOTHEM
    vertex_radius = apothem / math.cos(math.pi / sides)
    ring = lambda z: [radial(2 * math.pi * (k + 0.5) / sides) * vertex_radius + UP * z for k in range(sides)]
    loft(mesh, [ring(POD_RING_BOTTOM), ring(POD_RING_TOP)], "console", lambda point: Vector((point.x, point.y, 0)), smooth=False)
    cap(mesh, ring(POD_RING_BOTTOM), "panel_trim", -UP)
    cap(mesh, ring(POD_RING_TOP), "panel_trim", UP)
    face_half_width = apothem * math.tan(math.pi / sides)
    screens = iter(screen_names)
    for k in range(sides):
        normal = radial(2 * math.pi * k / sides)
        right = (-normal).cross(UP).normalized()
        center = normal * apothem + UP * (POD_RING_BOTTOM + POD_RING_TOP) / 2
        if k % 2 == 0:
            quad(mesh, center + normal * PRINT_LIFT, right, UP, 0.2, 0.16, "knob", normal)
            screen_face(mesh, center + normal * 2 * PRINT_LIFT, normal, 0.17, 0.13, next(screens))
        else:
            lamp_panel(mesh, center - right * (face_half_width - 0.04) - UP * 0.19 + normal * 0.001, right, UP, normal,
                       2 * face_half_width - 0.08, 0.38, scramble(61, k), block=(0.4, 0.3))


# A round spoked light on the ring's underside, shining down on the table.
def pod_downlight(mesh):
    light_z = POD_RING_BOTTOM - 0.04
    mesh.cylinder(UP * light_z, UP * (POD_RING_BOTTOM + 0.01), 0.42, "panel_trim", sides=32)
    cap(mesh, [radial(2 * math.pi * k / 32) * 0.38 + UP * (light_z - 0.002) for k in range(32)], "ind_white", -UP)
    for k in range(6):
        direction = radial(math.pi * k / 3)
        mesh.obox(direction * 0.05 - direction.cross(UP) * 0.0125 + UP * (light_z - 0.01), direction, direction.cross(UP), UP,
                  (0.33, 0.025, 0.006), "panel_trim")
    mesh.cylinder(UP * (light_z - 0.03), UP * (light_z + 0.005), 0.07, "panel_trim", sides=16)
    mesh.lights.append((UP * (light_z - 0.15), *POD_LIGHT))


# A drum hanging from the ceiling over the holotable, cables sagging from its underside to the screen ring below.
def monitor_pod(mesh, fixtures):
    sides, apothem = 8, POD_RING_APOTHEM
    vertex_radius = apothem / math.cos(math.pi / sides)
    screen_ring(mesh, POD_SCREENS)
    mesh.cylinder(UP * (POD_RING_TOP - 0.02), UP * (POD_DRUM_BOTTOM + 0.02), 0.55, "panel_trim", sides=24)
    mesh.cylinder(UP * (POD_DRUM_BOTTOM - 0.005), UP * (POD_DRUM_BOTTOM + 0.07), POD_DRUM_RADIUS + 0.03, "panel_trim", sides=40)
    mesh.cylinder(UP * POD_DRUM_BOTTOM, UP * (COCKPIT_CEILING + 0.05), POD_DRUM_RADIUS, "housing", sides=40)
    for z in (2.9, 3.08):
        mesh.cylinder(UP * z, UP * (z + 0.02), POD_DRUM_RADIUS + 0.006, "panel_trim", sides=40)
    for k in range(sides):
        angle = 2 * math.pi * (k + 0.5) / sides
        start = radial(angle) * (POD_DRUM_RADIUS - 0.1) + UP * (POD_DRUM_BOTTOM - 0.005)
        end = radial(angle + 0.3) * (vertex_radius - 0.06) + UP * (POD_RING_TOP - 0.03)
        sagging_cable(mesh, start, end, POD_RING_TOP - 0.18, "key_red" if k % 2 == 0 else "knob")
    pod_downlight(mesh)


def throttle_stand(mesh, fixtures):
    mesh.box(-0.25, -0.325, 0.0, 0.25, 0.325, 0.62, "console")
    for x in (-0.12, 0.12):
        mesh.cylinder((x, 0.025, 0.62), (x, 0.075, 0.86), 0.022, "rail", sides=8)
    fixtures.solid_box(-0.25, -0.325, 0.0, 0.25, 0.325, 0.62)


def mullions(mesh, wall_face_x, glass_x, centers_y, bottom, top):
    for y in centers_y:
        rounded_bar(mesh, Vector((glass_x, y, bottom)), UP, top - bottom, Vector((0, 1, 0)), Vector((-1, 0, 0)),
                    0.1, glass_x - wall_face_x + 0.02, "frame", radius=0.04)


def build_cockpit(detail, props):
    mullions(detail, 88.9, 89.31, (9.3, 10.7), COCKPIT_FLOOR + 0.9, COCKPIT_FLOOR + 2.3)
    place, run = props.place, props.place_run
    run("Bridge", "Bridge Helm Console", "HelmConsole", (86.95, 12.3, COCKPIT_FLOOR), (0, -1, 0), 4.6, (-1, 0, 0),
        lambda mesh, fixtures: console(mesh, fixtures, ORIGIN, LOCAL_ALONG, 4.6, LOCAL_FORWARD, 1.45, 0.55, 0.22, 11,
                                       screens=((0.9, "sweep"), (3.7, "nav"))))
    place("Bridge", "Bridge Throttle", "ThrottleStand", (86.625, 10.0, COCKPIT_FLOOR), (-1, 0), throttle_stand)
    run("Bridge", "Bridge Starboard Console", "StationConsoleStarboard", (77.2, 4.0, 0.0), (1, 0, 0), 3.0, (0, 1, 0),
        lambda mesh, fixtures: console(mesh, fixtures, ORIGIN, LOCAL_ALONG, 3.0, LOCAL_FORWARD, 0.8, 0.72, 0.18, 31,
                                       screens=((0.7, "crew"), (2.3, "environment"))))
    run("Bridge", "Bridge Port Console", "StationConsolePort", (80.6, 16.0, 0.0), (-1, 0, 0), 3.0, (0, -1, 0),
        lambda mesh, fixtures: console(mesh, fixtures, ORIGIN, LOCAL_ALONG, 3.0, LOCAL_FORWARD, 0.8, 0.72, 0.18, 37,
                                       screens=((0.7, "cargo"), (2.3, "boot"))))
    for name, position, facing, floor_z in SEATS:
        place("Bridge", f"Bridge Seat {name}", "BridgeSeat", (position[0], position[1], floor_z), facing,
              lambda mesh, fixtures: seat(mesh, fixtures, "Chair", ORIGIN, LOCAL_FORWARD, 0.0))
    place("Bridge", "Bridge Holotable", "Holotable", (79.6, 10.0, 0.0), (0, 1), holotable)
    place("Bridge", "Bridge Holotable Blood", "HolotableBlood", (79.6, 10.0, 0.0), (0, 1), holotable_blood)
    for side, position, facing in (("Starboard", (78.4, 3.1, 2.45), (0, 1)), ("Port", (78.6, 16.9, 2.45), (0, -1))):
        place("Bridge", f"Bridge {side} Wall Lamp", "WallLamp", position, facing, wall_lamp)
    for side, center_y, seed in (("Starboard", 4.4, 41), ("Port", 15.6, 43)):
        place("Bridge", f"Bridge {side} Rack", f"EquipmentRack{side}", (76.1, center_y, 0.0), (1, 0),
              lambda mesh, fixtures, seed=seed: rack(mesh, fixtures, ORIGIN, LOCAL_FORWARD, 1.9, seed))
    place("Bridge", "Bridge Monitor Pod", "MonitorPod", (79.6, 10.0, 0.0), (-1, 0), monitor_pod)
    for name, low_x, depth, low_z, y0, width, seed in (("Overhead Starboard", 87.9, -1.4, 2.6, 7.8, 1.7, 23),
                                                       ("Overhead Port", 87.9, -1.4, 2.6, 10.5, 1.7, 29)):
        place("Bridge", f"Bridge {name}", "Panel" + name.replace(" ", ""), (low_x, y0, 0.0), (0, 1),
              lambda mesh, fixtures, depth=depth, low_z=low_z, width=width, seed=seed: overhead_panel(mesh, depth, low_z, 3.2, width, seed))
