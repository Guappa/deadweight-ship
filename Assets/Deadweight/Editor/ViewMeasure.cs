using System;
using System.Collections.Generic;
using System.Linq;
using UnityEditor;
using UnityEngine;
using UnityEngine.Rendering;
using Object = UnityEngine.Object;

namespace Deadweight.EditorTools
{
    // A doorway's opening, as a flat panel across the door's own plane.
    struct Doorway
    {
        public string Room;
        public Vector3 Center, Right;
        public float Width, Height;
    }

    // Which room views can be seen from a set of eye points: each eye renders its six cube faces with every opaque object in
    // a flat colour naming its view (anything else in one occluder colour), so walls and props still hide what is behind
    // them. A single pixel counts as seen.
    // Measuring: glass lets the view through, and each doorway is drawn as a solid panel in its room's colour, so seeing
    // any of a doorway counts as seeing the room, a far bigger target than the sliver of the room seen through it. A panel
    // would also hide the rooms behind its doorway (rooms opening into rooms), so every eye renders once more without them.
    // Checking: no doorway panels, and glass counts as seen too, so a hidden room's window can't go unnoticed.
    sealed class ViewMeasure : IDisposable
    {
        const string ShaderPath = "Assets/Deadweight/Editor/ViewIdCapture.shader";
        const int FaceSize = 160;
        const int OccluderId = 0xFFFFFF;
        static readonly Quaternion[] FaceRotations =
        {
            Quaternion.LookRotation(Vector3.right), Quaternion.LookRotation(Vector3.left),
            Quaternion.LookRotation(Vector3.up, Vector3.back), Quaternion.LookRotation(Vector3.down, Vector3.forward),
            Quaternion.LookRotation(Vector3.forward), Quaternion.LookRotation(Vector3.back),
        };

        struct DrawItem { public Renderer Renderer; public int Submesh; public int Id; public bool DoubleSided; public Bounds Bounds; }
        struct Panel { public string Room; public Mesh Mesh; public int Id; }

        readonly List<DrawItem> opaque = new List<DrawItem>();
        readonly List<DrawItem> seeThrough = new List<DrawItem>();
        readonly List<Panel> panels = new List<Panel>();
        readonly List<string> viewNames;
        readonly int passes;
        readonly Material singleSided, doubleSided, overlay;
        readonly RenderTexture target;
        readonly Texture2D readback;
        readonly CommandBuffer buffer = new CommandBuffer { name = "Room view measure" };

        public ViewMeasure(Transform viewsRoot, IEnumerable<Doorway> doorways, bool glassCounts, string viewSuffix)
        {
            viewNames = viewsRoot.Cast<Transform>().Select(view => view.name).ToList();
            foreach (var renderer in Object.FindObjectsByType<MeshRenderer>(FindObjectsInactive.Exclude, FindObjectsSortMode.None))
            {
                var filter = renderer.GetComponent<MeshFilter>();
                if (!renderer.enabled || filter == null || filter.sharedMesh == null) continue;
                var view = renderer.transform.parent != null && renderer.transform.parent.parent == viewsRoot ? renderer.transform.parent.name : null;
                int id = view != null ? viewNames.IndexOf(view) + 1 : OccluderId;
                var materials = renderer.sharedMaterials;
                for (int submesh = 0; submesh < filter.sharedMesh.subMeshCount && submesh < materials.Length; submesh++)
                {
                    var material = materials[submesh];
                    if (material == null) continue;
                    var item = new DrawItem
                    {
                        Renderer = renderer, Submesh = submesh, Id = id, Bounds = renderer.bounds,
                        DoubleSided = material.HasProperty("_Cull") && material.GetFloat("_Cull") < 0.5f,
                    };
                    if (material.renderQueue < (int)RenderQueue.Transparent) opaque.Add(item);
                    else if (glassCounts && view != null) seeThrough.Add(item);
                }
            }
            foreach (var doorway in doorways)
            {
                int id = viewNames.IndexOf(doorway.Room + viewSuffix) + 1;
                if (id > 0) panels.Add(new Panel { Room = doorway.Room, Mesh = PanelMesh(doorway), Id = id });
            }
            var shader = AssetDatabase.LoadAssetAtPath<Shader>(ShaderPath);
            singleSided = new Material(shader) { hideFlags = HideFlags.HideAndDontSave };
            doubleSided = new Material(shader) { hideFlags = HideFlags.HideAndDontSave };
            overlay = new Material(shader) { hideFlags = HideFlags.HideAndDontSave };
            singleSided.SetFloat("_CullMode", (float)CullMode.Back);
            doubleSided.SetFloat("_CullMode", (float)CullMode.Off);
            overlay.SetFloat("_CullMode", (float)CullMode.Off);
            overlay.SetFloat("_ZWrite", 0f);
            passes = panels.Count > 0 ? 2 : 1;
            target = new RenderTexture(FaceSize * 6 * passes, FaceSize, 24, RenderTextureFormat.ARGB32, RenderTextureReadWrite.Linear) { hideFlags = HideFlags.HideAndDontSave };
            readback = new Texture2D(FaceSize * 6 * passes, FaceSize, TextureFormat.RGBA32, false, true) { hideFlags = HideFlags.HideAndDontSave };
        }

