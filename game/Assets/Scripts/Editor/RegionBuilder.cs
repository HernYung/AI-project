using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using RPG.Interaction;
using RPG.Player;
using RPG.World;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.Rendering;
using UnityEngine.Rendering.Universal;

namespace RPG.EditorTools
{
    /// <summary>
    /// 첫 지역(2km × 2km) 씬을 만든다. 높이·재질·나무 자리는 tools/world/make_region.py가 Region01/Source~에 만든 파일을 읽는다.
    /// 물건(나무, 바위, 기지, 첨탑)은 World/Props의 FBX(LOD0~2)다.
    /// 메뉴: RPG/첫 지역 만들기. 명령줄: -executeMethod RPG.EditorTools.RegionBuilder.BuildFromCommandLine (스크린샷 폴더는 환경 변수 RPG_SHOTS)
    /// </summary>
    public static class RegionBuilder
    {
        private const string Root = "Assets/World/Region01";
        private const string Props = "Assets/World/Props";
        private const string ScenePath = "Assets/Scenes/Region01.unity";
        private static readonly string[] Layers = { "Ground109", "Ground080", "Rock061", "Snow006", "Gravel022", "Ground048", "Ground110", "Ground037" };
        private static readonly Vector4[] LayerTint = { new Vector4(0.98f, 0.90f, 0.82f, 1f), new Vector4(0.80f, 0.74f, 0.67f, 1f), new Vector4(1f, 0.93f, 0.87f, 1f), Vector4.one, new Vector4(0.82f, 0.76f, 0.68f, 1f), new Vector4(1f, 0.42f, 0.48f, 1f), new Vector4(0.42f, 0.37f, 0.34f, 1f), new Vector4(0.70f, 0.68f, 0.52f, 1f) };
        private static readonly float[] LayerTile = { 4f, 5f, 11f, 6f, 3f, 5f, 3f, 3.5f };
        private static readonly Color HazeColor = new Color(0.74f, 0.68f, 0.60f);

        [Serializable]
        internal class Region
        {
            public float size, hmax, water, belly, bury, pitch, roll; public int heightRes, splatRes; public float[] lake, crash, door, slide; public Site[] sites;
            public Vector3 At(string n) { Site s = sites.First(q => q.name == n); return new Vector3(s.x, n == "base" && siteGround > 0f ? siteGround : Ground(s.x, s.z), s.z); }
        }

        [Serializable]
        internal class Site { public string name; public float x, z; }

        private static Region info;
        private static TerrainData data;
        private static float siteGround; private static float[,] before; // 배 밑을 파내기 전의 땅
        private static float Before(float x, float z)
        {
            int n = before.GetLength(0); float u = Mathf.Clamp(x / info.size * (n - 1), 0f, n - 1.001f), v = Mathf.Clamp(z / info.size * (n - 1), 0f, n - 1.001f); int i = (int)u, j = (int)v;
            return Mathf.Lerp(Mathf.Lerp(before[j, i], before[j, i + 1], u - i), Mathf.Lerp(before[j + 1, i], before[j + 1, i + 1], u - i), v - j) * info.hmax;
        }

        [MenuItem("RPG/첫 지역 만들기")]
        private static void BuildFromMenu() { if (EditorSceneManager.SaveCurrentModifiedScenesIfUserWantsTo()) Build(); }

        public static void Build()
        {
            info = JsonUtility.FromJson<Region>(File.ReadAllText($"{Root}/Source~/region.json"));
            var scene = EditorSceneManager.NewScene(NewSceneSetup.EmptyScene, NewSceneMode.Single);
            ImportTextures();
            CreateSky();
            CreateTerrain();
            CreateEdges();
            CreateWater();
            PlaceLandmarks();
            CreatePlayer();
            var world = AssetDatabase.LoadAssetAtPath<GameObject>(WeaponAssembler.WorldPrefab); if (world != null) PrefabUtility.InstantiatePrefab(world); else Debug.LogWarning("[Region] WeaponWorld 프리팹이 없다. 포탑과 로봇의 탄, 독·불 자리가 나오지 않는다. WeaponAssembler를 먼저 돌린다");
            CreaturePlacer.Place(); // 서식지, 군체 구조물, 깊은 물 지도
            CreatePostProcessing();
            SkySetup.Apply(); // 하루, 날씨, 캠프 안개, 밤의 등
            ShipAssembler.BakeReflections(shipInScene.gameObject, $"{Root}/ShipReflections");
            StorySetup.Place(shipInScene, info.At("relay"), info.At("jungle") + Vector3.up * 25f);
            SaveSetup.Bake(scene); // 저장 ID는 모든 것을 놓은 뒤 맨 끝에
            foreach (var guid in AssetDatabase.FindAssets("PC_RPAsset t:UniversalRenderPipelineAsset"))
            {
                var rp = AssetDatabase.LoadAssetAtPath<UniversalRenderPipelineAsset>(AssetDatabase.GUIDToAssetPath(guid));
                rp.shadowDistance = 180f; EditorUtility.SetDirty(rp); // 넓은 야외: 그림자를 더 멀리까지
            }
            EditorSceneManager.SaveScene(scene, ScenePath);
            var list = EditorBuildSettings.scenes.Where(s => s.path != ScenePath).ToList();
            list.Insert(0, new EditorBuildSettingsScene(ScenePath, true));
            EditorBuildSettings.scenes = list.ToArray();
            AssetDatabase.SaveAssets();
            Debug.Log($"[Region] {ScenePath} 생성 완료");
        }

        public static void BuildFromCommandLine()
        {
            try { Build(); Shots(); }
            catch (Exception e) { Debug.LogException(e); RunMany.Exit(1); }
        }

        /// <summary>다시 짓지 않고 저장된 장면에서 사진만 찍는다(RPG_SHOT_SET 묶음, RPG_SHOT_ONLY 이름을 쉼표로). 장면은 저장하지 않는다.</summary>
        public static void Photos()
        {
            info = JsonUtility.FromJson<Region>(File.ReadAllText($"{Root}/Source~/region.json")); EditorSceneManager.OpenScene(ScenePath); data = UnityEngine.Object.FindFirstObjectByType<Terrain>().terrainData; shipInScene = UnityEngine.Object.FindFirstObjectByType<ShipController>(); habInScene = shipInScene.hab; Shots();
        }

        // ---------- 재질 ----------
        /// <summary>제 빌더가 설정을 정하는 곳. 여기서 덮어쓰면 마스크가 색 그림으로 읽힌다.</summary>
        private static readonly string[] Others = { "Assets/World/Creatures/", "Assets/World/Fx/", "Assets/World/Items/", "Assets/World/Characters/Crew/", "Assets/World/Props/airlock/" };

        private static void ImportTextures()
        {
            foreach (string path in AssetDatabase.FindAssets("t:Texture2D", new[] { "Assets/World" }).Select(AssetDatabase.GUIDToAssetPath))
            {
                if (path.StartsWith(ShipAssembler.Dir) || path.StartsWith(WeaponAssembler.Gear) || Others.Any(path.StartsWith) || path.Contains("/Reflection_") || !(AssetImporter.GetAtPath(path) is TextureImporter ti)) continue; // 개척함과 장비 텍스처는 ShipAssembler, WeaponAssembler가 다룬다
                if (path.EndsWith(".hdr"))
                {
                    if (ti.maxTextureSize == 4096 && ti.isReadable) continue;
                    ti.maxTextureSize = 4096; ti.isReadable = true; ti.mipmapEnabled = false; ti.textureCompression = TextureImporterCompression.CompressedHQ; ti.wrapModeV = TextureWrapMode.Clamp; ti.SaveAndReimport(); continue;
                }
                if ((path.Contains("twig_color") || path.Contains("board_color")) && !ti.mipMapsPreserveCoverage) { ti.mipMapsPreserveCoverage = true; ti.alphaTestReferenceValue = 0.4f; ti.alphaIsTransparency = true; ti.SaveAndReimport(); }
                bool normal = path.Contains("_normal"), metal = path.Contains("_metallic") || path.Contains("_mask") || path.Contains("_lut");
                var type = normal ? TextureImporterType.NormalMap : TextureImporterType.Default;
                if (path.Contains("_lut") && ti.mipmapEnabled) { ti.mipmapEnabled = false; ti.textureCompression = TextureImporterCompression.Uncompressed; ti.wrapMode = TextureWrapMode.Clamp; ti.anisoLevel = 1; }
                if (ti.textureType == type && ti.sRGBTexture == !(normal || metal) && ti.anisoLevel == 8) continue;
                ti.textureType = type; ti.sRGBTexture = !(normal || metal); ti.anisoLevel = 8; ti.maxTextureSize = 2048;
                ti.SaveAndReimport();
            }
        }

        private static T Save<T>(T asset, string path) where T : UnityEngine.Object
        {
            Directory.CreateDirectory(Path.GetDirectoryName(path));
            AssetDatabase.DeleteAsset(path);
            AssetDatabase.CreateAsset(asset, path);
            return asset;
        }

        private static Texture2D Tex(string path)
        {
            var t = AssetDatabase.LoadAssetAtPath<Texture2D>(path);
            if (t == null) throw new FileNotFoundException(path);
            return t;
        }

        /// <summary>지형에 뿌리는 바위. 가까이는 구운 모델, 멀리는 면을 줄인 것(tools/world/rock_lod.py). fit = 크기 1일 때의 배율.</summary>
        private static GameObject RockPrefab(string name, float fit)
        {
            string dir = WeaponAssembler.Gear + "/field/rocks"; var root = new GameObject("Rock_" + name); var lods = new List<LOD>();
            foreach (var (file, at) in new[] { ("rocks", .14f), ("rocks_far", .008f) })
            {
                GameObject all = WeaponAssembler.Spawn($"{dir}/{file}.fbx"); WeaponAssembler.Paint(all, dir, "rocks"); Transform t = all.GetComponentsInChildren<Transform>().First(c => c.name == root.name);
                t.position = Vector3.zero; t.localScale *= fit; t.SetParent(root.transform, true); t.name = "LOD" + lods.Count; lods.Add(new LOD(at, t.GetComponentsInChildren<Renderer>())); UnityEngine.Object.DestroyImmediate(all);
            }
            var group = root.AddComponent<LODGroup>(); group.SetLODs(lods.ToArray()); group.RecalculateBounds(); Bounds b = WeaponAssembler.BoundsOf(root.transform.GetChild(0), null);
            var c = root.AddComponent<CapsuleCollider>(); c.radius = Mathf.Min(b.extents.x, b.extents.z) * .85f; c.height = b.size.y; c.center = b.center;
            var prefab = PrefabUtility.SaveAsPrefabAsset(root, $"{dir}/prefabs/Scatter_{name}.prefab"); UnityEngine.Object.DestroyImmediate(root); return prefab;
        }

