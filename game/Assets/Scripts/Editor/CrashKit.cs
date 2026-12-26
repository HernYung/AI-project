using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using RPG.World;
using UnityEditor;
using UnityEngine;
using Object = UnityEngine.Object;

namespace RPG.EditorTools
{
    /// <summary>
    /// 추락 현장의 새 물건(Props/crash/site/crash_site.fbx, tools/world/crash_export.py가 만든다)을 프리팹으로 만든다. 지역을 짓기 전에 한 번 부른다.
    /// 돌과 흙은 지형과 같은 바위·흙 그림에 색만 달리하고, 뜯긴 외판만 그을음을 구운 그림을 쓴다. 멀어지면 사라지게 LOD를 단다.
    /// </summary>
    public static class CrashKit
    {
        internal const string Dir = "Assets/World/Props/crash/site"; private const string Ground = "Assets/World/Ground", Fbx = Dir + "/crash_site.fbx", Lit = "Universal Render Pipeline/Lit";
        private static readonly Dictionary<string, (string tex, Color tint, float smooth, float metal)> Looks = new()
        {
            ["StoneTan"] = ("Rock061", new Color(1f, .90f, .76f), .07f, 0f), ["StoneGrey"] = ("Rock061", new Color(.80f, .77f, .72f), .07f, 0f), ["StoneRed"] = ("Rock061", new Color(.86f, .66f, .53f), .07f, 0f), ["StoneDark"] = ("Rock061", new Color(.56f, .50f, .45f), .07f, 0f),
            ["FreshRock"] = ("Rock061", new Color(1.12f, 1.02f, .92f), .05f, 0f), ["Soil"] = ("Ground109", new Color(.58f, .53f, .48f), .05f, 0f), ["Inner"] = (null, new Color(.055f, .05f, .043f), .38f, .55f),
            ["Rubber"] = (null, new Color(.022f, .021f, .02f), .22f, 0f), ["CableRed"] = (null, new Color(.30f, .055f, .02f), .3f, 0f), ["Copper"] = (null, new Color(.52f, .22f, .09f), .62f, 1f),
        };

        [MenuItem("RPG/추락 현장 물건 만들기")]
        public static void Build()
        {
            if (!File.Exists(Fbx)) { Debug.LogWarning($"[Crash] {Fbx}가 아직 없다"); return; }
            var mi = (ModelImporter)AssetImporter.GetAtPath(Fbx); if (mi.materialImportMode != ModelImporterMaterialImportMode.ImportViaMaterialDescription || !mi.preserveHierarchy || !mi.isReadable) { mi.materialImportMode = ModelImporterMaterialImportMode.ImportViaMaterialDescription; mi.preserveHierarchy = true; mi.isReadable = true; mi.importAnimation = false; mi.animationType = ModelImporterAnimationType.None; mi.SaveAndReimport(); }
            var src = AssetDatabase.LoadAssetAtPath<GameObject>(Fbx).GetComponentsInChildren<MeshFilter>(true).ToDictionary(m => m.name); int made = 0;
            foreach (string name in src.Keys.Where(k => !k.Contains("_LOD")).ToArray())
            {
                var root = new GameObject(name); var lods = new List<LOD>(); bool grit = name.StartsWith("Crash_Gravel"), heap = name.StartsWith("Crash_Heap"), cable = name == "Crash_Cable";
                string[] parts = new[] { name, name + "_LOD1", name + "_LOD2" }.Where(src.ContainsKey).ToArray(); float gone = grit ? .02f : heap ? .012f : cable ? .001f : .008f;
                for (int i = 0; i < parts.Length; i++)
                {
                    MeshFilter from = src[parts[i]]; var go = new GameObject("LOD" + i); go.transform.SetParent(root.transform, false); go.transform.localRotation = from.transform.rotation; go.transform.localScale = from.transform.lossyScale; go.transform.localPosition = cable ? from.transform.position : Vector3.zero;
                    go.AddComponent<MeshFilter>().sharedMesh = from.sharedMesh; var r = go.AddComponent<MeshRenderer>(); r.sharedMaterials = from.GetComponent<MeshRenderer>().sharedMaterials.Select(m => Skin(m == null ? "" : m.name.Split('.', ' ')[0])).ToArray(); if (grit || i == 2) r.shadowCastingMode = UnityEngine.Rendering.ShadowCastingMode.Off;
                    lods.Add(new LOD(i == parts.Length - 1 ? gone : i == 0 ? .22f : .06f, new Renderer[] { r }));
                }
                var group = root.AddComponent<LODGroup>(); group.SetLODs(lods.ToArray()); group.RecalculateBounds();
                if (name.StartsWith("Crash_Plate") || name.StartsWith("Crash_Split")) { var c = root.transform.GetChild(parts.Length - 1).gameObject.AddComponent<MeshCollider>(); c.sharedMesh = src[parts[parts.Length - 1]].sharedMesh; } // 자갈, 흙더미, 전선은 밟고 지나간다
                else if (name.StartsWith("Crash_Stone")) { var c = root.AddComponent<SphereCollider>(); c.radius = .8f; } // 큰 돌(반지름 25cm부터)만 지형 나무로 놓인다. 나머지는 StoneField가 그린다
                PrefabUtility.SaveAsPrefabAsset(root, $"{Dir}/{name}.prefab"); Object.DestroyImmediate(root); made++;
            }
            Glass(); AssetDatabase.SaveAssets(); Debug.Log($"[Crash] 현장 물건 프리팹 {made}개");
        }