        static Mesh PanelMesh(Doorway doorway)
        {
            var across = doorway.Right * (doorway.Width / 2f);
            var up = Vector3.up * (doorway.Height / 2f);
            var mesh = new Mesh { hideFlags = HideFlags.HideAndDontSave };
            mesh.vertices = new[] { doorway.Center - across - up, doorway.Center + across - up, doorway.Center + across + up, doorway.Center - across + up };
            mesh.triangles = new[] { 0, 1, 2, 0, 2, 3 };
            mesh.RecalculateBounds();
            return mesh;
        }

        // ownRoom's doorway panel is left out: seen from inside, it would cover the very doorway being looked out of.
        public HashSet<string> Seen(IEnumerable<Vector3> eyes, string ownRoom)
        {
            var seen = new HashSet<string>();
            foreach (var eye in eyes)
            {
                Render(eye, ownRoom);
                RenderTexture.active = target;
                readback.ReadPixels(new Rect(0, 0, target.width, target.height), 0, 0, false);
                RenderTexture.active = null;
                foreach (var pixel in readback.GetPixels32())
                {
                    int id = pixel.r | (pixel.g << 8) | (pixel.b << 16);
                    if (id > 0 && id <= viewNames.Count) seen.Add(viewNames[id - 1]);
                }
            }
            return seen;
        }

        void Render(Vector3 eye, string ownRoom)
        {
            var projection = Matrix4x4.Perspective(90.5f, 1f, 0.03f, 200f);
            buffer.Clear();
            buffer.SetRenderTarget(target);
            buffer.ClearRenderTarget(true, true, Color.clear);
            buffer.SetGlobalFloat("_ViewClipCutoff", -1f);
            for (int pass = 0; pass < passes; pass++)
                for (int face = 0; face < FaceRotations.Length; face++)
                {
                    var view = Matrix4x4.TRS(eye, FaceRotations[face], new Vector3(1f, 1f, -1f)).inverse;
                    var planes = GeometryUtility.CalculateFrustumPlanes(projection * view);
                    buffer.SetViewport(new Rect((pass * FaceRotations.Length + face) * FaceSize, 0, FaceSize, FaceSize));
                    buffer.SetViewProjectionMatrices(view, projection);
                    foreach (var item in opaque) Draw(item, planes, item.DoubleSided ? doubleSided : singleSided);
                    if (pass == 0)
                        foreach (var panel in panels.Where(panel => panel.Room != ownRoom))
                        {
                            SetId(panel.Id);
                            buffer.DrawMesh(panel.Mesh, Matrix4x4.identity, doubleSided, 0, 0);
                        }
                    foreach (var item in seeThrough) Draw(item, planes, overlay);
                }
            Graphics.ExecuteCommandBuffer(buffer);
        }

        void Draw(DrawItem item, Plane[] planes, Material material)
        {
            if (!GeometryUtility.TestPlanesAABB(planes, item.Bounds)) return;
            SetId(item.Id);
            buffer.DrawRenderer(item.Renderer, material, item.Submesh, 0);
        }

        void SetId(int id) => buffer.SetGlobalVector("_ViewId", new Vector4((id & 255) / 255f, ((id >> 8) & 255) / 255f, ((id >> 16) & 255) / 255f, 1f));

        public void Dispose()
        {
            buffer.Release();
            foreach (var panel in panels) Object.DestroyImmediate(panel.Mesh);
            Object.DestroyImmediate(singleSided);
            Object.DestroyImmediate(doubleSided);
            Object.DestroyImmediate(overlay);
            Object.DestroyImmediate(target);
            Object.DestroyImmediate(readback);
        }
    }
}