        private static Material Lit(string path, Texture2D color, Texture2D normal, float smooth, bool cutout, Color tint)
        {
            var m = new Material(Shader.Find("Universal Render Pipeline/Lit")) { enableInstancing = true };
            m.SetTexture("_BaseMap", color); m.SetColor("_BaseColor", tint); m.SetFloat("_Smoothness", smooth);
            if (normal != null) { m.SetTexture("_BumpMap", normal); m.EnableKeyword("_NORMALMAP"); }
            if (cutout)
            {
                m.SetFloat("_AlphaClip", 1f); m.SetFloat("_Cutoff", 0.4f); m.EnableKeyword("_ALPHATEST_ON"); m.SetFloat("_Cull", 0f); m.doubleSidedGI = true;
                m.SetOverrideTag("RenderType", "TransparentCutout"); m.renderQueue = (int)RenderQueue.AlphaTest;
            }
            return Save(m, path);
        }

        /// <summary>Poly Haven 전나무(CC0): 가까이 잎 카드, 중간 솎은 카드, 멀리 그림판.</summary>
        private static GameObject FirPrefab(string key)
        {
            string dir = $"{Props}/fir", fbx = $"{dir}/fir_{key}.fbx"; var leaf = new Color(1.05f, 1.45f, 1.35f); // 원본이 어두워 밝힌다. 조금 청록
            var mi = (ModelImporter)AssetImporter.GetAtPath(fbx); mi.importAnimation = false; mi.animationType = ModelImporterAnimationType.None; mi.isReadable = true; mi.SaveAndReimport();
            var mats = new Dictionary<string, Material>
            {
                ["twig"] = Lit($"{dir}/M_fir_{key}_twig.mat", Tex($"{dir}/fir_twig_color.png"), Tex($"{dir}/fir_twig_normal.png"), 0.15f, true, leaf),
                ["bark"] = Lit($"{dir}/M_fir_{key}_bark.mat", Tex($"{dir}/fir_bark_color.png"), Tex($"{dir}/fir_bark_normal.png"), 0.1f, false, Color.white),
                ["trunk"] = Lit($"{dir}/M_fir_{key}_trunk.mat", Tex($"{dir}/fir_trunk_{key}_color.png"), Tex($"{dir}/fir_trunk_{key}_normal.png"), 0.1f, false, Color.white),
                ["board"] = Lit($"{dir}/M_fir_{key}_board.mat", Tex($"{dir}/fir_{key}_board_color.png"), null, 0f, true, leaf * 0.42f) // 그림판에는 빛이 이미 구워져 있다
            };
            foreach (string k in new[] { "twig", "bark", "trunk" }) { mats[k].shader = Shader.Find("RPG/Foliage"); mats[k].EnableKeyword("_WIND_TREE"); mats[k].renderQueue = k == "twig" ? (int)RenderQueue.AlphaTest : -1; EditorUtility.SetDirty(mats[k]); } // 바람
            var root = new GameObject($"fir_{key}"); var lods = new LOD[3]; float[] cut = { 0.28f, 0.07f, 0.004f };
            var src = AssetDatabase.LoadAssetAtPath<GameObject>(fbx).GetComponentsInChildren<MeshRenderer>(true);
            for (int i = 0; i < 3; i++)
            {
                MeshRenderer from = src.First(r => r.name.EndsWith($"LOD{i}")); Mesh mesh = from.GetComponent<MeshFilter>().sharedMesh;
                if (i == 2) // 그림판도 하늘빛을 고르게 받게 노멀을 위로 세운다
                {
                    mesh = UnityEngine.Object.Instantiate(mesh); mesh.normals = Enumerable.Repeat(Vector3.up, mesh.vertexCount).ToArray(); Save(mesh, $"{dir}/fir_{key}_board.asset");
                }
                var part = new GameObject($"LOD{i}"); part.transform.SetParent(root.transform, false); part.AddComponent<MeshFilter>().sharedMesh = mesh;
                var r2 = part.AddComponent<MeshRenderer>();
                r2.sharedMaterials = from.sharedMaterials.Select(m => mats[mats.Keys.FirstOrDefault(k => m != null && m.name.Contains(k)) ?? "bark"]).ToArray();
                lods[i] = new LOD(cut[i], new Renderer[] { r2 });
            }
            var g = root.AddComponent<LODGroup>(); g.SetLODs(lods); g.RecalculateBounds();
            var c = root.AddComponent<CapsuleCollider>(); c.radius = 0.35f; c.height = 8f; c.center = Vector3.up * 4f;
            var prefab = PrefabUtility.SaveAsPrefabAsset(root, $"{dir}/fir_{key}.prefab"); UnityEngine.Object.DestroyImmediate(root); return prefab;
        }

        /// <summary>Poly Haven 황무지 식물(CC0). 재질 한 장, LOD 셋.</summary>
        private static GameObject PlantPrefab(string name, string saveAs = null, Color? tint = null)
        {
            string dir = $"{Props}/{name}", fbx = $"{dir}/{name}.fbx"; saveAs = saveAs ?? name; var mi = (ModelImporter)AssetImporter.GetAtPath(fbx); mi.importAnimation = false; mi.animationType = ModelImporterAnimationType.None; mi.materialImportMode = ModelImporterMaterialImportMode.None; mi.SaveAndReimport();
            var mat = Lit($"{dir}/M_{saveAs}.mat", Tex($"{dir}/{name}_color.png"), Tex($"{dir}/{name}_normal.png"), 0.2f, false, tint ?? new Color(1.1f, 1f, 0.88f)); mat.SetFloat("_Cull", 0f); mat.doubleSidedGI = true;
            var root = new GameObject(name); var meshes = AssetDatabase.LoadAllAssetsAtPath(fbx).OfType<Mesh>().ToArray(); var lods = new LOD[3]; float[] cut = { 0.22f, 0.06f, 0.006f };
            for (int i = 0; i < 3; i++)
            {
                var part = new GameObject($"LOD{i}"); part.transform.SetParent(root.transform, false); Mesh mesh = meshes.First(m => m.name.EndsWith($"LOD{i}")); part.AddComponent<MeshFilter>().sharedMesh = mesh;
                var r = part.AddComponent<MeshRenderer>(); r.sharedMaterials = Enumerable.Repeat(mat, mesh.subMeshCount).ToArray(); lods[i] = new LOD(cut[i], new Renderer[] { r });
            }
            var g = root.AddComponent<LODGroup>(); g.SetLODs(lods); g.RecalculateBounds(); var c = root.AddComponent<CapsuleCollider>(); c.radius = 0.2f; c.height = 1.8f; c.center = Vector3.up * 0.9f;
            var prefab = PrefabUtility.SaveAsPrefabAsset(root, $"{dir}/{saveAs}.prefab"); UnityEngine.Object.DestroyImmediate(root); return prefab;
        }

