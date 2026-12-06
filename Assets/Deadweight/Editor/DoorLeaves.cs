using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Text.RegularExpressions;
using UnityEngine;
using static Deadweight.EditorTools.SceneTools;

namespace Deadweight.EditorTools
{
    // Every door leaf the page slides, read from the page's own door table, so editor checks can stand the doors where the
    // page would: shut, or open as far as they go.
    static class DoorLeaves
    {
        public static List<(Transform slider, float slide)> All()
        {
            var leaves = new List<(Transform, float)>();
            var script = File.ReadAllText(WebScriptPath);
            foreach (Match leaf in Regex.Matches(script, @"\{ name: ""(Door\w+Slider)"", slide: (-?[\d.]+) \}"))
            {
                var slider = GameObject.Find(leaf.Groups[1].Value);
                if (slider != null) leaves.Add((slider.transform, float.Parse(leaf.Groups[2].Value, CultureInfo.InvariantCulture)));
            }
            return leaves;
        }

        public static void Stand(List<(Transform slider, float slide)> leaves, float opened)
        {
            foreach (var (slider, slide) in leaves) slider.localPosition = new Vector3(slide * opened, 0f, 0f);
        }
    }
}
