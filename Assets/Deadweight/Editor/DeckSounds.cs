using System.Linq;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.SceneManagement;

namespace Deadweight.EditorTools
{
    // A prop's looping sound carries as a sphere, so a room's hum reaches through the floor into the deck above. Each loop
    // plays from a copy in its deck's group under the ship, the prop's own source silenced, and the page keeps only the
    // group of the deck the player stands on playing.
    public static class DeckSounds
    {
        const string PropsRootName = "Props";
        const string GroupsName = "DeckSounds";
        static readonly string[] DeckLetters = { "A", "B", "C" };

        [MenuItem("Deadweight/Group Sounds By Deck")]
        public static void BuildFromMenu()
        {
            var scene = SceneManager.GetActiveScene();
            Debug.Log(Rebuild(scene));
            EditorSceneManager.MarkSceneDirty(scene);
            EditorSceneManager.SaveScene(scene);
        }

        public static string GroupName(int deck) => $"Deck{DeckLetters[deck]}Sounds";

        public static string Rebuild(Scene scene)
        {
            var ship = scene.GetRootGameObjects().FirstOrDefault(root => root.name == "Ship");
            var props = scene.GetRootGameObjects().FirstOrDefault(root => root.name == PropsRootName);
            if (ship == null || props == null) return "Deck sounds: not grouped. The scene needs its 'Ship' and 'Props' objects.";
            var old = ship.transform.Find(GroupsName);
            if (old != null) Object.DestroyImmediate(old.gameObject);
            var root = new GameObject(GroupsName).transform;
            root.SetParent(ship.transform, false);
            var groups = DeckLetters.Select((_, deck) => Group(root, GroupName(deck))).ToArray();
            int moved = 0;
            foreach (var source in props.GetComponentsInChildren<AudioSource>(true).Where(source => source.loop && source.spatialBlend > 0f))
            {
                source.enabled = true;
                int deck = Mathf.Clamp(Mathf.CeilToInt(-source.transform.position.y / RoomViews.DeckHeight), 0, groups.Length - 1);
                var copy = new GameObject($"{source.transform.parent.name} {source.name}");
                copy.transform.SetParent(groups[deck], false);
                copy.transform.position = source.transform.position;
                EditorUtility.CopySerialized(source, copy.AddComponent<AudioSource>());
                source.enabled = false;
                moved++;
            }
            return $"Deck sounds: {moved} prop loops grouped by deck ({string.Join(", ", groups.Select(group => $"{group.name} {group.childCount}"))}).";
        }

        static Transform Group(Transform root, string name)
        {
            var group = new GameObject(name);
            group.transform.SetParent(root, false);
            group.AddComponent<BS.BSObjectId>();
            return group.transform;
        }
    }
}
