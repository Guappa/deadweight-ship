#if BAKERY_INCLUDED
using System.Reflection;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;

namespace Deadweight.EditorTools
{
    // Bakery keeps its bake settings twice: on the scene's storage object and in its window's static fields. A script
    // reload resets the statics to Bakery's defaults, and the open window then writes those over the storage, so the
    // ship's settings go back after every reload, on opening the scene, and before every bake.
    [InitializeOnLoad]
    static class BakerySettingsGuard
    {
        const string ScenePath = "Assets/Scenes/Deadweight.unity";
        const string OutputPath = "Scenes/Deadweight";
        // the ship has several times the cabin's surface area; its dim, soft lighting holds up at a lower density
        internal const float FinalTexelsPerUnit = 10f;
        const int FinalMaxLightmapSize = 2048;
        // rendering at twice the kept density and scaling the colour maps down on import averages each kept texel over four
        const int Supersample = 2;
        const float TexelsPerUnit = FinalTexelsPerUnit * Supersample;
        const int MaxLightmapSize = FinalMaxLightmapSize * Supersample;
        // Bakery divides by 2^(int)((1 - value) * 6); the half step keeps float rounding from landing one power short
        static readonly float ColorMapScale = 1f - (Mathf.Log(Supersample, 2f) + 0.5f) / 6f;
        // the atlas padding is counted in rendered texels, so it grows with the supersampling to stay 3 texels after scaling
        const int AtlasPaddingTexels = 3 * Supersample;
        const int Bounces = 4;
        const int Samples = 16;
        // a short occlusion radius grounds furniture whose shadows fall under its own base
        const float OcclusionIntensity = 0.8f;
        const float OcclusionRadius = 0.15f;
        const string TempScenePath = "Assets/Bakery/_tempScene.unity";
        const string TempSceneDataPath = "Assets/Bakery/_tempScene";

        static BakerySettingsGuard()
        {
            ftRenderLightmap.OnPreFullRender += (sender, _) =>
            {
                Apply(sender as ftRenderLightmap);
                EditorApplication.update -= RemoveTempSceneWhenIdle;
                EditorApplication.update += RemoveTempSceneWhenIdle;
            };
            EditorSceneManager.sceneOpened += (_, _) => Apply(null);
            EditorApplication.delayCall += () => Apply(null);
        }

        // The probe pass saves a copy of the scene here; left behind, the Builder counts it as a second world in the
        // project. Bakery can still hold it open when its finish events fire, so the delete retries until it succeeds.
        static void RemoveTempSceneWhenIdle()
        {
            if (ftRenderLightmap.bakeInProgress || EditorApplication.isPlayingOrWillChangePlaymode) return;
            if (AssetDatabase.LoadMainAssetAtPath(TempScenePath) != null) AssetDatabase.DeleteAsset(TempScenePath);
            if (AssetDatabase.IsValidFolder(TempSceneDataPath)) AssetDatabase.DeleteAsset(TempSceneDataPath);
            if (AssetDatabase.LoadMainAssetAtPath(TempScenePath) == null && !AssetDatabase.IsValidFolder(TempSceneDataPath))
                EditorApplication.update -= RemoveTempSceneWhenIdle;
        }

        static void Apply(ftRenderLightmap window)
        {
            if (EditorApplication.isPlayingOrWillChangePlaymode || EditorSceneManager.GetActiveScene().path != ScenePath) return;

            var project = ftLightmaps.GetProjectSettings();
            // the app runs no Bakery scripts, so the maps must link through Unity's own LightingDataAsset; each bake makes a
            // new one, and only Bakery's probe render puts the reflection cubemaps back into it
            if (!project.newLightingDataPatch || !project.autoRenderRefProbes || project.texelPaddingForDefaultAtlasPacker != AtlasPaddingTexels)
            {
                project.newLightingDataPatch = true;
                project.autoRenderRefProbes = true;
                project.texelPaddingForDefaultAtlasPacker = AtlasPaddingTexels;
                EditorUtility.SetDirty(project);
            }

            var storage = ftRenderLightmap.FindRenderSettingsStorage();
            bool changed = storage.renderSettingsTexelsPerUnit != TexelsPerUnit || storage.renderSettingsMaxAutoResolution != MaxLightmapSize
                || storage.renderSettingsBounces != Bounces || storage.renderSettingsGISamples != Samples
                || storage.renderSettingsUserRenderMode != (int)ftRenderLightmap.RenderMode.FullLighting
                || storage.renderSettingsRenderDirMode != (int)ftRenderLightmap.RenderDirMode.None
                || storage.renderSettingsLightProbeMode != (int)ftRenderLightmap.LightProbeMode.L2
                || !storage.renderSettingsUseScenePath || storage.renderSettingsOutPath != OutputPath || !storage.renderSettingsRTXMode
                || storage.renderSettingsHackAOIntensity != OcclusionIntensity || storage.renderSettingsHackAORadius != OcclusionRadius
                || storage.renderSettingsTexelsColor != ColorMapScale;
            if (changed)
            {
                storage.renderSettingsTexelsPerUnit = TexelsPerUnit;
                storage.renderSettingsMaxAutoResolution = MaxLightmapSize;
                storage.renderSettingsBounces = Bounces;
                storage.renderSettingsGISamples = Samples;
                storage.renderSettingsUserRenderMode = (int)ftRenderLightmap.RenderMode.FullLighting;
                // RNM and SH need Bakery's shaders, which the app doesn't have
                storage.renderSettingsRenderDirMode = (int)ftRenderLightmap.RenderDirMode.None;
                storage.renderSettingsLightProbeMode = (int)ftRenderLightmap.LightProbeMode.L2;
                storage.renderSettingsUseScenePath = true;
                storage.renderSettingsOutPath = OutputPath;
                // the legacy CUDA baker fails on current GPUs before Bakery falls back to the RTX one
                storage.renderSettingsRTXMode = true;
                storage.renderSettingsHackAOIntensity = OcclusionIntensity;
                storage.renderSettingsHackAORadius = OcclusionRadius;
                storage.renderSettingsTexelsColor = ColorMapScale;
                EditorUtility.SetDirty(storage);
                EditorSceneManager.MarkSceneDirty(storage.gameObject.scene);
                Debug.Log($"Bakery settings for Deadweight restored (rendered at {TexelsPerUnit} texels/m up to {MaxLightmapSize}, kept at {FinalTexelsPerUnit} up to {FinalMaxLightmapSize}, 4 bounces, L2 probes, RTX, AO 0.8 at 0.15 m, output {OutputPath}).");
            }

            var target = window != null ? window : ftRenderLightmap.instance;
            if (target == null) return;
            target.LoadRenderSettings();
            // a bake checks its output folder before this hook runs, so the folder is checked again with the restored path
            typeof(ftRenderLightmap).GetMethod("ValidateOutputPath", BindingFlags.Instance | BindingFlags.NonPublic)?.Invoke(target, null);
        }
    }
}
#endif
