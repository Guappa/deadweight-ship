using System.Collections.Generic;
using System.IO;
using System.Linq;
using UnityEditor;
using UnityEngine;

namespace Deadweight.EditorTools
{
    // Z-fighting faces, shadow acne and fighting decals all change when the view moves by a hair, while solid geometry and
    // textures barely do. Each eye point renders twice, nudged, and patches that change (not thin edges) are flagged.
    public static class FlickerScan
    {
        const int Width = 480, Height = 270;
        const float GridSpacing = 3f;
        const float EyeHeight = 1.6f;
        const float PitchDown = 8f;
        const float NudgeDegrees = 0.08f;
        const float NudgeMetres = 0.002f;
        const float LuminanceThreshold = 0.1f;
        const int MinimumCluster = 12;
        static readonly Rect ScanArea = new Rect(-10f, 0f, 20f, 90f);
        const string OutputFolder = "Captures/FlickerScan";

        public struct Finding { public string view; public Vector3 point; public string near; public int pixels; }

        [MenuItem("Deadweight/Scan For Flicker")]
        public static void ScanMenu()
        {
            var findings = Scan(OutputFolder);
            var report = findings.Count == 0
                ? "No flicker found."
                : string.Join("\n", findings.Select(f => $"{f.near} at {f.point:F2} ({f.pixels} px, view {f.view})"));
            File.WriteAllText(Path.Combine(OutputFolder, "report.txt"), report);
            Debug.Log($"Deadweight flicker scan: {findings.Count} flickering spots. Marked views and report.txt are in {Path.GetFullPath(OutputFolder)}.\n{report}");
        }

        public static List<Finding> Scan(string folder)
        {
            if (Directory.Exists(folder)) Directory.Delete(folder, true);
            Directory.CreateDirectory(folder);
            Physics.SyncTransforms();
            var renderers = Object.FindObjectsByType<Renderer>(FindObjectsSortMode.None).Where(r => r.enabled && r.gameObject.activeInHierarchy).ToArray();
            var findings = new List<Finding>();
            var cameraObject = new GameObject("FlickerScanCamera") { hideFlags = HideFlags.HideAndDontSave };
            var camera = cameraObject.AddComponent<Camera>();
            camera.nearClipPlane = 0.05f;
            camera.fieldOfView = 75f;
            var target = new RenderTexture(Width, Height, 24);
            camera.targetTexture = target;
            var first = new Texture2D(Width, Height, TextureFormat.RGB24, false);
            var second = new Texture2D(Width, Height, TextureFormat.RGB24, false);
            try
            {
                int viewIndex = 0;
                foreach (var eye in EyePoints())
                    for (int heading = 0; heading < 360; heading += 90)
                    {
                        var rotation = Quaternion.Euler(PitchDown, heading, 0f);
                        Render(camera, eye, rotation, first);
                        Render(camera, eye + rotation * Vector3.right * NudgeMetres, rotation * Quaternion.Euler(0f, NudgeDegrees, 0f), second);
                        var clusters = FlickerClusters(first.GetPixels32(), second.GetPixels32());
                        if (clusters.Count == 0) continue;
                        var view = $"{viewIndex:D4}";
                        viewIndex++;
                        SaveMarked(first, clusters, Path.Combine(folder, view + ".png"));
                        camera.transform.SetPositionAndRotation(eye, rotation);
                        foreach (var cluster in clusters)
                        {
                            var centre = cluster.Aggregate(Vector2.zero, (sum, pixel) => sum + new Vector2(pixel % Width, pixel / Width)) / cluster.Count;
                            var ray = camera.ScreenPointToRay(new Vector3(centre.x, centre.y, 0f));
                            var point = Physics.Raycast(ray, out var hit, 60f, ~0, QueryTriggerInteraction.Ignore) ? hit.point : ray.GetPoint(3f);
                            findings.Add(new Finding { view = view, point = point, near = NearestRenderer(renderers, point), pixels = cluster.Count });
                        }
                    }
            }
            finally
            {
                camera.targetTexture = null;
                Object.DestroyImmediate(target);
                Object.DestroyImmediate(cameraObject);
                Object.DestroyImmediate(first);
                Object.DestroyImmediate(second);
            }
            return findings;
        }

