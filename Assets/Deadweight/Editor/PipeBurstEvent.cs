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
    // The pipe burst on the cold line, built from DeckBPipeBurst.json: the coolant pipe gives way over whoever walks under
    // it and vents freezing vapour down into the corridor for as long as its sound hisses. The jet bursts out with the
    // clip's crack, swells on its peak, flutters through the hiss and dies with it; puffs roll off the jet and sink.
    public static class PipeBurstEvent
    {
        const string LayoutPath = "Assets/Deadweight/Ship/DeckBPipeBurst.json";
        const string SoundPath = "Assets/Deadweight/Audio/PipeBurst.ogg";
        const string JetMaterialPath = "Assets/Deadweight/Ship/SteamJet.mat";
        const string PuffMaterialPath = "Assets/Deadweight/Ship/SteamPuff.mat";
        const string MeshFolder = "Assets/Deadweight/Events";
        const string EventName = "PipeBurstEvent";
        const string TriggerName = "PipeBurstTrigger";
        // the jet reaches down to about head height under the pipe, narrow at the break and fanning out
        const float JetLength = 1.6f, JetStartWidth = 0.08f, JetEndWidth = 0.9f;
        // the jet's size against the clip: a burst past full size on the peak, settling, then holding a little smaller
        const float PeakSize = 1.3f, HissSize = 0.85f, Flutter = 0.07f, FlutterSeconds = 0.09f;
        // puffs roll off the jet one after another, each growing, thinning and sinking as cold vapour does
        const int PuffCount = 12;
        const float PuffSeconds = 0.8f, PuffTravel = 1.9f, PuffSink = 0.4f, PuffSmall = 0.15f, PuffLarge = 0.95f, PuffOpacity = 0.85f;
        const float SoundNear = 3f, SoundRange = 18f;
        const float SampleRate = 60f;

        [Serializable] class Box { public float[] min; public float[] max; }
        [Serializable] class Layout
        {
            public float seconds; public Box[] triggers; public float[] nozzle; public float[] direction;
            public float burst; public float peak; public float settled; public float fadeStart; public float fadeEnd;
        }

        [MenuItem("Deadweight/Build Pipe Burst Event")]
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
                return $"Pipe burst event: not built. No {LayoutPath}; copy DeckBPipeBurst.json from the generator's output and rebuild.";
            var layout = JsonUtility.FromJson<Layout>(File.ReadAllText(LayoutPath));
            var root = Root(scene, new[] { EventName }.Concat(Enumerable.Range(1, layout.triggers.Length).Select(number => TriggerName + number)).ToArray());
            var eventObject = new GameObject(EventName);
            eventObject.transform.SetParent(root, false);
            eventObject.AddComponent<BS.BSObjectId>();
            var nozzle = ToVector(layout.nozzle);
            var direction = ToVector(layout.direction).normalized;
            var steam = new GameObject("Steam");
            steam.transform.SetParent(eventObject.transform, false);
            steam.transform.SetPositionAndRotation(nozzle, Quaternion.LookRotation(direction, Vector3.Cross(direction, Vector3.right)));
            PlayOnEnable(steam, EnvelopeClip(layout), WrapMode.ClampForever);
            Part(steam.transform, "Jet", JetMesh(), JetMaterialPath);
            var sinking = steam.transform.InverseTransformDirection(Vector3.down);
            for (int index = 0; index < PuffCount; index++)
            {
                var puff = Part(steam.transform, $"Puff{index + 1:00}", PuffMesh(), PuffMaterialPath);
                PlayOnEnable(puff, PuffClip(index, sinking), WrapMode.Loop);
            }
            var hiss = new GameObject("Hiss");
            hiss.transform.SetParent(eventObject.transform, false);
            hiss.transform.position = nozzle;
            Sound(hiss, SoundPath, 1f, SoundNear, SoundRange);
            for (int index = 0; index < layout.triggers.Length; index++)
                CreateTriggerBox(root, TriggerName + (index + 1), ToVector(layout.triggers[index].min), ToVector(layout.triggers[index].max));
            return $"Pipe burst event built: a {layout.seconds:0.0} s event bursting at {layout.burst:0.00} s, {layout.triggers.Length} triggers.";
        }

        static GameObject Part(Transform parent, string name, Mesh mesh, string materialPath)
        {
            var part = new GameObject(name);
            part.transform.SetParent(parent, false);
            part.AddComponent<MeshFilter>().sharedMesh = mesh;
            var renderer = part.AddComponent<MeshRenderer>();
            renderer.sharedMaterial = AssetDatabase.LoadAssetAtPath<Material>(materialPath);
            renderer.shadowCastingMode = UnityEngine.Rendering.ShadowCastingMode.Off;
            renderer.receiveShadows = false;
            return part;
        }

        // The steam's size over the event, following the clip's loudness: nothing until the crack, a burst past full size
        // on the peak, a flutter through the hiss, gone as the hiss fades.
        static AnimationClip EnvelopeClip(Layout layout)
        {
            var clip = NewClip("PipeBurstSteam");
            var random = new System.Random(6151);
            var size = new AnimationCurve(new Keyframe(0f, 0f), new Keyframe(layout.burst, 0f), new Keyframe(layout.peak, PeakSize));
            for (float time = layout.peak + FlutterSeconds; time < layout.fadeStart; time += FlutterSeconds)
            {
                var settling = Mathf.Clamp01((time - layout.peak) / (layout.settled - layout.peak));
                var body = Mathf.Lerp(PeakSize * 0.95f, HissSize, settling);
                size.AddKey(new Keyframe(time, body * (1f + Flutter * (float)(random.NextDouble() * 2 - 1))));
            }
            size.AddKey(new Keyframe(layout.fadeStart, HissSize));
            size.AddKey(new Keyframe(layout.fadeEnd, HissSize * 0.3f));
            size.AddKey(new Keyframe(layout.fadeEnd + 0.02f, 0f));
            foreach (var axis in new[] { "x", "y", "z" }) SetCurve(clip, typeof(Transform), "m_LocalScale." + axis, Linear(size));
            EditorUtility.SetDirty(clip);
            return clip;
        }

        // One puff's loop, each started at its own share of the loop so they leave the break one after another: out along
        // the jet, sinking, growing and thinning to nothing, so the jump back to the start is never seen.
        static AnimationClip PuffClip(int index, Vector3 sinking)
        {
            var clip = NewClip($"PipeBurstPuff{index + 1:00}");
            var phase = (float)index / PuffCount;
            var curves = new Dictionary<string, AnimationCurve>();
            Func<string, AnimationCurve> curve = name => curves.TryGetValue(name, out var found) ? found : (curves[name] = new AnimationCurve());
            for (float time = 0f; time <= PuffSeconds + 1e-4f; time += 1f / SampleRate)
            {
                var share = (time / PuffSeconds + phase) % 1f;
                var position = Vector3.forward * PuffTravel * share + sinking * PuffSink * share * share;
                var scale = Mathf.Lerp(PuffSmall, PuffLarge, Mathf.Sqrt(share));
                var opacity = PuffOpacity * Mathf.Clamp01(share / 0.1f) * (1f - share);
                curve("m_LocalPosition.x").AddKey(time, position.x);
                curve("m_LocalPosition.y").AddKey(time, position.y);
                curve("m_LocalPosition.z").AddKey(time, position.z);
                foreach (var axis in new[] { "x", "y", "z" }) curve("m_LocalScale." + axis).AddKey(time, scale);
                curve("material._BaseColor.a").AddKey(time, opacity);
            }
            foreach (var pair in curves)
                SetCurve(clip, pair.Key.StartsWith("material") ? typeof(MeshRenderer) : typeof(Transform), pair.Key, Linear(pair.Value));
            // a colour is keyed whole: keying only its alpha reads the other channels as zero
            foreach (var channel in new[] { "r", "g", "b" })
                SetCurve(clip, typeof(MeshRenderer), "material._BaseColor." + channel, new AnimationCurve(new Keyframe(0f, 1f), new Keyframe(PuffSeconds, 1f)));
            clip.wrapMode = WrapMode.Loop;
            EditorUtility.SetDirty(clip);
            return clip;
        }

        // Six faint planes crossed along the jet, each a strip widening from the break to the jet's far end, each set a
        // little off the axis so their densest middles never stack into one bright line.
        const int JetPlanes = 6;
        const float JetPlaneOffset = 0.035f;
        static Mesh JetMesh()
        {
            var vertices = new List<Vector3>();
            var uvs = new List<Vector2>();
            var triangles = new List<int>();
            for (int plane = 0; plane < JetPlanes; plane++)
            {
                var turn = Quaternion.AngleAxis(plane * 180f / JetPlanes, Vector3.forward);
                var across = turn * Vector3.right;
                var aside = turn * Vector3.up * JetPlaneOffset * (plane % 2 == 0 ? 1f : -1f);
                var start = vertices.Count;
                vertices.AddRange(new[] { aside - across * JetStartWidth / 2, aside + across * JetStartWidth / 2,
                                          aside * 4f + across * JetEndWidth / 2 + Vector3.forward * JetLength,
                                          aside * 4f - across * JetEndWidth / 2 + Vector3.forward * JetLength });
                uvs.AddRange(new[] { new Vector2(0, 0), new Vector2(1, 0), new Vector2(1, 1), new Vector2(0, 1) });
                triangles.AddRange(new[] { start, start + 1, start + 2, start, start + 2, start + 3 });
            }
            return SavedMesh("PipeBurstJet", vertices, uvs, triangles);
        }

        // Three square planes crossed at right angles, so a puff reads as a cloud from any side.
        static Mesh PuffMesh()
        {
            var vertices = new List<Vector3>();
            var uvs = new List<Vector2>();
            var triangles = new List<int>();
            foreach (var (u, v) in new[] { (Vector3.right, Vector3.up), (Vector3.forward, Vector3.up), (Vector3.right, Vector3.forward) })
            {
                var start = vertices.Count;
                vertices.AddRange(new[] { (-u - v) * 0.5f, (u - v) * 0.5f, (u + v) * 0.5f, (-u + v) * 0.5f });
                uvs.AddRange(new[] { new Vector2(0, 0), new Vector2(1, 0), new Vector2(1, 1), new Vector2(0, 1) });
                triangles.AddRange(new[] { start, start + 1, start + 2, start, start + 2, start + 3 });
            }
            return SavedMesh("PipeBurstPuff", vertices, uvs, triangles);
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
            EditorUtility.SetDirty(mesh);
            return mesh;
        }
    }
}
