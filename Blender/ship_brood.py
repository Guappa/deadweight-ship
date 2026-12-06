import json
import random

from mathutils import Vector

from ship_lift import DECK_FLOORS, direction_to_unity, to_unity

# The brood event on the plant floor (deck B), in plan coordinates and seconds from the trigger. Whoever comes in from the
# lift's vestibule meets it: the brood bursts from behind the third tank, scuttles across the floor at them and stops
# short, its sacs throb and burst, and the hatchlings scatter to hide under the plant while the brood flees back behind
# the tanks. Every creature ends sunk out of sight below the floor behind something, so nothing pops away in view.
FLOOR = DECK_FLOORS[1]
# one trigger inside each way in that players take: the archway from the lift's vestibule and the aft stairs' foot
TRIGGERS = (((27.2, 8.7, FLOOR), (28.8, 13.0, FLOOR + 2.4)), ((15.6, 8.7, FLOOR), (17.4, 10.2, FLOOR + 2.4)))
HIDE = (14.8, 18.7)
# the stinger's hit, 2.84 s into its clip (it starts with the event), lands as the brood stops
STINGER_HIT = 2.84
# the brood's run: out from behind the tank, between the tank and the first pump, across the floor into the open south
# lane, stopping where the tool cage doesn't hide it from the archway; times are shares of the run
RUN_PATH = ((0.0, HIDE), (0.19, (16.6, 17.4)), (0.48, (17.6, 14.0)), (0.77, (19.6, 11.0)), (1.0, (22.2, 10.0)))
RUN = tuple((share * STINGER_HIT, point) for share, point in RUN_PATH)
BURST_START, BURST_SECONDS, POP_SHARE = STINGER_HIT, 1.5, 0.8
POP = BURST_START + BURST_SECONDS * POP_SHARE
FLEE_START = BURST_START + BURST_SECONDS
FLEE = ((FLEE_START, (22.2, 10.0)), (FLEE_START + 0.9, (19.0, 12.5)), (FLEE_START + 1.8, (16.6, 17.4)), (FLEE_START + 2.3, HIDE))
SINK_SECONDS, SINK_DEPTH = 0.3, 0.7
# where the hatchlings run to hide: under the tanks, pumps, benches, tool cage and shelf, and out through the archways
HIDING = ((21.4, 16.3), (19.0, 16.3), (14.8, 16.0), (12.4, 16.0), (24.5, 14.0), (24.5, 12.0), (24.0, 7.9), (16.5, 7.9),
          (26.8, 19.3), (24.6, 19.3), (30.5, 9.6))
HATCHLING_SPEED = (2.0, 2.8)
SPLAT = (22.2, 10.0)
# the sacs' sound pops 0.2 s into its clip; the scatter's first burst of clicks comes 0.78 s into its own, so it starts
# just before the pop, its quiet opening under the burst and its clicks landing as the hatchlings move
SAC_SOUND_LEAD, SCATTER_SOUND_LEAD = 0.2, 0.5
# long enough for the goo to fade, short of the event's cooldown
SECONDS = 60.0
SPLAT_FADE = (20.0, 55.0)


def heading_keys(points, floor):
    keys = []
    for index, (time, (x, y)) in enumerate(points):
        ahead = points[min(index + 1, len(points) - 1)][1]
        behind = points[max(index - 1, 0)][1]
        heading = (ahead[0] - behind[0], ahead[1] - behind[1], 0.0)
        keys.append({"time": time, "position": to_unity((x, y, floor)), "heading": direction_to_unity(heading),
                     "up": direction_to_unity((0, 0, 1))})
    return keys


def sunk(keys, depth):
    last = dict(keys[-1])
    position = list(last["position"])
    position[1] -= depth
    last["time"] = keys[-1]["time"] + SINK_SECONDS
    last["position"] = position
    return keys + [last]


# The run, a hold facing the way it came while it bursts, then the flight back behind the tank.
def brood_route():
    run = heading_keys(RUN, FLOOR)
    hold = dict(run[-1], time=FLEE_START - 0.2)
    return run + [hold] + sunk(heading_keys(FLEE, FLOOR), SINK_DEPTH)


def hatchling_routes(seed=17):
    rng = random.Random(seed)
    routes = []
    for target in HIDING:
        start = Vector(SPLAT)
        end = Vector(target)
        side = Vector((-(end - start).y, (end - start).x)).normalized() * rng.uniform(-0.6, 0.6)
        middle = start.lerp(end, rng.uniform(0.35, 0.6)) + side
        speed = rng.uniform(*HATCHLING_SPEED)
        leave = POP + rng.uniform(0.0, 0.25)
        arrive_middle = leave + (middle - start).length / speed
        arrive = arrive_middle + (end - middle).length / speed
        points = ((leave, tuple(start)), (arrive_middle, tuple(middle)), (arrive, tuple(end)))
        routes.append({"appear": leave, "keys": sunk(heading_keys(points, FLOOR), 0.25)})
    return routes


def write_brood(path):
    triggers = []
    for low, high in TRIGGERS:
        corner_a, corner_b = to_unity(low), to_unity(high)
        triggers.append({"min": [min(a, b) for a, b in zip(corner_a, corner_b)], "max": [max(a, b) for a, b in zip(corner_a, corner_b)]})
    entry = {
        "seconds": SECONDS,
        "triggers": triggers,
        "route": brood_route(),
        "burstStart": BURST_START, "burstSeconds": BURST_SECONDS, "pop": POP, "fleeStart": FLEE_START,
        "sacSoundAt": POP - SAC_SOUND_LEAD, "scatterSoundAt": POP - SCATTER_SOUND_LEAD,
        "hatchlings": hatchling_routes(),
        "splat": to_unity((SPLAT[0], SPLAT[1], FLOOR + 0.012)),
        "splatFade": list(SPLAT_FADE),
    }
    with open(path, "w", encoding="utf-8") as handle:
        json.dump(entry, handle, indent=1)
    return len(entry["hatchlings"])
