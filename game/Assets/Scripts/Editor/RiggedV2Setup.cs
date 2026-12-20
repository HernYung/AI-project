using System.Collections.Generic;
using System.IO;
using System.Linq;
using RPG.Art;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;

namespace RPG.EditorTools
{
    /// <summary>
    /// 리깅 2차 모델(Assets/Models/Rigged, 원본 art/rigged_v2) 가져오기 설정과 시험 줄 세우기.
    /// 1) 리그: 사람형 3종은 Humanoid, 나머지는 Generic. 2) 반복 클립 Loop Time. 3) 텍스처·재질 추출, 발광 맵 연결.
    /// 4) 테스트 씬(TestPlayground) z=42(낮은 지붕 너머, 해가 앞을 비추는 쪽)에 11종을 한 줄로 세우고 움직이는 모델에 AnimationShowcase를 붙인다.
    /// 메뉴: RPG/리깅 2차 설정. 명령줄: -executeMethod RPG.EditorTools.RiggedV2Setup.Run
    /// TestSceneBuilder로 씬을 새로 만들면 줄이 사라지므로 BuildLineup을 다시 부른다.
    /// </summary>
    public static class RiggedV2Setup
    {
        public const string Folder = "Assets/Models/Rigged";
        private const string ScenePath = "Assets/Scenes/TestPlayground.unity";
        private static readonly string[] Humanoids = { "soldier", "engineer", "hive_warrior" };
        private static readonly string[] Loops = { "Idle", "Walk", "Run", "Drive", "DriveTurnLeft" };
        private static readonly string[] SoldierExtra = { "UnderSuit", "PistonBody", "PistonRod" };
        // 줄 순서(왼쪽부터)
        private static readonly string[] Order =
        {
            "soldier", "engineer", "hive_warrior", "respirator_helmet", "energy_rifle", "blast_door",
            "siege_beast", "walker_mech", "cargo_truck_6x6", "refinery_module", "hive_spire"
        };
        public const float EmissionStrength = 3f; // 선형 배수(흰색 × 3)

        [MenuItem("RPG/리깅 2차 설정")]
        public static void Run()
        {
            foreach (string model in Order) SetupModel(model);
            AssetDatabase.SaveAssets();
            BuildLineup();
        }

        private static string ClipShort(string n) => n.Contains("|") ? n.Substring(n.LastIndexOf('|') + 1) : n;

