using System;
using System.Collections.Generic;
using System.Linq;
using System.Reflection;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.SceneManagement;
using static Deadweight.EditorTools.SceneTools;

namespace Deadweight.EditorTools
{
    // Every SDK seat in the scene, wherever its prop stands now: the seated avatar's feet planted on the floor below, a
    // clear spot to stand up at, and room above for a seated head.
    public static class SeatCheck
    {
        const float SeatedHeadHeight = 0.95f;
        const float SeatedHeadRadius = 0.12f;

        [MenuItem("Deadweight/Check Seats")]
        public static void CheckFromMenu()
        {
            var scene = SceneManager.GetActiveScene();
            Debug.Log("Deadweight: " + CheckAll(scene));
            EditorSceneManager.MarkSceneDirty(scene);
        }

        public static string CheckAll(Scene scene)
        {
            var seats = InScene<BS.BSSeat>(scene);
            var place = FloorPlacement();
            var describe = place.DeclaringType.GetMethod("Describe", BindingFlags.Static | BindingFlags.NonPublic);
            var report = new List<string>();
            Physics.SyncTransforms();
            foreach (var seat in seats)
            {
                if (IsLying(seat))
                {
                    var lyingExit = ExitProblem(seat.transform, seat.transform.TransformPoint(seat.ExitPosition));
                    if (lyingExit != null) report.Add($"{Label(seat)}: exit {lyingExit}");
                    continue;
                }
                var arguments = new object[] { seat, seat.Pose, null, null };
                seat.Pose = (BS.SeatPose)place.Invoke(null, arguments);
                EditorUtility.SetDirty(seat);
                PrefabUtility.RecordPrefabInstancePropertyModifications(seat);
                var feet = (string)describe.Invoke(null, new[] { arguments[2], arguments[3] });
                var exitProblem = ExitProblem(seat.transform, seat.transform.TransformPoint(seat.ExitPosition));
                if (feet != null || exitProblem != null) report.Add($"{Label(seat)}: {feet ?? "feet planted"}{(exitProblem != null ? ", exit " + exitProblem : "")}");
            }
            var temporary = MakeVisibleMeshesSolid(scene);
            foreach (var seat in seats.Where(seat => !IsLying(seat)))
            {
                var headroom = HeadroomProblem(seat.transform);
                if (headroom != null) report.Add($"{Label(seat)}: {headroom}");
            }
            RemoveColliders(temporary);
            return report.Count == 0 ? $"{seats.Count} seats, all feet planted, exits clear and headroom free." : string.Join("\n", report);
        }

        // A bed's seat lies on its back with its legs along the mattress, so floor placement and seated headroom don't apply.
        static bool IsLying(BS.BSSeat seat) => Vector3.Dot(seat.transform.up, Vector3.up) < 0.5f;

        static string Label(BS.BSSeat seat) => seat.transform.parent != null ? $"{seat.transform.parent.name}/{seat.name}" : seat.name;

        static string ExitProblem(Transform seat, Vector3 exit)
        {
            if (Physics.CheckCapsule(exit + Vector3.up * (PlayerRadius + 0.1f), exit + Vector3.up * 1.6f, PlayerRadius, ~0, QueryTriggerInteraction.Ignore))
                return "blocked: a player-sized capsule there overlaps furniture or a wall";
            if (!Physics.Raycast(exit + Vector3.up * 0.3f, Vector3.down, out var hit, 0.6f, ~0, QueryTriggerInteraction.Ignore) || hit.distance < 0.25f)
                return "has no floor within 30 cm below it";
            var headHeight = Vector3.up * (exit.y - seat.position.y + 1.9f);
            if (Physics.Linecast(seat.position + headHeight, exit + Vector3.up * 1.9f, ~0, QueryTriggerInteraction.Ignore))
                return "is behind a wall or tall furniture as seen from the seat";
            return null;
        }

        // A seated avatar's head reaches about 0.9 m above the cushion; anything lower over the seat (a top bunk, a shelf)
        // puts the head through it.
        static string HeadroomProblem(Transform seat)
        {
            var start = seat.position + Vector3.up * 0.25f;
            var reach = SeatedHeadHeight - 0.25f - SeatedHeadRadius;
            var hits = Physics.SphereCastAll(start, SeatedHeadRadius, Vector3.up, reach, ~0, QueryTriggerInteraction.Ignore);
            var blocker = hits.Where(hit => hit.collider.GetComponentInParent<BS.BSSeat>() == null).OrderBy(hit => hit.distance).FirstOrDefault();
            return blocker.collider == null ? null : $"no headroom: {blocker.collider.name} is {blocker.distance + 0.25f + SeatedHeadRadius:0.00} m above the cushion (a seated head needs {SeatedHeadHeight:0.00})";
        }

        static MethodInfo FloorPlacement()
        {
            var assembly = AppDomain.CurrentDomain.GetAssemblies().First(candidate => candidate.GetName().Name == "BS.SDKEditor");
            var type = assembly.GetType("BS.SDKEditor.BSSeatFloorPlacement");
            return type.GetMethods(BindingFlags.Static | BindingFlags.NonPublic).First(method => method.Name == "Place" && method.GetParameters().Length == 4);
        }
    }
}
