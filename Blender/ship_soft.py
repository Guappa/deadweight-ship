import math

from mathutils import Vector

UP = Vector((0, 0, 1))
# a bar's closed base sits this far inside it, plus a share of its depth, so bars of different depths resting on the same
# surface never put their bases in one plane
BASE_INSET, BASE_INSET_SHARE = 0.002, 0.01


def arc(center_a, center_z, radius, start_degrees, end_degrees, steps):
    return [(center_a + math.cos(math.radians(angle)) * radius, center_z + math.sin(math.radians(angle)) * radius)
            for angle in (start_degrees + (end_degrees - start_degrees) * k / steps for k in range(steps + 1))]


def dedupe(points):
    result = []
    for point in points:
        if not result or math.dist(point, result[-1]) > 1e-6:
            result.append(point)
    return result


def rounded_profile(width, height, radius, steps=8):
    half_w, half_h = width / 2, height / 2
    radius = min(radius, half_w, half_h)
    corners = ((half_w - radius, half_h - radius, 0), (-half_w + radius, half_h - radius, 90),
               (-half_w + radius, -half_h + radius, 180), (half_w - radius, -half_h + radius, 270))
    points = []
    for center_a, center_z, start in corners:
        points += arc(center_a, center_z, radius, start, start + 90, steps)[:-1]
    return points


def arch_profile(width, height, radius, steps=6):
    half = width / 2
    radius = min(radius, half, height)
    right = arc(half - radius, height - radius, radius, 0, 90, steps)
    left = arc(-half + radius, height - radius, radius, 90, 180, steps)
    return dedupe([(half, 0.0)] + right + left + [(-half, 0.0)])


def project_to_rect(points, core, outer):
    core_a0, core_a1, core_z0, core_z1 = core
    outer_a0, outer_a1, outer_z0, outer_z1 = outer
    result = []
    for a, z in points:
        center_a, center_z = min(max(a, core_a0), core_a1), min(max(z, core_z0), core_z1)
        da, dz = a - center_a, z - center_z
        hits = []
        if da > 1e-9:
            hits.append((outer_a1 - center_a) / da)
        if da < -1e-9:
            hits.append((outer_a0 - center_a) / da)
        if dz > 1e-9:
            hits.append((outer_z1 - center_z) / dz)
        if dz < -1e-9:
            hits.append((outer_z0 - center_z) / dz)
        t = min(hits)
        result.append((center_a + da * t, center_z + dz * t))
    return result


def resample_closed(points, count):
    vectors = [Vector(point) for point in points]
    total_points = len(vectors)
    lengths = [(vectors[(i + 1) % total_points] - vectors[i]).length for i in range(total_points)]
    total = sum(lengths)
    result, segment, walked = [], 0, 0.0
    for k in range(count):
        target = total * k / count
        while segment < total_points - 1 and walked + lengths[segment] < target:
            walked += lengths[segment]
            segment += 1
        t = (target - walked) / lengths[segment]
        result.append(tuple(vectors[segment].lerp(vectors[(segment + 1) % total_points], t)))
    return result


def band(mesh, ring_a, ring_b, key, toward, closed=True, smooth=True):
    loft(mesh, [ring_a, ring_b], key, toward, closed, smooth)


def loft(mesh, rings, key, toward, closed=True, smooth=True):
    count = len(rings[0])
    spans = count if closed else count - 1
    verts = [point for ring in rings for point in ring]
    quads = [(row * count + i, row * count + (i + 1) % count, (row + 1) * count + (i + 1) % count, (row + 1) * count + i)
             for row in range(len(rings) - 1) for i in range(spans)]
    votes = 0.0
    for quad in quads:
        points = [verts[i] for i in quad]
        normal = (points[1] - points[0]).cross(points[2] - points[0])
        votes += normal.dot(toward(sum(points, Vector()) / 4))
    if votes < 0:
        quads = [tuple(reversed(quad)) for quad in quads]
    keys = [key(i % spans) for i in range(len(quads))] if callable(key) else key
    mesh.add(verts, quads, keys, smooth=smooth)


