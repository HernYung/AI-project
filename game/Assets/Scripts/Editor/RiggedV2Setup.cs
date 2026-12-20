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

        // 정지물 크기 기본값(art/rigged_v2/README.md): 헬멧은 긴 변, 나머지는 높이
        private static readonly Dictionary<string, (float size, bool longest)> StaticSize = new Dictionary<string, (float, bool)>
        {
            { "respirator_helmet", (0.5f, true) },
            { "refinery_module", (12f, false) },
            { "hive_spire", (18f, false) },
        };

        // 시험 줄 보조 조명. 주광(Directional Light, 회전 28,-35)은 −z·+x 쪽에서 비춘다.
        public const float RimIntensity = 1100f, FillIntensity = 800f;

        [MenuItem("RPG/리깅 2차 설정")]
        public static void Run()
        {
            foreach (string model in Order) SetupModel(model);
            AssetDatabase.SaveAssets();
            BuildLineup();
            // 정지물 크기 보정: 줄에 세운 모습(실제 쓰는 방향)으로 잰 값에 맞춰 가져오기 배율을 고친다.
            // 따로 꺼내 잰 값은 FBX 축 변환 때문에 축이 바뀌어 나올 때가 있다.
            bool again = false;
            foreach (var kv in StaticSize)
            {
                if (!LastSizes.TryGetValue(kv.Key, out var sz)) continue;
                float cur = kv.Value.longest ? Mathf.Max(sz.x, sz.y, sz.z) : sz.y;
                if (Mathf.Abs(cur / kv.Value.size - 1f) < 0.003f) continue;
                var imp = (ModelImporter)AssetImporter.GetAtPath($"{Folder}/{kv.Key}.fbx");
                imp.globalScale *= kv.Value.size / cur;
                imp.SaveAndReimport();
                Debug.Log($"[RiggedV2] {kv.Key} 크기 보정: {cur:F2}m → {kv.Value.size}m (가져오기 배율 {imp.globalScale:F3})");
                again = true;
            }
            if (again) BuildLineup();
        }

        private static readonly Dictionary<string, Vector3> LastSizes = new Dictionary<string, Vector3>();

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
            if (StaticSize.TryGetValue(model, out var want)) FitStaticSize(model, path, imp, want.size, want.longest);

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
            // 금속도 맵(R=금속도, A=매끈함): 색이 아니므로 선형으로
            string metalPath = $"{Folder}/{model}_metallic.png";
            if (AssetImporter.GetAtPath(metalPath) is TextureImporter mi && (mi.sRGBTexture || mi.alphaSource != TextureImporterAlphaSource.FromInput))
            {
                mi.sRGBTexture = false;
                mi.alphaSource = TextureImporterAlphaSource.FromInput;
                mi.alphaIsTransparency = false;
                mi.SaveAndReimport();
            }
            Texture2D metalTex = AssetDatabase.LoadAssetAtPath<Texture2D>(metalPath);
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
                if (!isUnder && !isPiston && metalTex != null)
                {
                    mat.SetTexture("_MetallicGlossMap", metalTex);
                    mat.EnableKeyword("_METALLICSPECGLOSSMAP");
                    mat.SetFloat("_SmoothnessTextureChannel", 0f); // Smoothness Source = Metallic Alpha
                    mat.DisableKeyword("_SMOOTHNESS_TEXTURE_ALBEDO_CHANNEL_A");
                    mat.SetFloat("_Smoothness", 1f);
                    mat.SetFloat("_Metallic", 1f);
                }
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
                Debug.Log($"[RiggedV2] {model} 재질 {mat.name}: 셰이더 {mat.shader.name}, 기본색 텍스처 {tex}, 금속 맵 {(mat.GetTexture("_MetallicGlossMap") ? mat.GetTexture("_MetallicGlossMap").name : "없음")}, 금속 {mat.GetFloat("_Metallic"):F2}, 매끈 {mat.GetFloat("_Smoothness"):F2}, 노멀 {(mat.HasProperty("_BumpMap") && mat.GetTexture("_BumpMap") ? "있음" : "없음")}, 발광 {(extra ? "안 함" : emis ? "연결" : "맵 없음")}");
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

        // 보조 조명: 주광 반대편(뒤·왼쪽 위)에서 윤곽을 그리는 림 라이트, 플레이어 쪽 위에서 약한 채움광.
        // 방향광을 더하면 정비 구역까지 밝아지므로 줄만 비추는 스포트 조명으로 둔다.
        private static void AddLights(Transform root, float width)
        {
            Vector3 c = root.position + Vector3.up * 1.5f;
            Light Spot(string n, Vector3 pos, float intensity, float angle, float range, Color col, LightShadows sh)
            {
                var go = new GameObject(n);
                go.transform.SetParent(root, true);
                go.transform.position = pos;
                go.transform.rotation = Quaternion.LookRotation(c - pos);
                var l = go.AddComponent<Light>();
                l.type = LightType.Spot; l.intensity = intensity; l.spotAngle = angle; l.innerSpotAngle = angle * 0.6f;
                l.range = range; l.color = col; l.shadows = sh;
                go.AddComponent<UnityEngine.Rendering.Universal.UniversalAdditionalLightData>();
                return l;
            }
            Spot("줄 림 라이트", root.position + new Vector3(-10f, 16f, 22f), RimIntensity, 120f, 60f, new Color(0.75f, 0.85f, 1f), LightShadows.None);
            Spot("줄 채움광", root.position + new Vector3(-6f, 9f, -16f), FillIntensity, 130f, 50f, new Color(1f, 0.95f, 0.88f), LightShadows.None);
        }

        // 정지물을 정한 크기로: 배율 1로 잰 뒤 가져오기 배율(globalScale)을 맞춘다
        private static void FitStaticSize(string model, string path, ModelImporter imp, float size, bool longest)
        {
            if (!Mathf.Approximately(imp.globalScale, 1f)) { imp.globalScale = 1f; imp.SaveAndReimport(); }
            var go = (GameObject)PrefabUtility.InstantiatePrefab(AssetDatabase.LoadAssetAtPath<GameObject>(path));
            Bounds b = MeshBounds(go);
            Object.DestroyImmediate(go);
            float cur = longest ? Mathf.Max(b.size.x, b.size.y, b.size.z) : b.size.y;
            float k = size / Mathf.Max(cur, 1e-4f);
            imp.globalScale = k;
            imp.SaveAndReimport();
            Debug.Log($"[RiggedV2] {model} 크기 맞춤: {(longest ? "긴 변" : "높이")} {cur:F2}m → {size}m (가져오기 배율 {k:F3})");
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

        /// <summary>테스트 씬 파일을 열어 줄을 다시 세우고 저장한다.</summary>
        public static void BuildLineup()
        {
            var scene = EditorSceneManager.OpenScene(ScenePath, OpenSceneMode.Single);
            AddLineup();
            EditorSceneManager.MarkSceneDirty(scene);
            EditorSceneManager.SaveScene(scene);
        }

        /// <summary>지금 열린 씬에 줄과 보조 조명을 세운다. TestSceneBuilder가 저장 전에 부른다.</summary>
        public static void AddLineup()
        {
            if (AssetDatabase.LoadAssetAtPath<GameObject>($"{Folder}/soldier.fbx") == null)
            {
                Debug.LogWarning($"[RiggedV2] {Folder}에 모델이 없어 시험 줄을 건너뛴다.");
                return;
            }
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
                LastSizes[model] = b.size;
                items.Add((go, b));

                var clips = AssetDatabase.LoadAllAssetsAtPath($"{Folder}/{model}.fbx").OfType<AnimationClip>()
                    .Where(c => !c.name.StartsWith("__preview__")).ToArray();
                if (clips.Length > 0)
                {
                    if (!go.GetComponent<Animator>()) go.AddComponent<Animator>();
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
            AddLights(root.transform, total);
            Debug.Log($"[RiggedV2] 줄 세우기 완료: 폭 {total:F1}m, z=42");
        }
    }
}
