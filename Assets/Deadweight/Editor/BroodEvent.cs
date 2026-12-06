using System;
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
    // The brood event on the plant floor, built from DeckBBrood.json: the brood runs out at whoever came in, stops, its
    // sacs throb and burst in a green flash, the hatchlings scatter to hide and the brood flees; a splat of goo stays on
    // the floor and fades before the event can play again. Every creature ends sunk below the floor behind cover.
    public static class BroodEvent
    {
        const string LayoutPath = "Assets/Deadweight/Ship/DeckBBrood.json";
        const string BroodPath = "Assets/Deadweight/Creatures/Brood.fbx";
        const string BroodMaterialPath = "Assets/Deadweight/Creatures/Brood.mat";
        const string HatchlingPath = "Assets/Deadweight/Creatures/Hatchling.fbx";
        const string HatchlingMaterialPath = "Assets/Deadweight/Creatures/Hatchling.mat";
        const string SplatMaterialPath = "Assets/Deadweight/Ship/GooSplat.mat";
        const string RunSoundPath = "Assets/Deadweight/Audio/BroodRun.ogg";
        const string BurstSoundPath = "Assets/Deadweight/Audio/BroodSacBurst.ogg";
        const string ScatterSoundPath = "Assets/Deadweight/Audio/HatchlingScatter.ogg";
        const string EventName = "BroodEvent";
        const string TriggerName = "BroodTrigger";
        const string WorkLightName = "BroodWorkLight";
        // about the size of a crouching dog, filling the lane between the tanks and the tool cage
        const float BroodScale = 1.5f;
        // the hatchling is built at four times life size, so its thin legs survive the voxel fuse; at this scale it is
        // about 30 cm across, big enough to read on a dim floor from the archway
        const float HatchlingScale = 0.45f;
        // the gaits are keyed for a slow creep; at the event's pace their legs would slide
        const float BroodSpeedUp = 4f, HatchlingSpeedUp = 3f;
        const float RunNear = 3f, RunRange = 20f, BurstNear = 4f, BurstRange = 20f, ScatterNear = 3f, ScatterRange = 14f;
        // the sacs light the floor around them green for a moment as they go
        const float FlashRange = 4f, FlashPeak = 3f, FlashSeconds = 0.4f, FlashHeight = 0.6f;
        static readonly Color FlashColor = new Color(0.65f, 0.95f, 0.3f);
        const float SplatSize = 1.8f, SplatGrowSeconds = 0.15f;
        // a cold work light over the lane stutters on as the brood comes and stays up through the burst and the scatter,
        // so all of it reads in the dim plant room; it goes out once the creatures are gone
        const float WorkLightHeight = 2.4f, WorkLightRange = 8f, WorkLightPeak = 1.6f, WorkLightOn = 0.6f, WorkLightOff = 10.5f;
        static readonly Color WorkLightColor = new Color(0.85f, 0.92f, 1f);

        [Serializable] class Hatchling { public float appear; public RouteKey[] keys; }
        [Serializable] class Box { public float[] min; public float[] max; }
        [Serializable] class Layout
        {
            public float seconds; public Box[] triggers; public RouteKey[] route;
            public float burstStart; public float burstSeconds; public float pop; public float fleeStart; public float sacSoundAt; public float scatterSoundAt;
            public Hatchling[] hatchlings; public float[] splat; public float[] splatFade;
        }

        [MenuItem("Deadweight/Build Brood Event")]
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
                return $"Brood event: not built. No {LayoutPath}; copy DeckBBrood.json from the generator's output and rebuild.";
            var layout = JsonUtility.FromJson<Layout>(File.ReadAllText(LayoutPath));
            ConfigureCreatureImport(BroodPath, "Brood_Burst");
            ConfigureCreatureImport(HatchlingPath);
            var root = Root(scene, new[] { EventName }.Concat(Enumerable.Range(1, layout.triggers.Length).Select(number => TriggerName + number)).ToArray());
            var eventObject = new GameObject(EventName);
            eventObject.transform.SetParent(root, false);
            eventObject.AddComponent<BS.BSObjectId>();
            var burstPoint = ToVector(layout.route.First(key => key.time >= layout.burstStart).position);
            BuildBrood(eventObject.transform, layout);
            for (int index = 0; index < layout.hatchlings.Length; index++) BuildHatchling(eventObject.transform, layout.hatchlings[index], index + 1);
            BuildFlash(eventObject.transform, burstPoint, layout.pop);
            BuildWorkLight(eventObject.transform, burstPoint);
            BuildSplat(eventObject.transform, layout);
            Stinger(eventObject.transform, burstPoint + Vector3.up * 1.2f);
            Sound(Cue(eventObject.transform, "SacBurst", layout.sacSoundAt), BurstSoundPath, 1f, BurstNear, BurstRange).transform.position = burstPoint + Vector3.up * 0.6f;
            Sound(Cue(eventObject.transform, "Scatter", layout.scatterSoundAt), ScatterSoundPath, 1f, ScatterNear, ScatterRange).transform.position = burstPoint + Vector3.up * 0.1f;
            for (int index = 0; index < layout.triggers.Length; index++)
                CreateTriggerBox(root, TriggerName + (index + 1), ToVector(layout.triggers[index].min), ToVector(layout.triggers[index].max));
            return $"Brood event built: a {layout.seconds:0} s event, {layout.hatchlings.Length} hatchlings, popping at {layout.pop:0.0} s, {layout.triggers.Length} triggers.";
        }

        // It runs, stops while its sacs swell and burst, then runs back with its sacs gone.
        static void BuildBrood(Transform parent, Layout layout)
        {
            var mover = new GameObject("Brood");
            mover.transform.SetParent(parent, false);
            var creature = Creature(mover.transform, BroodPath, BroodMaterialPath, BroodScale, "head", "abdomen");
            var crawl = CreatureClip(BroodPath, "Brood_Crawl");
            var burst = CreatureClip(BroodPath, "Brood_Burst");
            var end = layout.route[layout.route.Length - 1].time;
            Func<EditorCurveBinding, float?> sacsGone = binding => binding.path.Contains("sac_") && binding.propertyName.StartsWith("m_LocalScale") ? 0.01f : (float?)null;
            var clip = Composed("BroodEvent",
                new Stretch { Source = crawl, Start = 0f, End = layout.burstStart, SpeedUp = BroodSpeedUp },
                new Stretch { Source = burst, Start = layout.burstStart, End = layout.fleeStart, SpeedUp = 1f },
                new Stretch { Source = crawl, Start = layout.fleeStart, End = end, SpeedUp = BroodSpeedUp, Override = sacsGone });
            Gait(creature, clip, WrapMode.ClampForever, AnimationCullingType.AlwaysAnimate);
            var route = RouteClip("BroodRoute", layout.route);
            ShowBetween(route, 0f, end);
            PlayOnEnable(mover, route, WrapMode.ClampForever);
            Sound(mover, RunSoundPath, 1f, RunNear, RunRange);
        }

        static void BuildHatchling(Transform parent, Hatchling hatchling, int number)
        {
            var mover = new GameObject($"Hatchling{number:00}");
            mover.transform.SetParent(parent, false);
            var creature = Creature(mover.transform, HatchlingPath, HatchlingMaterialPath, HatchlingScale, "body", "abdomen");
            Gait(creature, SpedUpClip(CreatureClip(HatchlingPath, "Hatchling_Skitter"), HatchlingSpeedUp), WrapMode.Loop, AnimationCullingType.BasedOnRenderers);
            var route = RouteClip($"HatchlingRoute{number:00}", hatchling.keys);
            ShowBetween(route, hatchling.appear, hatchling.keys[hatchling.keys.Length - 1].time);
            PlayOnEnable(mover, route, WrapMode.ClampForever);
        }

        static void BuildFlash(Transform parent, Vector3 burstPoint, float pop)
        {
            var flash = new GameObject("BurstFlash");
            flash.transform.SetParent(parent, false);
            flash.transform.position = burstPoint + Vector3.up * FlashHeight;
            var light = flash.AddComponent<Light>();
            light.type = LightType.Point;
            light.lightmapBakeType = LightmapBakeType.Realtime;
            light.shadows = LightShadows.None;
            light.color = FlashColor;
            light.range = FlashRange;
            light.intensity = 0f;
            var clip = NewClip("BroodFlash");
            var curve = new AnimationCurve(new Keyframe(0f, 0f), new Keyframe(pop - 0.01f, 0f), new Keyframe(pop, FlashPeak), new Keyframe(pop + FlashSeconds, 0f));
            SetCurve(clip, typeof(Light), "m_Intensity", Linear(curve));
            EditorUtility.SetDirty(clip);
            PlayOnEnable(flash, clip, WrapMode.ClampForever);
        }

        static void BuildWorkLight(Transform parent, Vector3 burstPoint)
        {
            var lamp = new GameObject(WorkLightName);
            lamp.transform.SetParent(parent, false);
            lamp.transform.position = burstPoint + Vector3.up * WorkLightHeight;
            var light = lamp.AddComponent<Light>();
            light.type = LightType.Point;
            light.lightmapBakeType = LightmapBakeType.Realtime;
            light.shadows = LightShadows.None;
            light.color = WorkLightColor;
            light.range = WorkLightRange;
            light.intensity = 0f;
            var clip = NewClip("BroodWorkLight");
            var curve = new AnimationCurve(new Keyframe(0f, 0f), new Keyframe(WorkLightOn, 0f), new Keyframe(WorkLightOn + 0.05f, WorkLightPeak),
                new Keyframe(WorkLightOn + 0.12f, 0.2f), new Keyframe(WorkLightOn + 0.2f, WorkLightPeak), new Keyframe(WorkLightOn + 0.32f, 0.4f),
                new Keyframe(WorkLightOn + 0.4f, WorkLightPeak), new Keyframe(WorkLightOff - 1f, WorkLightPeak), new Keyframe(WorkLightOff, 0f));
            SetCurve(clip, typeof(Light), "m_Intensity", Linear(curve));
            EditorUtility.SetDirty(clip);
            PlayOnEnable(lamp, clip, WrapMode.ClampForever);
        }

        // Lands with the burst, lies on the floor, then fades out well before the event can play again.
        static void BuildSplat(Transform parent, Layout layout)
        {
            var splat = GameObject.CreatePrimitive(PrimitiveType.Quad);
            splat.name = "GooSplat";
            UnityEngine.Object.DestroyImmediate(splat.GetComponent<Collider>());
            splat.transform.SetParent(parent, false);
            splat.transform.position = ToVector(layout.splat);
            splat.transform.rotation = Quaternion.Euler(90f, 0f, 0f);
            var renderer = splat.GetComponent<MeshRenderer>();
            renderer.sharedMaterial = AssetDatabase.LoadAssetAtPath<Material>(SplatMaterialPath);
            renderer.shadowCastingMode = UnityEngine.Rendering.ShadowCastingMode.Off;
            var clip = NewClip("BroodSplat");
            var size = new AnimationCurve(new Keyframe(0f, 0f), new Keyframe(layout.pop, 0f), new Keyframe(layout.pop + SplatGrowSeconds, SplatSize));
            foreach (var axis in new[] { "x", "y", "z" }) SetCurve(clip, typeof(Transform), "m_LocalScale." + axis, Linear(size));
            // an animated colour channel's siblings read as zero, so the colour is keyed whole: white, its alpha fading
            var fade = new AnimationCurve(new Keyframe(0f, 1f), new Keyframe(layout.splatFade[0], 1f), new Keyframe(layout.splatFade[1], 0f));
            SetCurve(clip, typeof(MeshRenderer), "material._BaseColor.a", Linear(fade));
            foreach (var channel in new[] { "r", "g", "b" })
                SetCurve(clip, typeof(MeshRenderer), "material._BaseColor." + channel, new AnimationCurve(new Keyframe(0f, 1f), new Keyframe(layout.seconds, 1f)));
            EditorUtility.SetDirty(clip);
            PlayOnEnable(splat, clip, WrapMode.ClampForever);
        }
    }
}
