using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using UnityEditor;
using UnityEngine;
using UnityEngine.SceneManagement;
using static Deadweight.EditorTools.SceneTools;

namespace Deadweight.EditorTools
{
    // What the scripted events are built from: creatures turned to lead with their heads, legacy clips that play as an
    // event switches on (a route, a gait, a cue that switches a child on at its moment), and the film stinger every scare
    // opens with. The page switches an event on to play it and off once it has ended.
    static class EventParts
    {
        public const string RootName = "Events";
        const string ClipFolder = "Assets/Deadweight/Events";
        const string StingerPath = "Assets/Deadweight/Audio/CrawlerStinger.ogg";
        // the stinger is mixed about 5 dB over the creatures' sounds, so it reads as the film's cue rather than another
        // ship noise, and carries to everyone near the scare
        const float StingerVolume = 0.8f, StingerNear = 12f, StingerRange = 40f;
        const float SampleRate = 30f;
        // the platform's rule: a clip this long or longer loads compressed; a short scare sound stays decompressed, ready to
        // play the instant it is cued (and readable, as the flickering lamps read their crackles)
        const float LongClipSeconds = 10f;

        [Serializable] public class RouteKey { public float time; public float[] position; public float[] heading; public float[] up; }

        public static Transform Root(Scene scene, params string[] replacing)
        {
            var root = scene.GetRootGameObjects().FirstOrDefault(candidate => candidate.name == RootName);
            if (root == null)
            {
                root = new GameObject(RootName);
                SceneManager.MoveGameObjectToScene(root, scene);
            }
            foreach (var name in replacing)
            {
                var old = root.transform.Find(name);
                if (old != null) UnityEngine.Object.DestroyImmediate(old.gameObject);
            }
            Directory.CreateDirectory(ClipFolder);
            return root.transform;
        }

        // A creature model under its mover, wearing its palette material and turned so its head leads along the mover's
        // forward, whatever way it was modelled.
        public static GameObject Creature(Transform mover, string modelPath, string materialPath, float scale, string headBone, string tailBone)
        {
            var creature = (GameObject)PrefabUtility.InstantiatePrefab(AssetDatabase.LoadAssetAtPath<GameObject>(modelPath), mover);
            creature.transform.localPosition = Vector3.zero;
            creature.transform.localScale *= scale;
            var skin = AssetDatabase.LoadAssetAtPath<Material>(materialPath);
            foreach (var renderer in creature.GetComponentsInChildren<Renderer>()) renderer.sharedMaterial = skin;
            var head = FindDeep(creature.transform, headBone);
            var tail = FindDeep(creature.transform, tailBone);
            var modelForward = Vector3.ProjectOnPlane(head.position - tail.position, Vector3.up).normalized;
            creature.transform.localRotation = Quaternion.Inverse(Quaternion.LookRotation(modelForward, Vector3.up)) * creature.transform.localRotation;
            return creature;
        }

        // The creature's own gait, looping or once, from the moment the event switches on. A gait culled with its renderers
        // stops costing anything once the creature has gone out of sight.
        public static void Gait(GameObject creature, AnimationClip clip, WrapMode wrap, AnimationCullingType culling)
        {
            var gait = creature.GetComponent<Animation>();
            AnimationUtility.SetAnimationClips(gait, new[] { clip });
            gait.clip = clip;
            gait.playAutomatically = true;
            gait.wrapMode = wrap;
            gait.cullingType = culling;
        }

        public static void PlayOnEnable(GameObject holder, AnimationClip clip, WrapMode wrap)
        {
            var animation = holder.AddComponent<Animation>();
            AnimationUtility.SetAnimationClips(animation, new[] { clip });
            animation.clip = clip;
            animation.playAutomatically = true;
            animation.wrapMode = wrap;
            animation.cullingType = AnimationCullingType.AlwaysAnimate;
        }

        // Switches a child on at its moment, so a sound with play-on-awake starts then; a cue's child is off until it.
        public static GameObject Cue(Transform parent, string name, float at)
        {
            var holder = new GameObject(name + "Cue");
            holder.transform.SetParent(parent, false);
            var child = new GameObject(name);
            child.transform.SetParent(holder.transform, false);
            child.SetActive(false);
            var clip = NewClip(name + "Cue");
            var curve = new AnimationCurve(new Keyframe(0f, 0f), new Keyframe(at, 1f));
            AnimationUtility.SetEditorCurve(clip, EditorCurveBinding.FloatCurve(name, typeof(GameObject), "m_IsActive"), Constant(curve));
            EditorUtility.SetDirty(clip);
            PlayOnEnable(holder, clip, WrapMode.ClampForever);
            return child;
        }