        private static void SetupModel(string model)
        {
            string path = $"{Folder}/{model}.fbx";
            var imp = (ModelImporter)AssetImporter.GetAtPath(path);
            if (imp == null) { Debug.LogError($"[RiggedV2] 없음: {path}"); return; }
            Debug.Log($"[RiggedV2] ===== {model} 설정 시작 =====");

            bool human = Humanoids.Contains(model);
            imp.animationType = human ? ModelImporterAnimationType.Human : ModelImporterAnimationType.Generic;
            imp.avatarSetup = ModelImporterAvatarSetup.CreateFromThisModel;
            imp.importAnimation = true;
            imp.importCameras = false;
            imp.importLights = false;
            imp.SaveAndReimport();
            if (human) FillHumanMapping(model, path, imp);

            // 클립: 이름 정리, 반복 설정
            var clips = imp.defaultClipAnimations;
            foreach (var c in clips)
            {
                string s = ClipShort(c.name);
                c.name = s;
                c.loopTime = Loops.Contains(s);
            }
            imp.clipAnimations = clips;
            imp.SaveAndReimport();
            Debug.Log($"[RiggedV2] {model} 클립 {clips.Length}개: " + string.Join(", ", clips.Select(c => c.name + (c.loopTime ? "(반복)" : ""))));
            LogImportMessages(model, imp);

            // 텍스처·재질 추출
            string texDir = $"{Folder}/Textures/{model}";
            string matDir = $"{Folder}/Materials/{model}";
            Directory.CreateDirectory(texDir);
            Directory.CreateDirectory(matDir);
            imp.ExtractTextures(texDir);
            AssetDatabase.Refresh();
            // FBX에 같이 들어 있던 발광 맵은 따로 받은 {model}_emission.png와 같으므로 지운다
            AssetDatabase.DeleteAsset($"{texDir}/emission.png");
            string normalPath = $"{texDir}/normal.jpg";
            if (AssetImporter.GetAtPath(normalPath) is TextureImporter ni && ni.textureType != TextureImporterType.NormalMap)
            {
                ni.textureType = TextureImporterType.NormalMap;
                ni.SaveAndReimport();
            }
            Texture2D baseTex = AssetDatabase.LoadAssetAtPath<Texture2D>($"{texDir}/baseColor.jpg") ?? AssetDatabase.LoadAssetAtPath<Texture2D>($"{texDir}/Image_0.jpg");
            Texture2D normalTex = AssetDatabase.LoadAssetAtPath<Texture2D>(normalPath);
            Texture2D underTex = AssetDatabase.LoadAssetAtPath<Texture2D>($"{texDir}/under_base.jpg");
            foreach (var m in AssetDatabase.LoadAllAssetsAtPath(path).OfType<Material>().ToArray())
            {
                string mp = $"{matDir}/{m.name}.mat";
                string err = AssetDatabase.ExtractAsset(m, mp);
                if (!string.IsNullOrEmpty(err)) Debug.LogWarning($"[RiggedV2] {model} 재질 추출 실패 {m.name}: {err}");
            }
            AssetDatabase.WriteImportSettingsIfDirty(path);
            AssetDatabase.ImportAsset(path, ImportAssetOptions.ForceUpdate);

            // 발광
            var emis = AssetDatabase.LoadAssetAtPath<Texture2D>($"{Folder}/{model}_emission.png");
            foreach (string g in AssetDatabase.FindAssets("t:Material", new[] { matDir }))
            {
                var mat = AssetDatabase.LoadAssetAtPath<Material>(AssetDatabase.GUIDToAssetPath(g));
                // FBX 재질에 텍스처가 안 이어져 나오므로 직접 잇는다
                bool isUnder = mat.name.Contains("UnderSuit"), isPiston = mat.name.Contains("Piston");
                Texture2D bt = isUnder ? underTex : isPiston ? null : baseTex;
                if (bt != null) { mat.SetTexture("_BaseMap", bt); mat.SetColor("_BaseColor", Color.white); }
                if (!isUnder && !isPiston && normalTex != null) { mat.SetTexture("_BumpMap", normalTex); mat.SetFloat("_BumpScale", 1f); mat.EnableKeyword("_NORMALMAP"); }
                EditorUtility.SetDirty(mat);
                string tex = mat.HasProperty("_BaseMap") && mat.GetTexture("_BaseMap") ? mat.GetTexture("_BaseMap").name : "(없음)";
                bool extra = model == "soldier" && SoldierExtra.Any(x => mat.name.Contains(x));
                if (!extra && emis != null)
                {
                    mat.EnableKeyword("_EMISSION");
                    mat.SetTexture("_EmissionMap", emis);
                    mat.SetColor("_EmissionColor", Color.white * EmissionStrength);
                    mat.globalIlluminationFlags = MaterialGlobalIlluminationFlags.RealtimeEmissive;
                    EditorUtility.SetDirty(mat);
                }
                Debug.Log($"[RiggedV2] {model} 재질 {mat.name}: 셰이더 {mat.shader.name}, 기본색 텍스처 {tex}, 금속 {mat.GetFloat("_Metallic"):F2}, 매끈 {mat.GetFloat("_Smoothness"):F2}, 노멀 {(mat.HasProperty("_BumpMap") && mat.GetTexture("_BumpMap") ? "있음" : "없음")}, 발광 {(extra ? "안 함" : emis ? "연결" : "맵 없음")}");
            }

            // 아바타 확인
            var avatar = AssetDatabase.LoadAllAssetsAtPath(path).OfType<Avatar>().FirstOrDefault();
            if (human)
            {
                var hd = imp.humanDescription;
                Debug.Log($"[RiggedV2] {model} 아바타: {(avatar ? $"isHuman={avatar.isHuman} isValid={avatar.isValid}" : "없음")}, 매핑된 사람 뼈 {hd.human.Length}개");
                Debug.Log($"[RiggedV2] {model} 매핑: " + string.Join(", ", hd.human.OrderBy(h => h.humanName).Select(h => h.humanName == h.boneName ? h.humanName : h.humanName + "=" + h.boneName)));
                var mapped = new HashSet<string>(hd.human.Select(h => h.humanName));
                var missing = HumanTrait.BoneName.Where(b => !mapped.Contains(b)).ToArray();
                Debug.Log($"[RiggedV2] {model} 빈 사람 뼈 {missing.Length}개: " + string.Join(", ", missing));
            }
            else Debug.Log($"[RiggedV2] {model} 아바타(Generic): {(avatar ? $"isValid={avatar.isValid}" : "없음")}, 루트 뼈 '{imp.motionNodeName}'");
        }

        // 기본 자세 메시의 실제 꼭짓점 범위(스킨 렌더러의 bounds는 넉넉하게 잡혀 있어 바닥 맞추기에 못 쓴다)
        private static Bounds MeshBounds(GameObject go)
        {
            bool first = true; var b = new Bounds(go.transform.position, Vector3.zero); var m = new Mesh();
            foreach (var r in go.GetComponentsInChildren<Renderer>())
            {
                Vector3[] v; Matrix4x4 M;
                if (r is SkinnedMeshRenderer s) { s.BakeMesh(m, true); v = m.vertices; M = s.transform.localToWorldMatrix; }
                else { var mf = r.GetComponent<MeshFilter>(); if (!mf || !mf.sharedMesh) continue; v = mf.sharedMesh.vertices; M = r.transform.localToWorldMatrix; }
                foreach (var x in v) { var w = M.MultiplyPoint3x4(x); if (first) { b = new Bounds(w, Vector3.zero); first = false; } else b.Encapsulate(w); }
            }
            Object.DestroyImmediate(m);
            return b;
        }

