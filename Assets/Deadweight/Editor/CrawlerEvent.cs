using System;
using System.IO;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.SceneManagement;
using static Deadweight.EditorTools.EventParts;
using static Deadweight.EditorTools.SceneTools;

namespace Deadweight.EditorTools
{
    // The crawler event, built from the route the generator lays through the trench, the broken grate and the dropped
    // duct (DeckACrawler.json). The page switches it off on load and on when a player walks into its trigger; switching
    // it on replays every clip from the start, and each part ends out of sight (the crawler inside the duct, the light off).
    public static class CrawlerEvent
    {
        const string RoutePath = "Assets/Deadweight/Ship/DeckACrawler.json";
        const string CreaturePath = "Assets/Deadweight/Creatures/Latcher.fbx";
        // the creature models import without materials; each wears its palette material from beside it
        const string CreatureMaterialPath = "Assets/Deadweight/Creatures/Latcher.mat";
        const string CrawlClipName = "Latcher_Crawl";
        const string SoundPath = "Assets/Deadweight/Audio/CrawlerRun.ogg";
        const string EventName = "CrawlerEvent";
        const string TriggerName = "CrawlerTrigger";
        // its legs blur at the speed it runs: the gait is keyed for a slow creep
        const float CrawlSpeedUp = 5f;
        const float SoundNear = 3f, SoundRange = 22f;
        // a hard, cold flicker against the corridor's warm light, so the eye goes to it
        const float SurgeRange = 7f, SurgePeak = 6f;
        static readonly Color SurgeColor = new Color(0.8f, 0.9f, 1f);
        // larger than the specimens in the tubes, so it reads from the trigger six metres back; still fits the duct mouth
        const float CrawlerScale = 1.4f;

        [Serializable] class Route { public RouteKey[] route; public float seconds; public float[] triggerMin; public float[] triggerMax; public float[] surgeLight; }

        [MenuItem("Deadweight/Build Crawler Event")]
        public static void Build()
        {
            var scene = SceneManager.GetActiveScene();
            Debug.Log(Rebuild(scene));
            EditorSceneManager.MarkSceneDirty(scene);
            EditorSceneManager.SaveScene(scene);
        }

        public static string Rebuild(Scene scene)
        {
            if (!File.Exists(RoutePath))
                return $"Crawler event: not built. No {RoutePath}; copy DeckACrawler.json from the generator's output and rebuild.";
            var route = JsonUtility.FromJson<Route>(File.ReadAllText(RoutePath));
            var root = Root(scene, EventName, TriggerName);
            var eventObject = new GameObject(EventName);
            eventObject.transform.SetParent(root, false);
            eventObject.AddComponent<BS.BSObjectId>();
            BuildCrawler(eventObject.transform, route);
            BuildSurge(eventObject.transform, route);
            // the swell rises from the moment it starts and its hit lands as the crawler clears the grate
            Stinger(eventObject.transform, ToVector(route.surgeLight));
            CreateTriggerBox(root, TriggerName, ToVector(route.triggerMin), ToVector(route.triggerMax));
            return $"Crawler event built: a {route.seconds:0.0} s run along {route.route.Length} route keys, triggered at {TriggerName}.";
        }

        static void BuildCrawler(Transform parent, Route route)
        {
            var mover = new GameObject("Crawler");
            mover.transform.SetParent(parent, false);
            var creature = Creature(mover.transform, CreaturePath, CreatureMaterialPath, CrawlerScale, "head", "tail_1");
            Gait(creature, SpedUpClip(CreatureClip(CreaturePath, CrawlClipName), CrawlSpeedUp), WrapMode.Loop, AnimationCullingType.AlwaysAnimate);
            PlayOnEnable(mover, RouteClip("CrawlerRoute", route.route), WrapMode.ClampForever);
            Sound(mover, SoundPath, 1f, SoundNear, SoundRange);
        }

        static void BuildSurge(Transform parent, Route route)
        {
            var surge = new GameObject("SurgeLight");
            surge.transform.SetParent(parent, false);
            surge.transform.position = ToVector(route.surgeLight);
            var light = surge.AddComponent<Light>();
            light.type = LightType.Point;
            light.lightmapBakeType = LightmapBakeType.Realtime;
            light.shadows = LightShadows.None;
            light.color = SurgeColor;
            light.range = SurgeRange;
            light.intensity = 0f;
            PlayOnEnable(surge, SurgeClip(route.seconds), WrapMode.ClampForever);
        }

        // The light over the broken grate surges and stutters while the crawler runs, then dies.
        static AnimationClip SurgeClip(float seconds)
        {
            var clip = NewClip("CrawlerSurge");
            var random = new System.Random(4271);
            var curve = new AnimationCurve(new Keyframe(0f, 0f));
            var time = 0.15f;
            var on = true;
            while (time < seconds - 0.4f)
            {
                curve.AddKey(new Keyframe(time, on ? SurgePeak * (0.6f + 0.4f * (float)random.NextDouble()) : 0f));
                time += on ? 0.05f + 0.25f * (float)random.NextDouble() : 0.03f + 0.12f * (float)random.NextDouble();
                on = !on;
            }
            curve.AddKey(new Keyframe(time, 0f));
            SetCurve(clip, typeof(Light), "m_Intensity", Constant(curve));
            EditorUtility.SetDirty(clip);
            return clip;
        }
    }
}