        public static AudioSource Sound(GameObject holder, string clipPath, float volume, float near, float range)
        {
            var clip = AssetDatabase.LoadAssetAtPath<AudioClip>(clipPath);
            if (clip.length >= LongClipSeconds) DeckSetup.EnforceCompressedAudio(clipPath);
            var sound = holder.AddComponent<AudioSource>();
            sound.clip = clip;
            sound.playOnAwake = true;
            sound.volume = volume;
            sound.spatialBlend = 1f;
            sound.rolloffMode = AudioRolloffMode.Linear;
            sound.minDistance = near;
            sound.maxDistance = range;
            return sound;
        }

        // From the event's start, or cued so its hit lands on a moment of the scare.
        public static void Stinger(Transform parent, Vector3 position, float at = 0f)
        {
            GameObject stinger;
            if (at > 0f) stinger = Cue(parent, "Stinger", at);
            else
            {
                stinger = new GameObject("Stinger");
                stinger.transform.SetParent(parent, false);
            }
            stinger.transform.position = position;
            Sound(stinger, StingerPath, StingerVolume, StingerNear, StingerRange);
        }

        // Where a mover is at each route key, turned so its head follows the route and its back faces away from the
        // surface it clings to.
        public static AnimationClip RouteClip(string name, RouteKey[] keys)
        {
            var clip = NewClip(name);
            var axes = new[] { "x", "y", "z" };
            var position = axes.Select(_ => new AnimationCurve()).ToArray();
            var rotation = new[] { "x", "y", "z", "w" }.Select(_ => new AnimationCurve()).ToArray();
            var previous = Quaternion.identity;
            for (int index = 0; index < keys.Length; index++)
            {
                var key = keys[index];
                var point = ToVector(key.position);
                var up = ToVector(key.up).normalized;
                var ahead = Vector3.ProjectOnPlane(ToVector(key.heading), up);
                var turn = Quaternion.LookRotation(ahead.sqrMagnitude > 1e-6f ? ahead.normalized : Vector3.Cross(up, Vector3.right), up);
                if (index > 0 && Quaternion.Dot(previous, turn) < 0f) turn = new Quaternion(-turn.x, -turn.y, -turn.z, -turn.w);
                previous = turn;
                for (int axis = 0; axis < 3; axis++) position[axis].AddKey(new Keyframe(key.time, point[axis]));
                rotation[0].AddKey(new Keyframe(key.time, turn.x));
                rotation[1].AddKey(new Keyframe(key.time, turn.y));
                rotation[2].AddKey(new Keyframe(key.time, turn.z));
                rotation[3].AddKey(new Keyframe(key.time, turn.w));
            }
            for (int axis = 0; axis < 3; axis++)
                SetCurve(clip, typeof(Transform), "m_LocalPosition." + axes[axis], Linear(position[axis]));
            var components = new[] { "x", "y", "z", "w" };
            for (int index = 0; index < 4; index++) SetCurve(clip, typeof(Transform), "m_LocalRotation." + components[index], Linear(rotation[index]));
            EditorUtility.SetDirty(clip);
            return clip;
        }

        // Shows the mover from a moment on (scaled from nothing), and shrinks it to nothing at another.
        public static void ShowBetween(AnimationClip clip, float appear, float vanish) => ShowDuring(clip, new[] { (appear, vanish) });

        // Shows the mover only within each window (scaled from nothing), hidden before, between and after them, and kept
        // hidden to `until` so the clip's end can't be read as showing it; windows that overlap count as one.
        public static void ShowDuring(AnimationClip clip, IEnumerable<(float appear, float vanish)> windows, float until = 0f)
        {
            var merged = new List<(float appear, float vanish)>();
            foreach (var window in windows.OrderBy(window => window.appear))
            {
                if (merged.Count > 0 && window.appear <= merged[merged.Count - 1].vanish)
                    merged[merged.Count - 1] = (merged[merged.Count - 1].appear, Mathf.Max(merged[merged.Count - 1].vanish, window.vanish));
                else merged.Add(window);
            }
            // AddKey drops a key at a time already keyed, so a window opening at the start must not find a hidden key there
            var curve = new AnimationCurve();
            if (merged.Count == 0 || merged[0].appear > 0f) curve.AddKey(new Keyframe(0f, 0f));
            foreach (var (appear, vanish) in merged)
            {
                curve.AddKey(new Keyframe(appear, 1f));
                curve.AddKey(new Keyframe(vanish, 0f));
            }
            if (until > curve.keys[curve.length - 1].time) curve.AddKey(new Keyframe(until, 0f));
            foreach (var axis in new[] { "x", "y", "z" }) SetCurve(clip, typeof(Transform), "m_LocalScale." + axis, Constant(curve));
            EditorUtility.SetDirty(clip);
        }

        public static AnimationClip SpedUpClip(AnimationClip source, float speedUp)
        {
            var clip = NewClip(source.name + "Fast");
            foreach (var binding in AnimationUtility.GetCurveBindings(source))
            {
                var curve = AnimationUtility.GetEditorCurve(source, binding);
                var keys = curve.keys.Select(key => new Keyframe(key.time / speedUp, key.value, key.inTangent * speedUp, key.outTangent * speedUp)).ToArray();
                AnimationUtility.SetEditorCurve(clip, binding, new AnimationCurve(keys));
            }
            clip.wrapMode = WrapMode.Loop;
            EditorUtility.SetDirty(clip);
            return clip;
        }

