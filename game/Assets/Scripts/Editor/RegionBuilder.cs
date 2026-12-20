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
        private static readonly string[] Layers = { "Ground037", "Ground067", "Rock030", "Snow006", "Gravel022", "Ground048" };
        private static readonly Vector4[] LayerTint = { new Vector4(0.70f, 0.68f, 0.52f, 1f), new Vector4(0.80f, 0.82f, 0.84f, 1f), Vector4.one, Vector4.one, new Vector4(0.80f, 0.80f, 0.78f, 1f), new Vector4(1f, 0.42f, 0.48f, 1f) };
        private static readonly float[] LayerTile = { 3.5f, 4f, 9f, 6f, 3f, 5f };
        private static readonly Color HazeColor = new Color(0.60f, 0.66f, 0.71f);

        [Serializable]
        private class Region
        {
            public float size, hmax, water; public int heightRes, splatRes; public float[] lake; public Site[] sites;
            public Vector3 At(string n) { Site s = sites.First(q => q.name == n); return new Vector3(s.x, Ground(s.x, s.z), s.z); }
        }

        [Serializable]
        private class Site { public string name; public float x, z; }

        private static Region info;
        private static TerrainData data;

        [MenuItem("RPG/첫 지역 만들기")]
        public static void Build()
        {
            info = JsonUtility.FromJson<Region>(File.ReadAllText($"{Root}/Source~/region.json"));
            var scene = EditorSceneManager.NewScene(NewSceneSetup.EmptyScene, NewSceneMode.Single);
            ImportTextures();
            CreateSky();
            CreateTerrain();
            CreateWater();
            PlaceLandmarks();
            CreatePlayer();
            CreatePostProcessing();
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
            catch (Exception e) { Debug.LogException(e); EditorApplication.Exit(1); }
        }

        // ---------- 재질 ----------
        private static void ImportTextures()
        {
            foreach (string path in AssetDatabase.FindAssets("t:Texture2D", new[] { "Assets/World" }).Select(AssetDatabase.GUIDToAssetPath))
            {
                if (!(AssetImporter.GetAtPath(path) is TextureImporter ti)) continue;
                if (path.EndsWith(".hdr"))
                {
                    if (ti.maxTextureSize == 4096 && ti.isReadable) continue;
                    ti.maxTextureSize = 4096; ti.isReadable = true; ti.mipmapEnabled = false; ti.textureCompression = TextureImporterCompression.CompressedHQ; ti.wrapModeV = TextureWrapMode.Clamp; ti.SaveAndReimport(); continue;
                }
                if ((path.Contains("twig_color") || path.Contains("board_color")) && !ti.mipMapsPreserveCoverage) { ti.mipMapsPreserveCoverage = true; ti.alphaTestReferenceValue = 0.4f; ti.alphaIsTransparency = true; ti.SaveAndReimport(); }
                bool normal = path.Contains("_normal"), metal = path.Contains("_metallic");
                var type = normal ? TextureImporterType.NormalMap : TextureImporterType.Default;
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

        private static GameObject PropPrefab(string name, float[] lod, bool doubleSided, Action<GameObject, Bounds> addCollider)
        {
            string dir = $"{Props}/{name}", fbx = $"{dir}/{name}.fbx";
            var mi = (ModelImporter)AssetImporter.GetAtPath(fbx);
            mi.bakeAxisConversion = false; mi.materialImportMode = ModelImporterMaterialImportMode.None; mi.importAnimation = false;
            mi.animationType = ModelImporterAnimationType.None; mi.isReadable = false; mi.SaveAndReimport();

            var mat = new Material(Shader.Find("Universal Render Pipeline/Lit")) { enableInstancing = true };
            mat.SetTexture("_BaseMap", Tex($"{dir}/{name}_color.png"));
            mat.SetTexture("_BumpMap", Tex($"{dir}/{name}_normal.png")); mat.EnableKeyword("_NORMALMAP");
            mat.SetTexture("_MetallicGlossMap", Tex($"{dir}/{name}_metallic.png")); mat.EnableKeyword("_METALLICSPECGLOSSMAP");
            mat.SetFloat("_Smoothness", doubleSided ? 0.35f : 0.8f);
            if (name == "boulder") mat.SetColor("_BaseColor", new Color(0.58f, 0.57f, 0.54f));
            if (doubleSided) { mat.SetFloat("_Cull", 0f); mat.doubleSidedGI = true; }
            Save(mat, $"{dir}/M_{name}.mat");

            var root = new GameObject(name);
            var meshes = AssetDatabase.LoadAllAssetsAtPath(fbx).OfType<Mesh>().OrderBy(m => m.name).ToArray();
            var lods = new LOD[3];
            for (int i = 0; i < 3; i++)
            {
                var part = new GameObject($"LOD{i}");
                part.transform.SetParent(root.transform, false);
                part.AddComponent<MeshFilter>().sharedMesh = meshes.First(m => m.name.EndsWith($"LOD{i}"));
                var r = part.AddComponent<MeshRenderer>(); r.sharedMaterial = mat;
                lods[i] = new LOD(lod[i], new Renderer[] { r });
            }
            var group = root.AddComponent<LODGroup>(); group.SetLODs(lods); group.RecalculateBounds();
            Bounds b = meshes.First(m => m.name.EndsWith("LOD0")).bounds;
            addCollider(root, b);
            var prefab = PrefabUtility.SaveAsPrefabAsset(root, $"{dir}/{name}.prefab");
            UnityEngine.Object.DestroyImmediate(root);
            Debug.Log($"[Region] 물건 {name}: 크기 {b.size}, 바닥 {b.min.y:F2}");
            return prefab;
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
            data.SetHeights(0, 0, h);
            Save(data, $"{Root}/Region01_Terrain.asset");

            data.terrainLayers = Layers.Select((name, i) => Save(new TerrainLayer
            {
                diffuseTexture = Tex($"Assets/World/Ground/{name}_color.jpg"), normalMapTexture = Tex($"Assets/World/Ground/{name}_normal.jpg"),
                tileSize = Vector2.one * LayerTile[i], smoothness = i == 3 ? 0.35f : 0.1f, metallic = 0f, normalScale = 1.1f,
                diffuseRemapMax = LayerTint[i] // 마지막(5)은 외계 종족이 물들인 땅
            }, $"Assets/World/Ground/{(i == 5 ? "Blight" : name)}.terrainlayer")).ToArray();

            int s = info.splatRes, L = Layers.Length;
            byte[] sp = File.ReadAllBytes($"{Root}/Source~/splat.bin");
            var w = new float[s, s, L];
            for (int z = 0, k = 0; z < s; z++) for (int x = 0; x < s; x++)
            {
                float sum = 0f; for (int i = 0; i < L; i++) sum += sp[k + i];
                for (int i = 0; i < L; i++, k++) w[z, x, i] = sum > 0 ? sp[k] / sum : (i == 0 ? 1f : 0f);
            }
            data.SetAlphamaps(0, 0, w);

            // 나무와 바위
            var firA = FirPrefab("a"); var firC = FirPrefab("c");
            var rock = PropPrefab("boulder", new[] { 0.25f, 0.08f, 0.008f }, false, (go, b) =>
            { var c = go.AddComponent<CapsuleCollider>(); c.radius = b.extents.x * 0.8f; c.height = b.size.y; c.center = b.center; });
            data.treePrototypes = new[] { new TreePrototype { prefab = firA }, new TreePrototype { prefab = rock }, new TreePrototype { prefab = firC } };
            var inst = new List<TreeInstance>();
            foreach (var (file, proto) in new[] { ("trees", 0), ("rocks", 1) })
            {
                float[] f = Floats(file);
                for (int i = 0; i < f.Length; i += 4)
                    inst.Add(new TreeInstance { prototypeIndex = proto == 0 && (i / 4) % 9 > 3 ? 2 : proto, position = new Vector3(f[i] / info.size, 0, f[i + 1] / info.size), widthScale = f[i + 2], heightScale = f[i + 2], rotation = f[i + 3] * Mathf.Deg2Rad, color = Color.white, lightmapColor = Color.white });
            }
            data.SetTreeInstances(inst.ToArray(), true);

            // 풀
            var grass = GrassPrefab();
            data.SetDetailScatterMode(DetailScatterMode.InstanceCountMode);
            data.detailPrototypes = new[] { new DetailPrototype { usePrototypeMesh = true, useInstancing = true, prototype = grass, renderMode = DetailRenderMode.VertexLit, minWidth = 0.8f, maxWidth = 1.5f, minHeight = 0.6f, maxHeight = 1.35f, noiseSpread = 0.2f, healthyColor = Color.white, dryColor = Color.white, alignToGround = 0.6f, density = 1f } };
            int d = data.detailResolution; var map = new int[d, d]; var rnd = new System.Random(3);
            for (int z = 0; z < d; z++) for (int x = 0; x < d; x++)
            {
                float g = w[z * s / d, x * s / d, 0];
                if (g > 0.5f && rnd.NextDouble() < g) map[z, x] = 3 + rnd.Next(5);
            }
            data.SetDetailLayer(0, 0, 0, map);

            var go = Terrain.CreateTerrainGameObject(data); go.name = "Region01 Terrain";
            var t = go.GetComponent<Terrain>();
            t.materialTemplate = Save(new Material(Shader.Find("Universal Render Pipeline/Terrain/Lit")) { enableInstancing = true }, $"{Root}/M_Terrain.mat");
            t.drawInstanced = true; t.heightmapPixelError = 2f; t.basemapDistance = 900f;
            t.treeDistance = 2500f; t.treeMaximumFullLODCount = 100000; t.detailObjectDistance = 110f; t.detailObjectDensity = 1f;
            t.shadowCastingMode = ShadowCastingMode.TwoSided;
            Debug.Log($"[Region] 지형: 나무·바위 {data.treeInstanceCount}, 풀 해상도 {d}");
        }

        private static float[] Floats(string name)
        {
            byte[] b = File.ReadAllBytes($"{Root}/Source~/{name}.bin"); var f = new float[b.Length / 4];
            Buffer.BlockCopy(b, 0, f, 0, b.Length); return f;
        }

        private static float Ground(float x, float z) => data.GetInterpolatedHeight(x / info.size, z / info.size);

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
            var mat = new Material(Shader.Find("Universal Render Pipeline/Lit")) { enableInstancing = true };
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
                m.SetFloat("_Surface", 1f); m.SetFloat("_Blend", 0f); m.SetOverrideTag("RenderType", "Transparent"); m.renderQueue = (int)RenderQueue.Transparent;
                m.SetFloat("_SrcBlend", (float)BlendMode.SrcAlpha); m.SetFloat("_DstBlend", (float)BlendMode.OneMinusSrcAlpha); m.SetFloat("_ZWrite", 0f); m.EnableKeyword("_SURFACE_TYPE_TRANSPARENT");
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
            void Mesh0(GameObject go, Bounds b) { foreach (var mf in go.GetComponentsInChildren<MeshFilter>()) if (mf.name == "LOD1") go.AddComponent<MeshCollider>().sharedMesh = mf.sharedMesh; }
            var spire = PropPrefab("hive_spire", new[] { 0.5f, 0.2f, 0.001f }, false, Mesh0);
            void Put(GameObject prefab, float x, float z, float yaw, float scale)
            {
                var go = (GameObject)PrefabUtility.InstantiatePrefab(prefab); go.transform.SetPositionAndRotation(new Vector3(x, Ground(x, z), z), Quaternion.Euler(0, yaw, 0)); go.transform.localScale = Vector3.one * scale;
            }
            Vector3 b0 = info.At("base"), sp = info.At("spire");
            PlaceHab(b0.x - 16, b0.z + 4, 340, true); PlaceHab(b0.x + 7, b0.z + 17, 10, false); PlaceHab(b0.x + 23, b0.z - 8, 70, false);
            Put(spire, sp.x, sp.z, 25, 1f);
        }

        private static GameObject habPrefab;

        /// <summary>거주 모듈 조립: 부품을 이름으로 찾아 HabModule에 잇는다. 다리는 한 벌을 네 번 쓴다.</summary>
        private static GameObject HabPrefab()
        {
            string dir = $"{Props}/hab", fbx = $"{dir}/hab.fbx";
            var mi = (ModelImporter)AssetImporter.GetAtPath(fbx); mi.importAnimation = false; mi.animationType = ModelImporterAnimationType.None; mi.SaveAndReimport();
            var paint = Lit($"{dir}/M_hab_hull.mat", Tex($"{dir}/hab_color.png"), Tex($"{dir}/hab_normal.png"), 0.8f, false, new Color(0.82f, 0.82f, 0.80f));
            paint.SetTexture("_MetallicGlossMap", Tex($"{dir}/hab_metallic.png")); paint.EnableKeyword("_METALLICSPECGLOSSMAP"); paint.SetFloat("_Cull", 0f);
            var src = AssetDatabase.LoadAssetAtPath<GameObject>(fbx).GetComponentsInChildren<MeshRenderer>(true).ToDictionary(r => r.name);
            var root = new GameObject("HabModule"); var module = root.AddComponent<HabModule>(); var body = new GameObject("Body").transform; body.SetParent(root.transform, false);
            Transform Part(string name, Transform parent, bool collide = false)
            {
                MeshRenderer from = src[name]; var go = new GameObject(name); go.transform.SetParent(parent, false); go.transform.position = from.transform.position;
                Mesh mesh = from.GetComponent<MeshFilter>().sharedMesh; go.AddComponent<MeshFilter>().sharedMesh = mesh;
                go.AddComponent<MeshRenderer>().sharedMaterials = from.sharedMaterials.Select(m => m.name.StartsWith("HullPaint") ? paint : AssetDatabase.LoadAssetAtPath<Material>($"Assets/Materials/Prototype/M_{m.name}.mat")).ToArray();
                if (collide) go.AddComponent<MeshCollider>().sharedMesh = mesh;
                return go.transform;
            }
            var hull = new GameObject("Hull").transform; hull.SetParent(body, false); var lods = new LOD[3]; float[] cut = { 0.35f, 0.12f, 0.004f };
            for (int i = 0; i < 3; i++) lods[i] = new LOD(cut[i], new Renderer[] { Part($"Hull_LOD{i}", hull, i == 1).GetComponent<MeshRenderer>() });
            var group = hull.gameObject.AddComponent<LODGroup>(); group.SetLODs(lods); group.RecalculateBounds();
            Part("Frame", body, true); Part("RampSlot", body, true);
            module.body = body; module.door = Part("Door", body, true); module.wheel = Part("Wheel", module.door); module.ramp = Part("Ramp", body); module.ramp.gameObject.AddComponent<BoxCollider>();
            module.bolts = Enumerable.Range(0, 8).Select(i => Part($"Bolt{i}", module.door)).ToArray();
            module.legs = (from sx in new[] { -1f, 1f } from sz in new[] { -1f, 1f } select new HabModule.Leg
            {
                upper = Part("LegUpper", body), lower = Part("LegLower", body), foot = Part("LegFoot", body), pistonBody = Part("PistonBody", body), pistonRod = Part("PistonRod", body), hip = new Vector3(sx * 2.2f, -3.02f, sz * 3.45f)
            }).ToArray();
            Debug.Log($"[Region] 문 위치 {module.door.position} (기대: 1.64, -1.43, -5.82)");
            module.CaptureHome();
            var console = Part("Console", root.transform, true); console.localPosition = new Vector3(-2.6f, 0, -8.6f);
            foreach (var (kind, x) in new[] { (HabControl.Kind.Door, 0.16f), (HabControl.Kind.Legs, -0.16f) })
            {
                var b = Part("Button", console); b.localPosition = new Vector3(x, 1.03f, -0.12f); b.name = $"Button {kind}";
                var box = b.gameObject.AddComponent<BoxCollider>(); box.size = new Vector3(0.28f, 0.3f, 0.2f); var hc = b.gameObject.AddComponent<HabControl>(); hc.module = module; hc.kind = kind;
            }
            var lamp = new GameObject("Airlock Light").AddComponent<Light>(); lamp.transform.SetParent(body, false); lamp.transform.localPosition = new Vector3(0.09f, -0.7f, -3.8f);
            lamp.type = LightType.Point; lamp.color = new Color(1f, 0.72f, 0.4f); lamp.intensity = 6f; lamp.range = 5f;
            module.SetPose(1, 0, 0);
            var prefab = PrefabUtility.SaveAsPrefabAsset(root, $"{dir}/HabModule.prefab"); UnityEngine.Object.DestroyImmediate(root); return prefab;
        }

        private static void PlaceHab(float x, float z, float yaw, bool open)
        {
            habPrefab = habPrefab != null ? habPrefab : HabPrefab();
            var go = (GameObject)PrefabUtility.InstantiatePrefab(habPrefab); go.transform.SetPositionAndRotation(new Vector3(x, Ground(x, z), z), Quaternion.Euler(0, yaw, 0));
            var m = go.GetComponent<HabModule>();
            float H(Vector3 local) { Vector3 w = go.transform.TransformPoint(local); return Ground(w.x, w.z) - go.transform.position.y; }
            for (int i = 0; i < m.legs.Length; i++) m.legs[i].ground = H(new Vector3(m.legs[i].hip.x, 0, m.legs[i].hip.z));
            m.rampGround = H(new Vector3(0.09f, 0, -9.7f)); m.startOpen = open;
            Transform con = go.transform.Find("Console"); con.localPosition = new Vector3(con.localPosition.x, H(con.localPosition), con.localPosition.z);
            m.SetPose(1, open ? 1 : 0, open ? 1 : 0);
        }

        private static void CreatePlayer()
        {
            float x = info.At("base").x - 2, z = info.At("base").z - 22;
            var player = new GameObject("Player"); player.transform.SetPositionAndRotation(new Vector3(x, Ground(x, z) + 0.1f, z), Quaternion.Euler(0, -20, 0));
            player.AddComponent<Interactor>();
            var c = player.AddComponent<CharacterController>(); c.height = 1.8f; c.radius = 0.35f; c.center = new Vector3(0, 0.9f, 0); c.stepOffset = 0.35f; c.slopeLimit = 48f;
            var pivot = new GameObject("CameraPivot") { tag = "MainCamera" }; pivot.transform.SetParent(player.transform, false); pivot.transform.localPosition = new Vector3(0, 1.65f, 0);
            SetupCamera(pivot.AddComponent<Camera>()); pivot.AddComponent<AudioListener>();
            var so = new SerializedObject(player.AddComponent<FirstPersonController>()); so.FindProperty("cameraPivot").objectReferenceValue = pivot.transform; so.ApplyModifiedPropertiesWithoutUndo();
        }

        private static void SetupCamera(Camera cam)
        {
            cam.nearClipPlane = 0.08f; cam.farClipPlane = 4000f; cam.fieldOfView = 70f; cam.clearFlags = CameraClearFlags.Skybox;
            var d = cam.GetUniversalAdditionalCameraData(); d.renderPostProcessing = true; d.antialiasing = AntialiasingMode.SubpixelMorphologicalAntiAliasing; d.antialiasingQuality = AntialiasingQuality.High;
        }

        private static void CreateSky()
        {
            // Poly Haven 하늘(CC0). 사진 속 해 위치(u 0.5997, 고도 37.9도)에 맞춰 방향광을 둔다.
            float lon = (0.5f - 0.5997f) * 2f * Mathf.PI, el = 37.9f * Mathf.Deg2Rad;
            var toSun = new Vector3(Mathf.Cos(lon) * Mathf.Cos(el), Mathf.Sin(el), Mathf.Sin(lon) * Mathf.Cos(el));
            var sun = new GameObject("Sun").AddComponent<Light>(); sun.type = LightType.Directional; sun.color = new Color(1f, 0.93f, 0.82f); sun.intensity = 2.1f; sun.shadows = LightShadows.Soft; sun.shadowStrength = 0.95f;
            sun.transform.rotation = Quaternion.LookRotation(-toSun);
            Texture2D hdr = Tex("Assets/World/Sky/kloofendal_38d_partly_cloudy_puresky_4k.hdr");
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
            RenderSettings.ambientMode = AmbientMode.Trilight; RenderSettings.ambientSkyColor = new Color(0.52f, 0.60f, 0.70f); RenderSettings.ambientEquatorColor = new Color(0.42f, 0.44f, 0.45f); RenderSettings.ambientGroundColor = new Color(0.20f, 0.19f, 0.16f);
            RenderSettings.fog = true; RenderSettings.fogMode = FogMode.ExponentialSquared; RenderSettings.fogDensity = 0.00055f; RenderSettings.fogColor = HazeColor;
        }

        private static void CreatePostProcessing()
        {
            var p = Save(ScriptableObject.CreateInstance<VolumeProfile>(), $"{Root}/Region01_Volume.asset");
            p.Add<Tonemapping>(true).mode.Override(TonemappingMode.ACES);
            var b = p.Add<Bloom>(true); b.threshold.Override(1.1f); b.intensity.Override(0.35f); b.scatter.Override(0.7f);
            var c = p.Add<ColorAdjustments>(true); c.postExposure.Override(0.25f); c.contrast.Override(8f); c.saturation.Override(-6f);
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
            var rt = new RenderTexture(1600, 900, 24, RenderTextureFormat.ARGB32, RenderTextureReadWrite.sRGB); cam.targetTexture = rt;
            Vector3 b0 = info.At("base"), gate = info.At("gate"), relay = info.At("relay"), wreck = info.At("wreck");
            float[] rd = Floats("roads");
            Vector3 Road(int line, float t) { int at = 1; for (int i = 0; i < line; i++) at += 1 + (int)rd[at] * 4; int k = at + 1 + Mathf.RoundToInt(t * ((int)rd[at] - 1)) * 4; return new Vector3(rd[k], Ground(rd[k], rd[k + 1]), rd[k + 1]); }
            void Follow(string name, int line, float t) { Vector3 p = Road(line, t), q = Road(line, Mathf.Min(1f, t + 0.12f)); Shot(name, p.x, p.z, 1.65f, q + Vector3.up * 4f); }
            void Shot(string name, float x, float z, float up, Vector3 look)
            {
                cam.transform.position = new Vector3(x, Ground(x, z) + up, z); cam.transform.LookAt(look);
                for (int i = 0; i < 4; i++) cam.Render(); // 지형 LOD와 풀이 자리 잡게 몇 번 그린다
                var old = RenderTexture.active; RenderTexture.active = rt; var t = new Texture2D(1600, 900, TextureFormat.RGB24, false); t.ReadPixels(new Rect(0, 0, 1600, 900), 0, 0); RenderTexture.active = old;
                File.WriteAllBytes($"{dir}/{name}.jpg", t.EncodeToJPG(90)); Debug.Log($"[Region] 스크린샷 {name}");
            }
            HabModule[] habs = UnityEngine.Object.FindObjectsByType<HabModule>(FindObjectsSortMode.None).OrderBy(m => m.transform.position.x).ToArray(); HabModule h0 = habs[0];
            void Hab(string name, float l, float r, float d, Vector3 from, Vector3 look) { h0.SetPose(l, r, d); Vector3 p = h0.transform.TransformPoint(from); Shot(name, p.x, p.z, from.y, h0.transform.TransformPoint(look)); }
            var eye = new Vector3(-9, 1.7f, -12);
            Hab("h1_folded", 0, 0, 0, eye, new Vector3(0, 2.6f, -2)); Hab("h2_half", 0.5f, 0, 0, eye, new Vector3(0, 2.8f, -2)); Hab("h3_ramp", 1, 0.8f, 0.2f, eye, new Vector3(0, 3, -2)); Hab("h4_open", 1, 1, 1, eye, new Vector3(0, 3, -2));
            Hab("h5_leg", 1, 1, 1, new Vector3(-7, 1.2f, -5.5f), new Vector3(-2.4f, 1.1f, -3.4f)); Hab("h6_door", 1, 1, 1, new Vector3(-0.8f, 1.65f, -11f), new Vector3(0.1f, 3f, -5));
            Shot("1_base", b0.x + 2, b0.z - 34, 1.65f, b0 + Vector3.up * 5); Follow("2_road", 0, 0.3f); Follow("3_pass", 0, 0.62f); Follow("4_gate", 0, 0.9f); Follow("5_danger", 1, 0.3f); Follow("6_spire_road", 1, 0.82f);
            Shot("7_overlook", relay.x - 6, relay.z, 1.65f, gate + Vector3.up * 30); Shot("8_lake", wreck.x, wreck.z, 1.65f, new Vector3((info.lake[0] + info.lake[2]) / 2, info.water + 10, info.lake[3]));
            Shot("9_aerial", 900, 60, 420f, new Vector3(1080, 120, 1000)); Follow("a_forest", 6, 0.5f); Follow("b_start", 0, 0.04f);
            // 영상용 연속 장면: 거주 모듈 동작(12초)과 큰길 따라가기(20초), 25fps
            var small = new RenderTexture(1280, 720, 24, RenderTextureFormat.ARGB32, RenderTextureReadWrite.sRGB); cam.targetTexture = small; var frame = new Texture2D(1280, 720, TextureFormat.RGB24, false);
            void Frame(string sub, int i)
            {
                Directory.CreateDirectory($"{dir}/{sub}"); cam.Render(); var old = RenderTexture.active; RenderTexture.active = small; frame.ReadPixels(new Rect(0, 0, 1280, 720), 0, 0); RenderTexture.active = old;
                File.WriteAllBytes($"{dir}/{sub}/{i:D4}.jpg", frame.EncodeToJPG(88));
            }
            for (int i = 0; i < 300; i++)
            {
                float s = i / 25f; h0.SetPose(Mathf.Clamp01((s - 0.5f) / 4f), Mathf.Clamp01((s - 4.7f) / 2.6f), Mathf.Clamp01((s - 7.4f) / 3.6f));
                cam.transform.position = h0.transform.TransformPoint(Vector3.Lerp(new Vector3(-8.5f, 1.7f, -11f), new Vector3(-4.5f, 1.7f, -13f), s / 12f)); cam.transform.LookAt(h0.transform.TransformPoint(new Vector3(0, 2.7f, -3))); Frame("v_hab", i);
            }
            Vector3 Smooth(float t) { Vector3 sum = Vector3.zero; for (int k = -4; k <= 4; k++) sum += Road(0, Mathf.Clamp01(t + k * 0.006f)); return sum / 9f; }
            for (int i = 0; i < 500; i++)
            {
                float t = Mathf.Lerp(0.03f, 0.9f, i / 499f); Vector3 p = Smooth(t); p.y = Mathf.Max(p.y, Ground(p.x, p.z)) + 2.2f; cam.transform.position = p; cam.transform.LookAt(Smooth(Mathf.Min(1f, t + 0.06f)) + Vector3.up * 3.5f); Frame("v_road", i);
            }
            UnityEngine.Object.DestroyImmediate(cam.gameObject);
        }
    }
}