        // 자동 매핑이 빠뜨린 사람 뼈(Chest, 엄지 등)를 같은 이름의 뼈로 채운다. 뼈 이름이 Unity 규격(공백 없음)이다.
        private static void FillHumanMapping(string model, string path, ModelImporter imp)
        {
            var go = AssetDatabase.LoadAssetAtPath<GameObject>(path);
            var names = new HashSet<string>(go.GetComponentsInChildren<Transform>(true).Select(t => t.name));
            var hd = imp.humanDescription;
            var list = hd.human.ToList();
            var mapped = new HashSet<string>(list.Select(h => h.humanName));
            var added = new List<string>();
            foreach (string hn in HumanTrait.BoneName)
            {
                if (mapped.Contains(hn)) continue;
                string bn = hn.Replace(" ", "");
                if (!names.Contains(bn)) continue;
                list.Add(new HumanBone { humanName = hn, boneName = bn, limit = new HumanLimit { useDefaultValues = true } });
                added.Add(hn);
            }
            Debug.Log($"[RiggedV2] {model} 추가 매핑 {added.Count}개: {string.Join(", ", added)}");
            if (added.Count == 0) return;
            hd.human = list.ToArray();
            imp.humanDescription = hd;
            imp.SaveAndReimport();
        }

        // 동작 가져오기 메시지(Animation 탭의 Import Messages)는 공개 API가 없어 직렬화 필드에서 읽는다
        private static void LogImportMessages(string model, ModelImporter imp)
        {
            var so = new SerializedObject(imp);
            foreach (string f in new[] { "m_ImportAnimationErrors", "m_AnimationImportErrors", "m_ImportAnimationWarnings", "m_AnimationImportWarnings", "m_HumanoidOversampling" })
            {
                var sp = so.FindProperty(f);
                if (sp != null && sp.propertyType == SerializedPropertyType.String && !string.IsNullOrEmpty(sp.stringValue))
                    Debug.Log($"[RiggedV2] {model} {f}: {sp.stringValue.Trim()}");
            }
            foreach (var pi in typeof(ModelImporter).GetProperties(System.Reflection.BindingFlags.Instance | System.Reflection.BindingFlags.NonPublic | System.Reflection.BindingFlags.Public))
            {
                if (!(pi.Name.Contains("Warning") || pi.Name.Contains("Error")) || pi.PropertyType != typeof(string)) continue;
                string v = pi.GetValue(imp) as string;
                if (!string.IsNullOrEmpty(v)) Debug.Log($"[RiggedV2] {model} {pi.Name}: {v.Trim()}");
            }
        }

        public static void BuildLineup()
        {
            var scene = EditorSceneManager.OpenScene(ScenePath, OpenSceneMode.Single);
            var old = GameObject.Find("Rigged Lineup");
            if (old) Object.DestroyImmediate(old);
            var root = new GameObject("Rigged Lineup");
            root.transform.position = new Vector3(0f, 0f, 42f);

            var items = new List<(GameObject go, Bounds b)>();
            foreach (string model in Order)
            {
                var prefab = AssetDatabase.LoadAssetAtPath<GameObject>($"{Folder}/{model}.fbx");
                var go = (GameObject)PrefabUtility.InstantiatePrefab(prefab, root.transform);
                go.name = model;
                go.transform.localRotation = Quaternion.Euler(0f, 180f, 0f); // 모델 앞(+z)을 출발점 쪽(−z)으로 돌린다
                Bounds b = MeshBounds(go);
                items.Add((go, b));

                var clips = AssetDatabase.LoadAllAssetsAtPath($"{Folder}/{model}.fbx").OfType<AnimationClip>()
                    .Where(c => !c.name.StartsWith("__preview__")).ToArray();
                if (clips.Length > 0)
                {
                    if (!go.GetComponent<Animator>()) go.AddComponent<Animator>();
                    go.GetComponent<Animator>().applyRootMotion = false; // 걷기·달리기 동작이 모델을 줄 밖으로 끌고 가지 않게
                    var show = go.AddComponent<AnimationShowcase>();
                    show.clips = clips;
                }
                Debug.Log($"[RiggedV2] 줄 {model}: 크기 {b.size.x:F2}×{b.size.y:F2}×{b.size.z:F2}m, 클립 {clips.Length}개 {string.Join(",", clips.Select(c => c.name + (c.isLooping ? "*" : "")))}");
            }

            // 가로로 나란히: 모델 폭 + 1.5m 간격, 가운데 정렬
            const float gap = 1.5f;
            float total = items.Sum(i => i.b.size.x) + gap * (items.Count - 1);
            float x = -total / 2f;
            foreach (var (go, b) in items)
            {
                float cx = b.center.x - go.transform.position.x;
                float cz = b.center.z - go.transform.position.z;
                go.transform.position = new Vector3(x + b.size.x / 2f - cx, go.transform.position.y - b.min.y, root.transform.position.z - cz);
                x += b.size.x + gap;
            }
            EditorSceneManager.MarkSceneDirty(scene);
            EditorSceneManager.SaveScene(scene);
            Debug.Log($"[RiggedV2] 줄 세우기 완료: 폭 {total:F1}m, z=42");
        }
    }
}
