using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.SceneManagement;
using static Deadweight.EditorTools.EventParts;
using static Deadweight.EditorTools.SceneTools;

namespace Deadweight.EditorTools
{
    // Deck C's climax in the forward corridor, built from DeckCBowChase.json. The adult growls from the dark at the far end,
    // then charges, its gait planting a foot on every footfall of the charge's sound; it is seen only while a dead ceiling
    // light flashes on over it, each nearer. The seal door drops from its header in front of it, it pounds on the door, and
    // the door stays down until the event's last seconds, when it grinds back up into the header, so it can play again.
    public static class BowChaseEvent
    {
        const string LayoutPath = "Assets/Deadweight/Ship/DeckCBowChase.json";
        const string CreaturePath = "Assets/Deadweight/Creatures/Adult.fbx";
        const string CreatureMaterialPath = "Assets/Deadweight/Creatures/Adult.mat";
        const string GaitClipName = "Adult_Charge";
        // the charge plants a foot every quarter of its cycle, one leg after another
        const int StepsPerCycle = 4;
        const string AudioFolder = "Assets/Deadweight/Audio";
        const string GrowlClip = "BowGrowl.ogg", ChargeClip = "BowCharge.ogg", SlamClip = "SealDoorSlam.ogg", PoundingClip = "SealDoorPounding.ogg",
                     ReopenClip = "SealDoorReopen.ogg", FlickerClip = "LightFlicker.ogg";
        const string SlatMaterialPath = "Assets/Deadweight/Ship/DW_DoorPanel.mat", EdgeMaterialPath = "Assets/Deadweight/Ship/DW_Hazard.mat";
        const string GlowMaterialPath = "Assets/Deadweight/Ship/FlashPanel.mat";
        const string MeshFolder = "Assets/Deadweight/Events";
        const string EventName = "BowChaseEvent", TriggerName = "BowChaseTrigger";
        // the large one: it fills most of the doorway it is stopped at
        const float CreatureScale = 1.3f;
        // a flash lights the creature under it and little more of the corridor, in the corridor's own warm light
        const float FlashRange = 4.5f, FlashIntensity = 3.5f, FlashDrop = 0.4f;
        static readonly Color FlashColor = new Color(1f, 0.85f, 0.65f);
        // the lit panel: a square just under the dead one's cells
        const float GlowSize = 0.84f, GlowDrop = 0.07f;
        // each blow bulges the slats toward the player a little and lets them settle back
        const float PoundShake = 0.025f, PoundSettle = 0.18f;
        // slats on the same side of the stagger slide past each other as they drop and rise, so each sits a step deeper than
        // the one above, clear of z-fighting
        const float SlatLayerStep = 0.004f;
        const float SlatTile = 2.0f;
        // Where each blow of the pounding dents the door, in the door's own space: across from its middle and up from the
        // floor. Its head lands around head height, and the later blows fall on earlier dents and drive them deeper.
        static readonly Vector2[] DentSpots = {
            new Vector2(0.20f, 1.50f), new Vector2(-0.30f, 1.30f), new Vector2(0.25f, 1.45f), new Vector2(0.50f, 1.10f),
            new Vector2(-0.25f, 1.35f), new Vector2(0.00f, 1.80f), new Vector2(-0.30f, 1.28f), new Vector2(0.22f, 1.48f),
        };
        // a dent's half-width and half-height, and how far the loudest blow bulges the door toward the player; a quieter one
        // dents it less by its level in the clip
        const float DentHalfWidth = 0.2f, DentHalfHeight = 0.17f, DentDepth = 0.05f;
        // a dent springs in on its blow, past full, and settles
        const float DentOvershoot = 1.15f, DentPeak = 0.03f, DentSettle = 0.12f;
        // the slats' faces are a grid this fine, so a dent bends them smoothly
        const float SlatCell = 0.05f;
        // The door's face toward the player is lit only by probes, which leave a dent invisible, so the corridor's last working
        // ceiling light before the door jolts with every blow: a realtime light at its panel that flares by the blow's level
        // and stutters out, raking down across the slats as each dent springs in.
        const string ShipLightsPath = "Assets/Deadweight/Ship/DeckALights.json", CorridorRoom = "BowCorridor";
        const float JoltIntensity = 2.6f, JoltRange = 4.5f, JoltDrop = 0.05f;
        // the jolt's shape after its blow, as (seconds, share of the flare)
        static readonly (float time, float share)[] JoltShape = { (-0.01f, 0f), (0.01f, 1f), (0.06f, 0.3f), (0.1f, 0.75f), (0.18f, 0.15f), (0.3f, 0f) };

