# Deadweight

A low-poly sci-fi horror freighter for the relaunched AltspaceVR (SideQuest Creator SDK): decks A to C walked as a
slow reveal, with doors, scripted scares, screens and creatures. Scene: `Assets/Scenes/Deadweight.unity`.

## Requirements

- Unity **6000.3.21f1** (Unity 6), URP.
- SideQuest Creator SDK **4.0.37** and its Ora packages: the scoped registry is already in `Packages/manifest.json`;
  sign in to the SDK with your own SideQuest account.
- Blender **5.3**, only to rebuild the generated geometry (see Rebuilding).

## Not included: Bakery

Bakery (GPU Lightmapper) is a paid Asset Store package and is not part of this repo. The baked lightmaps are included,
so the ship looks right as it is; the scene's Bakery light components show as missing scripts until Bakery is imported.
To rebake, import your own copy of Bakery (it installs into `Assets/Bakery` and `Assets/Editor/x64`, both git-ignored
here). `Assets/Deadweight/Editor/BakerySettingsGuard.cs` then restores the bake settings the scene was baked with; all
Bakery-dependent editor code is behind `#if BAKERY_INCLUDED`, so the project compiles without it. Bakery needs an
NVIDIA GPU, and the rebake is started from Bakery's own window, not Unity's Lighting window.

## Where the creatures are

- The creatures players meet live in the scares under `Events/`: `CrawlerEvent` (deck A), `BroodEvent` (deck B) and
  `BowChaseEvent` (deck C); `PipeBurstEvent` has no creature.
- The page script `Assets/WebRoot/script.js` switches every scare off when the world loads and plays one for everyone
  when a player walks into its trigger (`CrawlerTrigger`, `BroodTrigger1`/`BroodTrigger2`, `BowChaseTrigger`). A scare
  then rests for its cooldown, and a player on another deck neither sees nor hears it. Without this page script
  running in the world, the triggers do nothing and no creature ever shows.
- To watch a scare in the editor, enter Play mode and switch its object off and on: its clips and sounds replay
  from the start.
- The inactive scene-root `Creatures` object holds one reference copy of each creature for building new scares, and
  stays off. The specimen tubes only ever show a cocoon, a tail or a hunched mass.

## Bringing it into another world

- Copy `Assets/Deadweight/` and the scene with its folder `Assets/Scenes/Deadweight/` (lightmaps, probes, lighting
  data). Lightmaps belong to the scene they were baked in: once the ship sits in another scene, rebake it there.
- **The page script** `Assets/WebRoot/script.js` runs the doors, scares, guards and screens, finding its objects by
  name. A world has one page script, so merge this one into yours and keep the object names it looks up.
- The scene's world link and the Builder preference name the original world (id 3212, slug `deadweight`); point them
  at yours before building.

## Rebuilding

- Unity menus under `Deadweight >`: Rebuild Deck A, Update Props, the Build ... Event menus, Check Room Views,
  Check Seats, Scan For Flicker.
- Headless Blender scripts in `Blender/`: `ship.py` (hull, rooms and prop designs), `creatures.py` (rigged
  creatures), `containment.py` (specimen tubes). Run them with `blender -b --factory-startup --python Blender/<script>.py`
  and grep each log for `Traceback` and `Error` (Blender exits 0 on a traceback).
- Hand-placed props are listed in `Assets/Deadweight/Props/PlacedProps.txt`; `Update Props` places only new designs and never moves
  props placed by hand.