        // ---------- 땅 ----------
        private static void CreateTerrain()
        {
            int n = info.heightRes;
            byte[] raw = File.ReadAllBytes($"{Root}/Source~/height.r16");
            var h = new float[n, n];
            for (int z = 0, k = 0; z < n; z++) for (int x = 0; x < n; x++, k += 2) h[z, x] = (raw[k] | raw[k + 1] << 8) / 65535f;

            data = new TerrainData { heightmapResolution = n, alphamapResolution = info.splatRes, baseMapResolution = 1024 };
            data.SetDetailResolution(2048, 32);
            data.size = new Vector3(info.size, info.hmax, info.size);
            { Site b = info.sites.First(q => q.name == "base"); var at = new Vector2(b.x, b.z); var ahead = new Vector2(info.crash[0], info.crash[1]); BowMound.Shape(h, at, ahead, info.size, info.hmax, (x, y) => BowMound.Height(x, y) + (info.slide != null && info.slide.Length > 0 ? 0f : BowMound.Scar(x, y))); before = (float[,])h.Clone(); siteGround = Before(b.x, b.z); BowMound.Shape(h, at, ahead, info.size, info.hmax, (x, y) => -BowMound.Dig(x, y)); } // 배의 코가 밀어낸 둔덕과 배 속의 파낸 자리
            data.SetHeights(0, 0, h);
            Save(data, $"{Root}/Region01_Terrain.asset");

            data.terrainLayers = Layers.Select((name, i) => Save(new TerrainLayer
            {
                diffuseTexture = Tex($"Assets/World/Ground/{name}_color.jpg"), normalMapTexture = Tex($"Assets/World/Ground/{name}_normal.jpg"),
                tileSize = Vector2.one * LayerTile[i], smoothness = i == 3 ? 0.35f : 0.1f, metallic = 0f, normalScale = 1.1f,
                diffuseRemapMax = LayerTint[i] // 5는 외계 종족이 물들인 땅
            }, $"Assets/World/Ground/{(i == 5 ? "Blight" : name)}.terrainlayer")).ToArray();

            int s = info.splatRes, L = Layers.Length;
            byte[] sp = File.ReadAllBytes($"{Root}/Source~/splat.bin");
            var w = new float[s, s, L];
            for (int z = 0, k = 0; z < s; z++) for (int x = 0; x < s; x++)
            {
                float sum = 0f; for (int i = 0; i < L; i++) sum += sp[k + i];
                for (int i = 0; i < L; i++, k++) w[z, x, i] = sum > 0 ? sp[k] / sum : (i == 0 ? 1f : 0f);
            }
            if (info.slide == null || info.slide.Length == 0) { // 배가 끌리고 눌러 드러난 속흙
                Site b = info.sites.First(q => q.name == "base"); Vector2 ahead = new Vector2(info.crash[0], info.crash[1]).normalized, right = new Vector2(ahead.y, -ahead.x); float cell = info.size / s;
                for (int z = Mathf.Max(0, (int)((b.z - 90f) / cell)); z < Mathf.Min(s, (int)((b.z + 90f) / cell)); z++) for (int x = Mathf.Max(0, (int)((b.x - 90f) / cell)); x < Mathf.Min(s, (int)((b.x + 90f) / cell)); x++)
                { Vector2 p = new Vector2((x + .5f) * cell - b.x, (z + .5f) * cell - b.z); float bare = BowMound.Raw(Vector2.Dot(p, right), Vector2.Dot(p, ahead)) * .6f; if (bare <= 0f) continue; for (int i = 0; i < L; i++) w[z, x, i] *= 1f - bare; w[z, x, 6] += bare * .55f; w[z, x, 4] += bare * .45f; }
            }
            data.SetAlphamaps(0, 0, w);

            // 나무와 바위
            var firA = FirPrefab("a"); var firC = FirPrefab("c");
            GameObject[] mid = new[] { "MidA", "MidC", "MidD", "MidB" }.Select(n => RockPrefab(n, .85f)).ToArray(), large = new[] { "LargeA", "LargeB", "LargeC" }.Select(n => RockPrefab(n, .42f)).ToArray(); // 크기 1에 너비 1.8m쯤
            data.treePrototypes = new[] { new TreePrototype { prefab = firA }, new TreePrototype { prefab = mid[0] }, new TreePrototype { prefab = firC } };
            var protos = data.treePrototypes.ToList();
            foreach (string plant in new[] { "quiver", "deadtrunk" }) protos.Add(new TreePrototype { prefab = PlantPrefab(plant) });
            int more = protos.Count; protos.AddRange(mid.Skip(1).Concat(large).Select(p => new TreePrototype { prefab = p })); data.treePrototypes = protos.ToArray();
            int Rock(int i, float size) => size > 1.9f ? more + mid.Length - 1 + i % large.Length : i % mid.Length == 0 ? 1 : more + i % mid.Length - 1; // 큰 자리에는 큰 바위 모양
            var inst = new List<TreeInstance>();
            foreach (var (file, proto) in new[] { ("trees", 0), ("rocks", 1), ("quiver", 3), ("dead", 4) })
            {
                float[] f = Floats(file);
                for (int i = 0; i < f.Length; i += 4)
                    inst.Add(new TreeInstance { prototypeIndex = proto == 1 ? Rock(i / 4, f[i + 2]) : proto == 0 && (i / 4) % 9 > 3 ? 2 : proto, position = new Vector3(f[i] / info.size, (Ground(f[i], f[i + 1]) - (proto == 1 ? .42f * f[i + 2] : 0f)) / info.hmax, f[i + 1] / info.size), widthScale = f[i + 2], heightScale = f[i + 2], rotation = f[i + 3] * Mathf.Deg2Rad, color = Color.white, lightmapColor = Color.white });
            }
            // 추락 현장의 돌: 하나씩 땅에 앉힌다. 큰 것만 지형 나무로 놓고(충돌체), 작은 것 수만 개는 StoneField가 인스턴싱으로 그린다(크기 = 반지름 m)
            GameObject[] stones = "ABCDEFGH".Select(c => AssetDatabase.LoadAssetAtPath<GameObject>($"{CrashKit.Dir}/Crash_Stone{c}.prefab")).Where(p => p != null).ToArray();
            if (stones.Length > 0 && File.Exists($"{Root}/Source~/stones.bin"))
            {
                int first = protos.Count, k = 0; protos.AddRange(stones.Select(p => new TreePrototype { prefab = p }));
                foreach (float[] f in CrashKit.Stones($"{Root}/Source~/stones.bin", null)) inst.Add(new TreeInstance { prototypeIndex = first + k++ % stones.Length, position = new Vector3(f[0] / info.size, (Ground(f[0], f[1]) - .1f * f[2]) / info.hmax, f[1] / info.size), widthScale = f[2], heightScale = f[2], rotation = f[3] * Mathf.Deg2Rad, color = Color.white, lightmapColor = Color.white });
            }
            else Debug.LogWarning("[Region] 추락 현장의 돌(Crash_StoneA~H, stones.bin)이 아직 없다");
            FloraPlanter.Trees(data, info, w, protos, inst); data.treePrototypes = protos.ToArray(); // 문 쪽 지평선의 외계 정글, 황무지의 덤불, 물가
            data.SetTreeInstances(inst.ToArray(), false); // 높이는 위에서 정했다: 가지에 매단 덩굴과 물에 뜬 잎이 땅에 붙지 않게

            // 풀
            var grass = GrassPrefab();
            data.SetDetailScatterMode(DetailScatterMode.InstanceCountMode);
            var leaves = new List<DetailPrototype> { new DetailPrototype { usePrototypeMesh = true, useInstancing = true, prototype = grass, renderMode = DetailRenderMode.VertexLit, minWidth = 0.8f, maxWidth = 1.5f, minHeight = 0.6f, maxHeight = 1.35f, noiseSpread = 0.2f, healthyColor = Color.white, dryColor = Color.white, alignToGround = 0.6f, density = 1f } };
            int d = data.detailResolution; var map = new int[d, d]; var rnd = new System.Random(3);
            for (int z = 0; z < d; z++) for (int x = 0; x < d; x++)
            {
                float g = w[z * s / d, x * s / d, 7];
                if (g > 0.5f && rnd.NextDouble() < g) map[z, x] = 3 + rnd.Next(5);
            }
            var layers = FloraPlanter.Details(leaves, map); data.detailPrototypes = leaves.ToArray(); for (int i = 0; i < layers.Count; i++) data.SetDetailLayer(0, 0, i, layers[i]);

            var go = Terrain.CreateTerrainGameObject(data); go.name = "Region01 Terrain";
            var t = go.GetComponent<Terrain>();
            t.materialTemplate = Save(new Material(Shader.Find("RPG/Ground") ?? Shader.Find("Universal Render Pipeline/Terrain/Lit")) { enableInstancing = true }, $"{Root}/M_Terrain.mat");
            t.drawInstanced = true; t.heightmapPixelError = 2f; t.basemapDistance = 900f;
            t.treeDistance = 2500f; t.treeMaximumFullLODCount = 100000; t.detailObjectDistance = 110f; t.detailObjectDensity = 1f;
            t.shadowCastingMode = ShadowCastingMode.TwoSided;
            Debug.Log($"[Region] 지형: 나무·바위 {data.treeInstanceCount}, 풀 해상도 {d}");
        }

        /// <summary>지도 네 변의 보이지 않는 벽. 사람도 차도 밖으로 떨어지지 않는다.</summary>
        private static void CreateEdges()
        {
            var root = new GameObject("Region01 Edges"); const float thick = 20f; float size = info.size, tall = info.hmax + 300f;
            for (int i = 0; i < 4; i++)
            {
                var box = new GameObject($"Edge{i}").AddComponent<BoxCollider>(); box.transform.SetParent(root.transform, false); float at = i % 2 == 0 ? 1f - thick / 2 : size - 1f + thick / 2; // 안쪽 면이 가장자리에서 1m 안
                box.transform.position = i < 2 ? new Vector3(at, tall / 2 - 50f, size / 2) : new Vector3(size / 2, tall / 2 - 50f, at); box.size = i < 2 ? new Vector3(thick, tall, size + thick * 2) : new Vector3(size + thick * 2, tall, thick);
            }
        }

        internal static float[] Floats(string name)
        {
            byte[] b = File.ReadAllBytes($"{Root}/Source~/{name}.bin"); var f = new float[b.Length / 4];
            Buffer.BlockCopy(b, 0, f, 0, b.Length); return f;
        }

        internal static float Size => info.size;
        internal static float Ground(float x, float z) => data.GetInterpolatedHeight(x / info.size, z / info.size);

        private static GameObject GrassPrefab()
        {
            var v = new List<Vector3>(); var nn = new List<Vector3>(); var uv = new List<Vector2>(); var tri = new List<int>(); var r = new System.Random(1);
            float R(float a, float b) => a + (float)r.NextDouble() * (b - a);
            for (int i = 0; i < 12; i++)
            {
                float a = R(0, Mathf.PI * 2), q = R(0, 0.32f), tall = R(0.22f, 0.5f), wide = R(0.012f, 0.022f), yaw = R(0, Mathf.PI * 2), lean = R(0.05f, 0.22f);
                var p = new Vector3(Mathf.Cos(a) * q, -0.03f, Mathf.Sin(a) * q); var side = new Vector3(Mathf.Cos(yaw), 0, Mathf.Sin(yaw)) * wide; var dir = new Vector3(-Mathf.Sin(yaw), 0, Mathf.Cos(yaw)) * lean;
                int k = v.Count;
                v.AddRange(new[] { p - side, p + side, p - side * 0.7f + Vector3.up * tall * 0.55f + dir * 0.35f, p + side * 0.7f + Vector3.up * tall * 0.55f + dir * 0.35f, p + Vector3.up * tall + dir });
                for (int j = 0; j < 5; j++) nn.Add((Vector3.up * 3f + dir).normalized);
                uv.AddRange(new[] { new Vector2(0, 0), new Vector2(1, 0), new Vector2(0, 0.55f), new Vector2(1, 0.55f), new Vector2(0.5f, 1) });
                tri.AddRange(new[] { k, k + 2, k + 1, k + 1, k + 2, k + 3, k + 2, k + 4, k + 3 });
            }
            var mesh = new Mesh { name = "GrassTuft" }; mesh.SetVertices(v); mesh.SetNormals(nn); mesh.SetUVs(0, uv); mesh.SetTriangles(tri, 0); mesh.RecalculateBounds();
            Save(mesh, $"{Props}/grass/GrassTuft.asset");
            var tex = new Texture2D(1, 32, TextureFormat.RGB24, false) { wrapMode = TextureWrapMode.Clamp };
            for (int y = 0; y < 32; y++) tex.SetPixel(0, y, Color.Lerp(new Color(0.20f, 0.24f, 0.12f), new Color(0.62f, 0.64f, 0.36f), y / 31f));
            tex.Apply(); Save(tex, $"{Props}/grass/GrassGradient.asset");
            var mat = new Material(Shader.Find("RPG/Foliage")) { enableInstancing = true }; // 빛은 Lit과 같고 바람에 흔들린다
            mat.SetTexture("_BaseMap", tex); mat.SetFloat("_Smoothness", 0.1f); mat.SetFloat("_Cull", 0f);
            Save(mat, $"{Props}/grass/M_grass.mat");
            var go = new GameObject("grass"); go.AddComponent<MeshFilter>().sharedMesh = mesh; go.AddComponent<MeshRenderer>().sharedMaterial = mat;
            var prefab = PrefabUtility.SaveAsPrefabAsset(go, $"{Props}/grass/grass.prefab"); UnityEngine.Object.DestroyImmediate(go);
            return prefab;
        }

