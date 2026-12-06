using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.Rendering;
using UnityEngine.SceneManagement;
using static Deadweight.EditorTools.SceneTools;

namespace Deadweight.EditorTools
{
    // Furniture and equipment are assets of their own. The generator writes one model per design and suggests where each
    // copy starts; a copy once placed belongs to the scene, so moving, duplicating or deleting it is never undone here.
    // Updating a design rebuilds its prefab, and every copy follows without moving.
    public static class PropSetup
    {
        const string PropsFolder = "Assets/Deadweight/Props";
        const string ModelsFolder = PropsFolder + "/Models";
        const string BlinkFolder = PropsFolder + "/Blink";
        const string LayoutPath = PropsFolder + "/DeckAProps.json";
        const string LedgerPath = PropsFolder + "/PlacedProps.txt";
        const string ShipFolder = "Assets/Deadweight/Ship";
        const string DeckModelPath = ShipFolder + "/DeckA.fbx";
        const string SeatPrefabPath = "Packages/com.sidequest.creator-sdk/Runtime/Resources/CreatorConveniences/Prefabs/Seat.prefab";
        const string SeatIcon = "sv_label_1";
        const string LyingPoseName = "lying";
        const string SceneRootName = "Props";
        const string BlinkMarker = "_Blink";
        // the generator's STROBE_GROUP: a warning strobe's double flash, every strobe of a design in step
        const int StrobeGroup = 3;
        const float StrobeFlash = 0.06f;
        const string DecalSuffix = "_Decal";
        const string FloatSuffix = "_Float";
        const string ScrollSuffix = "_Scroll";
        const string MotionFolder = PropsFolder + "/Motion";
        // a tube's contents drift 2 cm up and down, 1 cm aside and 4 degrees round over a loop of 6.5 to 9 s
        const float FloatRise = 0.02f, FloatSway = 0.01f, FloatTurnDegrees = 4f;
        const int FloatKeys = 24;
        // seconds for a scrolling layer to move one texture tile (bubbles rise 0.6 m in it, mist creeps 2 m)
        const float ScrollTileSeconds = 7f;
        const float ProbeLitSize = 0.5f;
        const float FixtureLightmapScale = 6f;
        const string AudioFolder = "Assets/Deadweight/Audio";

        [Serializable] class SeatEntry { public string name; public float[] position; public float[] forward; public float[] up; public string pose; public float[] exit; }
        [Serializable] class LightEntry { public float[] position; public string color; public float intensity; public float range; }
        [Serializable] class SoundEntry { public float[] position; public string clip; public float volume; public float near; public float range; }
        [Serializable] class SprayEntry { public float[] position; public float[] direction; }
        [Serializable] class ColliderEntry { public string shape; public float[] center; public float[] size; public float[] right; public float[] up; }
        [Serializable] class Design { public string name; public SeatEntry[] seats; public ColliderEntry[] colliders; public int[] blinkGroups; public LightEntry[] lights; public SoundEntry[] sounds; public SprayEntry[] sprays; }
        [Serializable] class Placement { public string name; public string design; public string room; public float[] position; public float yaw; }
        [Serializable] class Layout { public Design[] designs; public Placement[] placements; }

        [MenuItem("Deadweight/Update Props")]
        public static void UpdateProps()
        {
            if (!File.Exists(LayoutPath))
            {
                Debug.LogError($"Deadweight: no {LayoutPath}. Copy DeckAProps.json and the Props models from the generator's output, then run Update Props again.");
                return;
            }
            var layout = JsonUtility.FromJson<Layout>(File.ReadAllText(LayoutPath));
            Directory.CreateDirectory(BlinkFolder);
            var prefabs = new Dictionary<string, GameObject>();
            foreach (var design in layout.designs)
            {
                var prefab = BuildPrefab(design);
                if (prefab != null) prefabs[design.name] = prefab;
            }
            var scene = SceneManager.GetActiveScene();
            var placed = PlaceNew(scene, layout.placements, prefabs);
            var seats = SeatCheck.CheckAll(scene);
            var views = RoomViews.Rebuild(scene, false);
            var sounds = DeckSounds.Rebuild(scene);
            EditorSceneManager.MarkSceneDirty(scene);
            EditorSceneManager.SaveScene(scene);
            Debug.Log($"Deadweight: {prefabs.Count} of {layout.designs.Length} prop designs updated, {placed} new props placed.\n{seats}\n{views}\n{sounds}");
        }

