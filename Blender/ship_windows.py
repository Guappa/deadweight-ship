from mathutils import Vector

from ship_soft import band, project_to_rect, rolled_rim, rounded_profile

PORT_STYLES = {
    "porthole": {"center": 1.55, "width": 0.7, "height": 0.7, "radius": 0.35, "bezel": 0.14, "gap": 1.1},
    "porthole_low": {"center": -0.3, "width": 0.7, "height": 0.7, "radius": 0.35, "bezel": 0.14, "gap": 1.1},
    "stadium": {"center": 1.55, "width": 2.0, "height": 1.05, "radius": 0.52, "bezel": 0.17, "gap": 0.55},
    "viewport": {"center": 1.5, "width": 3.2, "height": 1.4, "radius": 0.6, "bezel": 0.24, "gap": 20.0},
    "canopy": {"center": 1.6, "width": 4.2, "height": 1.3, "radius": 0.5, "bezel": 0.26, "gap": 0.4},
}
REVEAL_DEPTH = 0.35
RIM_DEPTH = 0.11
PLUG_GLASS_GAP = 0.02


def port_layout(span_start, span_end, style_name):
    style = PORT_STYLES[style_name]
    pitch = style["width"] + 2 * style["bezel"] + style["gap"]
    count = max(1, int((span_end - span_start + style["gap"]) // pitch))
    middle = (span_start + span_end) / 2
    return [middle + (k - (count - 1) / 2) * pitch for k in range(count)]


def port_hole(center_a, style_name):
    style = PORT_STYLES[style_name]
    half_w = style["width"] / 2 + style["bezel"] + 0.04
    half_h = style["height"] / 2 + style["bezel"] + 0.04
    return center_a - half_w, center_a + half_w, style["center"] - half_h, style["center"] + half_h


def build_port(structure, detail, glass, collision, origin, u, v, skin, center_a, floor_z, style_name, wall_key):
    style = PORT_STYLES[style_name]
    w = Vector((0, 0, 1))
    center = origin + u * center_a + w * (floor_z + style["center"])
    inner_face = skin / 2
    back = -(skin / 2 + REVEAL_DEPTH)

    def ring(offset, depth):
        profile = rounded_profile(style["width"] + 2 * offset, style["height"] + 2 * offset, style["radius"] + offset)
        return [center + u * a + w * z + v * depth for a, z in profile]

    def ray_to_rect(depth, half_w, half_h):
        width, height = style["width"] + 2 * style["bezel"], style["height"] + 2 * style["bezel"]
        radius = min(style["radius"] + style["bezel"], width / 2, height / 2)
        core_a, core_z = width / 2 - radius, height / 2 - radius
        profile = rounded_profile(width, height, style["radius"] + style["bezel"])
        return [center + u * a + w * z + v * depth
                for a, z in project_to_rect(profile, (-core_a, core_a, -core_z, core_z), (-half_w, half_w, -half_h, half_h))]

    toward_axis = lambda point: (center + v * (point - center).dot(v)) - point
    facing_room = lambda point: v
    band(structure, ring(0.0, back), ring(0.0, inner_face), "wall_dark", toward_axis)
    rolled_rim(detail, lambda offset, depth: ring(offset, inner_face + depth), style["bezel"], RIM_DEPTH, "frame", v)
    plate_inner = ring(style["bezel"], inner_face)
    half_w = style["width"] / 2 + style["bezel"] + 0.04
    half_h = style["height"] / 2 + style["bezel"] + 0.04
    band(detail, plate_inner, ray_to_rect(inner_face, half_w, half_h), wall_key, facing_room, smooth=False)
    pane = ring(0.0, back + 0.04)
    if (pane[1] - pane[0]).cross(pane[2] - pane[0]).dot(v) < 0:
        pane.reverse()
    glass.add(pane, [tuple(range(len(pane)))], "glass")
    # the reveal behind the frame is a deep shelf a teleport can land on and wedge a player into: fill the wall's whole hole
    # up to the glass, flush with the wall face, so to a teleport the wall is flat there
    plug_back = back + PLUG_GLASS_GAP
    collision.obox(center - u * half_w - w * half_h + v * plug_back, u, v, w, (2 * half_w, inner_face - plug_back, 2 * half_h), "collider")