        private static Material Skin(string name)
        {
            if (name.StartsWith("Rock_") || name == "M_rocks") return AssetDatabase.LoadAssetAtPath<Material>(WeaponAssembler.Gear + "/field/rocks/M_rocks.mat");
            string path = $"{Dir}/M_{name}.mat"; var m = AssetDatabase.LoadAssetAtPath<Material>(path); if (m == null) { m = new Material(Shader.Find(Lit)); AssetDatabase.CreateAsset(m, path); } m.enableInstancing = true;
            if (Looks.TryGetValue(name, out var l))
            {
                m.SetColor("_BaseColor", l.tint.maxColorComponent < .6f && l.tex == null ? l.tint.gamma : l.tint); m.SetFloat("_Smoothness", l.smooth); m.SetFloat("_Metallic", l.metal);
                if (l.tex != null) { m.SetTexture("_BaseMap", Tex($"{Ground}/{l.tex}_color.jpg", false)); m.SetTexture("_BumpMap", Tex($"{Ground}/{l.tex}_normal.jpg", true)); m.EnableKeyword("_NORMALMAP"); }
            }
            else if (name == "CrashPlate")
            {
                Texture2D mask = Tex($"{Dir}/crash_plate_mask.png", false, false); m.SetTexture("_BaseMap", Tex($"{Dir}/crash_plate_color.jpg", false)); m.SetTexture("_BumpMap", Tex($"{Dir}/crash_plate_normal.jpg", true)); m.EnableKeyword("_NORMALMAP"); m.SetTexture("_MetallicGlossMap", mask); m.EnableKeyword("_METALLICSPECGLOSSMAP"); m.SetFloat("_Smoothness", 1f);
            }
            else Debug.LogWarning($"[Crash] 모르는 재질 {name}");
            EditorUtility.SetDirty(m); return m;
        }

        private static Texture2D Tex(string path, bool normal, bool srgb = true)
        {
            if (AssetImporter.GetAtPath(path) is TextureImporter ti && path.StartsWith(Dir)) { var type = normal ? TextureImporterType.NormalMap : TextureImporterType.Default; if (ti.textureType != type || ti.sRGBTexture != (srgb && !normal)) { ti.textureType = type; ti.sRGBTexture = srgb && !normal; ti.anisoLevel = 8; ti.SaveAndReimport(); } }
            var t = AssetDatabase.LoadAssetAtPath<Texture2D>(path); if (t == null) Debug.LogWarning($"[Crash] {path}가 없다"); return t;
        }

        // ---------- 녹은 모래: 땅에 비추는 자국 ----------
        private static void Glass()
        {
            string path = $"{Dir}/M_FusedSand.mat"; Shader sh = Shader.Find("RPG/FusedSand"); if (sh == null) { Debug.LogWarning("[Crash] 녹은 모래 셰이더가 없다"); return; }
            var m = AssetDatabase.LoadAssetAtPath<Material>(path); if (m == null) { m = new Material(sh); AssetDatabase.CreateAsset(m, path); }
            m.shader = sh; m.SetTexture("_BaseMap", Tex($"{Dir}/fused_sand_color.png", false)); m.SetTexture("_BumpMap", Tex($"{Dir}/fused_sand_normal.png", true)); EditorUtility.SetDirty(m);
        }