def rolled_rim(mesh, ring_at, bezel, height, key, facing, closed=True, steps=6):
    rings = [ring_at(bezel / 2 - bezel / 2 * math.cos(math.pi * k / steps), height * math.sin(math.pi * k / steps))
             for k in range(steps + 1)]
    loft(mesh, rings, key, lambda point: facing, closed)


def cap(mesh, ring, key, facing):
    ring = list(ring)
    normal = (ring[1] - ring[0]).cross(ring[2] - ring[0])
    if normal.dot(facing) < 0:
        ring.reverse()
    mesh.add(ring, [tuple(range(len(ring)))], key)


def rounded_bar(mesh, start, axis, length, side, out, width, depth, key, radius=None, steps=3):
    start, axis, side, out = Vector(start), Vector(axis).normalized(), Vector(side).normalized(), Vector(out).normalized()
    radius = min(radius if radius is not None else depth * 0.6, width / 2, depth)
    profile = dedupe([(-width / 2, 0.0)] + arc(-width / 2 + radius, depth - radius, radius, 180, 90, steps)
                     + arc(width / 2 - radius, depth - radius, radius, 90, 0, steps) + [(width / 2, 0.0)])
    ring = lambda base: [base + side * s + out * d for s, d in profile]
    near, far = ring(start), ring(start + axis * length)
    spine = lambda point: start + axis * (point - start).dot(axis) + out * (depth * 0.3)
    band(mesh, near, far, key, lambda point: point - spine(point), closed=False)
    cap(mesh, near, key, -axis)
    cap(mesh, far, key, axis)
    # the flat base is closed too, a hair inside the bar so it never lies flush with what the bar rests on: a bar seen from
    # behind (a chair back, a seat's underside) is otherwise see-through
    inset = out * (BASE_INSET + depth * BASE_INSET_SHARE)
    cap(mesh, [near[0] + inset, near[-1] + inset, far[-1] + inset, far[0] + inset], key, -out)


def cove(mesh, inner_rect, z_top, radius, key, steps=5):
    x0, y0, x1, y1 = inner_rect
    profile = arc(radius, radius, radius, 180, 270, steps)
    for a, b, inward in (((x0, y0), (x1, y0), (0, 1)), ((x1, y1), (x0, y1), (0, -1)),
                         ((x0, y1), (x0, y0), (1, 0)), ((x1, y0), (x1, y1), (-1, 0))):
        inward = Vector((inward[0], inward[1], 0))
        ring = lambda corner: [Vector((corner[0], corner[1], z_top)) + inward * s - UP * d for s, d in profile]
        band(mesh, ring(a), ring(b), key, lambda point, inward=inward: inward - UP, closed=False)


def axis_toward(center, inward):
    return lambda point: center + inward * (point - center).dot(inward) - point


def rounded_doorway(structure, detail, base, u, inward, width, height, wall_depth, bezel, radius,
                    tunnel_key, frame_key, steps=8):
    width, height = width - 0.024, height - 0.012

    def ring(offset, depth):
        return [base + u * a + UP * z + inward * depth for a, z in
                arch_profile(width + 2 * offset, height + offset, radius + offset, steps)]

    band(structure, ring(0.0, -wall_depth), ring(0.0, 0.0), tunnel_key, axis_toward(base + UP * (height * 0.5), inward), closed=False)
    rolled_rim(detail, ring, bezel, 0.12, frame_key, inward, closed=False)