        // A stretch of one source clip inside a composed clip: from start to end in the composed clip's time, the source
        // played at speedUp and looped; a binding the stretch overrides holds a fixed value instead.
        public struct Stretch
        {
            public AnimationClip Source;
            public float Start, End, SpeedUp;
            public Func<EditorCurveBinding, float?> Override;
        }

        // Several clips played one after the other as one, sampled, so a creature can run, stop for a burst and run on.
        public static AnimationClip Composed(string name, params Stretch[] stretches)
        {
            var clip = NewClip(name);
            var bindings = stretches.SelectMany(stretch => AnimationUtility.GetCurveBindings(stretch.Source)).Distinct().ToList();
            foreach (var binding in bindings)
            {
                var curve = new AnimationCurve();
                foreach (var stretch in stretches)
                {
                    var source = AnimationUtility.GetEditorCurve(stretch.Source, binding);
                    var fixedValue = stretch.Override?.Invoke(binding);
                    var length = stretch.Source.length / stretch.SpeedUp;
                    for (float time = stretch.Start; time < stretch.End - 1e-4f; time += 1f / SampleRate)
                    {
                        float value;
                        if (fixedValue.HasValue) value = fixedValue.Value;
                        else if (source != null) value = source.Evaluate(((time - stretch.Start) % length) * stretch.SpeedUp);
                        else continue;
                        curve.AddKey(new Keyframe(time, value));
                    }
                }
                if (curve.length > 0) AnimationUtility.SetEditorCurve(clip, binding, Linear(curve));
            }
            EditorUtility.SetDirty(clip);
            return clip;
        }

        public static AnimationClip CreatureClip(string modelPath, string clipName) =>
            AssetDatabase.LoadAllAssetsAtPath(modelPath).OfType<AnimationClip>().First(clip => clip.name == clipName);

        // A creature model imports with legacy clips, each looping unless it is a one-off (a burst plays once).
        public static void ConfigureCreatureImport(string modelPath, params string[] playedOnce)
        {
            var importer = (ModelImporter)AssetImporter.GetAtPath(modelPath);
            var clips = importer.defaultClipAnimations.Select(clip =>
            {
                var once = playedOnce.Any(name => clip.name.EndsWith(name));
                clip.name = clip.name.Substring(clip.name.IndexOf('|') + 1);
                clip.loopTime = !once;
                clip.wrapMode = once ? WrapMode.ClampForever : WrapMode.Loop;
                return clip;
            }).ToArray();
            var current = importer.clipAnimations;
            bool same = importer.animationType == ModelImporterAnimationType.Legacy && current.Length == clips.Length &&
                        current.Zip(clips, (a, b) => a.name == b.name && a.loopTime == b.loopTime && a.lastFrame == b.lastFrame).All(match => match);
            if (same) return;
            importer.animationType = ModelImporterAnimationType.Legacy;
            importer.materialImportMode = ModelImporterMaterialImportMode.None;
            importer.clipAnimations = clips;
            importer.SaveAndReimport();
        }

        public static AnimationClip NewClip(string name)
        {
            var path = $"{ClipFolder}/{name}.anim";
            var clip = AssetDatabase.LoadAssetAtPath<AnimationClip>(path);
            if (clip == null)
            {
                clip = new AnimationClip();
                AssetDatabase.CreateAsset(clip, path);
            }
            clip.ClearCurves();
            clip.legacy = true;
            return clip;
        }

        public static void SetCurve(AnimationClip clip, Type type, string property, AnimationCurve curve) => SetCurve(clip, "", type, property, curve);

        // A curve on a child of the clip's object, by its path below it.
        public static void SetCurve(AnimationClip clip, string path, Type type, string property, AnimationCurve curve) =>
            AnimationUtility.SetEditorCurve(clip, EditorCurveBinding.FloatCurve(path, type, property), curve);

        public static AnimationCurve Linear(AnimationCurve curve) => WithTangents(curve, AnimationUtility.TangentMode.Linear);

        public static AnimationCurve Constant(AnimationCurve curve) => WithTangents(curve, AnimationUtility.TangentMode.Constant);

        static AnimationCurve WithTangents(AnimationCurve curve, AnimationUtility.TangentMode mode)
        {
            for (int index = 0; index < curve.length; index++)
            {
                AnimationUtility.SetKeyLeftTangentMode(curve, index, mode);
                AnimationUtility.SetKeyRightTangentMode(curve, index, mode);
            }
            return curve;
        }

        public static Transform FindDeep(Transform parent, string name)
        {
            if (parent.name == name) return parent;
            foreach (Transform child in parent)
            {
                var found = FindDeep(child, name);
                if (found != null) return found;
            }
            return null;
        }
    }
}