        // Boxes and upright cylinders (as capsules), each on its own child so a box can turn with the prop's parts.
        static void BuildColliders(Transform root, ColliderEntry[] colliders)
        {
            var holder = new GameObject("Colliders").transform;
            holder.SetParent(root, false);
            for (int index = 0; index < colliders.Length; index++)
            {
                var entry = colliders[index];
                var shape = new GameObject($"{entry.shape} {index + 1}");
                shape.transform.SetParent(holder, false);
                var up = ToVector(entry.up);
                shape.transform.SetLocalPositionAndRotation(ToVector(entry.center), Quaternion.LookRotation(Vector3.Cross(ToVector(entry.right), up), up));
                var size = ToVector(entry.size);
                if (entry.shape != "cylinder") shape.AddComponent<BoxCollider>().size = size;
                else if (size.y >= size.x) AddCapsule(shape, size);
                else AddOctagon(shape, size);
            }
        }

        // a tall round solid: its rounded ends stay inside the cylinder's height
        static void AddCapsule(GameObject shape, Vector3 size)
        {
            var capsule = shape.AddComponent<CapsuleCollider>();
            capsule.direction = 1;
            capsule.radius = size.x / 2f;
            capsule.height = size.y;
        }

        // a wide, low round solid (a table): four crossed boxes make an octagon that fits the circle, where a capsule
        // would swell into a ball
        static void AddOctagon(GameObject shape, Vector3 size)
        {
            float radius = size.x / 2f;
            float halfSide = radius * Mathf.Tan(Mathf.PI / 8f);
            for (int turn = 0; turn < 4; turn++)
            {
                var bar = new GameObject($"bar {turn + 1}");
                bar.transform.SetParent(shape.transform, false);
                bar.transform.localRotation = Quaternion.Euler(0f, 45f * turn, 0f);
                bar.AddComponent<BoxCollider>().size = new Vector3(2f * radius, size.y, 2f * halfSide);
            }
        }

        static GameObject BuildPrefab(Design design)
        {
            var modelPath = $"{ModelsFolder}/{design.name}.fbx";
            if (!File.Exists(modelPath))
            {
                Debug.LogError($"Deadweight: prop design '{design.name}' is in {LayoutPath} but {modelPath} is missing; copy the Props models from the same generator run.");
                return null;
            }
            ConfigureImporter(modelPath);
            var root = new GameObject(design.name);
            var model = (GameObject)PrefabUtility.InstantiatePrefab(AssetDatabase.LoadAssetAtPath<GameObject>(modelPath), root.transform);
            PrefabUtility.UnpackPrefabInstance(model, PrefabUnpackMode.Completely, InteractionMode.AutomatedAction);
            model.name = "Model";
            var isFixture = design.lights.Length > 0;
            foreach (var renderer in model.GetComponentsInChildren<MeshRenderer>()) ConfigurePart(renderer, design.name, isFixture);
            for (int index = 0; index < design.lights.Length; index++)
            {
                var entry = design.lights[index];
                // a light inside a prefab never keeps its baked marking in the saved scene, so Unity would draw it live in
                // the app; Bakery bakes from its own light on the same object, so the Unity light stays switched off
                CreateBakedPointLight(root.transform, $"Light {index + 1}", ToVector(entry.position), entry.color, entry.intensity, entry.range).enabled = false;
            }
            BuildSounds(root.transform, design.sounds);
            PropSprays.Build(root.transform, (design.sprays ?? new SprayEntry[0]).Select(spray => (ToVector(spray.position), ToVector(spray.direction))));
            BuildColliders(root.transform, design.colliders);
            var seatPrefab = AssetDatabase.LoadAssetAtPath<GameObject>(SeatPrefabPath);
            var icon = (Texture2D)EditorGUIUtility.IconContent(SeatIcon).image;
            foreach (var entry in design.seats)
            {
                var seatObject = (GameObject)PrefabUtility.InstantiatePrefab(seatPrefab, root.transform);
                seatObject.name = "Seat " + entry.name;
                seatObject.transform.SetLocalPositionAndRotation(ToVector(entry.position), Quaternion.LookRotation(ToVector(entry.forward), ToVector(entry.up)));
                EditorGUIUtility.SetIconForObject(seatObject, icon);
                var seat = seatObject.GetComponent<BS.BSSeat>();
                seat.UseExitPosition = true;
                seat.ExitPosition = ToVector(entry.exit);
                if (entry.pose == LyingPoseName)
                {
                    seat.Pose = LyingPose();
                    seat.ViewMode = BS.SeatViewMode.FollowSeat;
                }
            }
            var prefab = PrefabUtility.SaveAsPrefabAsset(root, $"{PropsFolder}/{design.name}.prefab");
            UnityEngine.Object.DestroyImmediate(root);
            return prefab;
        }

