import json

from mathutils import Vector

from ship_lift import DECK_FLOORS, direction_to_unity, to_unity

# The pipe burst on the cold line (deck B), in plan coordinates: the coolant pipe along the north wall gives way just ahead
# of whoever walks the line, venting a jet of freezing vapour down into the corridor for as long as its sound hisses.
FLOOR = DECK_FLOORS[1]
# the frost pipes' lower coolant line: 0.18 m out from the north wall's inner face (y 11.4), 2.55 m up, 0.07 m thick
PIPE_Y, PIPE_HEIGHT, PIPE_RADIUS = 11.4 - 0.18, 2.55, 0.07
BURST_X = 64.5
# down and out into the corridor: cold vapour sinks as it leaves
JET_DIRECTION = Vector((0.0, -0.55, -0.85)).normalized()
# a trigger just short of the pipe on each side, so it bursts as a player walking the line either way is all but under it
TRIGGERS = (((63.2, 8.6, FLOOR), (64.0, 11.4, FLOOR + 2.4)), ((65.0, 8.6, FLOOR), (65.8, 11.4, FLOOR + 2.4)))
# the clip's burst comes 0.12 s in and peaks at 0.34 s; the hiss holds from 2.5 s and fades out between 9.1 and 9.7 s
BURST, PEAK, SETTLED, FADE_START, FADE_END = 0.12, 0.34, 2.5, 9.1, 9.7
SECONDS = 10.5


def write_pipe_burst(path):
    triggers = []
    for low, high in TRIGGERS:
        corner_a, corner_b = to_unity(low), to_unity(high)
        triggers.append({"min": [min(a, b) for a, b in zip(corner_a, corner_b)], "max": [max(a, b) for a, b in zip(corner_a, corner_b)]})
    nozzle = Vector((BURST_X, PIPE_Y, FLOOR + PIPE_HEIGHT)) + JET_DIRECTION * PIPE_RADIUS
    entry = {
        "seconds": SECONDS, "triggers": triggers,
        "nozzle": to_unity(tuple(nozzle)), "direction": direction_to_unity(tuple(JET_DIRECTION)),
        "burst": BURST, "peak": PEAK, "settled": SETTLED, "fadeStart": FADE_START, "fadeEnd": FADE_END,
    }
    with open(path, "w", encoding="utf-8") as handle:
        json.dump(entry, handle, indent=1)
    return len(triggers)