def arch_rib(mesh, origin, along, across, clear_width, clear_height, depth, thickness, radius, key, roll=0.05, steps=8):
    origin, along, across = Vector(origin), Vector(along).normalized(), Vector(across).normalized()
    inner_width, inner_height = clear_width - 2 * depth, clear_height - depth
    half_outer = clear_width / 2

    def profile(offset):
        return arch_profile(inner_width + 2 * offset, inner_height + offset, radius + offset, steps)

    def to_outer(offset):
        half, height, corner = inner_width / 2 + offset, inner_height + offset, radius + offset
        return project_to_rect(profile(offset), (-(half - corner), half - corner, 0.0, height - corner),
                               (-half_outer, half_outer, 0.0, clear_height))

    def place(points, position):
        return [origin + along * position + across * a + UP * z for a, z in points]

    toward_axis = axis_toward(origin + UP * (inner_height * 0.5), along)
    half = thickness / 2
    soffit_front, soffit_back = place(profile(0.0), -half + roll), place(profile(0.0), half - roll)
    edge_front, edge_back = place(profile(roll), -half), place(profile(roll), half)
    band(mesh, soffit_front, soffit_back, key, toward_axis, closed=False)
    band(mesh, edge_front, soffit_front, key, lambda point: toward_axis(point).normalized() - along, closed=False)
    band(mesh, soffit_back, edge_back, key, lambda point: toward_axis(point).normalized() + along, closed=False)
    band(mesh, edge_front, place(to_outer(roll), -half), key, lambda point: -along, closed=False, smooth=False)
    band(mesh, edge_back, place(to_outer(roll), half), key, lambda point: along, closed=False, smooth=False)


def hatch(mesh, center, u, inward, width, height, radius, bezel=0.24, stripes=24, steps=8):
    center, u, inward = Vector(center), Vector(u).normalized(), Vector(inward).normalized()
    samples = stripes * 4

    def ring(offset, depth):
        profile = rounded_profile(width + 2 * offset, height + 2 * offset, radius + offset, steps)
        return [center + u * a + UP * z + inward * depth for a, z in resample_closed(profile, samples)]

    toward_axis = axis_toward(center, inward)
    radial = lambda point: -toward_axis(point).normalized()
    slab = ring(0.0, 0.04)
    cap(mesh, slab, "wall_dark", inward)
    band(mesh, slab, ring(0.0, 0.16), "wall_dark", toward_axis)
    band(mesh, ring(0.0, 0.16), ring(0.05, 0.22), "frame", lambda point: toward_axis(point).normalized() + inward)
    band(mesh, ring(0.05, 0.22), ring(bezel * 0.7, 0.22), lambda index: "hazard" if (index // 4) % 2 == 0 else "hazard_dark",
         lambda point: inward, smooth=False)
    band(mesh, ring(bezel * 0.7, 0.22), ring(bezel, 0.06), "frame", lambda point: inward + radial(point))
    band(mesh, ring(bezel, 0.06), ring(bezel, 0.0), "frame", radial)


def arc_sweep(mesh, center, start_angle, end_angle, steps, profile, key, smooth=True):
    center = Vector(center)
    mid_r = sum(r for r, _ in profile) / len(profile)
    mid_z = sum(z for _, z in profile) / len(profile)
    direction = lambda angle: Vector((math.cos(angle), math.sin(angle), 0))
    tangent = lambda angle: Vector((-math.sin(angle), math.cos(angle), 0))
    angles = [start_angle + (end_angle - start_angle) * k / steps for k in range(steps + 1)]
    rings = [[center + direction(angle) * r + UP * z for r, z in profile] for angle in angles]

    def outward(point):
        flat = Vector((point.x - center.x, point.y - center.y, 0)).normalized()
        return point - (center + flat * mid_r + UP * mid_z)

    loft(mesh, rings, key, outward, closed=True, smooth=smooth)
    cap(mesh, rings[0], key, -tangent(start_angle))
    cap(mesh, rings[-1], key, tangent(end_angle))


def shifted_profile(width, height, radius, center_r, center_z, steps=3):
    return [(center_r + a, center_z + z) for a, z in rounded_profile(width, height, radius, steps)]