        static IEnumerable<Vector3> EyePoints()
        {
            for (float x = ScanArea.xMin + GridSpacing / 2; x < ScanArea.xMax; x += GridSpacing)
                for (float z = ScanArea.yMin + GridSpacing / 2; z < ScanArea.yMax; z += GridSpacing)
                {
                    var column = new Vector3(x, 0f, z);
                    if (!Physics.Raycast(column + Vector3.up * 0.3f, Vector3.down, out var floor, 1f, ~0, QueryTriggerInteraction.Ignore)) continue;
                    if (!Physics.Raycast(floor.point + Vector3.up * 0.1f, Vector3.up, 4f, ~0, QueryTriggerInteraction.Ignore)) continue;
                    var eye = floor.point + Vector3.up * EyeHeight;
                    if (!Physics.CheckCapsule(floor.point + Vector3.up * 0.4f, eye, 0.25f, ~0, QueryTriggerInteraction.Ignore)) yield return eye;
                }
        }

        static void Render(Camera camera, Vector3 position, Quaternion rotation, Texture2D into)
        {
            camera.transform.SetPositionAndRotation(position, rotation);
            camera.Render();
            RenderTexture.active = camera.targetTexture;
            into.ReadPixels(new Rect(0, 0, Width, Height), 0, 0);
            into.Apply();
            RenderTexture.active = null;
        }

        // Changed pixels whose whole 3x3 neighbourhood also changed: edges shifting under the nudge are a pixel or two wide
        // and drop out, while flickering surfaces change in patches.
        static List<List<int>> FlickerClusters(Color32[] a, Color32[] b)
        {
            var changed = new bool[a.Length];
            for (int i = 0; i < a.Length; i++) changed[i] = Mathf.Abs(Luminance(a[i]) - Luminance(b[i])) > LuminanceThreshold;
            var core = new bool[a.Length];
            for (int y = 1; y < Height - 1; y++)
                for (int x = 1; x < Width - 1; x++)
                {
                    bool all = true;
                    for (int dy = -1; dy <= 1 && all; dy++)
                        for (int dx = -1; dx <= 1 && all; dx++) all = changed[(y + dy) * Width + x + dx];
                    core[y * Width + x] = all;
                }
            var clusters = new List<List<int>>();
            var seen = new bool[a.Length];
            for (int start = 0; start < core.Length; start++)
            {
                if (!core[start] || seen[start]) continue;
                var cluster = new List<int>();
                var stack = new Stack<int>();
                stack.Push(start);
                seen[start] = true;
                while (stack.Count > 0)
                {
                    int pixel = stack.Pop();
                    cluster.Add(pixel);
                    int px = pixel % Width, py = pixel / Width;
                    foreach (var (nx, ny) in new[] { (px + 1, py), (px - 1, py), (px, py + 1), (px, py - 1) })
                    {
                        if (nx < 0 || ny < 0 || nx >= Width || ny >= Height) continue;
                        int next = ny * Width + nx;
                        if (core[next] && !seen[next]) { seen[next] = true; stack.Push(next); }
                    }
                }
                if (cluster.Count >= MinimumCluster) clusters.Add(cluster);
            }
            return clusters;
        }

        static float Luminance(Color32 colour) => (0.2126f * colour.r + 0.7152f * colour.g + 0.0722f * colour.b) / 255f;

        static void SaveMarked(Texture2D view, List<List<int>> clusters, string path)
        {
            var pixels = view.GetPixels32();
            foreach (var pixel in clusters.SelectMany(cluster => cluster)) pixels[pixel] = new Color32(255, 0, 0, 255);
            var marked = new Texture2D(Width, Height, TextureFormat.RGB24, false);
            marked.SetPixels32(pixels);
            marked.Apply();
            File.WriteAllBytes(path, marked.EncodeToPNG());
            Object.DestroyImmediate(marked);
        }

        static string NearestRenderer(Renderer[] renderers, Vector3 point)
        {
            var best = renderers.OrderBy(renderer => renderer.bounds.SqrDistance(point)).ThenBy(renderer => renderer.bounds.size.sqrMagnitude).FirstOrDefault();
            return best == null ? "nothing" : best.name;
        }
    }
}