        /// <summary>녹은 모래 한 자리. size = 지름(m).</summary>
        internal static void Fused(string name, Vector3 at, float size, float yaw, Transform parent)
        {
            var m = AssetDatabase.LoadAssetAtPath<Material>($"{Dir}/M_FusedSand.mat"); if (m == null) return; var go = new GameObject(name); go.transform.SetParent(parent, false); go.transform.SetPositionAndRotation(at, Quaternion.Euler(90f, yaw, 0f)); go.transform.localScale = new Vector3(size, size, 4f);
            go.AddComponent<MeshFilter>().sharedMesh = Resources.GetBuiltinResource<Mesh>("Cube.fbx"); var r = go.AddComponent<MeshRenderer>(); r.sharedMaterial = m; r.shadowCastingMode = UnityEngine.Rendering.ShadowCastingMode.Off; r.receiveShadows = false;
        }

        // ---------- 돌 ----------
        private const float Solid = .25f;
        /// <summary>stones.bin의 돌을 나눈다: 반지름 25cm부터는 돌려주어 지형 나무(충돌체 있음)로 놓고, 작은 것은 StoneField 하나가 인스턴싱으로 그린다.</summary>
        internal static List<float[]> Stones(string source, Transform parent)
        {
            var big = new List<float[]>(); byte[] raw = File.ReadAllBytes(source); var f = new float[raw.Length / 4]; Buffer.BlockCopy(raw, 0, f, 0, f.Length * 4); var small = new List<float>(); int total = 0;
            for (int i = 0; i + 3 < f.Length; i += 4) { float s = f[i + 2]; if (s >= Solid) { big.Add(new[] { f[i], f[i + 1], s, f[i + 3] }); continue; } small.AddRange(new[] { f[i], RegionBuilder.Ground(f[i], f[i + 1]) - .1f * s, f[i + 1], s, f[i + 3] }); total++; }
            var bytes = new byte[small.Count * 4]; Buffer.BlockCopy(small.ToArray(), 0, bytes, 0, bytes.Length); const string to = "Assets/World/Region01/stones.bytes"; File.WriteAllBytes(to, bytes); AssetDatabase.ImportAsset(to);
            var field = new GameObject("Stone Field").AddComponent<StoneField>(); field.transform.SetParent(parent, false); field.data = AssetDatabase.LoadAssetAtPath<TextAsset>(to); var kinds = new List<StoneField.Kind>();
            foreach (char c in "ABCDEFGH")
            {
                var p = AssetDatabase.LoadAssetAtPath<GameObject>($"{Dir}/Crash_Stone{c}.prefab"); if (p == null) continue; Transform t = p.transform; Mesh Of(int i) => Baked(t.GetChild(Mathf.Min(i, t.childCount - 1)), $"Crash_Stone{c}_{i}");
                kinds.Add(new StoneField.Kind { near = Of(0), mid = Of(1), far = Of(2), material = t.GetChild(0).GetComponent<MeshRenderer>().sharedMaterial });
            }
            field.kinds = kinds.ToArray(); field.enabled = kinds.Count > 0; Debug.Log($"[Crash] 돌: 인스턴싱 {total}개, 충돌체 있는 큰 돌 {big.Count}개"); return big;
        }

        /// <summary>프리팹 안의 회전과 크기를 꼭짓점에 구워 넣은 메시(인스턴싱은 자리 행렬만 쓴다).</summary>
        private static Mesh Baked(Transform part, string name)
        {
            string path = $"{Dir}/mesh/{name}.asset"; Directory.CreateDirectory(Dir + "/mesh"); var m = new Mesh { name = name }; m.CombineMeshes(new[] { new CombineInstance { mesh = part.GetComponent<MeshFilter>().sharedMesh, transform = Matrix4x4.TRS(part.localPosition, part.localRotation, part.localScale) } }, true, true);
            var had = AssetDatabase.LoadAssetAtPath<Mesh>(path); if (had != null) { EditorUtility.CopySerialized(m, had); Object.DestroyImmediate(m); return had; } AssetDatabase.CreateAsset(m, path); return m;
        }
    }
}
