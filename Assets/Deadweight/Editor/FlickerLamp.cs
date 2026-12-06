using System.IO;
using UnityEditor;
using UnityEngine;
using UnityEngine.Rendering;

namespace Deadweight.EditorTools
{
    // A ceiling light that never settles: a realtime light, the fixture's glowing cells and a looping crackle, all driven by
    // one clip keyed from the sound itself, so the light strobes on the crackles, dies in the silences and holds on the
    // buzz. The page restarts it on every whole cycle, which keeps sound and light locked and every player in step.
    public static class FlickerLamp
    {
        public const string ObjectName = "CorridorFlicker";
        const string LampPartName = "FlickerLamp";
        const string SoundPath = "Assets/Deadweight/Audio/LightFlicker.ogg";
        const string ClipPath = "Assets/Deadweight/Events/CorridorFlicker.anim";
        const float KeysPerSecond = 30f;
        // loudness against the loudest window: a crackle is close to it, silence far below, the buzz in between
        const float CrackleWithinDb = 12f, SilenceBelowDb = 40f;
        const float StrobeHigh = 1.35f, StrobeLow = 0.2f;
        const float GlowEmission = 1.2f;
        // a buzzing tube is heard under it, not along the corridor or through the floor into deck B 4.7 m below
        const float SoundNear = 1f, SoundRange = 4f;
        // from 2.65 m up, a 46 degree cone reaches 1.12 m to either side at the floor, inside the corridor walls at 1.15 m
        const float SpotAngle = 46f, SpotRange = 4f;

        public static void Build(Transform lightsRoot, Transform deck, Vector3 position, Color color, float intensity, float range)
        {
            var holder = new GameObject(ObjectName);
            holder.transform.SetParent(lightsRoot, false);
            holder.transform.position = position;
            holder.AddComponent<BS.BSObjectId>();
            // a shadowless point light would shine through the corridor walls into the rooms either side, so it is a spot
            // aimed at the floor, its cone just narrower than the corridor
            holder.transform.rotation = Quaternion.LookRotation(Vector3.down, Vector3.forward);
            var light = holder.AddComponent<Light>();
            light.type = LightType.Spot;
            light.spotAngle = SpotAngle;
            light.innerSpotAngle = SpotAngle * 0.5f;
            light.lightmapBakeType = LightmapBakeType.Realtime;
            light.shadows = LightShadows.None;
            light.color = color;
            light.range = Mathf.Min(range, SpotRange);
            light.intensity = intensity;
            var lamp = deck.Find(LampPartName);
            if (lamp == null)
            {
                Debug.LogWarning($"Deadweight: the deck has no {LampPartName} part, so the flickering light's fixture won't flicker with it. " +
                                 "Check the generator gave the corridor a flicker_at that matches a lit ceiling light, then rebuild.");
            }
            else
            {
                lamp.SetParent(holder.transform, true);
                GameObjectUtility.SetStaticEditorFlags(lamp.gameObject, 0);
                lamp.GetComponent<MeshRenderer>().shadowCastingMode = ShadowCastingMode.Off;
            }
            var sound = AssetDatabase.LoadAssetAtPath<AudioClip>(SoundPath);
            if (sound == null)
            {
                Debug.LogWarning($"Deadweight: no {SoundPath}, so the corridor light stays steady and silent; add the loop and rebuild.");
                return;
            }
            var audio = holder.AddComponent<AudioSource>();
            audio.clip = sound;
            audio.loop = true;
            audio.playOnAwake = true;
            audio.spatialBlend = 1f;
            audio.rolloffMode = AudioRolloffMode.Linear;
            audio.minDistance = SoundNear;
            audio.maxDistance = SoundRange;
            var animation = holder.AddComponent<Animation>();
            var clip = FlickerClip(sound, intensity, lamp != null);
            AnimationUtility.SetAnimationClips(animation, new[] { clip });
            animation.clip = clip;
            animation.playAutomatically = true;
            animation.wrapMode = WrapMode.Loop;
            animation.cullingType = AnimationCullingType.AlwaysAnimate;
        }

        static AnimationClip FlickerClip(AudioClip sound, float intensity, bool withLamp)
        {
            var levels = WindowLevels(sound);
            var light = new AnimationCurve();
            var glow = new AnimationCurve();
            for (int index = 0; index <= levels.Length; index++)
            {
                float time = Mathf.Min(index / KeysPerSecond, sound.length);
                float factor = Brightness(levels[Mathf.Min(index, levels.Length - 1)], index);
                light.AddKey(new Keyframe(time, intensity * factor));
                glow.AddKey(new Keyframe(time, GlowEmission * factor));
            }
            for (int index = 0; index < light.length; index++)
            {
                AnimationUtility.SetKeyLeftTangentMode(light, index, AnimationUtility.TangentMode.Constant);
                AnimationUtility.SetKeyRightTangentMode(light, index, AnimationUtility.TangentMode.Constant);
                AnimationUtility.SetKeyLeftTangentMode(glow, index, AnimationUtility.TangentMode.Constant);
                AnimationUtility.SetKeyRightTangentMode(glow, index, AnimationUtility.TangentMode.Constant);
            }
            var clip = new AnimationClip { name = ObjectName, legacy = true, wrapMode = WrapMode.Loop };
            AnimationUtility.SetEditorCurve(clip, EditorCurveBinding.FloatCurve("", typeof(Light), "m_Intensity"), light);
            if (withLamp)
                foreach (var channel in new[] { "r", "g", "b" })
                    AnimationUtility.SetEditorCurve(clip, EditorCurveBinding.FloatCurve(LampPartName, typeof(MeshRenderer), "material._EmissionColor." + channel), glow);
            Directory.CreateDirectory(Path.GetDirectoryName(ClipPath));
            AssetDatabase.DeleteAsset(ClipPath);
            AssetDatabase.CreateAsset(clip, ClipPath);
            return clip;
        }

        // Each key's window of the sound, in decibels below the loudest window.
        static float[] WindowLevels(AudioClip sound)
        {
            var samples = new float[sound.samples * sound.channels];
            sound.GetData(samples, 0);
            int window = Mathf.RoundToInt(sound.frequency / KeysPerSecond) * sound.channels;
            int count = Mathf.CeilToInt(samples.Length / (float)window);
            var levels = new float[count];
            float loudest = float.MinValue;
            for (int index = 0; index < count; index++)
            {
                double sum = 0;
                int end = Mathf.Min(samples.Length, (index + 1) * window);
                for (int sample = index * window; sample < end; sample++) sum += samples[sample] * samples[sample];
                levels[index] = 10f * Mathf.Log10((float)(sum / Mathf.Max(1, end - index * window)) + 1e-12f);
                loudest = Mathf.Max(loudest, levels[index]);
            }
            for (int index = 0; index < count; index++) levels[index] -= loudest;
            return levels;
        }

        static float Brightness(float levelBelowLoudest, int index)
        {
            if (levelBelowLoudest < -SilenceBelowDb) return 0f;
            if (levelBelowLoudest > -CrackleWithinDb) return index % 2 == 0 ? StrobeHigh : StrobeLow;
            return 1f;
        }
    }
}