        // ---------- 물 ----------
        private static void CreateWater()
        {
            const int n = 256; var tex = new Texture2D(n, n, TextureFormat.RGBA32, true, true) { wrapMode = TextureWrapMode.Repeat, name = "WaterNormal" };
            float H(int x, int y)
            {
                float s = 0; var r = new System.Random(5);
                for (int i = 0; i < 14; i++) { int fx = r.Next(-7, 8), fy = r.Next(-7, 8); s += Mathf.Sin((fx * x + fy * y) * Mathf.PI * 2 / n + (float)r.NextDouble() * 6.28f) / (1 + Mathf.Sqrt(fx * fx + fy * fy)); }
                return s;
            }
            var hh = new float[n, n]; for (int y = 0; y < n; y++) for (int x = 0; x < n; x++) hh[x, y] = H(x, y);
            for (int y = 0; y < n; y++) for (int x = 0; x < n; x++)
            {
                var v = new Vector3(hh[x, y] - hh[(x + 1) % n, y], hh[x, y] - hh[x, (y + 1) % n], 0.35f).normalized * 0.5f + Vector3.one * 0.5f;
                tex.SetPixel(x, y, new Color(v.x, v.y, v.z, v.x));
            }
            tex.Apply();
            File.WriteAllBytes($"{Root}/Water_normal.png", tex.EncodeToPNG()); AssetDatabase.ImportAsset($"{Root}/Water_normal.png");
            var ti = (TextureImporter)AssetImporter.GetAtPath($"{Root}/Water_normal.png"); ti.textureType = TextureImporterType.NormalMap; ti.SaveAndReimport();

            Material Make(string name, float tile)
            {
                var m = new Material(Shader.Find("Universal Render Pipeline/Lit"));
                m.SetFloat("_Surface", 1f); m.SetFloat("_Blend", 0f); m.SetOverrideTag("RenderType", "Transparent"); m.renderQueue = 2460; // 안개가 물 위에도 끼게 깊이를 쓰고 불투명 차례의 맨 뒤에 그린다
                m.SetFloat("_SrcBlend", (float)BlendMode.SrcAlpha); m.SetFloat("_DstBlend", (float)BlendMode.OneMinusSrcAlpha); m.SetFloat("_ZWrite", 1f); m.EnableKeyword("_SURFACE_TYPE_TRANSPARENT");
                m.SetColor("_BaseColor", new Color(0.045f, 0.13f, 0.145f, 0.86f)); m.SetFloat("_Smoothness", 0.94f);
                m.SetTexture("_BumpMap", Tex($"{Root}/Water_normal.png")); m.EnableKeyword("_NORMALMAP"); m.SetFloat("_BumpScale", 0.16f);
                m.SetTextureScale("_BaseMap", Vector2.one * tile);
                return Save(m, $"{Root}/{name}.mat");
            }
            void Add(string name, Mesh mesh, Material mat, Vector2 speed)
            {
                Save(mesh, $"{Root}/{name}.asset"); var go = new GameObject(name); go.AddComponent<MeshFilter>().sharedMesh = mesh;
                var r = go.AddComponent<MeshRenderer>(); r.sharedMaterial = mat; r.shadowCastingMode = ShadowCastingMode.Off; go.AddComponent<WaterFlow>().speed = speed;
            }
            float x0 = info.lake[0], z0 = info.lake[1], x1 = info.lake[2], z1 = info.lake[3], y0 = info.water, aspect = (z1 - z0) / (x1 - x0);
            var lake = new Mesh { name = "Lake", vertices = new[] { new Vector3(x0, y0, z0), new Vector3(x0, y0, z1), new Vector3(x1, y0, z1), new Vector3(x1, y0, z0) }, uv = new[] { Vector2.zero, new Vector2(0, aspect), new Vector2(1, aspect), Vector2.right }, triangles = new[] { 0, 1, 2, 0, 2, 3 } };
            lake.RecalculateNormals(); lake.RecalculateTangents(); lake.RecalculateBounds();
            Add("Lake", lake, Make("M_Lake", (x1 - x0) / 9f), new Vector2(0.06f, 0.04f));

            float[] f = Floats("rivers"); var v3 = new List<Vector3>(); var uv = new List<Vector2>(); var tr = new List<int>();
            for (int line = 0, at = 1; line < (int)f[0]; line++)
            {
                int cnt = (int)f[at++], s0 = at, first = v3.Count; at += cnt * 4; float len = 0;
                Vector3 P(int k) { k = Mathf.Clamp(k, 0, cnt - 1); return new Vector3(f[s0 + k * 4], f[s0 + k * 4 + 2], f[s0 + k * 4 + 1]); }
                for (int i = 0; i < cnt; i++)
                {
                    Vector3 p = P(i), dir = P(i + 2) - P(i - 2); dir.y = 0; dir.Normalize(); float half = f[s0 + i * 4 + 3]; var side = new Vector3(dir.z, 0, -dir.x) * half;
                    if (i > 0) len += Vector3.Distance(p, P(i - 1));
                    v3.Add(p - side); v3.Add(p + side); uv.Add(new Vector2(0, len / 9f)); uv.Add(new Vector2(half * 2f / 9f, len / 9f));
                    if (i > 0) { int k = first + i * 2; tr.AddRange(new[] { k - 2, k, k - 1, k - 1, k, k + 1 }); }
                }
            }
            var river = new Mesh { name = "River", indexFormat = IndexFormat.UInt32 }; river.SetVertices(v3); river.SetUVs(0, uv); river.SetTriangles(tr, 0); river.RecalculateNormals(); river.RecalculateTangents(); river.RecalculateBounds();
            Add("River", river, Make("M_River", 1f), new Vector2(0f, -0.18f));
        }

        // ---------- 명소, 플레이어, 하늘 ----------
        private static void PlaceLandmarks()
        {
            PlaceCrash(info.At("base")); FloraPlanter.Solid(); TracePlacer.Place(info.At("relay")); CrashSite.Place(info.At("mine")); // 교신 첨탑은 CreaturePlacer가 세운다(부술 수 있는 구조물)
        }

        private static readonly Dictionary<string, GameObject> crashParts = new Dictionary<string, GameObject>();
        private static readonly Dictionary<string, Material> shipMats = new Dictionary<string, Material>();

        // crash_to_unity.py의 MATS와 같은 표: 텍스처 세트와 색
        private static readonly Dictionary<string, (string set, Color tint)> ShipTex = new Dictionary<string, (string, Color)>
        {
            ["ShipPaint"] = ("ShipPaint", new Color(0.78f, 0.76f, 0.71f)), ["ShipAccent"] = ("ShipPaint", new Color(0.85f, 0.36f, 0.1f)), ["ShipInterior"] = ("ShipPaint", new Color(0.6f, 0.63f, 0.66f)),
            ["ShipDark"] = ("ShipBurnt", new Color(0.33f, 0.34f, 0.36f)), ["ShipBurnt"] = ("ShipBurnt", new Color(0.62f, 0.58f, 0.55f)), ["ShipFloor"] = ("ShipBurnt", new Color(0.42f, 0.42f, 0.43f)),
        };

        private static Material ShipMat(string name)
        {
            if (shipMats.TryGetValue(name, out var done)) return done;
            string dir = $"{Props}/crash", path = $"{dir}/M_{name}.mat"; Material m;
            Material Emit(Material e, Color c, Texture2D map = null) { e.EnableKeyword("_EMISSION"); e.SetColor("_EmissionColor", c); if (map != null) e.SetTexture("_EmissionMap", map); e.globalIlluminationFlags = MaterialGlobalIlluminationFlags.None; return e; }
            if (ShipTex.TryGetValue(name, out var t))
            {
                m = Lit(path, Tex($"{dir}/{t.set}_color.jpg"), Tex($"{dir}/{t.set}_normal.jpg"), 0.8f, false, t.tint);
                m.SetTexture("_MetallicGlossMap", Tex($"{dir}/{t.set}_metallic.png")); m.EnableKeyword("_METALLICSPECGLOSSMAP");
            }
            else if (AssetDatabase.LoadAssetAtPath<Material>($"Assets/Materials/Prototype/M_{name}.mat") is Material proto) m = proto;
            else switch (name)
            {
                case "EmissiveRed": m = Emit(Lit(path, null, null, 0.4f, false, new Color(0.6f, 0.04f, 0.03f)), new Color(9f, 0.5f, 0.3f)); break;
                default: throw new FileNotFoundException($"재질 없음: {name}");
            }
            EditorUtility.SetDirty(m); return shipMats[name] = m;
        }

        private static Dictionary<string, MeshRenderer> crashSource;
        private static Dictionary<string, MeshRenderer> CrashSource()
        {
            if (crashSource != null) return crashSource;
            string fbx = $"{Props}/crash/crash.fbx"; var mi = (ModelImporter)AssetImporter.GetAtPath(fbx); mi.importAnimation = false; mi.animationType = ModelImporterAnimationType.None; mi.materialImportMode = ModelImporterMaterialImportMode.ImportViaMaterialDescription; mi.SaveAndReimport();
            return crashSource = AssetDatabase.LoadAssetAtPath<GameObject>(fbx).GetComponentsInChildren<MeshRenderer>(true).ToDictionary(r => r.name);
        }

        /// <summary>FBX의 부품 하나를 parent 밑에 같은 자리(원점 = 회전축)로 만든다.</summary>
        private static Transform Part(string name, Transform parent, bool collide = true, string rename = null)
        {
            MeshRenderer from = CrashSource()[name]; var go = new GameObject(rename ?? name); go.transform.SetParent(parent, false); go.transform.position = from.transform.position;
            Mesh mesh = from.GetComponent<MeshFilter>().sharedMesh; go.AddComponent<MeshFilter>().sharedMesh = mesh;
            var r = go.AddComponent<MeshRenderer>(); r.sharedMaterials = from.sharedMaterials.Select(m => ShipMat(m.name.Split(' ')[0])).ToArray();
            if (collide) go.AddComponent<MeshCollider>().sharedMesh = mesh;
            return go.transform;
        }