        [Serializable] class ShipLight { public string room; public float[] position; public string color; public bool flicker; }
        [Serializable] class ShipLights { public ShipLight[] lights; }
        const float GrowlNear = 4f, GrowlRange = 34f, ChargeNear = 4f, ChargeRange = 30f, DoorNear = 5f, DoorRange = 30f;
        const float FlickerVolume = 0.6f, FlickerNear = 3f, FlickerRange = 16f, SoundHeight = 1.5f;

        [Serializable] class Lamp { public float[] position; public float[] blinks; }
        [Serializable]
        class Layout
        {
            public float seconds; public float[] triggerMin; public float[] triggerMax; public RouteKey[] route; public float stepSeconds;
            public float[] visible; public Lamp[] lamps; public float[] growl; public float chargeCue; public float flickerCue; public float[] flicker;
            public float stingerCue; public float[] doorCenter; public float doorWidth; public float doorHeight; public int slats; public float slatHeight;
            public float slatThickness; public float slatStagger; public float slam; public float slamSeconds; public float slamCue;
            public float poundingCue; public float[] pounds; public float[] poundLevels; public float reopen; public float reopenSeconds; public float reopenCue;
        }

        [MenuItem("Deadweight/Build Bow Chase Event")]
        public static void Build()
        {
            var scene = SceneManager.GetActiveScene();
            Debug.Log(Rebuild(scene));
            EditorSceneManager.MarkSceneDirty(scene);
            EditorSceneManager.SaveScene(scene);
        }

        public static string Rebuild(Scene scene)
        {
            if (!File.Exists(LayoutPath))
                return $"Bow chase event: not built. No {LayoutPath}; copy DeckCBowChase.json from the generator's output and rebuild.";
            var layout = JsonUtility.FromJson<Layout>(File.ReadAllText(LayoutPath));
            if (layout.poundLevels == null || layout.poundLevels.Length != layout.pounds.Length || layout.pounds.Length != DentSpots.Length)
                return $"Bow chase event: not built. {LayoutPath} lists {layout.pounds.Length} blows with {layout.poundLevels?.Length ?? 0} levels, " +
                       $"and the door has {DentSpots.Length} dent spots; rerun the generator, or give each blow a spot in BowChaseEvent.DentSpots.";
            ConfigureCreatureImport(CreaturePath, "Adult_Roar");
            var root = Root(scene, EventName, TriggerName);
            var eventObject = new GameObject(EventName);
            eventObject.transform.SetParent(root, false);
            eventObject.AddComponent<BS.BSObjectId>();
            var speedUp = BuildCreature(eventObject.transform, layout);
            for (int index = 0; index < layout.lamps.Length; index++) BuildLamp(eventObject.transform, $"Lamp{index + 1}", layout.lamps[index]);
            var door = BuildDoor(eventObject.transform, layout);
            var jolt = BuildJolt(eventObject.transform, layout, door.position);
            var growl = new GameObject("Growl");
            growl.transform.SetParent(eventObject.transform, false);
            growl.transform.position = ToVector(layout.growl);
            Sound(growl, $"{AudioFolder}/{GrowlClip}", 1f, GrowlNear, GrowlRange);
            CuedSound(eventObject.transform, "Flicker", layout.flickerCue, ToVector(layout.flicker), FlickerClip, FlickerVolume, FlickerNear, FlickerRange);
            var atDoor = door.position + Vector3.up * SoundHeight;
            CuedSound(eventObject.transform, "Slam", layout.slamCue, atDoor, SlamClip, 1f, DoorNear, DoorRange);
            CuedSound(eventObject.transform, "Pounding", layout.poundingCue, atDoor, PoundingClip, 1f, DoorNear, DoorRange);
            CuedSound(eventObject.transform, "Reopen", layout.reopenCue, atDoor, ReopenClip, 1f, DoorNear, DoorRange);
            Stinger(eventObject.transform, atDoor, layout.stingerCue);
            CreateTriggerBox(root, TriggerName, ToVector(layout.triggerMin), ToVector(layout.triggerMax));
            return $"Bow chase event built: a {layout.seconds:0} s event, {layout.lamps.Length} flashing lamps, the gait sped up {speedUp:0.00}x to a step every {layout.stepSeconds:0.000} s, the door down from {layout.slam + layout.slamSeconds:0.00} s to {layout.reopen:0.0} s, dented by {layout.pounds.Length} blows. {jolt}";
        }

