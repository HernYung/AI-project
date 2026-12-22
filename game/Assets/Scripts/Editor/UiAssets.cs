using UnityEditor;
using UnityEngine;
using UnityEngine.UIElements;

namespace RPG.EditorTools
{
    /// <summary>
    /// 화면 에셋(Assets/Resources/UI)을 지킨다: 그림은 작은 그대로 압축 없이 가져오고, 화면 판(Panel.asset)은 1080p 기준으로 높이에 맞춰 커지게 한다.
    /// 명령줄: -executeMethod RPG.EditorTools.UiAssets.Build
    /// </summary>
    public class UiAssets : AssetPostprocessor
    {
        private const string Folder = "Assets/Resources/UI/";

        private void OnPreprocessTexture()
        {
            if (!assetPath.StartsWith(Folder)) return; var t = (TextureImporter)assetImporter;
            t.textureType = TextureImporterType.Default; t.npotScale = TextureImporterNPOTScale.None; t.mipmapEnabled = false; t.wrapMode = TextureWrapMode.Clamp; t.alphaIsTransparency = true; t.textureCompression = TextureImporterCompression.Uncompressed;
        }

        [MenuItem("RPG/화면/판 에셋 다시 만들기")]
        public static void Build()
        {
            AssetDatabase.Refresh(); AssetDatabase.ImportAsset(Folder.TrimEnd('/'), ImportAssetOptions.ImportRecursive | ImportAssetOptions.ForceUpdate);
            var p = AssetDatabase.LoadAssetAtPath<PanelSettings>(Folder + "Panel.asset"); if (p == null) { p = ScriptableObject.CreateInstance<PanelSettings>(); AssetDatabase.CreateAsset(p, Folder + "Panel.asset"); }
            p.themeStyleSheet = AssetDatabase.LoadAssetAtPath<ThemeStyleSheet>(Folder + "Theme.tss"); p.scaleMode = PanelScaleMode.ScaleWithScreenSize; p.referenceResolution = new Vector2Int(1920, 1080); p.screenMatchMode = PanelScreenMatchMode.MatchWidthOrHeight; p.match = 1f;
            EditorUtility.SetDirty(p); AssetDatabase.SaveAssets(); Debug.Log($"[Ui] 화면 판: 바탕 모양 {(p.themeStyleSheet != null ? "있음" : "없음")}, 그림체 {(Resources.Load<StyleSheet>("UI/Ui") != null ? "있음" : "없음")}");
        }
    }
}