        private static GameObject CrashPart(string name)
        {
            if (crashParts.TryGetValue(name, out var done)) return done;
            var root = new GameObject(name); Part(name, root.transform).localPosition = Vector3.zero;
            if (name.StartsWith("Debris")) root.GetComponentInChildren<MeshRenderer>().sharedMaterial.SetColor("_BaseColor", new Color(0.50f, 0.49f, 0.43f)); // 배 외판의 바랜 올리브색
            var prefab = PrefabUtility.SaveAsPrefabAsset(root, $"{Props}/crash/{name}.prefab"); UnityEngine.Object.DestroyImmediate(root); return crashParts[name] = prefab;
        }

        private static ShipController shipInScene;
        private static HabModule habInScene;

        /// <summary>
        /// 불시착 지점(LVL-0008): 개척함은 긴 고랑을 파고 미끄러져 바위 턱에 코를 박고 배를 깔고 누웠다. 왼쪽 뒤 수직 추진기가 고장 나 다시 뜨지 못한다. 거주 모듈은 등에 실려 있고,
        /// 비상 정착 프로토콜을 켜면 배 왼쪽, 흙 둑 바깥의 평지로 날아가 앉는다(region.json의 hab 자리). 현장의 물건은 TracePlacer가 site.json대로 놓는다.
        /// </summary>
        private static void PlaceCrash(Vector3 b0)
        {
            var ahead = new Vector3(info.crash[0], 0, info.crash[1]); var door = new Vector3(-ahead.z, 0, ahead.x); float yaw = Quaternion.LookRotation(-ahead).eulerAngles.y; // 배의 앞(+Y)은 Unity에서 -Z, 왼쪽(-X)은 +X
            ShipAssembler.BuildPrefab(); ShipDetail.Open = Array.Empty<string>(); ShipDetail.Apply(); var go = (GameObject)PrefabUtility.InstantiatePrefab(AssetDatabase.LoadAssetAtPath<GameObject>($"{ShipAssembler.Dir}/Ship.prefab")); go.transform.SetPositionAndRotation(b0, Quaternion.Euler(0, yaw, 0));
            Transform ship = go.transform; shipInScene = go.GetComponent<ShipController>(); habInScene = shipInScene.hab;
            Vector3 W(float x, float y, float z) => ship.TransformPoint(ShipAssembler.Local(x, y, z));
            shipInScene.SetSite(b0, yaw, Before); before = null; BowMound.Attach(shipInScene, UnityEngine.Object.FindFirstObjectByType<Terrain>(), new Vector2(b0.x, b0.z), new Vector2(info.crash[0], info.crash[1])); // 발은 파내기 전의 땅에 맞춘다. shipInScene.SetPose(0); // 배를 깔고 누운 추락 자세. 문들은 여는 순간 땅을 잰다
            var rnd = new System.Random(11); float R(float a, float b) => a + (float)rnd.NextDouble() * (b - a);
            void Put(string name, Vector3 at, float turn, float pitch, float roll, float sink)
            {
                var p = (GameObject)PrefabUtility.InstantiatePrefab(name is "crate" or "tank" ? ShipAssembler.KitProp(name) : CrashPart(name)); at.y = Ground(at.x, at.z) - sink; p.transform.SetPositionAndRotation(at, Quaternion.Euler(0, yaw + turn, 0) * Quaternion.Euler(pitch, 0, roll));
            }
            Smoke("Smoke Pod", W(-13.2f, -8.8f, 13.5f), 1.2f); Smoke("Smoke Drive", W(0, -31f, 12f), 1.2f);
            var hatch = shipInScene.side;
            // 거주 모듈이 내려앉을 자리는 문 쪽 평지, 문은 우주선을 본다. 네 발의 땅에 맞춰 살짝 기운다
            Vector3 h = info.At("hab"); float hy = Quaternion.LookRotation(h - ship.position).eulerAngles.y; var turnTo = Quaternion.Euler(0, hy, 0);
            Vector3[] f4 = habInScene.anchors.Select(t => { Vector3 w = h + turnTo * new Vector3(t.localPosition.x, 0, t.localPosition.z); w.y = Ground(w.x, w.z); return w; }).ToArray();
            Vector3 n = Vector3.Cross(f4[3] - f4[0], f4[2] - f4[1]).normalized; if (n.y < 0) n = -n;
            habInScene.landPosition = new Vector3(h.x, f4.Average(w => w.y) - 0.05f, h.z); habInScene.landRotation = Quaternion.FromToRotation(Vector3.up, n) * turnTo;
            Vector3 hr = habInScene.landPosition + habInScene.landRotation * habInScene.ramp.localPosition, ht = hr + turnTo * Vector3.back * 3.9f; habInScene.rampAngle = Mathf.Asin(Mathf.Clamp((hr.y - Ground(ht.x, ht.z)) / HabModule.RampReach, 0.15f, 0.7f)) * Mathf.Rad2Deg;
            Debug.Log($"[Region] 추락 자세 코 {info.pitch:F1}도 옆 {info.roll:F1}도, 거주 모듈 기울기 {Vector3.Angle(n, Vector3.up):F1}도, 발판 각 {habInScene.rampAngle:F1}도");
            VehicleAssembler.Park(shipInScene); foreach (Component c in new Component[] { shipInScene, hatch, habInScene }) PrefabUtility.RecordPrefabInstancePropertyModifications(c); // 프리팹을 새로 저장하면 적어 두지 않은 값이 씬에서 빠진다
        }

        private const float BellyUp = 4.6f; // 배 원점(다리 끝)에서 선체 아랫면까지
        internal static float Belly => info.belly;
        internal static Vector3 At(string site) => info.At(site);

        /// <summary>추락 고랑과 둑, 흙더미의 자리인가. 식물을 심지 않는다. 고랑은 배(u = 0)에서 날아온 쪽으로 slide[0]까지 이어지고 조금 휘었다(make_region.py의 drift와 같은 식).</summary>
        internal static bool Scar(float x, float z, float body = 0f)
        {
            if (info.slide == null || info.slide.Length < 2) return false; Vector3 b = info.At("base"); float dx = x - b.x, dz = z - b.z, t = -(dx * info.crash[0] + dz * info.crash[1]), v = dx * info.crash[1] - dz * info.crash[0]; if (t < -66f - body || t > info.slide[0] + 34f + body) return false;
            float q = Mathf.Clamp01((t - 30f) / 90f); v += 9f * q * q * (3f - 2f * q) * Mathf.Sin(Mathf.Clamp(t - 30f, 0f, 250f) / 80f); return Mathf.Abs(v) < 31f + body;
        }

        /// <summary>연기 한 덩이 재질. 연기, 먼지, 먼 연기 기둥이 함께 쓴다.</summary>
        internal static Material SmokeMat()
        {
            string texPath = $"{Props}/crash/Smoke.asset", matPath = $"{Props}/crash/M_Smoke.mat"; var mat = AssetDatabase.LoadAssetAtPath<Material>(matPath);
            if (mat == null)
            {
                const int n = 128; var t = new Texture2D(n, n, TextureFormat.RGBA32, true) { wrapMode = TextureWrapMode.Clamp };
                for (int y = 0; y < n; y++) for (int x = 0; x < n; x++)
                {
                    float r = new Vector2(x - 63.5f, y - 63.5f).magnitude / 63.5f, q = Mathf.PerlinNoise(x * 0.045f, y * 0.045f) * 0.65f + Mathf.PerlinNoise(x * 0.11f + 9, y * 0.11f) * 0.35f;
                    t.SetPixel(x, y, new Color(1, 1, 1, Mathf.Clamp01((1 - r) * 1.5f) * Mathf.Clamp01(q * 1.7f - 0.25f)));
                }
                t.Apply(); Save(t, texPath); mat = new Material(Shader.Find("Universal Render Pipeline/Particles/Unlit")); mat.SetTexture("_BaseMap", t); mat.SetFloat("_Surface", 1f); mat.SetFloat("_SrcBlend", (float)BlendMode.SrcAlpha); mat.SetFloat("_DstBlend", (float)BlendMode.OneMinusSrcAlpha); mat.SetFloat("_ZWrite", 0f);
                mat.SetOverrideTag("RenderType", "Transparent"); mat.EnableKeyword("_SURFACE_TYPE_TRANSPARENT"); mat.renderQueue = (int)RenderQueue.Transparent; Save(mat, matPath);
            }
            return mat;
        }

        internal static void Smoke(string name, Vector3 at, float size, Transform root = null)
        {
            Material mat = SmokeMat(); var ps = new GameObject(name).AddComponent<ParticleSystem>(); ps.transform.SetParent(root, false); ps.transform.SetPositionAndRotation(at, Quaternion.Euler(-90, 0, 0));
            var m = ps.main; m.startLifetime = new ParticleSystem.MinMaxCurve(9f, 14f); m.startSpeed = new ParticleSystem.MinMaxCurve(1.2f, 2.2f); m.startSize = new ParticleSystem.MinMaxCurve(size, size * 2f); m.startRotation = new ParticleSystem.MinMaxCurve(0, 6.28f); m.startColor = new ParticleSystem.MinMaxGradient(new Color(0.07f, 0.06f, 0.055f, 0.55f), new Color(0.17f, 0.15f, 0.135f, 0.45f)); m.simulationSpace = ParticleSystemSimulationSpace.World; m.maxParticles = 160; m.prewarm = true;
            var e = ps.emission; e.rateOverTime = 8f; var sh = ps.shape; sh.shapeType = ParticleSystemShapeType.Cone; sh.angle = 9f; sh.radius = size * 0.4f;
            var f = ps.forceOverLifetime; f.enabled = true; f.space = ParticleSystemSimulationSpace.World; f.x = 0.16f; f.y = 0.04f; f.z = 0.07f; // 바람
            var g = ps.sizeOverLifetime; g.enabled = true; g.size = new ParticleSystem.MinMaxCurve(1f, AnimationCurve.Linear(0, 0.5f, 1, 4.5f)); var ro = ps.rotationOverLifetime; ro.enabled = true; ro.z = new ParticleSystem.MinMaxCurve(-0.15f, 0.15f);
            var col = ps.colorOverLifetime; col.enabled = true; var gr = new Gradient(); gr.SetKeys(new[] { new GradientColorKey(Color.white, 0), new GradientColorKey(Color.white, 1) }, new[] { new GradientAlphaKey(0, 0), new GradientAlphaKey(1, 0.08f), new GradientAlphaKey(0.5f, 0.5f), new GradientAlphaKey(0, 1) }); col.color = gr;
            var rr = ps.GetComponent<ParticleSystemRenderer>(); rr.sharedMaterial = mat; rr.shadowCastingMode = ShadowCastingMode.Off; rr.maxParticleSize = 2f;
        }