        static float BuildCreature(Transform parent, Layout layout)
        {
            var mover = new GameObject("Adult");
            mover.transform.SetParent(parent, false);
            var creature = Creature(mover.transform, CreaturePath, CreatureMaterialPath, CreatureScale, "head", "tail");
            var gait = CreatureClip(CreaturePath, GaitClipName);
            var speedUp = gait.length / StepsPerCycle / layout.stepSeconds;
            Gait(creature, SpedUpClip(gait, speedUp), WrapMode.Loop, AnimationCullingType.AlwaysAnimate);
            var route = RouteClip("BowChaseRoute", layout.route);
            // drawn from the moment it starts running until the last flash, so the flashing lamps light it rather than reveal it;
            // before that its gait would play on the spot
            var runStart = layout.route.TakeWhile(key => key.position.SequenceEqual(layout.route[0].position)).Last().time;
            ShowDuring(route, new[] { (runStart, layout.visible[layout.visible.Length - 1]) }, layout.seconds);
            PlayOnEnable(mover, route, WrapMode.ClampForever);
            var charge = Cue(mover.transform, "Charge", layout.chargeCue);
            Sound(charge, $"{AudioFolder}/{ChargeClip}", 1f, ChargeNear, ChargeRange);
            return speedUp;
        }

        // A dead ceiling panel that flashes: a realtime light under it and a lit square over its cells, both on only in its blinks.
        static void BuildLamp(Transform parent, string name, Lamp lamp)
        {
            var holder = new GameObject(name);
            holder.transform.SetParent(parent, false);
            holder.transform.position = ToVector(lamp.position) - Vector3.up * FlashDrop;
            var light = holder.AddComponent<Light>();
            light.type = LightType.Point;
            light.lightmapBakeType = LightmapBakeType.Realtime;
            light.shadows = LightShadows.None;
            light.color = FlashColor;
            light.range = FlashRange;
            light.intensity = 0f;
            var glow = new GameObject("Glow");
            glow.transform.SetParent(holder.transform, false);
            glow.transform.localPosition = Vector3.up * (FlashDrop - GlowDrop);
            glow.AddComponent<MeshFilter>().sharedMesh = GlowMesh();
            var renderer = glow.AddComponent<MeshRenderer>();
            renderer.sharedMaterial = GlowMaterial();
            renderer.shadowCastingMode = UnityEngine.Rendering.ShadowCastingMode.Off;
            glow.SetActive(false);
            var clip = NewClip("BowChase" + name);
            var intensity = new AnimationCurve(new Keyframe(0f, 0f));
            var shown = new AnimationCurve(new Keyframe(0f, 0f));
            foreach (var (on, off) in Pairs(lamp.blinks))
            {
                intensity.AddKey(new Keyframe(on, FlashIntensity));
                intensity.AddKey(new Keyframe(off, 0f));
                shown.AddKey(new Keyframe(on, 1f));
                shown.AddKey(new Keyframe(off, 0f));
            }
            SetCurve(clip, typeof(Light), "m_Intensity", Constant(intensity));
            SetCurve(clip, "Glow", typeof(GameObject), "m_IsActive", Constant(shown));
            EditorUtility.SetDirty(clip);
            PlayOnEnable(holder, clip, WrapMode.ClampForever);
        }

