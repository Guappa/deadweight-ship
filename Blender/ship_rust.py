import math

from mathutils import Vector

from rust_layout import PUDDLES, STREAKS, uv_rect
from ship_soft import UP

DECAL_LIFT = 0.004


def decal(mesh, corners, uv):
    u0, v0, u1, v1 = uv
    mesh.add(corners, [(0, 1, 2, 3)], "rust", uvs=[(u0, v0), (u1, v0), (u1, v1), (u0, v1)])


def rust_streak(mesh, rng, top, inward, width, length):
    inward = Vector(inward).normalized()
    right = (-inward).cross(UP).normalized()
    top = Vector(top) + inward * DECAL_LIFT
    bottom = top - UP * length
    decal(mesh, [bottom - right * width / 2, bottom + right * width / 2, top + right * width / 2, top - right * width / 2],
          uv_rect("streak", rng.randrange(STREAKS)))


def rust_puddle(mesh, rng, center, radius):
    angle = rng.uniform(0, math.pi)
    along = Vector((math.cos(angle), math.sin(angle), 0))
    across = UP.cross(along)
    center = Vector(center) + UP * DECAL_LIFT
    decal(mesh, [center - along * radius - across * radius, center + along * radius - across * radius,
                 center + along * radius + across * radius, center - along * radius + across * radius],
          uv_rect("puddle", rng.randrange(PUDDLES)))
