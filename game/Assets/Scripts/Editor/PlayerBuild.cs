using System;
using UnityEditor;
using UnityEditor.Build.Reporting;
using UnityEngine;

namespace RPG.EditorTools
{
    /// <summary>첫 지역만 담은 Windows 실행 파일. 명령줄: -executeMethod RPG.EditorTools.PlayerBuild.Region -buildTo 폴더 [-devBuild] [-noTitle]. 성능 검사(-perf)용 빌드는 -noTitle로 만든다</summary>
    public static class PlayerBuild
    {
        /// <summary>체험 장면 하나만 담는다. -buildTo 폴더</summary>
        public static void Showcase()
        {
            string[] a = Environment.GetCommandLineArgs(); int at = Array.IndexOf(a, "-buildTo"); string to = at >= 0 ? a[at + 1] : Environment.GetEnvironmentVariable("RPG_BUILD_TO"); PlayerSettings.enableFrameTimingStats = true; int limit = QualitySettings.globalTextureMipmapLimit; QualitySettings.globalTextureMipmapLimit = 2; /* 장면을 여는 메모리를 아낀다. 실행하면 GameSettings가 0으로 되돌린다 */
            var r = BuildPipeline.BuildPlayer(new BuildPlayerOptions { scenes = new[] { ShowcaseBuilder.ScenePath }, locationPathName = $"{to}/SFRPG_체험판.exe", target = BuildTarget.StandaloneWindows64, options = BuildOptions.None });
            QualitySettings.globalTextureMipmapLimit = limit;
            Debug.Log($"[Build] {r.summary.result}, {r.summary.totalSize / 1048576}MB, {r.summary.totalTime.TotalSeconds:F0}초, 오류 {r.summary.totalErrors}"); if (Application.isBatchMode) RunMany.Exit(r.summary.result == BuildResult.Succeeded ? 0 : 1);
        }

        /// <summary>내려받기용 가벼운 판: 텍스처를 한 단계(RPG_LIGHT_MIPS) 줄여 큰 밉을 파일에서 뺀다. 바꾼 프로젝트 설정은 끝나면 되돌린다. 폴더는 RPG_BUILD_TO.</summary>
        public static void RegionLight()
        {
            string to = Environment.GetEnvironmentVariable("RPG_BUILD_TO"); int drop = int.TryParse(Environment.GetEnvironmentVariable("RPG_LIGHT_MIPS"), out int m) ? m : 1; bool strip = PlayerSettings.mipStripping; int level = QualitySettings.GetQualityLevel(), n = QualitySettings.names.Length; var was = new int[n]; BuildReport r = null;
            try
            {
                for (int i = 0; i < n; i++) { QualitySettings.SetQualityLevel(i, false); was[i] = QualitySettings.globalTextureMipmapLimit; QualitySettings.globalTextureMipmapLimit = drop; }
                QualitySettings.SetQualityLevel(level, false); PlayerSettings.mipStripping = true; PlayerSettings.enableFrameTimingStats = true;
                r = BuildPipeline.BuildPlayer(new BuildPlayerOptions { scenes = new[] { TitleSceneBuilder.ScenePath, "Assets/Scenes/Region01.unity" }, locationPathName = $"{to}/RPG.exe", target = BuildTarget.StandaloneWindows64, options = Environment.GetEnvironmentVariable("RPG_DEV") == "1" ? BuildOptions.Development : BuildOptions.None });
            }
            finally { for (int i = 0; i < n; i++) { QualitySettings.SetQualityLevel(i, false); QualitySettings.globalTextureMipmapLimit = was[i]; } QualitySettings.SetQualityLevel(level, false); PlayerSettings.mipStripping = strip; AssetDatabase.SaveAssets(); }
            Debug.Log($"[Build] 가벼운 판 {r.summary.result}, {r.summary.totalSize / 1048576}MB, {r.summary.totalTime.TotalSeconds:F0}초, 오류 {r.summary.totalErrors}, 줄인 단계 {drop}"); if (Application.isBatchMode) RunMany.Exit(r.summary.result == BuildResult.Succeeded ? 0 : 1);
        }

        public static void Region()
        {
            string[] a = Environment.GetCommandLineArgs(); int at = Array.IndexOf(a, "-buildTo"); string to = at >= 0 ? a[at + 1] : Environment.GetEnvironmentVariable("RPG_BUILD_TO"); bool dev = Array.IndexOf(a, "-devBuild") >= 0;
            PlayerSettings.enableFrameTimingStats = true; int full = QualitySettings.globalTextureMipmapLimit; if ( int.TryParse(Environment.GetEnvironmentVariable("RPG_MIPS"), out int mips)) QualitySettings.globalTextureMipmapLimit = mips; // 장면을 여는 동안 텍스처를 줄여 메모리를 아낀다. 실행하면 GameSettings가 되돌린다
            var r = BuildPipeline.BuildPlayer(new BuildPlayerOptions { scenes = System.IO.File.Exists(TitleSceneBuilder.ScenePath) && Array.IndexOf(a, "-noTitle") < 0 ? new[] { TitleSceneBuilder.ScenePath, "Assets/Scenes/Region01.unity" } : new[] { "Assets/Scenes/Region01.unity" }, locationPathName = $"{to}/RPG.exe", target = BuildTarget.StandaloneWindows64, options = dev ? BuildOptions.Development : BuildOptions.None });
            QualitySettings.globalTextureMipmapLimit = full; Debug.Log($"[Build] {r.summary.result}, {r.summary.totalSize / 1048576}MB, {r.summary.totalTime.TotalSeconds:F0}초, 오류 {r.summary.totalErrors}");
            if (Application.isBatchMode) RunMany.Exit(r.summary.result == BuildResult.Succeeded ? 0 : 1);
        }
    }
}