        // In the tipped seat's frame the legs run down its y and the toes point along its z, at the ceiling.
        static BS.SeatPose LyingPose() => new BS.SeatPose
        {
            pelvisRotation = Quaternion.identity,
            leftFootPosition = new Vector3(-0.12f, -0.86f, 0.02f),
            rightFootPosition = new Vector3(0.12f, -0.86f, 0.02f),
            leftFootRotation = Quaternion.identity,
            rightFootRotation = Quaternion.identity,
            leftKneeHint = new Vector3(-0.12f, -0.43f, 0.3f),
            rightKneeHint = new Vector3(0.12f, -0.43f, 0.3f),
        };

        // Props wear the deck's materials (palette, glow and the tiling family textures), mapped the way the deck model maps them.
        static void ConfigureImporter(string path)
        {
            var importer = (ModelImporter)AssetImporter.GetAtPath(path);
            var deck = (ModelImporter)AssetImporter.GetAtPath(DeckModelPath);
            var current = importer.GetExternalObjectMap();
            var changed = false;
            foreach (var pair in deck.GetExternalObjectMap().Where(pair => pair.Key.type == typeof(Material)))
            {
                if (current.TryGetValue(pair.Key, out var existing) && existing == pair.Value) continue;
                importer.AddRemap(pair.Key, pair.Value);
                changed = true;
            }
            // a family only props use (tube liquid) has no deck remap
            changed |= MapFamilyMaterials(importer, ShipFolder, FamilyPrefix, key => current.ContainsKey(key) || deck.GetExternalObjectMap().ContainsKey(key));
            if (!importer.generateSecondaryUV || importer.animationType != ModelImporterAnimationType.None)
            {
                importer.generateSecondaryUV = true;
                importer.animationType = ModelImporterAnimationType.None;
                importer.importAnimation = false;
                changed = true;
            }
            if (changed) importer.SaveAndReimport();
        }