        // The seal door: slats stowed in the frame's header that drop to overlap down to the floor, bulge at every blow and
        // rise back into the header at the end. Each blow also leaves a dent, a blend shape on every slat it reaches, that
        // springs in on the blow's hit in the pounding's clip; the event replays from its start, where every dent is out.
        static Transform BuildDoor(Transform parent, Layout layout)
        {
            var door = new GameObject("SealDoor");
            door.transform.SetParent(parent, false);
            door.transform.position = ToVector(layout.doorCenter);
            var stowed = layout.doorHeight + 0.005f;
            var spacing = (layout.doorHeight + 0.01f - layout.slatHeight) / (layout.slats - 1);
            var loudest = layout.poundLevels.Max();
            var dentDepths = layout.poundLevels.Select(level => DentDepth * Mathf.Pow(10f, (level - loudest) / 20f)).ToArray();
            var clip = NewClip("BowChaseDoor");
            var landed = layout.slam + layout.slamSeconds;
            var risen = layout.reopen + layout.reopenSeconds;
            for (int index = 0; index < layout.slats; index++)
            {
                var name = $"Slat{index + 1}";
                var slat = new GameObject(name);
                slat.transform.SetParent(door.transform, false);
                var depth = (index % 2 == 0 ? -0.5f : 0.5f) * layout.slatStagger + index * SlatLayerStep;
                var closed = index * spacing;
                slat.transform.localPosition = new Vector3(0f, stowed, depth);
                var slatMesh = SlatMesh($"BowChaseSlat{index + 1}", layout.doorWidth, layout.slatHeight, layout.slatThickness);
                var blows = AddDents(slatMesh, closed, dentDepths);
                var renderer = slat.AddComponent<SkinnedMeshRenderer>();
                renderer.sharedMesh = slatMesh;
                var bounds = slatMesh.bounds;
                bounds.Expand(new Vector3(0f, 0f, 2f * dentDepths.Sum()));
                renderer.localBounds = bounds;
                renderer.sharedMaterial = AssetDatabase.LoadAssetAtPath<Material>(index == 0 ? EdgeMaterialPath : SlatMaterialPath);
                foreach (var blow in blows)
                {
                    var pound = layout.pounds[blow];
                    var dent = new AnimationCurve(new Keyframe(0f, 0f), new Keyframe(pound - 0.01f, 0f), new Keyframe(pound + DentPeak, 100f * DentOvershoot),
                                                  new Keyframe(pound + DentPeak + DentSettle, 100f));
                    SetCurve(clip, name, typeof(SkinnedMeshRenderer), $"blendShape.{BlowShape(blow)}", Linear(dent));
                }
                var height = Linear(new AnimationCurve(new Keyframe(0f, stowed), new Keyframe(layout.slam, stowed), new Keyframe(landed, closed),
                                                       new Keyframe(layout.reopen, closed), new Keyframe(risen, stowed)));
                var bulge = new AnimationCurve(new Keyframe(0f, depth));
                foreach (var pound in layout.pounds)
                {
                    bulge.AddKey(new Keyframe(pound - 0.01f, depth));
                    bulge.AddKey(new Keyframe(pound, depth - PoundShake));
                    bulge.AddKey(new Keyframe(pound + PoundSettle, depth));
                }
                SetCurve(clip, name, typeof(Transform), "m_LocalPosition.x", Linear(new AnimationCurve(new Keyframe(0f, 0f), new Keyframe(layout.seconds, 0f))));
                SetCurve(clip, name, typeof(Transform), "m_LocalPosition.y", height);
                SetCurve(clip, name, typeof(Transform), "m_LocalPosition.z", Linear(bulge));
            }
            EditorUtility.SetDirty(clip);
            PlayOnEnable(door, clip, WrapMode.ClampForever);
            return door.transform;
        }

