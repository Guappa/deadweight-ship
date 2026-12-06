# Deadweight

## Purpose

A low-poly sci-fi horror freighter, scene `Assets/Scenes/Deadweight.unity`: decks A to C walked as a slow-reveal horror,
with scripted scares. The look follows Alien (1979) by the user's choice, but the creatures are its own: no 1:1
xenomorphs, none of the film's names or logos (the ship computer is WARDEN).

## Ownership

- This repo: the ship as a self-contained Unity project; see the README for requirements, Bakery and bringing it into
  another world.
- `Blender/`: headless Blender scripts. `ship.py` builds the hull and rooms (`DeckA.fbx`) and every furniture and
  equipment design (`Props/<Design>.fbx` plus `DeckAProps.json`); `creatures.py` builds the rigged creatures;
  `containment.py` the specimen-tube states the containment screen also draws.
- `Assets/Deadweight/`: the ship, props, creatures and the `Deadweight >` editor menus (Rebuild Deck A, Update Props,
  the Build ... Event menus, Check Room Views, Check Seats, Scan For Flicker).
- `Assets/WebRoot/script.js`: the page script (doors, scares, guards, screens).

## Local Contracts

- Skeleton generated, interior as props: anything placed in a room, lamps included, is a prop design placed by
  `Update Props`; only built-in ceiling panels stay with the skeleton. `Update Props` places only never-placed copies
  (`Props/PlacedProps.txt`); the user moves, duplicates and deletes props by hand, so never re-place or reposition them.
- The scene keeps one of each creature under the inactive scene-root `Creatures` object; never delete them, move them out
  when placing a scare.
- Slow reveal: specimen tubes hold murky liquid with only a cocoon, a lone tail or a hunched mass, never a full creature.
- A scare plays for everyone once a player triggers it, then rests on a shared cooldown so it never repeats in quick
  succession.
- Lighting is baked; realtime lights only in scare areas (flicker or swing), short range, no shadows. Keep the
  exponential fog. Rebake after either rebuild.
- Upload destination: deadweight.worldspace.host, slug `deadweight`; check both before pressing the Builder's Confirm.

## Work Guidance

- Taste: soft, rounded, padded sci-fi rather than blocky; grit as broad wear and grime, never evenly spread scratch lines;
  rust only where liquid would gather; mostly matte metal; dark and moody with few dim warm lights and some dead fixtures,
  social rooms (mess, lounge, bridge) a bit brighter. Equipment reads as fitted equipment, not hull.
- Vary every repeated organic prop's shape per copy; identical repeats read as wrong.

## Verification

- `Deadweight > Check Room Views` after any change to walls, doors or openings (each room is drawn only from the views
  that can see into it, so a new opening needs its views rechecked).
- `Deadweight > Check Seats` after placing or moving seats.
- Every Blender log is grepped for `Traceback` and `Error` (Blender exits 0 on a traceback).

## Child DOX Index

None.