        static void ConfigurePart(MeshRenderer renderer, string design, bool isFixture)
        {
            var part = renderer.gameObject;
            if (part.name.EndsWith(DecalSuffix))
            {
                SceneTools.MakeOverlay(part, renderer);
                return;
            }
            if (part.name.EndsWith(FloatSuffix))
            {
                // drifts in its tube, so it can't be static: lit from probes, its loop set per design
                GameObjectUtility.SetStaticEditorFlags(part, 0);
                renderer.receiveGI = ReceiveGI.LightProbes;
                renderer.shadowCastingMode = ShadowCastingMode.Off;
                PlayLoop(part, FloatClip(design, part.transform), AnimationCullingType.BasedOnRenderers);
                return;
            }
            if (part.name.EndsWith(ScrollSuffix))
            {
                GameObjectUtility.SetStaticEditorFlags(part, 0);
                renderer.receiveGI = ReceiveGI.LightProbes;
                renderer.shadowCastingMode = ShadowCastingMode.Off;
                PlayLoop(part, ScrollClip(design), AnimationCullingType.BasedOnRenderers);
                return;
            }
            var blink = part.name.IndexOf(BlinkMarker, StringComparison.Ordinal);
            if (blink >= 0)
            {
                // a lamp that switches on and off must not bake its glow into the lightmaps
                GameObjectUtility.SetStaticEditorFlags(part, StaticEditorFlags.OccludeeStatic);
                renderer.shadowCastingMode = ShadowCastingMode.Off;
                // a renderer the clip has switched off counts as unseen, so culling by renderers would freeze it dark
                PlayLoop(part, BlinkClip(design, int.Parse(part.name.Substring(blink + BlinkMarker.Length))), AnimationCullingType.AlwaysAnimate);
                return;
            }
            if (isFixture)
            {
                // lightmapped like the wall it hangs on (probes metres away would leave it dark), and casting no shadow so it
                // never blocks the light it carries
                GameObjectUtility.SetStaticEditorFlags(part, StaticEditorFlags.ContributeGI | StaticEditorFlags.OccludeeStatic
                                                             | StaticEditorFlags.BatchingStatic | StaticEditorFlags.ReflectionProbeStatic);
                renderer.shadowCastingMode = ShadowCastingMode.Off;
                renderer.scaleInLightmap = FixtureLightmapScale;
                return;
            }
            GameObjectUtility.SetStaticEditorFlags(part, StaticEditorFlags.ContributeGI | StaticEditorFlags.OccludeeStatic
                                                         | StaticEditorFlags.BatchingStatic | StaticEditorFlags.ReflectionProbeStatic);
            // a small prop gets no useful lightmap texels; it lights from probes and still casts its baked shadow
            var size = renderer.bounds.size;
            if (Mathf.Max(size.x, size.y, size.z) < ProbeLitSize) renderer.receiveGI = ReceiveGI.LightProbes;
        }

        // A design's own sound loops from the moment the world loads, heard only within its range of the prop.
        static void BuildSounds(Transform root, SoundEntry[] sounds)
        {
            for (int index = 0; index < sounds.Length; index++)
            {
                var entry = sounds[index];
                DeckSetup.EnforceCompressedAudio($"{AudioFolder}/{entry.clip}");
                var holder = new GameObject($"Sound {index + 1}");
                holder.transform.SetParent(root, false);
                holder.transform.localPosition = ToVector(entry.position);
                var audio = holder.AddComponent<AudioSource>();
                audio.clip = DeckSetup.LoadClip(entry.clip);
                audio.loop = true;
                audio.playOnAwake = true;
                audio.volume = entry.volume;
                audio.spatialBlend = 1f;
                audio.rolloffMode = AudioRolloffMode.Linear;
                audio.minDistance = entry.near;
                audio.maxDistance = entry.range;
            }
        }

        static void PlayLoop(GameObject part, AnimationClip clip, AnimationCullingType culling)
        {
            var animation = part.AddComponent<Animation>();
            animation.AddClip(clip, clip.name);
            animation.clip = clip;
            animation.playAutomatically = true;
            animation.wrapMode = WrapMode.Loop;
            animation.cullingType = culling;
        }

