using System;
using System.Collections.Generic;
using System.Linq;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.SceneManagement;
using static Deadweight.EditorTools.SceneTools;

namespace Deadweight.EditorTools
{
    // A teleport aimed straight up lands on whatever is over the ceiling; under the hull's outside, that is the roof, where
    // only a guard sends the player back. A thin collider on the Invisible layer just under each such ceiling stops the arc
    // there with the red cross, and the guards stay as the fallback. Ceilings with a deck above get none, since teleporting
    // between floors is expected. Caps follow the first underside straight above each floor cell, so a stairwell or a hatch
    // stays open up to the ceiling above it, and they sit out of a standing avatar's reach.
    public static class CeilingCaps
    {
        const string RootName = "CeilingCaps";
        // the SDK's Invisible layer: solid and unseen, and the teleport line stops at it with the red cross
        const int InvisibleLayer = 21;
        const float Cell = 0.25f;
        const float LevelStep = 0.05f;
        const float CapThickness = 0.02f;
        const float BelowCeiling = 0.01f;
        // a standing avatar is 1.9 m tall; a ceiling lower than this over its floor gets no cap, so a cap never touches anyone
        const float LowestCap = 2.1f;
        const float SampleAbove = 2.4f;
        // how far above a ceiling the ground under a stopped arc is looked for: past a deck's floor slab, short of the next ceiling
        const float LandingSearch = 2f;
        static readonly float[] DeckFloors = { 0f, -RoomViews.DeckHeight, -2f * RoomViews.DeckHeight };

        [MenuItem("Deadweight/Build Ceiling Caps")]
        public static void BuildFromMenu()
        {
            var scene = SceneManager.GetActiveScene();
            var ship = scene.GetRootGameObjects().FirstOrDefault(root => root.name == "Ship");
            if (ship == null)
            {
                Debug.LogError("Deadweight: no 'Ship' object in the open scene. Open Assets/Scenes/Deadweight.unity and try again.");
                return;
            }
            Debug.Log(Rebuild(ship));
            EditorSceneManager.MarkSceneDirty(scene);
            EditorSceneManager.SaveScene(scene);
        }

        public static string Rebuild(GameObject ship)
        {
            var old = ship.transform.Find(RootName);
            if (old != null) UnityEngine.Object.DestroyImmediate(old.gameObject);
            Physics.SyncTransforms();
            var ceilings = CeilingCells(SolidBounds(ship));
            var root = new GameObject(RootName).transform;
            root.SetParent(ship.transform, false);
            var boxes = Merge(ceilings);
            for (int index = 0; index < boxes.Count; index++)
            {
                var cap = new GameObject($"Cap{index:000}") { layer = InvisibleLayer };
                cap.transform.SetParent(root, false);
                cap.transform.position = boxes[index].center;
                cap.AddComponent<BoxCollider>().size = boxes[index].size;
                GameObjectUtility.SetStaticEditorFlags(cap, 0);
            }
            Physics.SyncTransforms();
            return $"Ceiling caps: {boxes.Count} boxes under {ceilings.Count} ceiling cells, on the Invisible layer.";
        }

        static Bounds SolidBounds(GameObject ship)
        {
            var solids = ship.GetComponentsInChildren<Collider>().Where(collider => !collider.isTrigger).ToList();
            var bounds = solids[0].bounds;
            foreach (var solid in solids) bounds.Encapsulate(solid.bounds);
            return bounds;
        }

        static bool AvatarFits(Vector3 feet) =>
            !Physics.CheckCapsule(feet + Vector3.up * (PlayerRadius + 0.1f), feet + Vector3.up * (StandingHeight - PlayerRadius), PlayerRadius,
                                  ~0, QueryTriggerInteraction.Ignore);

        // An arc stopped by a ceiling lands on the ground found looking down from a little above where it hit: from under a deck
        // that is the deck's floor, where teleporting between floors is expected, and from under the top deck the hull's
        // outside. A ceiling leads out when that ground has open sky over it, or no room for a standing avatar (the void
        // between a ceiling and the hull's skin).
        static bool OpensOntoHull(Vector3 ceiling)
        {
            if (!Physics.Raycast(ceiling + Vector3.up * LandingSearch, Vector3.down, out var ground, LandingSearch, ~0, QueryTriggerInteraction.Ignore)
                || ground.normal.y < 0.6f)
                return false;
            var openSky = !Physics.Raycast(ground.point + Vector3.up * 0.1f, Vector3.up, 100f, ~0, QueryTriggerInteraction.Ignore);
            return openSky || !AvatarFits(ground.point);
        }

