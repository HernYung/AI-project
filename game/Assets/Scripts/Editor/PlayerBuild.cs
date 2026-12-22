using System;
using UnityEditor;
using UnityEditor.Build.Reporting;
using UnityEngine;

namespace RPG.EditorTools
{
    /// <summary>첫 지역만 담은 Windows 실행 파일. 명령줄: -executeMethod RPG.EditorTools.PlayerBuild.Region -buildTo 폴더 [-devBuild] [-noTitle]. 성능 검사(-perf)용 빌드는 -noTitle로 만든다</summary>
    public static class PlayerBuild
    {
        public static void Region()
        {
            string[] a = Environment.GetCommandLineArgs(); string to = a[Array.IndexOf(a, "-buildTo") + 1]; bool dev = Array.IndexOf(a, "-devBuild") >= 0;
            PlayerSettings.enableFrameTimingStats = true;
            var r = BuildPipeline.BuildPlayer(new BuildPlayerOptions { scenes = System.IO.File.Exists(TitleSceneBuilder.ScenePath) && Array.IndexOf(a, "-noTitle") < 0 ? new[] { TitleSceneBuilder.ScenePath, "Assets/Scenes/Region01.unity" } : new[] { "Assets/Scenes/Region01.unity" }, locationPathName = $"{to}/RPG.exe", target = BuildTarget.StandaloneWindows64, options = dev ? BuildOptions.Development : BuildOptions.None });
            Debug.Log($"[Build] {r.summary.result}, {r.summary.totalSize / 1048576}MB, {r.summary.totalTime.TotalSeconds:F0}초, 오류 {r.summary.totalErrors}");
            if (Application.isBatchMode) RunMany.Exit(r.summary.result == BuildResult.Succeeded ? 0 : 1);
        }
    }
}
