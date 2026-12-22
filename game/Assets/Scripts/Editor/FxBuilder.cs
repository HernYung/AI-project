using System.IO;
using RPG.Effects;
using UnityEditor;
using UnityEngine;

namespace RPG.EditorTools
{
    /// <summary>효과 그림의 들여오기 설정을 맞추고 Resources/FxBank.asset(셰이더와 그림 모음)을 만든다. 은행이 없으면 편집기가 열릴 때 저절로 한 번 돈다.</summary>
    public static class FxBuilder
    {
        public const string Root = "Assets/World/Fx", Bank = "Assets/Resources/FxBank.asset";

        [InitializeOnLoadMethod]
        private static void Auto() { if (!File.Exists(Bank)) EditorApplication.delayCall += () => { if (!File.Exists(Bank) && !EditorApplication.isPlayingOrWillChangePlaymode && !EditorApplication.isCompiling) Build(); }; }

        [MenuItem("RPG/효과 은행 만들기")]
        public static void Build()
        {
            AssetDatabase.Refresh(); FxBank b = AssetDatabase.LoadAssetAtPath<FxBank>(Bank); if (b == null) { Directory.CreateDirectory(Path.GetDirectoryName(Bank)); b = ScriptableObject.CreateInstance<FxBank>(); AssetDatabase.CreateAsset(b, Bank); }
            b.smoke = Find("Smoke"); b.glow = Find("Glow"); b.distort = Find("Distort"); b.decal = Find("Decal"); b.debris = Find("Debris"); b.surface = Find("Surface"); b.cloak = Find("Cloak"); b.shield = Find("Shield"); b.holo = Find("Holo"); b.membrane = Find("Membrane");
            b.smokeA = Picture("fx_smoke_a", false, false); b.smokeB = Picture("fx_smoke_b", false, false); b.flame = Picture("fx_flame", false, false); b.liquid = Picture("fx_liquid", false, false); b.noise = Picture("fx_noise", false, true); b.decalA = Picture("fx_decal_a", true, false); b.decalB = Picture("fx_decal_b", false, false);
            EditorUtility.SetDirty(b); AssetDatabase.SaveAssets(); if (!b.Complete) Debug.LogError("[Fx] 빠진 셰이더나 그림이 있다: " + Root); else Debug.Log("[Fx] 효과 은행을 만들었다: " + Bank);
        }

        private static Shader Find(string name) => AssetDatabase.LoadAssetAtPath<Shader>($"{Root}/Shaders/Fx{name}.shader");

        /// <summary>color = 눈에 보이는 색(sRGB). 나머지는 숫자라 선형으로 읽는다.</summary>
        private static Texture2D Picture(string name, bool color, bool tile)
        {
            string path = $"{Root}/Tex/{name}.png"; if (AssetImporter.GetAtPath(path) is not TextureImporter t) return null; TextureWrapMode wrap = tile ? TextureWrapMode.Repeat : TextureWrapMode.Clamp;
            if (t.sRGBTexture != color || t.wrapMode != wrap || t.textureCompression != TextureImporterCompression.CompressedHQ || t.alphaIsTransparency)
            {
                t.textureType = TextureImporterType.Default; t.sRGBTexture = color; t.wrapMode = wrap; t.alphaSource = TextureImporterAlphaSource.FromInput; t.alphaIsTransparency = false; t.mipmapEnabled = true; t.streamingMipmaps = false; t.filterMode = FilterMode.Trilinear; t.anisoLevel = 1; t.maxTextureSize = 2048; t.textureCompression = TextureImporterCompression.CompressedHQ; t.SaveAndReimport();
            }
            return AssetDatabase.LoadAssetAtPath<Texture2D>(path);
        }
    }
}
