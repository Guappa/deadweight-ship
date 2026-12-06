import math

from mathutils import Matrix, Vector

from ship_cockpit import PRINT_LIFT, lamp_panel, quad
from ship_furniture import Frame
from ship_medical import ring
from ship_props import LOCAL_FORWARD, ORIGIN
from ship_soft import UP, cap, loft, rounded_bar
from ship_terminal import screen_face

HUB_RADIUS, HUB_HEIGHT = 0.7, 1.0
POD_INNER, POD_LENGTH, POD_WIDTH = 0.78, 2.0, 0.84
SHELL_BOTTOM, SHELL_TOP, RIM_HEIGHT = 0.32, 0.72, 0.1
CANOPY_RISE, CANOPY_OPEN_DEGREES = 0.34, 45
POD_ANGLES = (0, 60, 120, 180, 240, 300)
# the pods that stay sealed; the rest stand open like wings
SEALED_PODS = (1, 4)
# head on the pillow at the hub end, heels at the far end of the padding
SLEEPER_PELVIS_FROM_POD_START, SLEEPER_PELVIS_LIFT = 1.0, 0.1
# getting up puts the player just past the pod's foot, out in the open; the chamber's walls leave room for that at every angle
POD_EXIT_CLEARANCE = 0.32


# The chamber's centre: an octagonal console under a stepped crown that glows at its top, its control board and readout
# facing the door.
def cryo_hub(mesh, fixtures):
    frame = Frame(ORIGIN, LOCAL_FORWARD)
    mesh.cylinder(ORIGIN, UP * HUB_HEIGHT, HUB_RADIUS, "pod", sides=8)
    crown = [ring(ORIGIN, radius, z, 8) for radius, z in ((HUB_RADIUS, HUB_HEIGHT), (0.56, HUB_HEIGHT + 0.22), (0.3, HUB_HEIGHT + 0.38))]
    loft(mesh, crown, "pod", lambda point: Vector((point.x, point.y, 0.4)), smooth=False)
    cap(mesh, ring(ORIGIN, 0.3, HUB_HEIGHT + 0.38, 8), "lab_light", UP)
    front = HUB_RADIUS * math.cos(math.pi / 8)
    frame.box(mesh, (-0.32, 0.32), (front - 0.05, front + 0.14), (0.42, HUB_HEIGHT - 0.04), "pod")
    face = front + 0.14
    lamp_panel(mesh, frame.at(-0.29, face + 0.001, 0.46), frame.right, UP, frame.forward, 0.58, 0.3, 97, block=(0.24, 0.1), pitch=0.045)
    screen_face(mesh, frame.at(0.0, face + 0.003, 0.86), frame.forward, 0.12, 0.06, "readout")
    emblem = frame.at(0.0, face + PRINT_LIFT, 0.62)
    quad(mesh, emblem, frame.right, UP, 0.07, 0.07, "key_red", frame.forward)
    quad(mesh, emblem + frame.forward * PRINT_LIFT, frame.right, UP, 0.055, 0.055, "pod", frame.forward)
    quad(mesh, emblem + frame.forward * 2 * PRINT_LIFT + UP * 0.01, frame.right, UP, 0.028, 0.02, "ind_blue", frame.forward)
    fixtures.solid_cylinder(ORIGIN, HUB_RADIUS, HUB_HEIGHT + 0.38)


def canopy_arc(along, half_width, base):
    return [Vector((half_width * math.cos(math.pi * k / 12), along, base + CANOPY_RISE * math.sin(math.pi * k / 12))) for k in range(13)]


# A sleeper pod reaching out from the hub: a white shell on a plinth with raised rims round its padding and a pillow at the
# hub end, under a glass canopy hinged at that end, either sealed down or swung up like a wing.
def cryo_pod(mesh, fixtures, sealed):
    frame = Frame(ORIGIN, LOCAL_FORWARD)
    start, end = POD_INNER, POD_INNER + POD_LENGTH
    half = POD_WIDTH / 2
    frame.box(mesh, (-0.26, 0.26), (start + 0.15, end - 0.25), (0.0, SHELL_BOTTOM), "pod")
    rounded_bar(mesh, frame.at(0, start, SHELL_BOTTOM), frame.forward, POD_LENGTH, frame.right, UP, POD_WIDTH, SHELL_TOP - SHELL_BOTTOM, "pod", radius=0.12)
    for side in (-1, 1):
        rounded_bar(mesh, frame.at(side * (half - 0.06), start + 0.02, SHELL_TOP), frame.forward, POD_LENGTH - 0.04, frame.right, UP, 0.1, RIM_HEIGHT, "pod",
                    radius=0.04)
    rounded_bar(mesh, frame.at(-half + 0.11, end - 0.07, SHELL_TOP), frame.right, POD_WIDTH - 0.22, frame.forward, UP, 0.1, RIM_HEIGHT, "pod", radius=0.04)
    rounded_bar(mesh, frame.at(0, start + 0.1, SHELL_TOP), frame.forward, POD_LENGTH - 0.22, frame.right, UP, POD_WIDTH - 0.24, 0.05, "pod_pad", radius=0.02)
    rounded_bar(mesh, frame.at(0, start + 0.14, SHELL_TOP + 0.05), frame.forward, 0.3, frame.right, UP, 0.42, 0.07, "pod_pad", radius=0.03)
    base = SHELL_TOP + RIM_HEIGHT
    hinge = Vector((0, start + 0.04, base))
    near, far = canopy_arc(start + 0.04, half - 0.04, base), canopy_arc(end - 0.04, half - 0.04, base)
    if not sealed:
        turn = Matrix.Rotation(math.radians(CANOPY_OPEN_DEGREES), 3, Vector((1, 0, 0)))
        near = [hinge + turn @ (point - hinge) for point in near]
        far = [hinge + turn @ (point - hinge) for point in far]
    middle = lambda point: point - (near[0] + near[-1]) / 2 - (point - (near[0] + near[-1]) / 2).project((far[0] - near[0]).normalized())
    loft(mesh, [near, far], "glass", middle, closed=False)
    cap(mesh, near, "glass", near[0] - far[0])
    cap(mesh, far, "glass", far[0] - near[0])
    for arc in (near, far):
        for a, b in zip(arc, arc[1:]):
            mesh.cylinder(a, b, 0.012, "steel", sides=6)
    top = len(near) // 2
    spine = (far[top] - near[top]).normalized() * 0.015
    mesh.cylinder(near[top] - spine, far[top] + spine, 0.012, "steel", sides=6)
    frame.solid(fixtures, (-half, half), (start, end), (0.0, base))
    if not sealed:
        pelvis_ahead = start + SLEEPER_PELVIS_FROM_POD_START
        fixtures.lying_seat("Hypersleep Pod", frame.at(0, pelvis_ahead, SHELL_TOP + 0.05 + SLEEPER_PELVIS_LIFT), -frame.forward, 0.0,
                            frame.at(0, end + POD_EXIT_CLEARANCE, 0.0))