        private static void CreatePlayer()
        {
            Transform ship = shipInScene.transform; Vector3 at = ship.TransformPoint(ShipAssembler.Local(0f, 18.68f, ShipAssembler.BridgeFloor + 0.08f)); // 함교 의자 뒤에서 깨어난다. 경고가 뜬 화면과 창밖을 본다
            Vector3 look = -ship.forward;
            var player = new GameObject("Player"); player.transform.SetPositionAndRotation(at, Quaternion.Euler(0, Quaternion.LookRotation(look).eulerAngles.y, 0));
            player.AddComponent<Interactor>();
            var c = player.AddComponent<CharacterController>(); c.height = 1.8f; c.radius = 0.35f; c.center = new Vector3(0, 0.9f, 0); c.stepOffset = 0.35f; c.slopeLimit = 48f;
            var pivot = new GameObject("CameraPivot") { tag = "MainCamera" }; pivot.transform.SetParent(player.transform, false); pivot.transform.localPosition = new Vector3(0, 1.65f, 0);
            SetupCamera(pivot.AddComponent<Camera>()); pivot.AddComponent<AudioListener>();
            var so = new SerializedObject(player.AddComponent<FirstPersonController>()); so.FindProperty("cameraPivot").objectReferenceValue = pivot.transform; so.ApplyModifiedPropertiesWithoutUndo(); PlayerKit.Add(player, PlayerKit.Arms.Owned); // 맨손으로 시작해 주운 것만 든다. 첫 무기는 StorySetup.FirstWeapon
        }

        internal static void SetupCamera(Camera cam)
        {
            cam.nearClipPlane = 0.03f; cam.farClipPlane = 4000f; cam.fieldOfView = 70f; cam.clearFlags = CameraClearFlags.Skybox;
            var d = cam.GetUniversalAdditionalCameraData(); d.renderPostProcessing = true; d.antialiasing = AntialiasingMode.SubpixelMorphologicalAntiAliasing; d.antialiasingQuality = AntialiasingQuality.High;
        }

        private static void CreateSky()
        {
            // Poly Haven 하늘(CC0)을 tools/world/make_sky.py로 외계 하늘로 바꾼 것. 사진 속 해 위치(u 0.5997, 고도 37.9도)에 맞춰 방향광을 둔다.
            float lon = (0.5f - 0.5997f) * 2f * Mathf.PI, el = 37.9f * Mathf.Deg2Rad;
            var toSun = new Vector3(Mathf.Cos(lon) * Mathf.Cos(el), Mathf.Sin(el), Mathf.Sin(lon) * Mathf.Cos(el));
            var sun = new GameObject("Sun").AddComponent<Light>(); sun.type = LightType.Directional; sun.color = new Color(1f, 0.95f, 0.87f); sun.intensity = 1.7f; sun.shadows = LightShadows.Soft; sun.shadowStrength = 0.95f;
            sun.transform.rotation = Quaternion.LookRotation(-toSun);
            Texture2D hdr = Tex("Assets/World/Sky/region01_sky.hdr");
            var sky = new Material(Shader.Find("Skybox/Panoramic")); sky.SetTexture("_MainTex", hdr); sky.SetFloat("_Mapping", 1f); sky.SetFloat("_Exposure", 1.15f); sky.SetColor("_Tint", new Color(0.5f, 0.5f, 0.5f, 0.5f));
            RenderSettings.skybox = Save(sky, $"{Root}/M_Sky.mat"); RenderSettings.sun = sun;
            const int n = 64; var cube = new Cubemap(n, TextureFormat.RGBAHalf, true); // 물과 금속에 비칠 하늘
            Vector3[] fw = { Vector3.right, Vector3.left, Vector3.up, Vector3.down, Vector3.forward, Vector3.back };
            Vector3[] rt = { Vector3.back, Vector3.forward, Vector3.right, Vector3.right, Vector3.right, Vector3.left };
            Vector3[] dn = { Vector3.down, Vector3.down, Vector3.forward, Vector3.back, Vector3.down, Vector3.down };
            for (int k = 0; k < 6; k++) for (int y = 0; y < n; y++) for (int x = 0; x < n; x++)
            {
                Vector3 v = (fw[k] + rt[k] * ((x + 0.5f) / n * 2 - 1) + dn[k] * ((y + 0.5f) / n * 2 - 1)).normalized;
                Color c = hdr.GetPixelBilinear(0.5f - Mathf.Atan2(v.z, v.x) / (2 * Mathf.PI), 0.5f + Mathf.Asin(v.y) / Mathf.PI);
                cube.SetPixel((CubemapFace)k, x, y, new Color(Mathf.Min(c.r, 12f), Mathf.Min(c.g, 12f), Mathf.Min(c.b, 12f), 1f));
            }
            cube.Apply(true); RenderSettings.defaultReflectionMode = DefaultReflectionMode.Custom; RenderSettings.customReflectionTexture = Save(cube, $"{Root}/SkyReflection.asset"); RenderSettings.reflectionIntensity = 0.8f;
            RenderSettings.ambientMode = AmbientMode.Trilight; RenderSettings.ambientSkyColor = new Color(0.52f, 0.51f, 0.50f).gamma; RenderSettings.ambientEquatorColor = new Color(0.48f, 0.45f, 0.41f).gamma; RenderSettings.ambientGroundColor = new Color(0.34f, 0.30f, 0.26f).gamma; // 블렌더 미리보기의 둘레 빛과 같은 밝기
            RenderSettings.fog = true; RenderSettings.fogMode = FogMode.ExponentialSquared; RenderSettings.fogDensity = 0.00055f; RenderSettings.fogColor = HazeColor;
        }

        private const float ViewExposure = 0.25f;
        private static void CreatePostProcessing()
        {
            var p = Save(ScriptableObject.CreateInstance<VolumeProfile>(), $"{Root}/Region01_Volume.asset");
            // 화면 색은 블렌더 미리보기와 같은 AgX로 낸다: 노출 -2 EV → Neutral → LUT(tools/world/make_view_lut.py가 앞 두 단계를 풀고 AgX를 입힌다)
            p.Add<Tonemapping>(true).mode.Override(TonemappingMode.Neutral);
            var b = p.Add<Bloom>(true); b.threshold.Override(1.2f); b.intensity.Override(0.25f); b.scatter.Override(0.65f);
            p.Add<ColorAdjustments>(true).postExposure.Override(-2f + ViewExposure);
            var lut = p.Add<ColorLookup>(true); lut.texture.Override(Tex("Assets/World/Sky/AgxView_lut.png")); lut.contribution.Override(1f);
            var v = p.Add<Vignette>(true); v.intensity.Override(0.2f); v.smoothness.Override(0.5f);
            foreach (var x in p.components) AssetDatabase.AddObjectToAsset(x, p);
            EditorUtility.SetDirty(p);
            var vol = new GameObject("Global Volume").AddComponent<Volume>(); vol.isGlobal = true; vol.sharedProfile = p;
        }

