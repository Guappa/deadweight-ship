using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using UnityEditor;
using UnityEngine;
using UnityEngine.SceneManagement;

namespace Deadweight.EditorTools
{
    static class SceneTools
    {
        public const float PlayerRadius = 0.25f;
        public const float StandingHeight = 1.9f;
        public const int TriggerLayer = 13;
        public const string WebScriptPath = "Assets/WebRoot/script.js";

        public static Transform ChildOrCreate(Transform parent, string name)
        {
            var child = parent.Find(name);
            if (child != null) return child;
            child = new GameObject(name).transform;
            child.SetParent(parent, false);
            return child;
        }

        public static Vector3 ToVector(float[] values) => new Vector3(values[0], values[1], values[2]);

        // A box the page hears the local player walk into: a trigger on the layer the app reports to BS Collider Events.
        public static GameObject CreateTriggerBox(Transform parent, string name, Vector3 low, Vector3 high)
        {
            var trigger = new GameObject(name) { layer = TriggerLayer };
            trigger.transform.SetParent(parent, false);
            // low and high are world corners, so the box stays world-aligned under a parent imported with a rotation
            trigger.transform.SetPositionAndRotation((low + high) / 2f, Quaternion.identity);
            var box = trigger.AddComponent<BoxCollider>();
            box.isTrigger = true;
            box.size = high - low;
            trigger.AddComponent<BS.BSObjectId>();
            trigger.AddComponent<BS.BSColliderEvents>();
            return trigger;
        }

        // Replaces the text between two marker comments in the page script; false, with the reason logged, if either is gone.
        public static bool WriteScriptBlock(string startMarker, string endMarker, string body, string what)
        {
            var script = File.ReadAllText(WebScriptPath);
            int start = script.IndexOf(startMarker, StringComparison.Ordinal);
            int end = script.IndexOf(endMarker, StringComparison.Ordinal);
            if (start < 0 || end < start)
            {
                Debug.LogError($"Deadweight: {WebScriptPath} has no '{startMarker}' / '{endMarker}' markers, so {what} can't be written; restore them.");
                return false;
            }
            File.WriteAllText(WebScriptPath, script.Substring(0, start) + startMarker + "\n" + body + script.Substring(end));
            AssetDatabase.ImportAsset(WebScriptPath);
            return true;
        }

        // Pipes, ribs, arches and furniture detail carry no colliders of their own, so geometry checks make every visible
        // mesh in the scene briefly solid and remove the colliders again afterwards.
        public static List<MeshCollider> MakeVisibleMeshesSolid(Scene scene)
        {
            var temporary = scene.GetRootGameObjects()
                .SelectMany(root => root.GetComponentsInChildren<MeshFilter>())
                .Where(filter => filter.GetComponent<Collider>() == null && filter.GetComponent<MeshRenderer>() != null)
                .Select(filter => { var collider = filter.gameObject.AddComponent<MeshCollider>(); collider.sharedMesh = filter.sharedMesh; return collider; })
                .ToList();
            Physics.SyncTransforms();
            return temporary;
        }

        public static void RemoveColliders(List<MeshCollider> temporary)
        {
            foreach (var collider in temporary) UnityEngine.Object.DestroyImmediate(collider);
            Physics.SyncTransforms();
        }

        public static List<T> InScene<T>(Scene scene) where T : Component =>
            scene.GetRootGameObjects().SelectMany(root => root.GetComponentsInChildren<T>()).ToList();

        // The bake is tuned for Quest, where most players are and the lightmaps show about a quarter darker than on a PC;
        // PC players see it that much brighter.
        public const float BakeBrightness = 1.25f;

        // the generator names each texture family's material DW_<family>; the Ship folder holds <family>.mat or DW_<family>.mat
        public const string FamilyPrefix = "DW_";

        // A family material the importer has no remap for maps to the Ship material of the same name, when there is one.
        public static bool MapFamilyMaterials(ModelImporter importer, string shipFolder, string familyPrefix, Func<AssetImporter.SourceAssetIdentifier, bool> mapped)
        {
            var changed = false;
            foreach (var material in AssetDatabase.LoadAllAssetsAtPath(importer.assetPath).OfType<Material>())
            {
                var key = new AssetImporter.SourceAssetIdentifier(typeof(Material), material.name);
                if (mapped(key) || !material.name.StartsWith(familyPrefix)) continue;
                var own = AssetDatabase.LoadAssetAtPath<Material>($"{shipFolder}/{material.name.Substring(familyPrefix.Length)}.mat");
                if (own == null) continue;
                importer.AddRemap(key, own);
                changed = true;
            }
            return changed;
        }

        // A see-through layer laid on a surface (rust, blood) is lightmapped like the surface under it, since one probe sample
        // for a room's merged stains lights a dark corner like the room's middle; it casts nothing onto that surface.
        public static void MakeOverlay(GameObject part, MeshRenderer renderer)
        {
            GameObjectUtility.SetStaticEditorFlags(part, StaticEditorFlags.ContributeGI | StaticEditorFlags.OccludeeStatic | StaticEditorFlags.BatchingStatic);
            renderer.receiveGI = ReceiveGI.Lightmaps;
            renderer.shadowCastingMode = UnityEngine.Rendering.ShadowCastingMode.Off;
        }

        public static Light CreateBakedPointLight(Transform parent, string name, Vector3 localPosition, string colorHex, float intensity, float range)
        {
            var lightObject = new GameObject(name);
            lightObject.transform.SetParent(parent, false);
            lightObject.transform.localPosition = localPosition;
            var light = lightObject.AddComponent<Light>();
            light.type = LightType.Point;
            ColorUtility.TryParseHtmlString("#" + colorHex, out var color);
            light.color = color;
            light.intensity = intensity * BakeBrightness;
            light.range = range;
            light.shadows = LightShadows.None;
            light.lightmapBakeType = LightmapBakeType.Baked;
#if BAKERY_INCLUDED
            MatchBakeryPoint(light);
#endif
            return light;
        }

#if BAKERY_INCLUDED
        // Bakery bakes only its own lights, matched as the inspector's "Match lightmapped to real-time" does for URP
        // (physical falloff).
        public static void MatchBakeryPoint(Light light)
        {
            var point = light.GetComponent<BakeryPointLight>();
            if (point == null) point = light.gameObject.AddComponent<BakeryPointLight>();
            point.color = light.color;
            point.intensity = light.intensity;
            point.cutoff = light.range;
            point.indirectIntensity = light.bounceIntensity;
            point.realisticFalloff = true;
            point.falloffMinRadius = 0.01f;
            point.projMode = BakeryPointLight.ftLightProjectionMode.Omni;
        }
#endif
    }
}
