using UnityEditor;

namespace RPG.EditorTools
{
    /// <summary>
    /// tools/blender/make_mechanisms.py로 만든 부품(Assets/Models/Mechanisms)의 가져오기 설정.
    /// Blender에서 축 변환을 이미 적용(bake_space_transform)했으므로 Unity에서는 추가 변환을 하지 않는다.
    /// 머티리얼은 씬 생성 도구가 직접 지정하므로 가져오지 않는다.
    /// </summary>
    public class MechanismModelPostprocessor : AssetPostprocessor
    {
        public const string Folder = "Assets/Models/Mechanisms";

        private void OnPreprocessModel()
        {
            if (!assetPath.StartsWith(Folder)) return;
            var importer = (ModelImporter)assetImporter;
            importer.globalScale = 1f;
            importer.useFileScale = true;
            importer.bakeAxisConversion = false;
            importer.materialImportMode = ModelImporterMaterialImportMode.None;
            importer.importAnimation = false;
            importer.importCameras = false;
            importer.importLights = false;
            importer.addCollider = false;
            importer.isReadable = false;
        }
    }
}