        // ---------- 확인용 스크린샷 ----------
        private static void Shots()
        {
            string dir = Environment.GetEnvironmentVariable("RPG_SHOTS"); if (string.IsNullOrEmpty(dir)) return;
            Directory.CreateDirectory(dir); DynamicGI.UpdateEnvironment();
            var cam = new GameObject("ShotCam").AddComponent<Camera>(); SetupCamera(cam);
            var hdr = new RenderTexture(1600, 900, 24, RenderTextureFormat.ARGBHalf, RenderTextureReadWrite.Linear); cam.targetTexture = hdr; // 8비트로 바로 그리면 밝은 빛이 1에서 잘린다
            var rt = new RenderTexture(1600, 900, 0, RenderTextureFormat.ARGB32, RenderTextureReadWrite.sRGB);
            Vector3 b0 = info.At("base"), relay = info.At("relay"), wreck = info.At("wreck");
            string[] names = (Environment.GetEnvironmentVariable("RPG_SHOT_ONLY") ?? "").Split(new[] { ',' }, StringSplitOptions.RemoveEmptyEntries); float[] rd = Floats("roads");
            Vector3 Road(int line, float t) { int at = 1; for (int i = 0; i < line; i++) at += 1 + (int)rd[at] * 4; int k = at + 1 + Mathf.RoundToInt(t * ((int)rd[at] - 1)) * 4; return new Vector3(rd[k], Ground(rd[k], rd[k + 1]), rd[k + 1]); }
            void Follow(string name, int line, float t) { Vector3 p = Road(line, t), q = Road(line, Mathf.Min(1f, t + 0.12f)); Shot(name, p.x, p.z, 1.65f, q + Vector3.up * 4f); }
            void Shot(string name, float x, float z, float up, Vector3 look)
            {
                if (names.Length > 0 && !names.Contains(name)) return; cam.transform.position = new Vector3(x, Ground(x, z) + up, z); cam.transform.LookAt(look);
                for (int i = 0; i < 4; i++) cam.Render(); // 지형 LOD와 풀이 자리 잡게 몇 번 그린다
                Graphics.Blit(hdr, rt); var old = RenderTexture.active; RenderTexture.active = rt; var t = new Texture2D(1600, 900, TextureFormat.RGB24, false); t.ReadPixels(new Rect(0, 0, 1600, 900), 0, 0); RenderTexture.active = old;
                File.WriteAllBytes($"{dir}/{name}.jpg", t.EncodeToJPG(90)); Debug.Log($"[Region] 스크린샷 {name}");
            }
            foreach (var ps in UnityEngine.Object.FindObjectsByType<ParticleSystem>(FindObjectsSortMode.None)) ps.Simulate(14f, true, true); // 연기가 피어오른 상태로 찍는다
            Transform ship = shipInScene.transform; HabModule hab = habInScene; ShipRig rig = shipInScene.rig; Vector3 S(float x, float y, float z) => ship.TransformPoint(ShipAssembler.Local(x, y, z));
            Vector3 jungle = info.At("jungle") + Vector3.up * 25; const float FL = ShipAssembler.LowerFloor, FU = ShipAssembler.UpperFloor, FS = ShipAssembler.SternFloor, FB = ShipAssembler.BridgeFloor, E = 1.65f;
            Vector3 OnGround(Vector3 p) { p.y = Ground(p.x, p.z) + E; return p; }
            void Free(string name, Vector3 from, Vector3 look) => Shot(name, from.x, from.z, from.y - Ground(from.x, from.z), look);
            string only = Environment.GetEnvironmentVariable("RPG_SHOT_SET") ?? "all"; bool Want(string set) => only == "all" || only.Contains(set);
            if (Want("match")) // 블렌더 미리보기(view.py)와 같은 카메라: 그림체가 같은지 나란히 본다
            {
                cam.fieldOfView = 2f * Mathf.Atan(36f * 9f / 16f / 2f / 24f) * Mathf.Rad2Deg;
                void M(string n, Vector3 a, Vector3 b) => Free(n, S(a.x, a.y, a.z), S(b.x, b.y, b.z));
                M("u_e1", new Vector3(-60, 52, 20), new Vector3(0, 0, 8)); M("u_e3", new Vector3(-60, 0, 7), new Vector3(0, 0, 9)); M("u_e8", new Vector3(0, 34, 1.6f), new Vector3(0, 0, 6)); M("u_e9", new Vector3(12, 34, 26), new Vector3(0, 17, 18));
                shipInScene.SetPose(1);
                M("u_i1", new Vector3(0, 16.4f, 19 + E), new Vector3(0, 22, 19.6f)); M("u_i2", new Vector3(.3f, 20.6f, 19 + E), new Vector3(0, 15, 20)); M("u_i3", new Vector3(-3.2f, 18.3f, FU + E), new Vector3(1.5f, 16, 10.2f)); M("u_i4", new Vector3(-3.2f, 19.3f, FU + E), new Vector3(1.5f, 21.3f, 10.2f));
                M("u_i5", new Vector3(-.5f, 15, FU + E), new Vector3(1.5f, 11, 10.2f)); M("u_i6", new Vector3(-1, 9.6f, FU + E), new Vector3(.6f, -9, 7)); M("u_i7", new Vector3(-2.2f, -9.4f, FL + E), new Vector3(1, 6, 7.4f)); M("u_i8", new Vector3(0, 16.6f, FL + E), new Vector3(0, 10.6f, 6.6f));
                M("u_i9", new Vector3(.6f, -11.2f, FS + E), new Vector3(0, -16, 9.4f)); M("u_ia", new Vector3(0, -20, FS + E), new Vector3(.6f, -26, 7.8f)); M("u_ib", new Vector3(0, -12, E), new Vector3(0, 2, 4.4f)); M("u_ic", new Vector3(0, 5, 14.2f + 2.44f + E), new Vector3(0, -6, 17.4f));
                shipInScene.SetPose(0); cam.fieldOfView = 70f;
            }
            Vector3 dockPos = hab.transform.position; Quaternion dockRot = hab.transform.rotation; Vector3 land = hab.landPosition, away = Vector3.ProjectOnPlane(land - ship.position, Vector3.up).normalized;
            if (Want("play"))
            {
                Free("1_wake", S(0, 18.68f, FB + E), S(0, 24f, FB + 1.2f)); shipInScene.SetPose(1); Free("5_hatch", S(0, 5.5f, FL + E), S(0, -3f, 2f)); Free("6_under", OnGround(S(-3f, 9f, 0)), jungle);
                Free("7_ship", OnGround(S(-52f, 44f, 0)), S(0, 0, 9f)); Free("8_rear", OnGround(S(44f, -52f, 0)), S(0, -4f, 9f)); rig.SetTestPose(8.2f); Free("9_test", OnGround(S(-30f, 34f, 0)), S(0, 6f, 11f)); rig.SetTestPose(0f);
                hab.ResetState(false); hab.SetPose(1, 1, 1); Free("a_hab", OnGround(land + away * 17f + Vector3.Cross(Vector3.up, away) * 14f), Vector3.Lerp(land + Vector3.up * 3f, S(0, 0, 8f), 0.35f)); Free("b_habfront", OnGround(land + hab.landRotation * new Vector3(3f, 0, -14f)), land + Vector3.up * 2.4f); Free("c_habin", land + hab.landRotation * new Vector3(0, 2.44f + E, -4.4f), land + hab.landRotation * new Vector3(0, 3.2f, 6f));
                hab.transform.SetPositionAndRotation(dockPos, dockRot); hab.ResetState(true); shipInScene.SetPose(0);
            }
            if (Want("deck")) // 격납고 배치, 에어록, 꾸민 방, 운전석
            {
                Free("k1_deck", S(0, 9.8f, FU + E), S(0, -6f, 6.2f)); Free("k2_rear", S(1.5f, -9.6f, FL + E), S(-.5f, 6f, 7.2f)); Free("k3_left", S(-2.5f, 3.5f, FL + E), S(-4.6f, -6f, 6.5f)); Free("k4_right", S(2.4f, 3.5f, FL + E), S(4.6f, -6f, 6.5f));
                Free("k5_lock", S(4.1f, 17.2f, FU + E), S(8f, 17.1f, 10.4f)); Free("k6_mess", S(2.6f, 14.7f, FU + E), S(-2f, 11.4f, 10.2f)); Free("k7_shop", S(2.4f, 14.6f, FL + E), S(-2.4f, 11.2f, 6.6f)); Free("k8_store", S(-2.6f, 16.2f, FL + E), S(2f, 19.6f, 6.6f));
                foreach (var v in UnityEngine.Object.FindObjectsByType<VehicleController>(FindObjectsSortMode.None)) Free("s_" + v.name, v.seat.position, v.seat.position + v.transform.forward * 5f - Vector3.up * .8f);
                shipInScene.SetPose(1); shipInScene.side.SetPose(1, 1); Free("m1_ramp", OnGround(S(7f, -19f, 0)), S(0, -3f, 4.5f)); Free("m2_side", OnGround(S(19f, 25f, 0)), S(8f, 17f, 5f)); shipInScene.side.SetPose(0, 0); shipInScene.SetPose(0);
            }
            if (Want("world"))
            {
                Shot("d_jungle", info.At("jungle").x - info.door[0] * 160, info.At("jungle").z - info.door[1] * 160, 1.65f, jungle); Follow("e_valley", 1, 0.5f); if (GameObject.Find(WreckPlacer.NearName) is GameObject near) { Vector3 c = near.transform.Find(WreckPlacer.NearMain).position; for (int i = 0; i < 4; i++) { Vector3 p = OnGround(c + Quaternion.Euler(0f, 45f + 90f * i, 0f) * Vector3.forward * (i < 2 ? 24f : 32f)); p.y = Mathf.Max(p.y, c.y + (i < 2 ? 1.65f : 12f)); Free("f_wreck" + (i + 1), p, c + Vector3.up); } }
                Shot("g_lake", wreck.x, wreck.z, 1.65f, new Vector3((info.lake[0] + info.lake[2]) / 2, info.water + 10, info.lake[3])); Shot("h_aerial", b0.x - info.door[0] * 140 + info.crash[0] * 70, b0.z - info.door[1] * 140 + info.crash[1] * 70, 80f, b0);
            }
            if (Want("wreck")) // 추락 잔해가 놓인 양옆
            {
                Free("w1_left", OnGround(S(-20f, 30f, 0)), S(-32f, -10f, 1f)); Free("w2_right", OnGround(S(20f, 30f, 0)), S(32f, -10f, 1f)); Free("w3_back", OnGround(S(-42f, -34f, 0)), S(-26f, 4f, 2f)); Follow("w4_road", 1, .3f); Follow("w5_road", 0, .5f);
            }
            if (Want("wild")) // 새로 놓은 것들: 정글, 황무지, 군체, 광맥, 배 안의 크루
            {
                Vector3 nest = info.At("nest"), spire = info.At("spire"), wing = info.At("wreck"), mine = info.At("mine"); Vector3 Low(float x, float z, float up = 3f) => new Vector3(x, Ground(x, z) + up, z);
                Shot("x1_jungle", 290f, 290f, E, Low(275f, 253f)); Shot("x2_jungle", 302f, 164f, E, Low(274f, 136f)); Shot("x3_jungle", 326f, 220f, E, Low(295f, 197f)); Follow("x4_waste", 0, .3f); Follow("x4_waste_flat", 0, .1f); Follow("x4_waste_gate", 5, .6f); Follow("x5_waste", 4, .45f);
                Shot("x6_spire", spire.x - 52f, spire.z - 46f, E, spire + Vector3.up * 9f); Shot("x7_nest", nest.x - 33f, nest.z - 19f, E, nest + Vector3.up * 2f); Shot("x8_far", spire.x - 283f, spire.z - 283f, E, spire + Vector3.up * 12f); Shot("x9_shore", wing.x - 60f, wing.z + 40f, E, Low(1200f, 1500f, 0f));
                void Trunk(string n, string kind, float away, float up) // 나무 바로 앞: 껍질을 본다
                {
                    TreePrototype[] kinds = data.treePrototypes; int k = Array.FindIndex(kinds, p => p.prefab != null && p.prefab.name == kind); if (k < 0) { Debug.LogWarning($"[Region] 사진 {n}: {kind} 없음"); return; } var near = data.treeInstances.Where(t => t.prototypeIndex == k).OrderBy(t => (new Vector2(t.position.x, t.position.z) * info.size - new Vector2(290f, 230f)).sqrMagnitude).ToArray(); if (near.Length == 0) return;
                    float x = near[0].position.x * info.size, z = near[0].position.z * info.size; Shot(n, x - away * .5f, z + away * .87f, E, new Vector3(x, Ground(x, z) + up, z));
                }
                Trunk("t1_buttress", "tree_buttress", 7f, 2.6f); Trunk("t2_buttress_near", "tree_buttress", 4.2f, 1.6f); Trunk("t3_fern", "tree_fern", 2.6f, 1.6f); Trunk("t4_paddle", "tree_paddle", 2.6f, 1.2f);
                if (GameObject.Find("lost_pod_wreck") is GameObject pod) { Vector3 at = pod.transform.position, p = at + pod.transform.forward * 9f + pod.transform.right * 3.6f; Shot("y6_pod", p.x, p.z, E, at + Vector3.up); }
                Shot("y1_vein", mine.x + 2f, mine.z - 6f, E, new Vector3(mine.x - 15f, mine.y - 1f, mine.z + 10f)); shipInScene.SetPose(1); Free("z1_cryo", S(-1.4f, 19.35f, FU + E), S(.8f, 21.2f, 10.7f)); Free("z2_crew", S(1.25f, 19.5f, FU + E), S(1.25f, 21f, 10.75f)); Free("z3_warn", S(1.9f, 19.5f, FU + E), S(2.5f, 21f, 10.6f)); shipInScene.SetPose(0);
            }
            if (Want("crash")) // 추락 현장: Blender 확인 그림(tools/world/crash_site.py)과 같은 카메라
            {
                Vector3 G(float u, float v, float up) { var p = new Vector3(b0.x + info.crash[0] * u + info.crash[1] * v, 0, b0.z + info.crash[1] * u - info.crash[0] * v); p.y = Ground(p.x, p.z) + up; return p; }
                Free("c1_hero", G(52, -60, 14), S(0, 0, 7)); Free("c2_air", new Vector3(G(-205, 165, 0).x, b0.y + 120, G(-205, 165, 0).z), G(-112, 0, 0)); Free("c3_door", G(27, 33, E), S(3, -4, 7)); Free("c4_nose", G(63, -25, E), S(0, 24, 8.5f)); Free("c5_rear", G(-128, 3, E), S(0, -20, 9)); Free("c6_impact", G(-285, 22, 7), G(-150, 0, 1));
            }
            if (Want("belly")) // 배 속에 땅이 올라오지 않는지, 배 밑과 일어선 자리가 어떻게 보이는지
            {
                shipInScene.SetPose(0); Free("n1_armory", S(.9f, 17.4f, FL + E), S(-.2f, 19f, FL + .7f)); Free("n2_store", S(-2.6f, 11.2f, FL + E), S(1.5f, 16.8f, FL)); Free("n3_deck", S(0, 9.6f, FL + E), S(0, -5f, FL)); Free("n4_stern", S(0, -11.4f, FS + E), S(.6f, -19f, FS)); Free("n5_farm", S(0, -20f, FS + E), S(0, -25.6f, FS));
                Free("n6_bow", OnGround(S(-13f, 27f, 0)), S(0, 17f, 6.4f)); Free("n7_side", OnGround(S(-17f, 2f, 0)), S(-5f, 8f, 6.2f)); shipInScene.SetGear(1f); Free("n8_stand", OnGround(S(-30f, 34f, 0)), S(0, 4f, 7f)); Free("n9_print", OnGround(S(-10f, 14f, 0)), S(1f, 12f, 0f)); shipInScene.SetGear(0f);
            }
            if (Want("flora")) // 식물을 한 종씩 하늘에 늘어놓는다: 재질이 빠지거나 자홍색인 것을 찾는다
            {
                string[] all = AssetDatabase.FindAssets("t:Prefab", new[] { $"{WeaponAssembler.Gear}/flora" }).Select(AssetDatabase.GUIDToAssetPath).OrderBy(p => p).ToArray(); int bad = 0;
                foreach (string p in all) foreach (Renderer r in AssetDatabase.LoadAssetAtPath<GameObject>(p).GetComponentsInChildren<Renderer>(true)) if (r.sharedMaterials.Length == 0 || r.sharedMaterials.Any(m => m == null || m.shader == null || !m.shader.isSupported || m.shader.name.Contains("Error") || m.GetTexture("_BaseMap") == null)) { bad++; Debug.LogWarning($"[Region] 식물 재질 빠짐: {p} {r.name}"); }
                Debug.Log($"[Region] 식물 재질 확인: 프리팹 {all.Length}, 빠진 렌더러 {bad}");
                for (int page = 0; page * 12 < all.Length; page++)
                {
                    var set = new GameObject("Flora Page").transform; Vector3 o = b0 + Vector3.up * 120f;
                    for (int i = page * 12; i < Mathf.Min(all.Length, page * 12 + 12); i++) { var g = (GameObject)PrefabUtility.InstantiatePrefab(AssetDatabase.LoadAssetAtPath<GameObject>(all[i]), set); Bounds b = WeaponAssembler.BoundsOf(g.transform, null); float k = 2.6f / Mathf.Max(b.size.x, b.size.y, b.size.z); g.transform.localScale *= k; g.transform.position = o + new Vector3((i % 12 % 6 - 2.5f) * 3f, i % 12 < 6 ? 1.7f : -1.7f, 0f) - (b.center - g.transform.position) * k; if (g.TryGetComponent(out LODGroup l)) l.ForceLOD(0); }
                    Debug.Log($"[Region] 식물 {page}쪽: {string.Join(", ", all.Skip(page * 12).Take(12).Select(Path.GetFileNameWithoutExtension))}"); Free($"fl{page}", o + new Vector3(0f, 0f, -9f), o); UnityEngine.Object.DestroyImmediate(set.gameObject);
                }
            }
            if (Want("video")) Walkthrough(cam, dir, S, jungle);
            UnityEngine.Object.DestroyImmediate(cam.gameObject);
        }