        // The jolting light at the corridor's last working panel on the player's side of the door; with no such panel, none.
        static string BuildJolt(Transform parent, Layout layout, Vector3 door)
        {
            var panel = File.Exists(ShipLightsPath)
                ? JsonUtility.FromJson<ShipLights>(File.ReadAllText(ShipLightsPath)).lights
                    .Where(light => light.room == CorridorRoom && !light.flicker && light.position[2] < door.z)
                    .OrderByDescending(light => light.position[2]).FirstOrDefault()
                : null;
            if (panel == null) return $"No working {CorridorRoom} light before the door in {ShipLightsPath}, so no light jolts with the blows.";
            var holder = new GameObject("DoorJolt");
            holder.transform.SetParent(parent, false);
            holder.transform.position = ToVector(panel.position) - Vector3.up * JoltDrop;
            var light = holder.AddComponent<Light>();
            light.type = LightType.Point;
            light.lightmapBakeType = LightmapBakeType.Realtime;
            light.shadows = LightShadows.None;
            light.color = ColorUtility.TryParseHtmlString("#" + panel.color, out var color) ? color : FlashColor;
            light.range = JoltRange;
            light.intensity = 0f;
            var loudest = layout.poundLevels.Max();
            var intensity = new AnimationCurve(new Keyframe(0f, 0f));
            for (int blow = 0; blow < layout.pounds.Length; blow++)
            {
                var flare = JoltIntensity * Mathf.Pow(10f, (layout.poundLevels[blow] - loudest) / 20f);
                foreach (var (time, share) in JoltShape) intensity.AddKey(new Keyframe(layout.pounds[blow] + time, flare * share));
            }
            var clip = NewClip("BowChaseDoorJolt");
            SetCurve(clip, typeof(Light), "m_Intensity", Linear(intensity));
            EditorUtility.SetDirty(clip);
            PlayOnEnable(holder, clip, WrapMode.ClampForever);
            return $"The corridor light {Vector3.Distance(holder.transform.position, door):0.0} m from the door jolts with each blow.";
        }

        static void CuedSound(Transform parent, string name, float at, Vector3 position, string clip, float volume, float near, float range)
        {
            var holder = Cue(parent, name, at);
            holder.transform.position = position;
            Sound(holder, $"{AudioFolder}/{clip}", volume, near, range);
        }

        static IEnumerable<(float, float)> Pairs(float[] moments)
        {
            for (int index = 0; index + 1 < moments.Length; index += 2) yield return (moments[index], moments[index + 1]);
        }

        static Material GlowMaterial()
        {
            var material = AssetDatabase.LoadAssetAtPath<Material>(GlowMaterialPath);
            if (material != null) return material;
            material = new Material(Shader.Find("Universal Render Pipeline/Unlit")) { name = "FlashPanel" };
            material.SetColor("_BaseColor", new Color(1f, 0.92f, 0.8f));
            AssetDatabase.CreateAsset(material, GlowMaterialPath);
            return material;
        }

        static Mesh GlowMesh()
        {
            var half = GlowSize / 2;
            var vertices = new List<Vector3> { new Vector3(-half, 0, -half), new Vector3(half, 0, -half), new Vector3(half, 0, half), new Vector3(-half, 0, half) };
            var uvs = new List<Vector2> { new Vector2(0, 0), new Vector2(1, 0), new Vector2(1, 1), new Vector2(0, 1) };
            // both windings, so it shows from below however it is turned
            return SavedMesh("BowChaseGlow", vertices, uvs, new List<int> { 0, 1, 2, 0, 2, 3, 0, 2, 1, 0, 3, 2 });
        }