        // A slow drift in the liquid: a rise and fall, a lesser sway and a slight turn, all whole cycles of one loop so it
        // never jumps, the loop's length set per design so no two tubes move in step.
        static AnimationClip FloatClip(string design, Transform part)
        {
            var random = new System.Random(StableSeed(design) * 17 + 5);
            float seconds = 6.5f + (float)random.NextDouble() * 2.5f;
            float phase = (float)(random.NextDouble() * Math.PI * 2);
            var rest = part.localPosition;
            var restTurn = part.localRotation;
            var position = new[] { new AnimationCurve(), new AnimationCurve(), new AnimationCurve() };
            var turn = new[] { new AnimationCurve(), new AnimationCurve(), new AnimationCurve(), new AnimationCurve() };
            for (int step = 0; step <= FloatKeys; step++)
            {
                float time = seconds * step / FloatKeys;
                float angle = 2f * Mathf.PI * step / FloatKeys + phase;
                var offset = new Vector3(FloatSway * Mathf.Sin(2f * angle), FloatRise * Mathf.Sin(angle), FloatSway * Mathf.Cos(angle));
                var rotation = Quaternion.Euler(0f, FloatTurnDegrees * Mathf.Sin(angle + 1f), 0f) * restTurn;
                for (int axis = 0; axis < 3; axis++) position[axis].AddKey(time, rest[axis] + offset[axis]);
                for (int component = 0; component < 4; component++) turn[component].AddKey(time, rotation[component]);
            }
            var clip = LoopClip($"{MotionFolder}/{design}_Float.anim");
            var axes = new[] { "x", "y", "z", "w" };
            for (int axis = 0; axis < 3; axis++)
                AnimationUtility.SetEditorCurve(clip, EditorCurveBinding.FloatCurve("", typeof(Transform), "m_LocalPosition." + axes[axis]), Smooth(position[axis]));
            for (int component = 0; component < 4; component++)
                AnimationUtility.SetEditorCurve(clip, EditorCurveBinding.FloatCurve("", typeof(Transform), "m_LocalRotation." + axes[component]), Smooth(turn[component]));
            EditorUtility.SetDirty(clip);
            return clip;
        }

        // The bubble texture rising one tile per loop, a little faster or slower per design.
        static AnimationClip ScrollClip(string design)
        {
            var random = new System.Random(StableSeed(design) * 13 + 3);
            float seconds = ScrollTileSeconds * (0.8f + (float)random.NextDouble() * 0.4f);
            var clip = LoopClip($"{MotionFolder}/{design}_Scroll.anim");
            var fixedValues = new Dictionary<string, float> { { "x", 1f }, { "y", 1f }, { "z", 0f } };
            foreach (var pair in fixedValues)
                AnimationUtility.SetEditorCurve(clip, EditorCurveBinding.FloatCurve("", typeof(MeshRenderer), "material._BaseMap_ST." + pair.Key),
                                                AnimationCurve.Constant(0f, seconds, pair.Value));
            AnimationUtility.SetEditorCurve(clip, EditorCurveBinding.FloatCurve("", typeof(MeshRenderer), "material._BaseMap_ST.w"),
                                            AnimationCurve.Linear(0f, 0f, seconds, -1f));
            EditorUtility.SetDirty(clip);
            return clip;
        }

        static AnimationClip LoopClip(string path)
        {
            Directory.CreateDirectory(MotionFolder);
            var clip = AssetDatabase.LoadAssetAtPath<AnimationClip>(path);
            if (clip == null)
            {
                clip = new AnimationClip();
                AssetDatabase.CreateAsset(clip, path);
            }
            clip.ClearCurves();
            clip.legacy = true;
            clip.wrapMode = WrapMode.Loop;
            return clip;
        }

        static AnimationCurve Smooth(AnimationCurve curve)
        {
            for (int index = 0; index < curve.length; index++) curve.SmoothTangents(index, 0f);
            return curve;
        }

