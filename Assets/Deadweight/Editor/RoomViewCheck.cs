using System.Collections.Generic;
using System.Linq;
using UnityEditor;
using UnityEngine;
using UnityEngine.SceneManagement;

namespace Deadweight.EditorTools
{
    // Proves the room views never leave something visible undrawn. From eye points the measurement never used (another
    // spacing, heights shifted) it renders the six cube directions naming what each pixel shows, glass included, with every
    // door shut and again with every door open; any view seen there that the page's table hides is a failure.
    public static class RoomViewCheck
    {
        const float Step = 0.6f, Inset = 0.3f;
        const string ViewSuffix = "View";
        // the whole check takes a few minutes, longer than an editor bridge call waits, so it also leaves its result here
        const string ReportPath = "Captures/room_view_check.txt";

        [MenuItem("Deadweight/Check Room Views")]
        public static void CheckFromMenu()
        {
            var result = Check(SceneManager.GetActiveScene(), null);
            System.IO.Directory.CreateDirectory("Captures");
            System.IO.File.WriteAllText(ReportPath, result);
            Debug.Log(result);
        }

        // zoneFilter limits the eye points to zones whose names start with one of these, so a check can run in parts
        public static string Check(Scene scene, string[] zoneFilter)
        {
            var zones = RoomViews.PublishedZones();
            var views = GameObject.Find("Ship/Views");
            if (zones.Count == 0 || views == null) return "Room view check: no zones or views; run Deadweight > Update Room Views first.";
            var allViews = views.transform.Cast<Transform>().Select(view => view.name).ToList();
            var leaves = DoorLeaves.All();
            var failures = new List<string>();
            int eyes = 0;
            using (var measure = new ViewMeasure(views.transform, new Doorway[0], true, ViewSuffix))
            {
                try
                {
                    foreach (var opened in new[] { 0f, 1f })
                    {
                        DoorLeaves.Stand(leaves, opened);
                        foreach (var zone in zones.Where(zone => zoneFilter == null || zoneFilter.Any(prefix => zone.Name.StartsWith(prefix))))
                        {
                            foreach (var eye in RoomViews.EyePoints(zone.Bounds, Step, Inset).Select(point => point + new Vector3(0f, 0.15f, 0f)))
                            {
                                var standingIn = zones.Where(other => other.Bounds.Contains(eye)).ToList();
                                var shown = RoomViews.Shown(standingIn, allViews);
                                var missing = measure.Seen(new[] { eye }, null).Where(view => !shown.Contains(view)).ToList();
                                eyes++;
                                if (missing.Count > 0)
                                    failures.Add($"{zone.Name} at {eye:F2}, doors {(opened > 0 ? "open" : "shut")}: sees {string.Join(", ", missing)}, which it hides");
                            }
                        }
                    }
                }
                finally
                {
                    DoorLeaves.Stand(leaves, 0f);
                }
            }
            var summary = $"Room view check: {eyes} eye points, six directions each, {failures.Count} seeing something undrawn.";
            return failures.Count == 0 ? summary : summary + "\n" + string.Join("\n", failures.Take(40));
        }
    }
}
