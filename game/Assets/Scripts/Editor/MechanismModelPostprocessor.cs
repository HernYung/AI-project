using UnityEditor;
using UnityEngine;

namespace RPG.EditorTools
{
    /// <summary>
    /// tools/blender/make_mechanisms.py로 만든 부품(Assets/Models/Mechanisms)과 구운 텍스처(그 아래 Textures)의 가져오기 설정.
    /// Blender에서 축 변환을 이미 적용(bake_space_transform)했으므로 Unity에서는 추가 변환을 하지 않는다.
    /// 머티리얼은 씬 생성 도구가 구운 텍스처로 만든 M_부품을 끼운다. 텍스처가 없을 때를 위해 재질 슬롯 이름도 가져온다.
    /// </summary>
    public class MechanismModelPostprocessor : AssetPostprocessor
    {
        public const string Folder = "Assets/Models/Mechanisms";
        public const string TextureFolder = Folder + "/Textures";

        private void OnPreprocessModel()
        {
            if (!assetPath.StartsWith(Folder)) return;
            var importer = (ModelImporter)assetImporter;
            importer.globalScale = 1f;
            importer.useFileScale = true;
            importer.bakeAxisConversion = false;
            importer.materialImportMode = ModelImporterMaterialImportMode.ImportStandard;
            importer.importAnimation = false;
            importer.importCameras = false;
            importer.importLights = false;
            importer.addCollider = false;
            importer.isReadable = false;
            // 텍스처를 구운 탄젠트와 맞춘다: Blender가 내보낸 노멀과 탄젠트를 그대로 쓴다.
            importer.importNormals = ModelImporterNormals.Import;
            importer.importTangents = ModelImporterTangents.Import;
        }

        private void OnPreprocessTexture()
        {
            if (!assetPath.StartsWith(TextureFolder)) return;
            var importer = (TextureImporter)assetImporter;
            string file = System.IO.Path.GetFileNameWithoutExtension(assetPath);
            importer.mipmapEnabled = true;
            importer.anisoLevel = 4;
            importer.maxTextureSize = 2048;
            importer.textureCompression = TextureImporterCompression.CompressedHQ;
            importer.wrapMode = TextureWrapMode.Clamp;
            if (file.EndsWith("_Normal"))
            {
                importer.textureType = TextureImporterType.NormalMap;
            }
            else
            {
                importer.textureType = TextureImporterType.Default;
                // 색 텍스처만 sRGB. 금속성·부드러움은 데이터다.
                importer.sRGBTexture = file.EndsWith("_BaseColor") || file.EndsWith("_Emission");
                importer.alphaSource = file.EndsWith("_MetallicSmoothness") ? TextureImporterAlphaSource.FromInput : TextureImporterAlphaSource.None;
            }
        }
    }
}