        static bool OnLift(Collider collider) => collider.GetComponentsInParent<Transform>().Any(part => LiftSetup.IsMovingPart(part.name));

        // Per cell and deck: the floor under the deck's standing height, then the first underside straight above it, keyed by
        // that underside's height level.
        static Dictionary<(Vector2Int cell, int level), float> CeilingCells(Bounds hull)
        {
            var cells = new Dictionary<(Vector2Int, int), float>();
            for (int ix = Mathf.FloorToInt(hull.min.x / Cell); ix * Cell <= hull.max.x; ix++)
                for (int iz = Mathf.FloorToInt(hull.min.z / Cell); iz * Cell <= hull.max.z; iz++)
                    for (int deck = 0; deck < DeckFloors.Length; deck++)
                    {
                        var start = new Vector3((ix + 0.5f) * Cell, DeckFloors[deck] + SampleAbove, (iz + 0.5f) * Cell);
                        if (!Physics.Raycast(start, Vector3.down, out var floor, RoomViews.DeckHeight, ~0, QueryTriggerInteraction.Ignore)) continue;
                        // the lift car resting at deck A counts as floor; the shaft's ceiling over it is fixed
                        if (floor.normal.y < 0.6f) continue;
                        if (!Physics.Raycast(floor.point + Vector3.up * 0.1f, Vector3.up, out var ceiling, 20f, ~0, QueryTriggerInteraction.Ignore)) continue;
                        if (ceiling.normal.y > -0.3f || OnLift(ceiling.collider)) continue;
                        // anything an avatar can stand on within its radius of the cell (a crate top) counts as this cell's floor;
                        // a wall's trim or kick plate, where no avatar fits, doesn't
                        var standing = Physics.SphereCast(start, PlayerRadius, Vector3.down, out var near, RoomViews.DeckHeight, ~0, QueryTriggerInteraction.Ignore)
                                       && near.normal.y >= 0.6f && AvatarFits(near.point)
                            ? Mathf.Max(floor.point.y, near.point.y) : floor.point.y;
                        if (ceiling.point.y - standing < LowestCap || !OpensOntoHull(ceiling.point)) continue;
                        cells[(new Vector2Int(ix, iz), Mathf.RoundToInt(ceiling.point.y / LevelStep))] = ceiling.point.y;
                    }
            return cells;
        }

        struct CapBox { public Vector3 center; public Vector3 size; }

        // Cells at one level join into rectangles; each cap's top sits just under the lowest ceiling it covers.
        static List<CapBox> Merge(Dictionary<(Vector2Int cell, int level), float> ceilings)
        {
            var taken = new HashSet<(Vector2Int, int)>();
            var boxes = new List<CapBox>();
            foreach (var start in ceilings.Keys.OrderBy(key => key.level).ThenBy(key => key.cell.y).ThenBy(key => key.cell.x))
            {
                if (taken.Contains(start)) continue;
                var level = start.level;
                Func<Vector2Int, bool> free = cell => !taken.Contains((cell, level)) && ceilings.ContainsKey((cell, level));
                int width = 1;
                while (free(new Vector2Int(start.cell.x + width, start.cell.y))) width++;
                int depth = 1;
                while (Enumerable.Range(0, width).All(dx => free(new Vector2Int(start.cell.x + dx, start.cell.y + depth)))) depth++;
                var members = Enumerable.Range(0, width).SelectMany(dx => Enumerable.Range(0, depth)
                    .Select(dz => (new Vector2Int(start.cell.x + dx, start.cell.y + dz), level))).ToList();
                foreach (var member in members) taken.Add(member);
                var top = members.Min(member => ceilings[member]) - BelowCeiling;
                boxes.Add(new CapBox
                {
                    center = new Vector3((start.cell.x + width / 2f) * Cell, top - CapThickness / 2, (start.cell.y + depth / 2f) * Cell),
                    size = new Vector3(width * Cell, CapThickness, depth * Cell),
                });
            }
            return boxes;
        }
    }
}