        // A slat as a box standing on its pivot, across the doorway (x), up (y) and through it (z), its texture laid out in metres
        // and every face a grid of SlatCell, so a dent can bend it.
        static Mesh SlatMesh(string name, float width, float height, float thickness)
        {
            var vertices = new List<Vector3>();
            var uvs = new List<Vector2>();
            var triangles = new List<int>();
            var low = new Vector3(-width / 2, 0f, -thickness / 2);
            var size = new Vector3(width, height, thickness);
            foreach (var (normal, u, v) in new[] { (Vector3.forward, Vector3.left, Vector3.up), (Vector3.back, Vector3.right, Vector3.up),
                                                    (Vector3.right, Vector3.forward, Vector3.up), (Vector3.left, Vector3.back, Vector3.up),
                                                    (Vector3.up, Vector3.right, Vector3.forward), (Vector3.down, Vector3.right, Vector3.back) })
            {
                var center = low + Vector3.Scale(size, Vector3.one * 0.5f) + Vector3.Scale(normal, size * 0.5f);
                var halfU = Vector3.Scale(u, size * 0.5f).magnitude;
                var halfV = Vector3.Scale(v, size * 0.5f).magnitude;
                int columns = Mathf.Max(1, Mathf.CeilToInt(2f * halfU / SlatCell)), rows = Mathf.Max(1, Mathf.CeilToInt(2f * halfV / SlatCell));
                var start = vertices.Count;
                for (int row = 0; row <= rows; row++)
                    for (int column = 0; column <= columns; column++)
                    {
                        var point = center + u * halfU * (2f * column / columns - 1f) + v * halfV * (2f * row / rows - 1f);
                        vertices.Add(point);
                        uvs.Add(new Vector2(Vector3.Dot(point, u) / SlatTile, Vector3.Dot(point, v) / SlatTile));
                    }
                for (int row = 0; row < rows; row++)
                    for (int column = 0; column < columns; column++)
                    {
                        var corner = start + row * (columns + 1) + column;
                        var above = corner + columns + 1;
                        triangles.AddRange(new[] { corner, above + 1, corner + 1, corner, above, above + 1 });
                    }
            }
            return SavedMesh(name, vertices, uvs, triangles);
        }

        static string BlowShape(int blow) => $"Blow{blow + 1}";

        // How far a blow's dent bulges the door toward the player at a point in the door's own space: full at its spot, easing
        // to nothing at its edge, steepest round its middle like metal punched rather than pressed.
        static float DentAt(Vector2 spot, float depth, float across, float up)
        {
            var dx = (across - spot.x) / DentHalfWidth;
            var dy = (up - spot.y) / DentHalfHeight;
            var reach = 1f - Mathf.Sqrt(dx * dx + dy * dy);
            return reach <= 0f ? 0f : depth * reach * reach;
        }

        // One blend shape per blow that reaches this slat where it hangs closed, measured in the door's space so overlapping
        // slats bend together; its normals follow the bend, so the flashes catch the dent. Returns the blows it carries.
        static List<int> AddDents(Mesh mesh, float closed, float[] depths)
        {
            mesh.ClearBlendShapes();
            var vertices = mesh.vertices;
            var normals = mesh.normals;
            var triangles = mesh.triangles;
            var blows = new List<int>();
            for (int blow = 0; blow < depths.Length; blow++)
            {
                var offsets = vertices.Select(point => Vector3.back * DentAt(DentSpots[blow], depths[blow], point.x, point.y + closed)).ToArray();
                if (offsets.All(offset => offset == Vector3.zero)) continue;
                var bent = new Mesh { vertices = vertices.Select((point, index) => point + offsets[index]).ToArray(), triangles = triangles };
                bent.RecalculateNormals();
                var normalOffsets = bent.normals.Select((normal, index) => normal - normals[index]).ToArray();
                UnityEngine.Object.DestroyImmediate(bent);
                mesh.AddBlendShapeFrame(BlowShape(blow), 100f, offsets, normalOffsets, null);
                blows.Add(blow);
            }
            EditorUtility.SetDirty(mesh);
            return blows;
        }

        static Mesh SavedMesh(string name, List<Vector3> vertices, List<Vector2> uvs, List<int> triangles)
        {
            var path = $"{MeshFolder}/{name}.asset";
            var mesh = AssetDatabase.LoadAssetAtPath<Mesh>(path);
            if (mesh == null)
            {
                mesh = new Mesh { name = name };
                AssetDatabase.CreateAsset(mesh, path);
            }
            mesh.Clear();
            mesh.SetVertices(vertices);
            mesh.SetUVs(0, uvs);
            mesh.SetTriangles(triangles, 0);
            mesh.RecalculateBounds();
            mesh.RecalculateNormals();
            // the slats' material is normal-mapped, which shades from the tangents
            mesh.RecalculateTangents();
            EditorUtility.SetDirty(mesh);
            return mesh;
        }
    }
}
