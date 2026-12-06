import math
import os
import random
import sys

import bpy
from mathutils import Euler, Matrix, Quaternion, Vector, noise

LAB = "CreatureLab"
PREFIX = "CL_"


def srgb_to_linear(hex_color):
    channels = [int(hex_color[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    return tuple(c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in channels)


def make_material(name, hex_color, roughness=0.7, glow_hex=None, glow_strength=0.0, alpha=1.0):
    material = bpy.data.materials.new(PREFIX + name)
    material["hex"] = hex_color
    material["glow_hex"] = glow_hex or ""
    material["glow_strength"] = glow_strength
    if hasattr(material, "use_nodes"):
        material.use_nodes = True
    bsdf = material.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = (*srgb_to_linear(hex_color), 1)
    bsdf.inputs["Roughness"].default_value = roughness
    if glow_hex:
        bsdf.inputs["Emission Color"].default_value = (*srgb_to_linear(glow_hex), 1)
        bsdf.inputs["Emission Strength"].default_value = glow_strength
    if alpha < 1:
        bsdf.inputs["Alpha"].default_value = alpha
        material.surface_render_method = "BLENDED"
    return material


def perpendicular_basis(direction):
    direction = Vector(direction).normalized()
    reference = Vector((0, 0, 1)) if abs(direction.z) < 0.9 else Vector((1, 0, 0))
    side = reference.cross(direction).normalized()
    up = direction.cross(side).normalized()
    return side, up, direction


def basis_from_axes(x_axis, y_axis, z_axis):
    return Matrix((x_axis, y_axis, z_axis)).transposed()


def basis_pointing(direction):
    return basis_from_axes(*perpendicular_basis(direction))


class Tone:
    def __init__(self, upper, lower, axis=(0, 0, 1), threshold=-0.1, wobble=0.25, frequency=3.5):
        self.upper = upper
        self.lower = lower
        self.axis = Vector(axis).normalized()
        self.threshold = threshold
        self.wobble = wobble
        self.frequency = frequency


class Builder:
    def __init__(self):
        self.verts = []
        self.faces = []
        self.face_materials = []
        self.vertex_bones = []
        self.bone = "root"
        self.bones = {}

    def define_bone(self, name, head, tail, parent=None):
        self.bones[name] = [Vector(head), Vector(tail), parent]

    def add(self, verts, faces, material_index):
        base = len(self.verts)
        self.verts.extend(Vector(v) for v in verts)
        self.vertex_bones.extend([self.bone] * len(verts))
        for face in faces:
            indices = [i + base for i in face]
            deduped = [idx for k, idx in enumerate(indices) if idx != indices[k - 1]]
            if len(deduped) >= 3:
                self.faces.append(tuple(deduped))
                self.face_materials.append(self.resolve_material(material_index, deduped))

    def resolve_material(self, material, face):
        if not isinstance(material, Tone):
            return material
        a, b, c = (self.verts[i] for i in face[:3])
        normal = (b - a).cross(c - a)
        if normal.length == 0:
            return material.lower
        center = sum((self.verts[i] for i in face), Vector()) / len(face)
        shift = material.wobble * noise.noise(center * material.frequency)
        return material.upper if normal.normalized().dot(material.axis) + shift > material.threshold else material.lower

    def transform(self, matrix):
        for vertex in self.verts:
            vertex[:] = matrix @ vertex
        for bone in self.bones.values():
            bone[0] = matrix @ bone[0]
            bone[1] = matrix @ bone[1]

    def build(self, name, materials, collection):
        mesh = bpy.data.meshes.new(PREFIX + name)
        mesh.from_pydata([tuple(v) for v in self.verts], [], self.faces)
        for material in materials:
            mesh.materials.append(material)
        for polygon, material_index in zip(mesh.polygons, self.face_materials):
            polygon.material_index = material_index
        obj = bpy.data.objects.new(name, mesh)
        collection.objects.link(obj)
        for bone in sorted(set(self.vertex_bones)):
            group = obj.vertex_groups.new(name=bone)
            group.add([i for i, b in enumerate(self.vertex_bones) if b == bone], 1.0, "REPLACE")
        return obj


def icosphere_data(subdivisions):
    import bmesh
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=subdivisions, radius=1.0)
    bm.verts.index_update()
    verts = [v.co.copy() for v in bm.verts]
    faces = [[v.index for v in f.verts] for f in bm.faces]
    bm.free()
    return verts, faces


ICO = {n: icosphere_data(n) for n in (1, 2, 3)}


def blob(builder, material_index, center, scale, basis=None, subdivisions=2, seed=0.0, amplitude=0.15,
         frequency=1.6, flatten_bottom=False, inward=False):
    basis = basis or Matrix.Identity(3)
    offset = Vector((seed * 7.13, seed * 3.71, seed * 5.29))
    unit_verts, faces = ICO[subdivisions]
    verts = []
    for unit in unit_verts:
        direction = unit.normalized()
        bump = 1 + amplitude * noise.noise(direction * frequency + offset)
        local = Vector((direction.x * scale[0], direction.y * scale[1], direction.z * scale[2])) * bump
        if flatten_bottom and local.z < 0:
            local.z *= 0.2
        verts.append(Vector(center) + basis @ local)
    if inward:
        faces = [list(reversed(f)) for f in faces]
    builder.add(verts, faces, material_index)


def tube(builder, material_index, points, radii, sides=6, jitter=0.0, seed=0.0, caps=True):
    points = [Vector(p) for p in points]
    verts, rings = [], []
    normal = None
    for i, point in enumerate(points):
        tangent = (points[min(i + 1, len(points) - 1)] - points[max(i - 1, 0)]).normalized()
        if normal is None:
            reference = Vector((0, 0, 1)) if abs(tangent.z) < 0.9 else Vector((1, 0, 0))
            normal = (reference - tangent * reference.dot(tangent)).normalized()
        else:
            normal = (normal - tangent * normal.dot(tangent)).normalized()
        binormal = tangent.cross(normal)
        if radii[i] <= 1e-5:
            verts.append(point)
            rings.append([len(verts) - 1] * sides)
            continue
        ring = []
        for k in range(sides):
            angle = 2 * math.pi * k / sides
            radius = radii[i]
            if jitter:
                radius *= 1 + jitter * noise.noise(point * 7 + Vector((math.cos(angle), math.sin(angle), seed)) * 1.3)
            ring.append(len(verts))
            verts.append(point + (normal * math.cos(angle) + binormal * math.sin(angle)) * radius)
        rings.append(ring)
    faces = []
    for i in range(len(rings) - 1):
        for k in range(sides):
            faces.append((rings[i][k], rings[i][(k + 1) % sides], rings[i + 1][(k + 1) % sides], rings[i + 1][k]))
    if caps:
        if len(set(rings[0])) > 1:
            faces.append(tuple(reversed(rings[0])))
        if len(set(rings[-1])) > 1:
            faces.append(tuple(rings[-1]))
    builder.add(verts, faces, material_index)


def quadratic(p0, p1, p2, count):
    p0, p1, p2 = Vector(p0), Vector(p1), Vector(p2)
    return [p0 * (1 - t) ** 2 + p1 * 2 * (1 - t) * t + p2 * t * t for t in (i / (count - 1) for i in range(count))]


def path_sample(points, radii, fraction):
    lengths = [(Vector(b) - Vector(a)).length for a, b in zip(points, points[1:])]
    target = fraction * sum(lengths)
    for i, length in enumerate(lengths):
        if target <= length or i == len(lengths) - 1:
            t = min(1.0, target / length)
            position = Vector(points[i]).lerp(Vector(points[i + 1]), t)
            tangent = (Vector(points[i + 1]) - Vector(points[i])).normalized()
            return position, radii[i] + (radii[i + 1] - radii[i]) * t, tangent
        target -= length


def spike(builder, material_index, root, direction, length, radius, sides=4):
    direction = Vector(direction).normalized()
    root = Vector(root)
    tube(builder, material_index, [root - direction * radius, root + direction * length], [radius, 0.0], sides=sides)


def plate(builder, material_index, center, normal, along, size, subdivisions=1, seed=0.0):
    along = Vector(along).normalized()
    normal = Vector(normal)
    normal = (normal - along * normal.dot(along)).normalized()
    across = normal.cross(along).normalized()
    blob(builder, material_index, center, size, basis_from_axes(across, normal, along), subdivisions=subdivisions,
         seed=seed, amplitude=0.15)


def claw_foot(builder, material_index, ball, forward, length, toe_radius):
    side = forward.cross(Vector((0, 0, 1))).normalized()
    for toe, spread in enumerate((-0.55, 0.0, 0.55)):
        direction = (forward + side * spread).normalized()
        tip = ball + direction * length * (0.85 + 0.15 * (toe == 1)) - Vector((0, 0, ball.z + 0.005))
        middle = ball + direction * length * 0.55 + Vector((0, 0, 0.025))
        tube(builder, material_index, quadratic(ball, middle, tip, 5), [toe_radius, toe_radius * 0.9, toe_radius * 0.7, toe_radius * 0.4, 0.0], sides=5)
    back_tip = ball - forward * length * 0.45 - Vector((0, 0, ball.z * 0.6))
    tube(builder, material_index, quadratic(ball, ball - forward * length * 0.25 + Vector((0, 0, 0.02)), back_tip, 4),
         [toe_radius * 0.85, toe_radius * 0.6, toe_radius * 0.3, 0.0], sides=5)


def surface_arc(center, scale, basis, u, v, start, sweep, count):
    points = []
    for i in range(count):
        t = start + sweep * i / (count - 1)
        local = u * math.cos(t) + v * math.sin(t)
        points.append(center + basis @ Vector((local.x * scale[0], local.y * scale[1], local.z * scale[2])))
    return points


def random_unit(rng):
    while True:
        candidate = Vector((rng.uniform(-1, 1), rng.uniform(-1, 1), rng.uniform(-1, 1)))
        if 0.01 < candidate.length <= 1:
            return candidate.normalized()


def taper(start, end, count):
    return [start + (end - start) * i / (count - 1) for i in range(count)]


def jointed_leg(body, details, tone, claw_material, bone_prefix, hip, knee, foot, radii, claw_length, sides=7, parent="body"):
    hip, knee, foot = Vector(hip), Vector(knee), Vector(foot)
    body.define_bone(bone_prefix + "_upper", hip, knee, parent)
    body.define_bone(bone_prefix + "_lower", knee, foot, bone_prefix + "_upper")
    body.bone = bone_prefix + "_upper"
    tube(body, tone, quadratic(hip, hip.lerp(knee, 0.5) + Vector((0, 0, 0.012)), knee, 5), taper(radii[0], radii[1], 5), sides=sides, jitter=0.1)
    blob(body, tone, knee, (radii[1] * 1.35, radii[1] * 1.35, radii[1] * 1.35), subdivisions=1, amplitude=0.12)
    body.bone = bone_prefix + "_lower"
    outward = Vector((foot.x - hip.x, foot.y - hip.y, 0)).normalized()
    tube(body, tone, quadratic(knee, knee.lerp(foot, 0.5) + outward * radii[1] * 2, foot, 5), taper(radii[1], radii[2], 5), sides=sides, jitter=0.1)
    details.bone = bone_prefix + "_lower"
    heading = (foot - knee).normalized()
    spike(details, claw_material, foot - heading * radii[2] * 2, (heading - outward * 0.6).normalized(), claw_length, radii[2] * 1.1)


def surface_veins(details, material_index, center, scale, count, rng, thickness):
    for _ in range(count):
        u = random_unit(rng)
        v = u.cross(random_unit(rng)).normalized()
        start = rng.uniform(0, math.tau)
        sweep = rng.uniform(1.2, 2.2)
        directions = [u * math.cos(start + sweep * i / 6) + v * math.sin(start + sweep * i / 6) for i in range(7)]
        points = [center + Vector((d.x * scale[0], d.y * scale[1], d.z * scale[2])) * 0.95 for d in directions]
        tube(details, material_index, points, taper(thickness, thickness * 0.4, 7), sides=4)


def ellipsoid_point(center, scale, direction):
    direction = Vector(direction).normalized()
    return Vector(center) + Vector((direction.x * scale[0], direction.y * scale[1], direction.z * scale[2]))


def build_brood(origin, collection):
    origin = Vector(origin)
    palette = [
        ("membrane", "BroodMembrane", "#4a161c", 0.35), ("sac_upper", "BroodSacUpper", "#7f8a2e", 0.2),
        ("sac_lower", "BroodSacLower", "#2e5220", 0.25), ("shell_upper", "BroodShellUpper", "#2e1214", 0.35),
        ("shell_lower", "BroodShellLower", "#6a2a2c", 0.45), ("vein", "BroodVein", "#7a1a28", 0.3),
        ("eye", "BroodEye", "#050405", 0.05), ("hook", "BroodHook", "#d6c8b0", 0.35),
    ]
    m = {key: index for index, (key, _, _, _) in enumerate(palette)}
    materials = [make_material(name, color, roughness,
                               glow_hex="#8fb040" if key == "sac_upper" else None,
                               glow_strength=0.08 if key == "sac_upper" else 0.0)
                 for key, name, color, roughness in palette]
    sac = Tone(m["sac_upper"], m["sac_lower"], threshold=-0.2, wobble=0.35, frequency=6.0)
    shell = Tone(m["shell_upper"], m["shell_lower"], threshold=-0.1)
    rng = random.Random(7)
    body = Builder()
    details = Builder()

    body.define_bone("root", (0, 0, 0), (0, 0, 0.1))
    body.define_bone("body", (0, 0.05, 0.17), (0, -0.15, 0.14), "root")
    body.define_bone("head", (0, -0.15, 0.13), (0, -0.27, 0.12), "body")
    body.define_bone("abdomen", (0, 0.02, 0.22), (0, 0.3, 0.52), "body")
    body.bone = "body"
    blob(body, shell, (0, -0.08, 0.15), (0.1, 0.12, 0.07), subdivisions=3, seed=1, amplitude=0.1)
    blob(body, shell, (0, 0.03, 0.2), (0.12, 0.1, 0.1), subdivisions=2, seed=4, amplitude=0.1)
    body.bone = "head"
    head = Vector((0, -0.22, 0.125))
    blob(body, shell, head, (0.065, 0.055, 0.048), subdivisions=2, seed=2, amplitude=0.12)
    details.bone = "head"
    for side in (-1, 1):
        root = head + Vector((side * 0.032, -0.04, -0.015))
        mandible = quadratic(root, root + Vector((side * 0.03, -0.05, -0.01)), root + Vector((-side * 0.015, -0.085, -0.02)), 5)
        tube(details, m["hook"], mandible, taper(0.009, 0.0, 5), sides=5)
        for dx, dz, size in ((0.028, 0.028, 0.009), (0.042, 0.014, 0.006)):
            blob(details, m["eye"], head + Vector((side * dx, -0.038, dz)), (size, size, size), subdivisions=1, amplitude=0)

    body.bone = "abdomen"
    abdomen = Vector((0, 0.19, 0.36))
    abdomen_scale = (0.23, 0.29, 0.25)
    blob(body, m["membrane"], abdomen, abdomen_scale, subdivisions=3, seed=3, amplitude=0.12)
    golden = math.pi * (3 - math.sqrt(5))
    count = 30
    for k in range(count):
        z = 1 - 2 * (k + 0.5) / count
        if z < -0.35:
            continue
        ring = math.sqrt(1 - z * z)
        direction = Vector((math.cos(golden * k) * ring, math.sin(golden * k) * ring, z))
        if direction.y < -0.45 and direction.z > 0.3:
            continue
        size = rng.uniform(0.06, 0.1)
        surface = ellipsoid_point(abdomen, abdomen_scale, direction)
        normal = Vector((direction.x / abdomen_scale[0], direction.y / abdomen_scale[1], direction.z / abdomen_scale[2])).normalized()
        body.bone = f"sac_{k}"
        position = surface - normal * size * 0.45
        body.define_bone(body.bone, position, position + normal * size, "abdomen")
        blob(body, sac, position, (size, size, size * 0.85), basis_pointing(normal), subdivisions=2, seed=k + 10, amplitude=0.12)
        details.bone = f"sac_{k}"
        if rng.random() < 0.6:
            surface_veins(details, m["vein"], position, (size * 1.02, size * 1.02, size * 0.87), 1, rng, 0.005)

    for side in (-1, 1):
        for index, (hip_y, degrees) in enumerate(((-0.14, 45), (-0.06, 90), (0.03, 130))):
            angle = math.radians(degrees)
            direction = Vector((side * math.sin(angle), -math.cos(angle), 0))
            hip = Vector((side * 0.09, hip_y, 0.13))
            knee = hip + direction * 0.12 + Vector((0, 0, 0.09))
            foot = hip + direction * 0.25
            foot.z = 0.01
            jointed_leg(body, details, shell, m["hook"], f"leg_{'l' if side < 0 else 'r'}{index}", hip, knee, foot,
                        (0.022, 0.015, 0.009), 0.03)
    body.transform(Matrix.Translation(origin))
    details.transform(Matrix.Translation(origin))
    return fuse_creature("Brood", body, details, materials, collection, voxel_size=0.005, target_triangles=7000)


# The brood's hatchling: a palm-sized spider, cephalothorax and swollen abdomen in the brood's own shell and membrane,
# eight legs splayed wide. Built at four times its size, so the voxel fuse keeps its thin legs; the event scales it down.
def build_hatchling(origin, collection):
    origin = Vector(origin)
    palette = [
        ("membrane", "HatchlingMembrane", "#4a161c", 0.35), ("shell_upper", "HatchlingShellUpper", "#2e1214", 0.35),
        ("shell_lower", "HatchlingShellLower", "#6a2a2c", 0.45), ("eye", "HatchlingEye", "#050405", 0.05),
        ("hook", "HatchlingHook", "#d6c8b0", 0.35),
    ]
    m = {key: index for index, (key, _, _, _) in enumerate(palette)}
    materials = [make_material(name, color, roughness) for key, name, color, roughness in palette]
    shell = Tone(m["shell_upper"], m["shell_lower"], threshold=-0.1)
    body = Builder()
    details = Builder()
    body.define_bone("root", (0, 0, 0), (0, 0, 0.1))
    body.define_bone("body", (0, 0.04, 0.12), (0, -0.1, 0.12), "root")
    body.define_bone("abdomen", (0, 0.05, 0.13), (0, 0.24, 0.17), "body")
    body.bone = "body"
    blob(body, shell, (0, -0.03, 0.12), (0.07, 0.08, 0.05), subdivisions=2, seed=21, amplitude=0.1)
    details.bone = "body"
    for side in (-1, 1):
        for dx, dz, size in ((0.018, 0.035, 0.009), (0.036, 0.028, 0.007)):
            blob(details, m["eye"], Vector((side * dx, -0.1, 0.12 + dz * 0.5)), (size, size, size), subdivisions=1, amplitude=0)
    body.bone = "abdomen"
    blob(body, m["membrane"], (0, 0.15, 0.15), (0.09, 0.12, 0.085), subdivisions=2, seed=22, amplitude=0.14)
    for side in (-1, 1):
        for index, (hip_y, degrees) in enumerate(SPIDER_HIPS):
            angle = math.radians(degrees)
            direction = Vector((side * math.sin(angle), -math.cos(angle), 0))
            hip = Vector((side * 0.05, hip_y, 0.11))
            knee = hip + direction * 0.11 + Vector((0, 0, 0.1))
            foot = hip + direction * 0.26
            foot.z = 0.008
            jointed_leg(body, details, shell, m["hook"], f"leg_{'l' if side < 0 else 'r'}{index}", hip, knee, foot,
                        (0.016, 0.011, 0.007), 0.02, sides=5)
    body.transform(Matrix.Translation(origin))
    details.transform(Matrix.Translation(origin))
    return fuse_creature("Hatchling", body, details, materials, collection, voxel_size=0.006, target_triangles=900)


def build_latcher(origin, collection):
    origin = Vector(origin)
    palette = [
        ("skin_upper", "LatcherSkinUpper", "#4a3442", 0.35), ("skin_lower", "LatcherSkinLower", "#a8906a", 0.35),
        ("ridge", "LatcherRidge", "#2e1c24", 0.35), ("joint_upper", "LatcherJointUpper", "#5a2e2a", 0.35),
        ("joint_lower", "LatcherJointLower", "#8a5a4a", 0.35), ("eye", "LatcherEye", "#050405", 0.04),
        ("hook", "LatcherHook", "#d6c8b0", 0.35), ("throat", "LatcherThroat", "#1a0508", 0.6),
    ]
    m = {key: index for index, (key, _, _, _) in enumerate(palette)}
    materials = [make_material(name, color, roughness) for _, name, color, roughness in palette]
    skin = Tone(m["skin_upper"], m["skin_lower"], threshold=-0.2, wobble=0.45, frequency=14.0)
    limb = Tone(m["joint_upper"], m["joint_lower"], threshold=0.0)
    body = Builder()
    details = Builder()

    body.define_bone("root", (0, 0, 0), (0, 0, 0.06))
    body.define_bone("body", (0, 0.09, 0.07), (0, -0.07, 0.07), "root")
    body.define_bone("head", (0, -0.07, 0.075), (0, -0.14, 0.085), "body")
    body.define_bone("jaw", (0, -0.075, 0.052), (0, -0.14, 0.036), "head")
    body.bone = "body"
    center = Vector((0, 0, 0.07))
    body_scale = (0.1, 0.115, 0.042)
    blob(body, skin, center, body_scale, subdivisions=3, seed=1, amplitude=0.08)
    plate_rng = random.Random(21)
    for row, offset in enumerate((-0.065, -0.03, 0.005, 0.04, 0.075)):
        for column in ((-0.032, 0.032) if row % 2 == 0 else (-0.05, 0.0, 0.05)):
            x = column + plate_rng.uniform(-0.006, 0.006)
            y = offset + plate_rng.uniform(-0.005, 0.005)
            reach = 1 - (x / body_scale[0]) ** 2 - (y / body_scale[1]) ** 2
            if reach <= 0.05:
                continue
            normal = Vector((x / body_scale[0] ** 2, y / body_scale[1] ** 2, math.sqrt(reach) / body_scale[2])).normalized()
            surface = center + Vector((x, y, body_scale[2] * math.sqrt(reach) * 0.93))
            size = plate_rng.uniform(0.017, 0.024)
            plate(body, m["ridge"], surface, normal, Vector((plate_rng.uniform(-0.4, 0.4), 1, 0)),
                  (size, 0.006, size * plate_rng.uniform(0.8, 1.2)), subdivisions=1, seed=row * 3 + column * 100)
    for k, offset in enumerate((-0.05, -0.015, 0.02, 0.055)):
        details.bone = "body"
        top = center + Vector((0, offset, body_scale[2] * math.sqrt(1 - (offset / body_scale[1]) ** 2) * 0.97))
        spike(details, m["hook"], top - Vector((0, 0, 0.004)), Vector((0, 0.5, 1)), 0.014 - k * 0.002, 0.004)
    body.bone = "head"
    lip_center, lip_scale = Vector((0, -0.112, 0.082)), (0.058, 0.034, 0.02)
    blob(body, skin, lip_center, lip_scale, subdivisions=2, seed=2, amplitude=0.06)
    blob(body, m["throat"], (0, -0.098, 0.06), (0.046, 0.028, 0.02), subdivisions=2, seed=3)
    body.bone = "jaw"
    jaw_tilt = Matrix.Rotation(math.radians(-30), 3, "X")
    jaw_center, jaw_scale = Vector((0, -0.106, 0.038)), (0.052, 0.032, 0.013)
    blob(body, skin, jaw_center, jaw_scale, jaw_tilt, subdivisions=2, seed=4, amplitude=0.06)
    details.bone = "head"
    for position, size in (((-0.012, -0.128, 0.097), 0.0042), ((0.013, -0.127, 0.096), 0.0038),
                           ((-0.026, -0.12, 0.096), 0.0032), ((0.027, -0.119, 0.095), 0.003),
                           ((-0.003, -0.122, 0.101), 0.0028), ((-0.038, -0.108, 0.092), 0.0025),
                           ((0.036, -0.11, 0.091), 0.0024)):
        blob(details, m["eye"], position, (size, size, size), subdivisions=1, amplitude=0)
    rng = random.Random(9)
    for k in range(15):
        a = math.radians(-75 + 150 * k / 14)
        rim = ellipsoid_point(lip_center, lip_scale, Vector((0.85 * math.sin(a), -0.85 * math.cos(a), -0.55)))
        root = lip_center + (rim - lip_center) * 0.9
        length = 0.009 + 0.006 * math.cos(a) + rng.uniform(-0.002, 0.003)
        spike(details, m["hook"], root, Vector((rng.uniform(-0.12, 0.12), 0.2, -1)), length, 0.0028, sides=3)
    details.bone = "jaw"
    for k in range(13):
        a = math.radians(-72 + 144 * k / 12)
        root = Vector((0.04 * math.sin(a), -0.098 - 0.034 * math.cos(a), 0.047))
        length = 0.01 + 0.006 * math.cos(a) + rng.uniform(-0.002, 0.003)
        spike(details, m["hook"], root, Vector((rng.uniform(-0.12, 0.12), 0.15, 1)), length, 0.0026, sides=3)

    tail = quadratic((0, 0.1, 0.06), (0.01, 0.3, 0.05), (0.14, 0.37, 0.03), 8)
    tail += quadratic((0.14, 0.37, 0.03), (0.27, 0.36, 0.02), (0.3, 0.22, 0.018), 7)[1:]
    tail_radii = taper(0.03, 0.007, len(tail))
    thirds = [range(0, 6), range(5, 11), range(10, len(tail))]
    for third, indices in enumerate(thirds):
        body.bone = f"tail_{third + 1}"
        body.define_bone(body.bone, tail[indices[0]], tail[indices[-1]], "body" if third == 0 else f"tail_{third}")
        tube(body, skin, [tail[i] for i in indices], [tail_radii[i] for i in indices], sides=8, jitter=0.06, seed=third)
        for i in list(indices)[:-1]:
            tangent = (tail[i + 1] - tail[i]).normalized()
            blob(body, m["ridge"], tail[i], (tail_radii[i] * 1.22, tail_radii[i] * 1.22, tail_radii[i] * 0.4),
                 basis_pointing(tangent), subdivisions=1, seed=i + 20)
    details.bone = "tail_3"
    heading = (tail[-1] - tail[-2]).normalized()
    spike(details, m["hook"], tail[-1] - heading * 0.004, heading, 0.03, 0.007)
    side_axis = heading.cross(Vector((0, 0, 1))).normalized()
    for side in (-1, 1):
        spike(details, m["hook"], tail[-1] + heading * 0.008, (-heading + side_axis * side * 0.8).normalized(), 0.018, 0.005)

    for side in (-1, 1):
        for index, (hip_y, degrees) in enumerate(((-0.045, 58), (0.0, 95), (0.05, 135))):
            angle = math.radians(degrees)
            direction = Vector((side * math.sin(angle), -math.cos(angle), 0))
            hip = Vector((side * 0.08, hip_y, 0.06))
            knee = hip + direction * 0.065 + Vector((0, 0, 0.055))
            foot = hip + direction * 0.1
            foot.z = 0.008
            jointed_leg(body, details, limb, m["hook"], f"leg_{'l' if side < 0 else 'r'}{index}", hip, knee, foot,
                        (0.02, 0.015, 0.009), 0.03, sides=7)
    leg_segments = [(head, tail_end) for name, (head, tail_end, _) in body.bones.items() if name.startswith("leg_")]
    require_clearance("Latcher tail", tail, tail_radii, leg_segments, leg_radius=0.02, gap=0.012)
    body.transform(Matrix.Translation(origin))
    details.transform(Matrix.Translation(origin))
    return fuse_creature("Latcher", body, details, materials, collection, voxel_size=0.003, target_triangles=4500)


def segment_distance(point, start, end):
    span = end - start
    t = max(0.0, min(1.0, (point - start).dot(span) / span.length_squared))
    return (point - (start + span * t)).length


def require_clearance(label, points, radii, segments, leg_radius, gap):
    closest = min(segment_distance(point, start, end) - radius - leg_radius
                  for point, radius in zip(points, radii) for start, end in segments)
    if closest < gap:
        raise ValueError(f"{label} comes within {closest * 100:.1f} cm of a leg; the voxel fuse would weld them together")
    print(f"CLEARANCE {label}: {closest * 100:.1f} cm")




def densify(points, radii):
    dense_points, dense_radii = [], []
    for (a, ra), (b, rb) in zip(zip(points, radii), zip(points[1:], radii[1:])):
        dense_points += [Vector(a), Vector(a).lerp(Vector(b), 0.5)]
        dense_radii += [ra, (ra + rb) / 2]
    return dense_points + [Vector(points[-1])], dense_radii + [radii[-1]]


def evaluated_mesh(obj):
    depsgraph = bpy.context.evaluated_depsgraph_get()
    return bpy.data.meshes.new_from_object(obj.evaluated_get(depsgraph))


def fused_surface(body, materials, collection, voxel_size, target_triangles):
    source = body.build("FuseSource", materials, collection)
    remesh = source.modifiers.new("Remesh", "REMESH")
    remesh.mode = "VOXEL"
    remesh.voxel_size = voxel_size
    smooth = source.modifiers.new("Smooth", "SMOOTH")
    smooth.factor = 0.5
    smooth.iterations = 3
    remeshed = evaluated_mesh(source)
    host = bpy.data.objects.new("FuseDecimate", remeshed)
    collection.objects.link(host)
    decimate = host.modifiers.new("Decimate", "DECIMATE")
    triangles = sum(len(p.vertices) - 2 for p in remeshed.polygons)
    decimate.ratio = min(1.0, target_triangles / max(1, triangles))
    final = evaluated_mesh(host)
    source_mesh = source.data
    bpy.data.objects.remove(source, do_unlink=True)
    bpy.data.objects.remove(host, do_unlink=True)
    bpy.data.meshes.remove(source_mesh)
    bpy.data.meshes.remove(remeshed)
    return final


def smooth_bone_weights(vertex_bones, edges, iterations):
    count = len(vertex_bones)
    neighbours = [[] for _ in range(count)]
    for a, b in edges:
        neighbours[a].append(b)
        neighbours[b].append(a)
    weights = {bone: [1.0 if owner == bone else 0.0 for owner in vertex_bones] for bone in set(vertex_bones)}
    for _ in range(iterations):
        for bone, values in weights.items():
            weights[bone] = [(values[i] + sum(values[n] for n in neighbours[i])) / (1 + len(neighbours[i])) for i in range(count)]
    return {bone: {i: w for i, w in enumerate(values) if w > 0.01} for bone, values in weights.items()}


def fuse_creature(name, body, details, materials, collection, voxel_size, target_triangles):
    from mathutils.bvhtree import BVHTree
    final = fused_surface(body, materials, collection, voxel_size, target_triangles)
    tree = BVHTree.FromPolygons(body.verts, body.faces)
    verts = [v.co.copy() for v in final.vertices]
    faces = [tuple(p.vertices) for p in final.polygons]
    face_materials = [body.face_materials[tree.find_nearest(p.center)[2]] for p in final.polygons]
    vertex_bones = [body.vertex_bones[body.faces[tree.find_nearest(v.co)[2]][0]] for v in final.vertices]
    weights = smooth_bone_weights(vertex_bones, [tuple(e.vertices) for e in final.edges], iterations=4)
    bpy.data.meshes.remove(final)
    base = len(verts)
    verts += details.verts
    faces += [tuple(i + base for i in face) for face in details.faces]
    face_materials += details.face_materials
    for i, bone in enumerate(details.vertex_bones):
        weights.setdefault(bone, {})[base + i] = 1.0
    mesh = bpy.data.meshes.new(PREFIX + name)
    mesh.from_pydata([tuple(v) for v in verts], [], faces)
    for material in materials:
        mesh.materials.append(material)
    for polygon, material_index in zip(mesh.polygons, face_materials):
        polygon.material_index = material_index
        polygon.use_smooth = False
    obj = bpy.data.objects.new(name, mesh)
    collection.objects.link(obj)
    for bone, vertex_weights in sorted(weights.items()):
        group = obj.vertex_groups.new(name=bone)
        for index, weight in vertex_weights.items():
            group.add([index], weight, "REPLACE")
    build_rig(name, body.bones, obj, collection)
    return obj


def human_tooth(builder, material_index, root, down, outward, rng, scale=1.0):
    if rng.random() < 0.18:
        return
    down = Vector(down).normalized()
    outward = (Vector(outward) - down * Vector(outward).dot(down)).normalized()
    tangent = down.cross(outward).normalized()
    tilt = Matrix.Rotation(rng.uniform(-0.35, 0.35), 3, outward) @ Matrix.Rotation(rng.uniform(-0.2, 0.2), 3, tangent)
    height = rng.uniform(0.012, 0.024) * scale * (1.5 if rng.random() < 0.15 else 1.0)
    width = rng.uniform(0.006, 0.009) * scale
    blob(builder, material_index, Vector(root) + down * height * 0.5,
         (width, 0.0042 * scale, height), tilt @ basis_from_axes(tangent, outward, down), subdivisions=1,
         seed=rng.random() * 10, amplitude=0.15)


def build_adult(origin, collection):
    origin = Vector(origin)
    palette = [
        ("skin_upper", "AdultSkinUpper", "#4f4a46", 0.55), ("skin_lower", "AdultSkinLower", "#9a8a66", 0.55),
        ("ridge", "AdultRidge", "#cbc2ac", 0.5), ("limb_upper", "AdultLimbUpper", "#3e3432", 0.5),
        ("limb_lower", "AdultLimbLower", "#6a4a40", 0.5), ("gum", "AdultGum", "#5a1c22", 0.35),
        ("throat", "AdultThroat", "#170506", 0.6), ("tooth", "AdultTooth", "#cfc4a2", 0.4),
        ("eye", "AdultEye", "#d6d3c6", 0.12), ("socket", "AdultSocket", "#0c0707", 0.7),
        ("claw", "AdultClaw", "#141010", 0.3), ("bruise", "AdultBruise", "#4e3448", 0.55),
        ("face_upper", "AdultFaceUpper", "#8b8377", 0.5), ("face_lower", "AdultFaceLower", "#a69a84", 0.5),
    ]
    m = {key: index for index, (key, _, _, _) in enumerate(palette)}
    materials = [make_material(name, color, roughness, glow_hex="#e8e4d0" if key == "eye" else None,
                               glow_strength=0.8 if key == "eye" else 0.0)
                 for key, name, color, roughness in palette]
    skin = Tone(m["skin_upper"], m["skin_lower"], threshold=-0.15)
    rng = random.Random(11)
    body = Builder()
    details = Builder()
    across = Vector((1, 0, 0))

    spine = [(0, 0.47, 1.2), (0, 0.3, 1.29), (0, 0.08, 1.33), (0, -0.12, 1.44), (0, -0.3, 1.53), (0, -0.44, 1.56)]
    spine_radii = [0.06, 0.115, 0.07, 0.125, 0.135, 0.095]
    for bone_name, section in (("hips", slice(0, 3)), ("chest", slice(2, 6))):
        body.bone = bone_name
        points, radii = densify(spine[section], spine_radii[section])
        tube(body, skin, points, radii, sides=12, jitter=0.08, seed=len(bone_name))
    for k in range(16):
        fraction = 0.03 + k * 0.06
        body.bone = "hips" if fraction < 0.4 else "chest"
        center, radius, tangent = path_sample(spine, spine_radii, fraction)
        up = tangent.cross(across).normalized()
        knob = 0.022 + 0.006 * math.sin(k * 1.7)
        blob(body, m["ridge"], center + up * radius * 0.93, (knob, knob * 1.3, knob), basis_pointing(up), subdivisions=1, seed=k)
    body.bone = "chest"
    for k in range(7):
        center, radius, tangent = path_sample(spine[2:], spine_radii[2:], 0.12 + k * 0.11)
        up = tangent.cross(across).normalized()
        arc = [math.radians(a) for a in range(195, 346, 15)]
        points = [center + (across * math.cos(a) + up * math.sin(a)) * radius * 1.02 for a in arc]
        tube(body, m["ridge"], points, [0.009] + [0.014] * (len(points) - 2) + [0.009], sides=5)
    for side in (-1, 1):
        blob(body, m["ridge"], (side * 0.08, -0.33, 1.6), (0.05, 0.09, 0.018),
             basis_from_axes(Vector((1, 0, side * 0.4)).normalized(), Vector((0, 1, 0)), Vector((-side * 0.4, 0, 1)).normalized()), seed=side)
        body.bone = "hips"
        blob(body, m["ridge"], (side * 0.075, 0.33, 1.34), (0.035, 0.05, 0.03), subdivisions=1, seed=side + 3)
        body.bone = "chest"
    for k in range(9):
        center, radius, tangent = path_sample(spine, spine_radii, rng.uniform(0.1, 0.9))
        body.bone = "chest" if center.y < 0.08 else "hips"
        normal = (Vector((rng.uniform(-1, 1), 0, rng.uniform(0.2, 1)))).normalized()
        blob(body, m["bruise"], center + normal * radius * 0.92, (0.035, 0.05, 0.02), basis_pointing(normal), subdivisions=1, seed=k + 50)

    body.bone = "tail"
    tail = quadratic((0, 0.46, 1.21), (0, 0.7, 1.12), (0, 0.86, 0.9), 7)
    tube(body, skin, tail, [0.06, 0.05, 0.04, 0.032, 0.024, 0.016, 0.0], sides=8, jitter=0.1, seed=4)

    body.bone = "neck"
    neck = quadratic((0, -0.43, 1.56), (0, -0.68, 1.58), (0, -0.885, 1.322), 7)
    tube(body, skin, neck, [0.085, 0.07, 0.058, 0.052, 0.05, 0.052, 0.058], sides=10, jitter=0.1, seed=6)
    for k in range(1, 6):
        center = neck[k]
        tangent = (neck[k + 1] - neck[k - 1]).normalized()
        up = tangent.cross(across).normalized()
        blob(body, m["ridge"], center + up * 0.048, (0.016, 0.02, 0.016), basis_pointing(up), subdivisions=1, seed=k + 70)

    head = Vector((0, -0.92, 1.3))
    forward = Vector((0, -1, -0.55)).normalized()
    up = forward.cross(across).normalized()
    head_basis = basis_from_axes(across, up, forward)
    face = Tone(m["face_upper"], m["face_lower"], threshold=-0.2)
    body.bone = "head"
    blob(body, face, head, (0.072, 0.07, 0.1), head_basis, subdivisions=3, seed=21, amplitude=0.08)
    for side in (-1, 1):
        blob(body, face, head + across * side * 0.036 + forward * 0.08 + up * 0.034, (0.022, 0.011, 0.02), head_basis, subdivisions=1, seed=side + 22)
        cheek_basis = basis_from_axes(across, up, (forward + across * side * 0.35).normalized())
        blob(body, face, head + across * side * 0.056 + forward * 0.05 - up * 0.016, (0.016, 0.015, 0.046), cheek_basis, subdivisions=2, seed=side + 23)
    blob(body, face, head + forward * 0.08 - up * 0.026, (0.05, 0.03, 0.055), head_basis, subdivisions=2, seed=24)
    blob(body, m["gum"], head + forward * 0.09 - up * 0.05, (0.05, 0.014, 0.05), head_basis, subdivisions=2, seed=25)
    blob(body, m["throat"], head + forward * 0.03 - up * 0.075, (0.046, 0.04, 0.06), head_basis, subdivisions=2, seed=26)
    body.bone = "jaw"
    hinge = head - up * 0.05
    open_jaw = Matrix.Rotation(math.radians(38), 3, across)
    jaw_forward = open_jaw @ forward
    jaw_up = open_jaw @ up
    jaw_basis = basis_from_axes(across, jaw_up, jaw_forward)
    blob(body, face, hinge + jaw_forward * 0.1 - jaw_up * 0.012, (0.05, 0.018, 0.1), jaw_basis, subdivisions=2, seed=27)
    for side in (-1, 1):
        blob(body, face, hinge + jaw_forward * 0.08 + across * side * 0.042 - jaw_up * 0.016, (0.012, 0.012, 0.07), jaw_basis, subdivisions=1, seed=side + 29)
    blob(body, m["gum"], hinge + jaw_forward * 0.11 + jaw_up * 0.006, (0.044, 0.011, 0.078), jaw_basis, subdivisions=2, seed=28)

    details.bone = "head"
    for side in (-1, 1):
        socket = head + across * side * 0.036 + forward * 0.088 + up * 0.016
        facing = (forward * 0.85 + across * side * 0.45).normalized()
        blob(details, m["socket"], socket, (0.026, 0.022, 0.012), basis_pointing(facing), subdivisions=1, amplitude=0.12, seed=side)
        blob(details, m["eye"], socket + facing * 0.004 - up * 0.004, (0.0028, 0.0028, 0.0028), subdivisions=1, amplitude=0)
        crease = [head + across * side * (0.046 + 0.012 * t) + forward * (0.11 - 0.1 * t) - up * (0.05 - 0.012 * t) for t in (0, 0.33, 0.66, 1)]
        tube(details, m["throat"], crease, [0.006, 0.005, 0.004, 0.0], sides=4)
    for k in range(14):
        a = math.radians(-78 + 156 * k / 13 + rng.uniform(-4, 4))
        root = (head + across * 0.046 * math.sin(a) + forward * (0.09 + 0.048 * math.cos(a) + rng.uniform(-0.004, 0.004))
                - up * (0.058 + rng.uniform(-0.003, 0.003)))
        human_tooth(details, m["tooth"], root, -up, across * math.sin(a) + forward * math.cos(a), rng)
    details.bone = "jaw"
    for k in range(12):
        a = math.radians(-72 + 144 * k / 11 + rng.uniform(-4, 4))
        root = (hinge + across * 0.04 * math.sin(a) + jaw_forward * (0.11 + 0.046 * math.cos(a) + rng.uniform(-0.004, 0.004))
                + jaw_up * (0.012 + rng.uniform(-0.003, 0.003)))
        human_tooth(details, m["tooth"], root, jaw_up, across * math.sin(a) + jaw_forward * math.cos(a), rng, scale=0.9)

    body.define_bone("root", (0, 0, 0), (0, 0, 0.25))
    body.define_bone("hips", (0, 0.3, 1.29), (0, 0.08, 1.33), "root")
    body.define_bone("chest", (0, 0.08, 1.33), (0, -0.43, 1.56), "hips")
    body.define_bone("neck", (0, -0.43, 1.56), (0, -0.885, 1.322), "chest")
    body.define_bone("head", (0, -0.885, 1.322), head + forward * 0.12, "neck")
    body.define_bone("jaw", hinge, hinge + jaw_forward * 0.16, "head")
    body.define_bone("tail", (0, 0.46, 1.21), (0, 0.86, 0.9), "hips")
    legs = {
        "front_l": (Vector((-0.13, -0.38, 1.5)), Vector((-0.3, -0.62, 1.0)), Vector((-0.36, -0.72, 0.4)), Vector((-0.38, -0.8, 0.05))),
        "front_r": (Vector((0.13, -0.38, 1.5)), Vector((0.3, -0.62, 1.0)), Vector((0.36, -0.72, 0.4)), Vector((0.38, -0.8, 0.05))),
        "rear_l": (Vector((-0.12, 0.3, 1.24)), Vector((-0.29, 0.03, 0.78)), Vector((-0.32, 0.42, 0.38)), Vector((-0.34, 0.32, 0.05))),
        "rear_r": (Vector((0.12, 0.3, 1.24)), Vector((0.29, 0.03, 0.78)), Vector((0.32, 0.42, 0.38)), Vector((0.34, 0.32, 0.05))),
    }
    for name, (root, knee, ankle, ball) in legs.items():
        rear = name.startswith("rear")
        side = -1 if name.endswith("_l") else 1
        outer = Vector((side, 0, 0.5)).normalized()
        leg_skin = Tone(m["skin_upper"], m["skin_lower"], outer, threshold=-0.15)
        shin_skin = Tone(m["limb_upper"], m["limb_lower"], outer, threshold=-0.15)
        body.define_bone(f"{name}_upper", root, knee, "hips" if rear else "chest")
        body.define_bone(f"{name}_lower", knee, ankle, f"{name}_upper")
        body.define_bone(f"{name}_foot", ankle, ball, f"{name}_lower")
        upper_radii = [0.085, 0.07, 0.056, 0.045, 0.038, 0.034] if rear else [0.065, 0.055, 0.045, 0.038, 0.032, 0.03]
        # a leg tube alone plugs into the belly like a stump; a haunch on the torso bone gives the fused skin a hip to grow from
        body.bone = "hips" if rear else "chest"
        socket = Vector((root.x * 0.3, root.y, root.z + 0.06))
        thigh_direction = (knee - root).normalized()
        haunch = root.lerp(socket, 0.35) + thigh_direction * upper_radii[0] * 0.6
        haunch_axis = (thigh_direction + (root - socket).normalized()).normalized()
        haunch_size = upper_radii[0] * (1.25 if rear else 1.15)
        blob(body, leg_skin, haunch, (haunch_size, haunch_size, haunch_size * 1.7), basis_pointing(haunch_axis), subdivisions=2,
             seed=len(name) + 40, amplitude=0.06)
        body.bone = f"{name}_upper"
        upper = [socket] + quadratic(root, root.lerp(knee, 0.5) + Vector((side * 0.02, 0, 0.03)), knee, 6)
        upper_radii = [upper_radii[0]] + upper_radii
        tube(body, leg_skin, upper, upper_radii, sides=9, jitter=0.1, seed=len(name))
        blob(body, m["ridge"], knee, (0.042, 0.042, 0.048), subdivisions=1, seed=len(name) + 1)
        body.bone = f"{name}_lower"
        tube(body, shin_skin, quadratic(knee, knee.lerp(ankle, 0.5) + Vector((0, 0, 0.01)), ankle, 5),
             [0.032, 0.028, 0.025, 0.022, 0.021], sides=8, jitter=0.1, seed=len(name) + 2)
        blob(body, shin_skin, ankle, (0.028, 0.028, 0.032), subdivisions=1, seed=len(name) + 3)
        body.bone = f"{name}_foot"
        tube(body, shin_skin, [ankle, ankle.lerp(ball, 0.5), ball], [0.021, 0.019, 0.022], sides=8)
        forward_foot = Vector((ball.x * 0.3, -1, 0)).normalized()
        side_axis = forward_foot.cross(Vector((0, 0, 1))).normalized()
        if rear:
            spreads, length, radius = (-0.5, 0.0, 0.5), 0.12, 0.015
        else:
            spreads, length, radius = (-0.35, 0.0, 0.35, 1.3), 0.19, 0.014
            blob(body, shin_skin, ball + forward_foot * 0.02, (0.035, 0.045, 0.018), basis_pointing(forward_foot), subdivisions=1)
        for index, spread in enumerate(spreads):
            direction = (forward_foot + side_axis * spread * side).normalized()
            finger_length = length * (0.55 if spread > 1 else 1.0)
            tip = ball + direction * finger_length - Vector((0, 0, ball.z - 0.012))
            middle = ball + direction * finger_length * 0.5 + Vector((0, 0, 0.045 if not rear else 0.025))
            points = quadratic(ball, middle, tip, 6)
            tube(body, shin_skin, points, [radius, radius * 0.95, radius * 0.85, radius * 0.75, radius * 0.65, radius * 0.55], sides=6)
            details.bone = f"{name}_foot"
            heading = (points[-1] - points[-2]).normalized()
            spike(details, m["claw"], points[-1] - heading * 0.006, heading + Vector((0, 0, -0.6)), 0.035 if rear else 0.028, radius * 0.6)
    scale = Matrix.Translation(origin) @ Matrix.Scale(1.2, 4)
    body.transform(scale)
    details.transform(scale)
    return fuse_creature("Adult", body, details, materials, collection, voxel_size=0.007, target_triangles=7000)


def build_reference_human(origin, collection):
    builder = Builder()
    material = make_material("ScaleHuman", "#7b828a", 0.8)
    for side in (-1, 1):
        tube(builder, 0, [(side * 0.1, 0, 0.0), (side * 0.1, 0, 0.9)], [0.07, 0.08], sides=6)
        tube(builder, 0, [(side * 0.21, 0, 1.42), (side * 0.25, 0, 0.8)], [0.05, 0.04], sides=6)
    tube(builder, 0, [(0, 0, 0.88), (0, 0, 1.45)], [0.17, 0.19], sides=8)
    blob(builder, 0, (0, 0, 1.62), (0.1, 0.11, 0.125), subdivisions=1, amplitude=0)
    builder.transform(Matrix.Translation(Vector(origin)))
    return builder.build("ScaleHuman_1_75m", [material], collection)


def fresh_lab_collection():
    old = bpy.data.collections.get(LAB)
    if old:
        for obj in list(old.objects):
            bpy.data.objects.remove(obj, do_unlink=True)
        bpy.data.collections.remove(old)
    for blocks in (bpy.data.meshes, bpy.data.materials, bpy.data.lights, bpy.data.cameras):
        for block in list(blocks):
            if block.name.startswith(PREFIX) and block.users == 0:
                blocks.remove(block)
    collection = bpy.data.collections.new(LAB)
    bpy.context.scene.collection.children.link(collection)
    return collection


def add_plane(name, material, location, size, collection, rotation=(0, 0, 0)):
    builder = Builder()
    half_x, half_y = size[0] / 2, size[1] / 2
    builder.add([(-half_x, -half_y, 0), (half_x, -half_y, 0), (half_x, half_y, 0), (-half_x, half_y, 0)], [(0, 1, 2, 3)], 0)
    obj = builder.build(name, [material], collection)
    obj.location = location
    obj.rotation_euler = rotation
    return obj


def add_light(name, kind, location, energy, collection, color=(1, 1, 1), size=1.0, target=None):
    data = bpy.data.lights.new(PREFIX + name, kind)
    data.energy = energy
    data.color = color
    if kind == "AREA":
        data.size = size
    else:
        data.shadow_soft_size = size
    obj = bpy.data.objects.new(name, data)
    collection.objects.link(obj)
    obj.location = location
    if target is not None:
        obj.rotation_euler = (Vector(target) - Vector(location)).to_track_quat("-Z", "Y").to_euler()
    return obj


def studio_lights(prefix, center, scale, collection):
    center = Vector(center)
    return [
        add_light(prefix + "Key", "AREA", center + Vector((-1.4, -2.0, 2.4)) * scale, 260 * scale * scale, collection, (1, 0.95, 0.88), 1.5 * scale, center),
        add_light(prefix + "Fill", "AREA", center + Vector((2.2, -1.4, 1.0)) * scale, 90 * scale * scale, collection, (0.8, 0.88, 1), 2 * scale, center),
        add_light(prefix + "Rim", "AREA", center + Vector((0.6, 2.2, 2.0)) * scale, 300 * scale * scale, collection, (0.55, 0.9, 1), 1 * scale, center),
    ]


def build_rig(name, bones, mesh_object, collection):
    armature = bpy.data.armatures.new(PREFIX + name + "Rig")
    rig = bpy.data.objects.new(name + "Rig", armature)
    collection.objects.link(rig)
    view_layer = bpy.context.view_layer
    view_layer.objects.active = rig
    bpy.ops.object.mode_set(mode="EDIT")
    for bone_name, (head, tail, _) in bones.items():
        edit_bone = armature.edit_bones.new(bone_name)
        edit_bone.head = head
        edit_bone.tail = tail
    for bone_name, (_, _, parent) in bones.items():
        if parent:
            armature.edit_bones[bone_name].parent = armature.edit_bones[parent]
    bpy.ops.object.mode_set(mode="OBJECT")
    mesh_object.parent = rig
    modifier = mesh_object.modifiers.new("Armature", "ARMATURE")
    modifier.object = rig
    unbound = [group.name for group in mesh_object.vertex_groups if group.name not in bones]
    if unbound:
        print(f"RIG {name}: vertex groups without a bone: {unbound}")
    return rig


def pose_bones(rig, pose):
    for bone_name, (rotation_degrees, scale) in pose.items():
        pose_bone = rig.pose.bones[bone_name]
        pose_bone.rotation_mode = "XYZ"
        pose_bone.rotation_euler = [math.radians(angle) for angle in rotation_degrees]
        pose_bone.scale = (scale, scale, scale)


# Every pose rotation is a quaternion: the FBX exporter reads only the curves matching each bone's current rotation mode.
def clear_pose(rig):
    for pose_bone in rig.pose.bones:
        pose_bone.rotation_mode = "QUATERNION"
        pose_bone.rotation_quaternion = Quaternion()
        pose_bone.scale = (1, 1, 1)
        pose_bone.location = (0, 0, 0)


TEST_POSES = {
    "Brood": {"leg_l0_upper": ((-40, 0, 0), 1), "leg_l0_lower": ((30, 0, 0), 1), "leg_r1_upper": ((35, 0, 0), 1),
              "abdomen": ((12, 0, 8), 1), "head": ((15, 0, 0), 1), "sac_12": ((0, 0, 0), 1.3), "sac_15": ((0, 0, 0), 1.3)},
    "Hatchling": {"leg_l0_upper": ((-35, 0, 0), 1), "leg_r2_upper": ((30, 0, 0), 1), "abdomen": ((15, 0, 0), 1)},
    "Latcher": {"jaw": ((35, 0, 0), 1), "body": ((-15, 0, 0), 1), "tail_1": ((0, 0, 25), 1), "tail_2": ((0, 0, 30), 1),
                "tail_3": ((0, 0, 30), 1), "leg_l0_upper": ((-45, 0, 0), 1), "leg_r0_upper": ((-45, 0, 0), 1)},
    "Adult": {"front_l_upper": ((-35, 0, 0), 1), "front_l_lower": ((45, 0, 0), 1), "neck": ((20, 0, 10), 1),
              "jaw": ((-20, 0, 0), 1), "tail": ((0, 0, 30), 1), "rear_r_upper": ((25, 0, 0), 1)},
}

POSE_SHOTS = {
    "Brood": ((1.2, -1.45, 0.85), (0.0, 0.05, 0.3), 35),
    "Hatchling": ((-2.2, -0.9, 0.55), (-3.0, 0.05, 0.12), 35),
    "Latcher": ((6.38, -0.48, 0.25), (6.03, 0.02, 0.05), 40),
    "Adult": ((14.0, -3.2, 1.6), (11.7, 0, 0.95), 35),
}


def render_poses(out_dir, creatures, lights, human):
    scene = bpy.context.scene
    for light in lights:
        light.hide_render = False
    human.hide_render = False
    scene.world.node_tree.nodes.get("Background").inputs["Color"].default_value = (*srgb_to_linear("#151a20"), 1)
    for creature in creatures:
        rig = creature.parent
        pose_bones(rig, TEST_POSES[creature.name])
        location, target, lens = POSE_SHOTS[creature.name]
        set_camera(scene.camera, location, target, lens)
        scene.render.filepath = os.path.join(out_dir, creature.name.lower() + "_posed.png")
        bpy.ops.render.render(write_still=True)
        clear_pose(rig)


def shade_variants(hex_color, count, spread):
    import colorsys
    red, green, blue = (int(hex_color[i:i + 2], 16) / 255 for i in (1, 3, 5))
    hue, saturation, value = colorsys.rgb_to_hsv(red, green, blue)
    variants = []
    for i in range(count):
        t = i / (count - 1) * 2 - 1
        variants.append(colorsys.hsv_to_rgb((hue + 0.035 * t) % 1.0, min(1.0, saturation * (1 - 0.25 * spread * t)),
                                            min(1.0, value * (1 + spread * t))))
    return variants


def face_variant(center, face_index, count, frequency):
    patch = noise.noise(center * frequency)
    flicker = ((face_index * 2654435761) % 1000) / 500.0 - 1.0
    blend = max(-1.0, min(1.0, 0.75 * patch + 0.55 * flicker))
    return int(round((blend + 1) / 2 * (count - 1)))


def bake_palette(creature, out_dir, cell=4, columns=16, variants=6, spread=0.32, frequency=6.0):
    size = cell * columns
    color_pixels = [1.0] * (size * size * 4)
    glow_pixels = [0.0] * (size * size * 4)
    for index in range(3, len(glow_pixels), 4):
        glow_pixels[index] = 1.0
    materials = list(creature.data.materials)
    cells = {}
    for material_index, material in enumerate(materials):
        glow = [0.0, 0.0, 0.0]
        if material["glow_hex"]:
            glow = [min(1.0, int(material["glow_hex"][i:i + 2], 16) / 255 * material["glow_strength"]) for i in (1, 3, 5)]
        for variant, color in enumerate(shade_variants(material["hex"], variants, spread)):
            cell_index = material_index * variants + variant
            cells[(material_index, variant)] = cell_index
            column, row = cell_index % columns, cell_index // columns
            for y in range(row * cell, (row + 1) * cell):
                for x in range(column * cell, (column + 1) * cell):
                    offset = (y * size + x) * 4
                    color_pixels[offset:offset + 3] = color
                    glow_pixels[offset:offset + 3] = glow
    images = {}
    for suffix, pixels in (("Palette", color_pixels), ("Glow", glow_pixels)):
        image = bpy.data.images.new(PREFIX + creature.name + suffix, size, size)
        image.pixels = pixels
        image.filepath_raw = os.path.join(out_dir, f"{creature.name}{suffix}.png")
        image.file_format = "PNG"
        image.save()
        images[suffix] = image
    uv_layer = creature.data.uv_layers.new(name="Palette")
    for polygon in creature.data.polygons:
        variant = face_variant(polygon.center, polygon.index, variants, frequency)
        cell_index = cells[(polygon.material_index, variant)]
        column, row = cell_index % columns, cell_index // columns
        uv = ((column + 0.5) / columns, (row + 0.5) / columns)
        for loop_index in polygon.loop_indices:
            uv_layer.data[loop_index].uv = uv
    palette_material = bpy.data.materials.new(PREFIX + creature.name + "Palette")
    if hasattr(palette_material, "use_nodes"):
        palette_material.use_nodes = True
    nodes = palette_material.node_tree.nodes
    bsdf = nodes.get("Principled BSDF")
    for suffix, socket in (("Palette", "Base Color"), ("Glow", "Emission Color")):
        texture = nodes.new("ShaderNodeTexImage")
        texture.image = images[suffix]
        texture.interpolation = "Closest"
        palette_material.node_tree.links.new(texture.outputs["Color"], bsdf.inputs[socket])
    bsdf.inputs["Emission Strength"].default_value = 1.0
    bsdf.inputs["Roughness"].default_value = 0.45
    creature.data.materials.clear()
    creature.data.materials.append(palette_material)
    for polygon in creature.data.polygons:
        polygon.material_index = 0


def export_creature(creature, out_dir):
    rig = creature.parent
    display_location = rig.location.copy()
    rig.location = (0, 0, 0)
    view_layer = bpy.context.view_layer
    for obj in view_layer.objects:
        obj.select_set(False)
    creature.select_set(True)
    rig.select_set(True)
    view_layer.objects.active = rig
    bpy.ops.export_scene.fbx(filepath=os.path.join(out_dir, creature.name + ".fbx"), use_selection=True,
                             object_types={"ARMATURE", "MESH"}, add_leaf_bones=False, bake_anim=True,
                             bake_anim_use_all_actions=True, bake_anim_use_nla_strips=False,
                             bake_anim_force_startend_keying=True, bake_anim_simplify_factor=0.0,
                             use_armature_deform_only=True, mesh_smooth_type="FACE", apply_scale_options="FBX_SCALE_ALL")
    rig.location = display_location
    print(f"EXPORT {creature.name}: {len(rig.data.bones)} bones")




FPS = 30
FORWARD = Vector((0, -1, 0))
UP = Vector((0, 0, 1))
HEXAPOD_LEGS = [f"leg_{side}{index}" for side in "lr" for index in range(3)]
# a spider's four legs a side, hips from front to back with the angle each leg splays out at
SPIDER_HIPS = ((-0.07, 35), (-0.035, 75), (0.0, 110), (0.035, 145))
SPIDER_LEGS = [f"leg_{side}{index}" for side in "lr" for index in range(len(SPIDER_HIPS))]
# spiders walk on alternating tetrapods: front and third legs of one side with second and fourth of the other
SPIDER_PHASE = {leg: (0.0 if (index % 2 == 0) == (side == "l") else 0.5) for leg in SPIDER_LEGS
                for side, index in [(leg[4], int(leg[5]))]}
# the burst clip's length and the share of it at which the sacs pop (1.5 s, popping at 1.2 s)
BROOD_BURST_FRAMES, BROOD_POP = 45, 0.8
TRIPOD_PHASE = {"leg_l0": 0.0, "leg_r1": 0.0, "leg_l2": 0.0, "leg_r0": 0.5, "leg_l1": 0.5, "leg_r2": 0.5}
ADULT_LEGS = ["front_l", "front_r", "rear_l", "rear_r"]
ADULT_PHASE = {"rear_l": 0.0, "front_l": 0.25, "rear_r": 0.5, "front_r": 0.75}
# The bow chase runs the adult (scaled 1.3) 12.8 m in 3.103 s with a footfall every 0.324 s. A planted foot sweeps back
# at that ground speed or it skates, so the charge's time on the ground is its stride over that speed: a bounding sprint.
CHARGE_GROUND_SPEED = 12.8 / 3.103 / 1.3
CHARGE_CYCLE = 4 * 0.324
CHARGE_STRIDE = 0.8


def rest_point(rig, bone_name, end):
    bone = rig.data.bones[bone_name]
    return (bone.head_local if end == "head" else bone.tail_local).copy()


def enter_mode(rig, mode):
    view_layer = bpy.context.view_layer
    view_layer.objects.active = rig
    rig.select_set(True)
    bpy.ops.object.mode_set(mode=mode)


def add_control_bones(rig, specs):
    enter_mode(rig, "EDIT")
    edit_bones = rig.data.edit_bones
    for name, head, tail, parent in specs:
        edit_bone = edit_bones.new(name)
        edit_bone.head = head
        edit_bone.tail = tail
        edit_bone.use_deform = False
        edit_bone.parent = edit_bones[parent] if parent else None
    bpy.ops.object.mode_set(mode="OBJECT")


def chain_deviation(rig, bone_names):
    bpy.context.view_layer.update()
    total = 0.0
    for name in bone_names:
        posed = rig.pose.bones[name].matrix
        rest = rig.data.bones[name].matrix_local
        total += (posed.to_translation() - rest.to_translation()).length
        total += (posed.col[0].xyz - rest.col[0].xyz).length + (posed.col[1].xyz - rest.col[1].xyz).length
    return total


def add_leg_ik(rig, chain_bones, target, pole):
    constraint = rig.pose.bones[chain_bones[-1]].constraints.new("IK")
    constraint.target = rig
    constraint.subtarget = target
    constraint.chain_count = len(chain_bones)
    if pole is None:
        print(f"IK {rig.name} {chain_bones[-1]}: no pole, deviation {chain_deviation(rig, chain_bones):.4f}")
        return
    constraint.pole_target = rig
    constraint.pole_subtarget = pole
    best = min((math.radians(a) for a in range(-180, 180, 5)),
               key=lambda angle: (setattr(constraint, "pole_angle", angle), chain_deviation(rig, chain_bones))[1])
    constraint.pole_angle = best
    print(f"IK {rig.name} {chain_bones[-1]}: pole {math.degrees(best):.0f} deviation {chain_deviation(rig, chain_bones):.4f}")


def hexapod_legs(rig, names=HEXAPOD_LEGS):
    legs = {}
    for leg in names:
        hip = rest_point(rig, f"{leg}_upper", "head")
        knee = rest_point(rig, f"{leg}_upper", "tail")
        foot = rest_point(rig, f"{leg}_lower", "tail")
        line = (foot - hip).normalized()
        bend = (knee - hip) - line * (knee - hip).dot(line)
        legs[leg] = {"foot": foot, "bend": bend.normalized(), "upper": (knee - hip).length, "lower": (foot - knee).length}
    return legs


def aim_bone(rig, bone_name, head, direction):
    pose_bone = rig.pose.bones[bone_name]
    pose_bone.rotation_mode = "QUATERNION"
    rest = pose_bone.bone.matrix_local
    turn = rest.col[1].xyz.normalized().rotation_difference(direction.normalized())
    pose_bone.matrix = Matrix.Translation(head) @ (turn.to_matrix() @ rest.to_3x3()).to_4x4()
    bpy.context.view_layer.update()
    pose_bone.keyframe_insert("location", frame=bpy.context.scene.frame_current)
    pose_bone.keyframe_insert("rotation_quaternion", frame=bpy.context.scene.frame_current)


def solve_leg(rig, leg, data, target):
    hip = rig.pose.bones[f"{leg}_upper"].head.copy()
    upper, lower = data["upper"], data["lower"]
    reach = target - hip
    distance = max(abs(upper - lower) + 1e-4, min(upper + lower - 1e-4, reach.length))
    direction = reach.normalized()
    along = (upper * upper - lower * lower + distance * distance) / (2 * distance)
    rise = math.sqrt(max(0.0, upper * upper - along * along))
    side = data["bend"] - direction * data["bend"].dot(direction)
    knee = hip + direction * along + side.normalized() * rise
    foot = hip + direction * distance
    aim_bone(rig, f"{leg}_upper", hip, knee - hip)
    aim_bone(rig, f"{leg}_lower", knee, foot - knee)


def pose_hexapod_frame(rig, legs, frame, body_offset, foot_offsets):
    scene = bpy.context.scene
    scene.frame_set(frame)
    key_offset(rig, "body", body_offset, frame)
    bpy.context.view_layer.update()
    for leg, data in legs.items():
        solve_leg(rig, leg, data, data["foot"] + foot_offsets.get(leg, Vector()))


def gait_offsets(t, phases, stance, stride, lift):
    return {leg: step_offset((t + phase) % 1.0, stance, stride, lift) for leg, phase in phases.items()}


def animate_latcher(rig):
    legs = hexapod_legs(rig)
    clips = []
    frames = 90
    new_action(rig, "Latcher_Idle")
    for frame in range(frames + 1):
        t = frame / frames
        tap = {"leg_l0": UP * 0.025 * twitch(t, 0.5, 0.05) + FORWARD * 0.01 * twitch(t, 0.5, 0.05)}
        pose_hexapod_frame(rig, legs, frame, UP * 0.003 * wave(t, 3), tap)
        key_rotation(rig, "jaw", (14 * twitch(t, 0.3) + 20 * twitch(t, 0.75, 0.025), 0, 0), frame)
        for k, bone in enumerate(("tail_1", "tail_2", "tail_3")):
            key_rotation(rig, bone, (0, 0, (8 + 4 * k) * wave(t, 1, -0.12 * k)), frame)
    clips.append(("Latcher_Idle", frames))

    frames = 16
    new_action(rig, "Latcher_Crawl")
    for frame in range(frames + 1):
        t = frame / frames
        pose_hexapod_frame(rig, legs, frame, UP * 0.004 * wave(t, 2), gait_offsets(t, TRIPOD_PHASE, 0.55, 0.07, 0.03))
        key_rotation(rig, "jaw", (6, 0, 0), frame)
        for k, bone in enumerate(("tail_1", "tail_2", "tail_3")):
            key_rotation(rig, bone, (0, 0, 10 * wave(t, 1, -0.15 * k)), frame)
    clips.append(("Latcher_Crawl", frames))

    frames = 15
    new_action(rig, "Latcher_Snap")
    for frame in range(frames + 1):
        keys = ((0, 0, 0), (5, 40, -0.005), (8, -2, 0.02), (11, 4, 0.01), (15, 0, 0))
        before = max(k for k in keys if k[0] <= frame)
        after = min(k for k in keys if k[0] >= frame)
        mix = 0.0 if after[0] == before[0] else (frame - before[0]) / (after[0] - before[0])
        jaw = before[1] + (after[1] - before[1]) * mix
        jolt = before[2] + (after[2] - before[2]) * mix
        pose_hexapod_frame(rig, legs, frame, FORWARD * jolt, {})
        key_rotation(rig, "jaw", (jaw, 0, 0), frame)
    clips.append(("Latcher_Snap", frames))

    frames = 36
    new_action(rig, "Latcher_Pounce")
    distance, height = 0.9, 0.35
    for frame in range(frames + 1):
        if frame <= 10:
            body, reach = -UP * 0.03 * (frame / 10), 0.0
        elif frame <= 24:
            flight = (frame - 10) / 14
            body = FORWARD * distance * flight + UP * (height * math.sin(math.pi * flight) - 0.03 * (1 - flight))
            reach = math.sin(math.pi * flight)
        else:
            settle = (frame - 24) / 12
            body, reach = FORWARD * distance - UP * 0.015 * math.sin(math.pi * settle), 0.0
        planted = FORWARD * (distance if frame > 24 else 0.0)
        feet = {leg: planted if reach == 0.0 else body + FORWARD * 0.05 * reach + UP * 0.02 * reach for leg in legs}
        pose_hexapod_frame(rig, legs, frame, body, feet)
        key_rotation(rig, "jaw", (35 * twitch(frame / frames, 0.5, 0.18), 0, 0), frame)
        for k, bone in enumerate(("tail_1", "tail_2", "tail_3")):
            key_rotation(rig, bone, (0, 0, 25 * math.sin(math.pi * min(1.0, frame / 24)) * (1 + 0.3 * k)), frame)
    clips.append(("Latcher_Pounce", frames))
    return clips


def animate_brood(rig):
    legs = hexapod_legs(rig)
    sacs = [bone.name for bone in rig.data.bones if bone.name.startswith("sac_")]
    clips = []
    for name, frames, walking in (("Brood_Idle", 90, False), ("Brood_Crawl", 24, True)):
        new_action(rig, name)
        for frame in range(frames + 1):
            t = frame / frames
            cycles = 1 if walking else 3
            feet = gait_offsets(t, TRIPOD_PHASE, 0.6, 0.12, 0.04) if walking else {}
            pose_hexapod_frame(rig, legs, frame, UP * (0.005 if walking else 0.002) * wave(t, 2 if walking else 3), feet)
            key_rotation(rig, "abdomen", (3 * wave(t, cycles), 0, 4 * wave(t, 1, 0.25)), frame)
            key_rotation(rig, "head", (3 * wave(t, 2) if walking else 10 * twitch(t, 0.4), 0 if walking else 8 * twitch(t, 0.8), 0), frame)
            for k, sac in enumerate(sacs):
                key_scale(rig, sac, 1 + 0.09 * wave(t, cycles, k * 0.37), frame)
        clips.append((name, frames))
    # the burst: the sacs swell and throb while the body shivers, then pop at BROOD_POP and stay gone
    frames = BROOD_BURST_FRAMES
    new_action(rig, "Brood_Burst")
    for frame in range(frames + 1):
        t = frame / frames
        pose_hexapod_frame(rig, legs, frame, UP * 0.008 * wave(t, 7) * min(1.0, t * 2), {})
        key_rotation(rig, "abdomen", (6 * wave(t, 5) + 18 * twitch(t, BROOD_POP, 0.05), 0, 4 * wave(t, 3)), frame)
        key_rotation(rig, "head", (-25 * twitch(t, BROOD_POP, 0.06), 0, 6 * wave(t, 7)), frame)
        for k, sac in enumerate(sacs):
            swell = 1 + 0.55 * min(1.0, t / BROOD_POP) + 0.12 * wave(t, 6, k * 0.37)
            key_scale(rig, sac, swell if t < BROOD_POP else 0.01, frame)
    clips.append(("Brood_Burst", frames))
    return clips


def animate_hatchling(rig):
    legs = hexapod_legs(rig, SPIDER_LEGS)
    frames = 12
    new_action(rig, "Hatchling_Skitter")
    for frame in range(frames + 1):
        t = frame / frames
        pose_hexapod_frame(rig, legs, frame, UP * 0.004 * wave(t, 2), gait_offsets(t, SPIDER_PHASE, 0.55, 0.07, 0.035))
        key_rotation(rig, "abdomen", (4 * wave(t, 2), 0, 5 * wave(t, 1)), frame)
    return [("Hatchling_Skitter", frames)]




def setup_adult_ik(rig):
    specs, chains = [], []
    for leg in ADULT_LEGS:
        hip = rest_point(rig, f"{leg}_upper", "head")
        knee = rest_point(rig, f"{leg}_upper", "tail")
        ankle = rest_point(rig, f"{leg}_lower", "tail")
        ball = rest_point(rig, f"{leg}_foot", "tail")
        size = 0.05
        pole = knee + (knee - (hip + ankle) / 2).normalized() * 0.4
        specs += [(f"ball_{leg}", ball, ball + UP * size, "root"), (f"ankle_{leg}", ankle, ankle + UP * size, f"ball_{leg}"),
                  (f"pole_{leg}", pole, pole + UP * size, "root")]
        chains.append((leg, [f"{leg}_upper", f"{leg}_lower"], f"ankle_{leg}", f"pole_{leg}"))
    add_control_bones(rig, specs)
    for leg, chain, target, pole in chains:
        add_leg_ik(rig, chain, target, pole)
        track = rig.pose.bones[f"{leg}_foot"].constraints.new("DAMPED_TRACK")
        track.target = rig
        track.subtarget = f"ball_{leg}"
        track.head_tail = 1.0


def new_action(rig, name):
    action = bpy.data.actions.new(name)
    action.use_fake_user = True
    rig.animation_data_create()
    rig.animation_data.action = action
    clear_pose(rig)
    return action


def key_offset(rig, bone_name, offset, frame):
    pose_bone = rig.pose.bones[bone_name]
    pose_bone.location = pose_bone.bone.matrix_local.to_3x3().inverted() @ Vector(offset)
    pose_bone.keyframe_insert("location", frame=frame)


def key_rotation(rig, bone_name, degrees, frame):
    pose_bone = rig.pose.bones[bone_name]
    pose_bone.rotation_mode = "QUATERNION"
    pose_bone.rotation_quaternion = Euler([math.radians(d) for d in degrees]).to_quaternion()
    pose_bone.keyframe_insert("rotation_quaternion", frame=frame)


def key_scale(rig, bone_name, scale, frame):
    pose_bone = rig.pose.bones[bone_name]
    pose_bone.scale = (scale, scale, scale)
    pose_bone.keyframe_insert("scale", frame=frame)


def step_offset(phase, stance, stride, lift):
    if phase < stance:
        return FORWARD * (stride / 2 - stride * phase / stance)
    swing = (phase - stance) / (1 - stance)
    return FORWARD * (-stride / 2 + stride * swing) + UP * lift * math.sin(math.pi * swing)


def key_gait(rig, controls, phases, frames, stance, stride, lift):
    for frame in range(frames + 1):
        t = frame / frames
        for leg, control in controls.items():
            key_offset(rig, control, step_offset((t + phases[leg]) % 1.0, stance, stride, lift), frame)


def wave(t, cycles=1.0, offset=0.0):
    return math.sin(math.tau * (t * cycles + offset))


def twitch(t, at, width=0.04):
    return math.exp(-((t - at) / width) ** 2)


# Holds each value until the next key's moment, then snaps to it within `blend` of the cycle: a motion with no ease in
# its holds, which reads as a body moved by something other than muscle. Keys are (moment, value) over one looping cycle.
def jerk(t, keys, blend=0.03):
    keys = sorted(keys)
    index = max((i for i, (moment, _) in enumerate(keys) if moment <= t), default=len(keys) - 1)
    moment, value = keys[index]
    previous = keys[index - 1][1]
    elapsed = (t - moment) % 1.0
    progress = min(1.0, elapsed / blend)
    return previous + (value - previous) * progress * progress * (3 - 2 * progress)


def animate_adult(rig):
    setup_adult_ik(rig)
    controls = {leg: f"ball_{leg}" for leg in ADULT_LEGS}
    clips = []
    frames = 120
    new_action(rig, "Adult_Idle")
    for frame in range(frames + 1):
        t = frame / frames
        key_offset(rig, "hips", UP * 0.01 * wave(t, 2), frame)
        key_rotation(rig, "chest", (2.5 * wave(t, 2), 0, 0), frame)
        key_rotation(rig, "neck", (3 * wave(t, 1), 0, 6 * wave(t, 1, 0.2)), frame)
        key_rotation(rig, "head", (0, 0, 14 * twitch(t, 0.62, 0.02)), frame)
        key_rotation(rig, "jaw", (5 * wave(t, 3), 0, 0), frame)
        key_rotation(rig, "tail", (0, 0, 12 * wave(t, 1, 0.1)), frame)
    clips.append(("Adult_Idle", frames))

    frames = 48
    new_action(rig, "Adult_Walk")
    key_gait(rig, controls, ADULT_PHASE, frames, 0.75, 0.42, 0.09)
    for frame in range(frames + 1):
        t = frame / frames
        key_offset(rig, "hips", UP * 0.014 * wave(t, 2, 0.25), frame)
        key_rotation(rig, "hips", (0, 0, 3 * wave(t, 1)), frame)
        key_rotation(rig, "neck", (3 * wave(t, 2), 0, -4 * wave(t, 1)), frame)
        key_rotation(rig, "jaw", (4 * wave(t, 2), 0, 0), frame)
        key_rotation(rig, "tail", (0, 0, 10 * wave(t, 1, 0.3)), frame)
    clips.append(("Adult_Walk", frames))

    # The charge keeps the walk's frame count and footfall phases, so a run timed to footstep audio stays on its beats; the
    # rest is low and wrong: a body that drops hard just after every footfall and surges on, long slamming strides, a head
    # that holds still and then snaps to a new angle, a jaw clacking and the tail lashing high.
    new_action(rig, "Adult_Charge")
    key_gait(rig, controls, ADULT_PHASE, frames, CHARGE_STRIDE / (CHARGE_GROUND_SPEED * CHARGE_CYCLE), CHARGE_STRIDE, 0.24)
    head_turn = ((0.05, 16), (0.29, -11), (0.46, 24), (0.71, -18), (0.9, 5))
    head_tilt = ((0.12, -26), (0.38, 9), (0.6, 32), (0.83, -7))
    neck_jab = ((0.2, 0), (0.56, -14), (0.64, 6), (0.95, -4))
    for frame in range(frames + 1):
        t = frame / frames
        # a foot lands on every quarter of the cycle; the body takes the landing just after it
        step = (t * 4) % 1.0
        impact = twitch(step, 0.24, 0.09) + twitch(step, 1.24, 0.09) + twitch(step, -0.76, 0.09)
        key_offset(rig, "hips", UP * (-0.1 - 0.1 * impact) + FORWARD * 0.05 * wave(step, 1, -0.15), frame)
        key_rotation(rig, "hips", (-4, 0, 6 * wave(t, 1)), frame)
        key_rotation(rig, "chest", (12 + 3 * impact, 5 * wave(t, 1, 0.5), 0), frame)
        # the head holds steady against the body's landings, so only its own slow snaps move it
        key_rotation(rig, "neck", (6 - 13 * impact + jerk(t, neck_jab), 0, 0.5 * jerk(t, head_turn)), frame)
        key_rotation(rig, "head", (-14 + 10 * impact, jerk(t, head_tilt), jerk(t, head_turn)), frame)
        clacks = twitch(t, 0.18, 0.02) + twitch(t, 0.25, 0.02) + twitch(t, 0.62, 0.02) + twitch(t, 0.69, 0.02)
        key_rotation(rig, "jaw", (24 - 16 * clacks, 0, 0), frame)
        key_rotation(rig, "tail", (-16 + 5 * wave(t, 4), 0, 24 * wave(t, 2, 0.15)), frame)
    clips.append(("Adult_Charge", frames))

    frames = 60
    new_action(rig, "Adult_Roar")
    for frame in range(frames + 1):
        t = frame / frames
        rise = min(1.0, t / 0.25) if t < 0.7 else max(0.0, 1 - (t - 0.7) / 0.3)
        tremble = 1.5 * math.sin(frame * 2.2) * rise
        key_offset(rig, "hips", UP * 0.03 * rise, frame)
        key_rotation(rig, "chest", (-6 * rise, 0, 0), frame)
        key_rotation(rig, "neck", (-18 * rise + tremble, 0, 0), frame)
        key_rotation(rig, "head", (-10 * rise, 0, tremble), frame)
        key_rotation(rig, "jaw", (22 * rise + tremble, 0, 0), frame)
        key_rotation(rig, "tail", (0, 0, 20 * rise * math.sin(frame * 0.5)), frame)
    clips.append(("Adult_Roar", frames))
    return clips


def channelbag(action):
    from bpy_extras import anim_utils
    return anim_utils.action_get_channelbag_for_slot(action, action.slots[0])


def bake_clips(rig, clips):
    scene = bpy.context.scene
    scene.render.fps = FPS
    for name, frames in clips:
        action = bpy.data.actions[name]
        rig.animation_data.action = action
        enter_mode(rig, "POSE")
        bpy.ops.pose.select_all(action="SELECT")
        bpy.ops.nla.bake(frame_start=0, frame_end=frames, only_selected=True, visual_keying=True,
                         clear_constraints=False, use_current_action=True, bake_types={"POSE"})
        bpy.ops.object.mode_set(mode="OBJECT")
        action.use_frame_range = True
        action.frame_start, action.frame_end = 0, frames
    for pose_bone in rig.pose.bones:
        for constraint in list(pose_bone.constraints):
            pose_bone.constraints.remove(constraint)
    controls = [bone.name for bone in rig.data.bones if not bone.use_deform]
    for name, _ in clips:
        bag = channelbag(bpy.data.actions[name])
        for curve in list(bag.fcurves):
            if any(f'"{control}"' in curve.data_path for control in controls):
                bag.fcurves.remove(curve)
    enter_mode(rig, "EDIT")
    for control in controls:
        rig.data.edit_bones.remove(rig.data.edit_bones[control])
    bpy.ops.object.mode_set(mode="OBJECT")
    rig.animation_data.action = None
    clear_pose(rig)


ANIMATORS = {"Brood": animate_brood, "Latcher": animate_latcher, "Adult": animate_adult, "Hatchling": animate_hatchling}


def animate_creatures(creatures):
    clip_list = {}
    for creature in creatures:
        rig = creature.parent
        clips = ANIMATORS[creature.name](rig)
        bake_clips(rig, clips)
        clip_list[creature.name] = clips
        print(f"CLIPS {creature.name}: " + ", ".join(f"{name} ({frames} frames)" for name, frames in clips))
    return clip_list


SHEET_SHOTS = {"Latcher_Pounce": ((7.7, -0.55, 0.45), (6.0, -0.5, 0.15), 30)}


def render_contact_sheets(out_dir, creatures, clip_list, columns=4):
    import numpy
    scene = bpy.context.scene
    scene.render.resolution_x, scene.render.resolution_y = 600, 400
    scene.eevee.taa_render_samples = 16
    for creature in creatures:
        rig = creature.parent
        for name, frames in clip_list[creature.name]:
            location, target, lens = SHEET_SHOTS.get(name, POSE_SHOTS[creature.name])
            set_camera(scene.camera, location, target, lens)
            rig.animation_data.action = bpy.data.actions[name]
            tiles = []
            for i in range(columns * 2):
                scene.frame_set(round(frames * i / (columns * 2)))
                path = os.path.join(out_dir, "frame.png")
                scene.render.filepath = path
                bpy.ops.render.render(write_still=True)
                image = bpy.data.images.load(path)
                tiles.append(numpy.array(image.pixels[:]).reshape(400, 600, 4))
                bpy.data.images.remove(image)
            rows = [numpy.concatenate(tiles[r * columns:(r + 1) * columns], axis=1) for r in (1, 0)]
            sheet = numpy.concatenate(rows, axis=0)
            output = bpy.data.images.new(name + "_sheet", sheet.shape[1], sheet.shape[0])
            output.pixels = sheet.ravel()
            output.filepath_raw = os.path.join(out_dir, f"sheet_{name}.png")
            output.file_format = "PNG"
            output.save()
        rig.animation_data.action = None
        scene.frame_set(0)




def build_lab():
    collection = fresh_lab_collection()
    add_plane("Floor", make_material("Floor", "#2b3037", 0.8), (6, 0, 0), (40, 20), collection)
    brood = build_brood((0, 0, 0), collection)
    hatchling = build_hatchling((0, 0, 0), collection)
    hatchling.parent.location = (-3, 0, 0)
    latcher = build_latcher((0, 0, 0), collection)
    adult = build_adult((0, 0, 0), collection)
    latcher.parent.location = (6, 0, 0)
    adult.parent.location = (12, 0, 0)
    human = build_reference_human((10.9, 0.1, 0), collection)
    lights = (studio_lights("Brood", (0, 0.2, 0.4), 1.0, collection)
              + studio_lights("Latcher", (6, 0, 0.15), 0.6, collection)
              + studio_lights("Adult", (12, 0, 1.2), 1.8, collection)
              + studio_lights("Hatchling", (-3, 0.05, 0.12), 0.5, collection))
    for obj in (brood, latcher, adult, hatchling):
        print(f"TRIS {obj.name}: {sum(len(p.vertices) - 2 for p in obj.data.polygons)}")
    return collection, human, lights, [brood, latcher, adult, hatchling]


def set_camera(camera, location, target, lens):
    camera.location = location
    camera.rotation_euler = (Vector(target) - Vector(location)).to_track_quat("-Z", "Y").to_euler()
    camera.data.lens = lens


def render_previews(out_dir, collection, human, lights):
    scene = bpy.context.scene
    engines = {e.identifier for e in scene.render.bl_rna.properties["engine"].enum_items}
    scene.render.engine = "BLENDER_EEVEE" if "BLENDER_EEVEE" in engines else "BLENDER_EEVEE_NEXT"
    scene.render.resolution_x, scene.render.resolution_y = 1500, 1000
    scene.eevee.taa_render_samples = 64
    world = scene.world or bpy.data.worlds.new("World")
    scene.world = world
    if hasattr(world, "use_nodes"):
        world.use_nodes = True
    world.node_tree.nodes.get("Background").inputs["Color"].default_value = (*srgb_to_linear("#151a20"), 1)
    camera = bpy.data.objects.new("PreviewCamera", bpy.data.cameras.new(PREFIX + "Camera"))
    collection.objects.link(camera)
    scene.camera = camera
    shots = [
        ("brood", (1.2, -1.45, 0.85), (0.0, 0.05, 0.3), 35),
        ("brood_side", (1.75, 0.1, 0.5), (0.0, 0.05, 0.3), 35),
        ("latcher_front", (6.38, -0.48, 0.25), (6.03, 0.02, 0.05), 40),
        ("latcher_mouth", (6.1, -0.33, 0.12), (6.0, -0.11, 0.065), 50),
        ("latcher_side", (6.6, 0.1, 0.2), (6.05, 0.03, 0.05), 40),
        ("latcher_top", (6.3, -0.3, 0.6), (6.05, 0.02, 0.04), 40),
        ("adult_full", (14.0, -3.2, 1.6), (11.7, 0, 0.95), 35),
        ("adult_side", (15.2, -0.5, 1.2), (12.0, 0, 0.95), 35),
        ("adult_face", (12.55, -2.05, 1.62), (12.0, -1.1, 1.5), 55),
        ("adult_haunch", (11.05, 0.75, 2.45), (11.85, 0.36, 1.45), 40),
        ("adult_shoulder", (11.0, -1.0, 2.5), (11.84, -0.46, 1.75), 40),
    ]
    for name, location, target, lens in shots:
        set_camera(camera, location, target, lens)
        scene.render.filepath = os.path.join(out_dir, name + ".png")
        bpy.ops.render.render(write_still=True)
    for light in lights:
        light.hide_render = True
    human.hide_render = True
    world.node_tree.nodes.get("Background").inputs["Color"].default_value = (*srgb_to_linear("#030405"), 1)
    add_light("CorridorTube", "AREA", (12.3, -1.6, 2.9), 60, collection, (0.8, 0.9, 1.0), 0.3, (12.0, -0.6, 1.2))
    set_camera(camera, (12.35, -3.4, 1.65), (12.0, -0.6, 1.25), 40)
    scene.render.filepath = os.path.join(out_dir, "adult_dark.png")
    bpy.ops.render.render(write_still=True)


if bpy.app.background:
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj, do_unlink=True)
    output = sys.argv[sys.argv.index("--") + 1]
    os.makedirs(output, exist_ok=True)
    collection, human, lights, creatures = build_lab()
    export_dir = os.path.join(output, "export")
    os.makedirs(export_dir, exist_ok=True)
    for creature in creatures:
        bake_palette(creature, export_dir)
    render_previews(output, collection, human, lights)
    render_poses(output, creatures, lights, human)
    clip_list = animate_creatures(creatures)
    clip_names = {name for clips in clip_list.values() for name, _ in clips}
    for action in list(bpy.data.actions):
        if action.name not in clip_names:
            bpy.data.actions.remove(action)
    render_contact_sheets(output, creatures, clip_list)
    for creature in creatures:
        export_creature(creature, export_dir)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(export_dir, "creatures.blend"))
else:
    build_lab()