        // Three rhythms, each loop a different length per design, so the lamps on a board never visibly fall into step:
        // a status lamp that mostly holds and drops out now and then, a slow pulse, and bursts of data chatter.
        static AnimationClip BlinkClip(string design, int group)
        {
            var random = new System.Random(StableSeed(design) * 31 + group);
            Func<double, double, float> between = (low, high) => (float)(low + random.NextDouble() * (high - low));
            var segments = new List<(float duration, bool on)>();
            if (group == StrobeGroup)
            {
                segments.Add((StrobeFlash, true));
                segments.Add((StrobeFlash * 2f, false));
                segments.Add((StrobeFlash, true));
                segments.Add((between(0.9, 1.1), false));
            }
            else switch (group % 3)
            {
                case 0:
                    for (int drop = 0, drops = 2 + random.Next(3); drop < drops; drop++)
                    {
                        segments.Add((between(1.2, 3.5), true));
                        segments.Add((between(0.07, 0.3), false));
                    }
                    break;
                case 1:
                    for (int beat = 0, beats = 3 + random.Next(3); beat < beats; beat++)
                    {
                        segments.Add((between(0.35, 0.75), true));
                        segments.Add((between(0.3, 0.6), false));
                    }
                    break;
                default:
                    for (int burst = 0, bursts = 2 + random.Next(2); burst < bursts; burst++)
                    {
                        segments.Add((between(0.6, 1.8), true));
                        for (int flick = 0, flicks = 3 + random.Next(5); flick < flicks; flick++)
                            segments.Add((between(0.04, 0.14), flick % 2 == 1));
                        segments.Add((between(0.2, 0.9), false));
                    }
                    break;
            }
            var curve = new AnimationCurve();
            var time = 0f;
            foreach (var (duration, on) in segments)
            {
                curve.AddKey(new Keyframe(time, on ? 1f : 0f));
                time += duration;
            }
            curve.AddKey(new Keyframe(time, segments[0].on ? 1f : 0f));
            for (int index = 0; index < curve.length; index++)
            {
                AnimationUtility.SetKeyLeftTangentMode(curve, index, AnimationUtility.TangentMode.Constant);
                AnimationUtility.SetKeyRightTangentMode(curve, index, AnimationUtility.TangentMode.Constant);
            }
            var path = $"{BlinkFolder}/{design}{BlinkMarker}{group}.anim";
            var clip = AssetDatabase.LoadAssetAtPath<AnimationClip>(path);
            if (clip == null)
            {
                clip = new AnimationClip();
                AssetDatabase.CreateAsset(clip, path);
            }
            clip.ClearCurves();
            clip.legacy = true;
            clip.wrapMode = WrapMode.Loop;
            AnimationUtility.SetEditorCurve(clip, EditorCurveBinding.FloatCurve("", typeof(MeshRenderer), "m_Enabled"), curve);
            EditorUtility.SetDirty(clip);
            return clip;
        }

        static int StableSeed(string text)
        {
            unchecked
            {
                var hash = (int)2166136261;
                foreach (var character in text) hash = (hash ^ character) * 16777619;
                return hash & 0x7fffffff;
            }
        }

        // Each suggested spot is used once: a copy already placed, moved or deleted stays as it is.
        static int PlaceNew(Scene scene, Placement[] placements, Dictionary<string, GameObject> prefabs)
        {
            var ledger = File.Exists(LedgerPath) ? new HashSet<string>(File.ReadAllLines(LedgerPath)) : new HashSet<string>();
            var root = scene.GetRootGameObjects().FirstOrDefault(candidate => candidate.name == SceneRootName);
            if (root == null)
            {
                root = new GameObject(SceneRootName);
                SceneManager.MoveGameObjectToScene(root, scene);
            }
            var placed = 0;
            foreach (var placement in placements)
            {
                if (ledger.Contains(placement.name) || !prefabs.TryGetValue(placement.design, out var prefab)) continue;
                var instance = (GameObject)PrefabUtility.InstantiatePrefab(prefab, ChildOrCreate(root.transform, placement.room));
                instance.name = placement.name;
                instance.transform.SetPositionAndRotation(ToVector(placement.position), Quaternion.Euler(0f, placement.yaw, 0f));
                ledger.Add(placement.name);
                placed++;
            }
            Physics.SyncTransforms();
            File.WriteAllLines(LedgerPath, ledger.OrderBy(name => name, StringComparer.Ordinal));
            AssetDatabase.ImportAsset(LedgerPath);
            return placed;
        }
    }
}