        /// <summary>영상(25fps): 함교에서 깨어나 → 승강기로 내려와 → 식당과 격납고를 지나 계단을 내려가 → 램프로 밖에 나가 돌아서면 외부 장비가 점검되고 거주 모듈이 날아와 앉는다.</summary>
        private static void Walkthrough(Camera cam, string dir, Func<float, float, float, Vector3> S, Vector3 jungle)
        {
            const int W = 1280, H = 720; const float dt = 0.04f, E = 1.65f, Speed = 2.7f; const float FL = ShipAssembler.LowerFloor, FU = ShipAssembler.UpperFloor, FB = ShipAssembler.BridgeFloor;
            var hdr = new RenderTexture(W, H, 24, RenderTextureFormat.ARGBHalf, RenderTextureReadWrite.Linear); var rt = new RenderTexture(W, H, 0, RenderTextureFormat.ARGB32, RenderTextureReadWrite.sRGB); var frame = new Texture2D(W, H, TextureFormat.RGB24, false); cam.targetTexture = hdr; Directory.CreateDirectory($"{dir}/v_start"); int count = 0;
            var smokes = UnityEngine.Object.FindObjectsByType<ParticleSystem>(FindObjectsSortMode.None); var doors = shipInScene.GetComponentsInChildren<ShipDoor>(); var lift = shipInScene.GetComponentInChildren<ShipLift>(); Quaternion look = Quaternion.LookRotation(S(0, 24f, FB + 1.2f) - S(0, 18.68f, FB + E));
            void Frame(Vector3 pos, Vector3 target, float turn = 0.07f)
            {
                foreach (var ps in smokes) ps.Simulate(dt, true, false);
                shipInScene.Tick(dt, true); lift.Tick(dt);
                foreach (var d in doors) { float p = Mathf.MoveTowards(d.Phase, (d.transform.position + Vector3.up * E - pos).magnitude < d.reach + 0.4f ? 1f : 0f, dt / d.seconds); if (p != d.Phase) d.SetPose(p); }
                look = Quaternion.LookRotation(Quaternion.Slerp(look, Quaternion.LookRotation(target - pos), turn) * Vector3.forward); cam.transform.SetPositionAndRotation(pos, look); cam.Render(); Graphics.Blit(hdr, rt);
                var old = RenderTexture.active; RenderTexture.active = rt; frame.ReadPixels(new Rect(0, 0, W, H), 0, 0); RenderTexture.active = old; File.WriteAllBytes($"{dir}/v_start/{count++:D4}.jpg", frame.EncodeToJPG(90));
            }
            void Go(Vector3[] path, Vector3? lookAt = null)
            {
                for (int k = 1; k < path.Length; k++)
                {
                    float len = Vector3.Distance(path[k - 1], path[k]); int n = Mathf.Max(1, Mathf.RoundToInt(len / (Speed * dt)));
                    for (int i = 0; i < n; i++) { Vector3 pos = Vector3.Lerp(path[k - 1], path[k], (i + 1f) / n), next = i > n * 0.6f && k + 1 < path.Length ? path[k + 1] : path[k]; if ((next - pos).magnitude < 0.8f) next = pos + look * Vector3.forward * 3f; Vector3 d = next - pos; d.y *= 0.5f; Frame(pos, lookAt ?? pos + d.normalized * 5f); }
                }
            }
            Vector3 bridge = S(0, 18.68f, FB + E), deck = S(0, 17f, FB + E);
            for (int i = 0; i < 60; i++) Frame(bridge, S(0, 24f, FB + 1.2f));
            for (int i = 0; i < 25; i++) Frame(bridge, S(0, 12f, FB + 1.4f), 0.1f);
            Go(new[] { bridge, deck }, S(0, 10f, FB + 1.4f)); lift.Toggle();
            for (int i = 0; i < 15 || lift.Moving; i++) Frame(lift.transform.position + Vector3.up * E, S(0, 10f, 0) + Vector3.up * lift.transform.localPosition.y + Vector3.up * 1.3f);
            Vector3 low = lift.transform.position + Vector3.up * E;
            Go(new[] { low, S(0, 15.4f, FU + E), S(0, 12.6f, FU + E), S(0, 9.8f, FU + E) });
            for (int i = 0; i < 45; i++) Frame(S(0, 9.8f, FU + E), S(0.5f, -6f, FL + 0.6f)); // 격납고를 내려다본다
            shipInScene.ToggleDoor();
            for (int i = 0; i < 70; i++) Frame(S(0, 9.8f, FU + E), S(0, -1f, FL - 1f));
            Go(new[] { S(0, 9.8f, FU + E), S(-3.2f, 9.7f, FU + E), S(-3.2f, 8.9f, FU + E), S(-3.2f, 4.5f, FL + E), S(-3.0f, 3.7f, FL + E), S(-1.2f, 3.9f, FL + E), S(0, 3.4f, FL + E), S(0, 2.8f, FL + E) });
            Vector3 G(float x, float y) { Vector3 p = S(x, y, 0); p.y = Ground(p.x, p.z) + E; return p; }
            Go(new[] { S(0, 2.8f, FL + E), G(0, -5.6f), G(0, -10f), G(-9f, -19f), G(-23f, -25f) });
            for (int i = 0; i < 60; i++) Frame(G(-23f, -25f), jungle);
            shipInScene.rig.StartTest(); for (int i = 0; i < 150; i++) Frame(G(-23f, -25f), S(0, 4f, 11f));
            shipInScene.StartDeploy(); HabModule hab = habInScene;
            for (int i = 0; i < 500; i++) Frame(G(-23f, -25f), hab.transform.position + Vector3.up * 2.5f, 0.09f);
            Debug.Log($"[Region] 영상 {count}장");
        }
    }
}
