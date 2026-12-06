using System.Collections.Generic;
using UnityEditor;
using UnityEngine;

namespace Deadweight.EditorTools
{
    // A prop's water sprayers: each nozzle a small particle system spraying a fine cone of droplets in pulses, as a garden's
    // misters run, a few seconds on in every cycle.
    static class PropSprays
    {
        const string MaterialPath = "Assets/Deadweight/Ship/WaterSpray.mat";
        const string TexturePath = "Assets/Deadweight/Ship/Grit/SprayDroplet_Albedo.png";
        const float Cycle = 12f, SprayOn = 3f, Rate = 90f;
        const float ConeAngle = 22f, NozzleRadius = 0.01f;
        const float SpeedLow = 1.4f, SpeedHigh = 2.2f, LifeLow = 0.5f, LifeHigh = 0.8f, SizeLow = 0.025f, SizeHigh = 0.045f;
        const int MaxParticles = 110;
        static readonly Color DropletColor = new Color(0.85f, 0.92f, 1f, 0.65f);

        public static void Build(Transform root, IEnumerable<(Vector3 position, Vector3 direction)> nozzles)
        {
            int index = 0;
            foreach (var (position, direction) in nozzles)
            {
                var holder = new GameObject($"Spray {++index}");
                holder.transform.SetParent(root, false);
                holder.transform.localPosition = position;
                holder.transform.localRotation = Quaternion.LookRotation(direction);
                var system = holder.AddComponent<ParticleSystem>();
                var main = system.main;
                main.duration = Cycle;
                main.loop = true;
                main.playOnAwake = true;
                main.startLifetime = new ParticleSystem.MinMaxCurve(LifeLow, LifeHigh);
                main.startSpeed = new ParticleSystem.MinMaxCurve(SpeedLow, SpeedHigh);
                main.startSize = new ParticleSystem.MinMaxCurve(SizeLow, SizeHigh);
                main.startColor = DropletColor;
                main.gravityModifier = 1f;
                main.maxParticles = MaxParticles;
                main.simulationSpace = ParticleSystemSimulationSpace.World;
                var emission = system.emission;
                var pulse = new AnimationCurve(new Keyframe(0f, 1f), new Keyframe(SprayOn / Cycle, 1f), new Keyframe(SprayOn / Cycle + 0.01f, 0f), new Keyframe(1f, 0f));
                emission.rateOverTime = new ParticleSystem.MinMaxCurve(Rate, pulse);
                var shape = system.shape;
                shape.shapeType = ParticleSystemShapeType.Cone;
                shape.angle = ConeAngle;
                shape.radius = NozzleRadius;
                var fade = system.colorOverLifetime;
                fade.enabled = true;
                var gradient = new Gradient();
                gradient.SetKeys(new[] { new GradientColorKey(Color.white, 0f), new GradientColorKey(Color.white, 1f) },
                                 new[] { new GradientAlphaKey(1f, 0f), new GradientAlphaKey(1f, 0.6f), new GradientAlphaKey(0f, 1f) });
                fade.color = gradient;
                var renderer = holder.GetComponent<ParticleSystemRenderer>();
                renderer.sharedMaterial = SprayMaterial();
                renderer.renderMode = ParticleSystemRenderMode.Billboard;
                renderer.shadowCastingMode = UnityEngine.Rendering.ShadowCastingMode.Off;
                renderer.receiveShadows = false;
            }
        }

        static Material SprayMaterial()
        {
            var material = AssetDatabase.LoadAssetAtPath<Material>(MaterialPath);
            if (material != null) return material;
            material = new Material(Shader.Find("Universal Render Pipeline/Particles/Unlit")) { name = "WaterSpray" };
            material.SetTexture("_BaseMap", AssetDatabase.LoadAssetAtPath<Texture2D>(TexturePath));
            material.SetColor("_BaseColor", Color.white);
            material.SetFloat("_Surface", 1f);
            material.SetFloat("_Blend", 0f);
            material.SetFloat("_SrcBlend", (float)UnityEngine.Rendering.BlendMode.SrcAlpha);
            material.SetFloat("_DstBlend", (float)UnityEngine.Rendering.BlendMode.OneMinusSrcAlpha);
            material.SetFloat("_ZWrite", 0f);
            material.EnableKeyword("_SURFACE_TYPE_TRANSPARENT");
            material.renderQueue = (int)UnityEngine.Rendering.RenderQueue.Transparent;
            AssetDatabase.CreateAsset(material, MaterialPath);
            return material;
        }
    }
}
