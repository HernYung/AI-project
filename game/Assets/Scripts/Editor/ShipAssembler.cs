using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using RPG.World;
using UnityEditor;
using UnityEngine;
using UnityEngine.Rendering;

namespace RPG.EditorTools
{
    /// <summary>
    /// 개척함을 조립한다. tools/world/ship_build.py가 만든 ship.json(물체마다 메시·부모·자리·종류)을 그대로 따라 세우고 움직임을 잇는다.
    /// 그림체 유지: 텍스처에 색을 덧칠하지 않고(흰색), 4K로 쓰고, 재질 값은 블렌더와 같다. 외피는 한 면만 그려 함교 창밖이 보인다.
    /// </summary>
    public static class ShipAssembler
    {
        public const string Dir = "Assets/World/Props/ship";
        /// <summary>바닥 높이: 격납고(아래층), 위층, 뒤쪽 동력 구역, 함교. ship_build.py의 FL, FU, FS, FB.</summary>
        public const float LowerFloor = 5.6f, UpperFloor = 9.2f, SternFloor = 6.8f, BridgeFloor = 18.9f, CargoY = -3.25f, CargoSill = 6.28f, RampHinge = 2.98f, RampReach = 12.2f; // Ramp*는 옛 배 밑 문 치수: RegionBuilder가 새 문으로 바뀌면 지운다
        /// <summary>우주선 모델 좌표(Blender: x 오른쪽, y 앞, z 위, 땅 z=0)를 Unity 로컬로.</summary>
        public static Vector3 Local(float x, float y, float z) => new Vector3(-x, z, -y);

        [Serializable] private class Model { public Node[] nodes; public MeshInfo[] meshes; public CoverInfo[] doors; public GearInfo[] gear; public float[] podStow; public float habFloor, habFace, rampTilt; }
        [Serializable] private class Node { public string name, mesh, parent, kind; public float data; public Vector3 pos, scale; public Quaternion rot; }
        [Serializable] private class MeshInfo { public string name; public string[] mats; }
        [Serializable] private class CoverInfo { public string node; public Vector3 lift, slide, axis; public float angle; }
        [Serializable] private class GearInfo { public float up, down, sole; }

        private static readonly Dictionary<string, Material> mats = new Dictionary<string, Material>();
        private static readonly Dictionary<string, GameObject> props = new Dictionary<string, GameObject>();
        // ship_kit.py의 EMIT과 같은 표: sRGB 색과 세기
        private static readonly Dictionary<string, (Color color, float power)> Emit = new Dictionary<string, (Color, float)>
        {
            ["EmitWhite"] = (new Color32(255, 238, 214, 255), 6f), ["EmitSoft"] = (new Color32(255, 238, 214, 255), 2.6f), ["EmitAmber"] = (new Color32(255, 150, 40, 255), 6f), ["EmitGreen"] = (new Color32(90, 255, 130, 255), 4f),
            ["EmitCyan"] = (new Color32(110, 220, 255, 255), 5f), ["EmitRed"] = (new Color32(255, 40, 24, 255), 6f), ["EmitGrow"] = (new Color32(255, 190, 235, 255), 5f),
        };
        private static readonly Dictionary<string, Color> LampColor = new Dictionary<string, Color>
        {
            ["warm"] = new Color(1f, .86f, .70f), ["white"] = new Color(.93f, .96f, 1f), ["cyan"] = new Color(.45f, .85f, 1f), ["red"] = new Color(1f, .12f, .07f), ["amber"] = new Color(1f, .6f, .25f), ["grow"] = new Color(1f, .72f, .92f),
        };
        // 방마다 비침(반사) 상자: 이름, 가운데, 크기 (Blender 좌표)
        private static readonly (string name, Vector3 c, Vector3 s)[] Rooms =
        {
            ("Bridge", new Vector3(0, 18.1f, 20f), new Vector3(4.2f, 5.6f, 2.4f)), ("Hangar", new Vector3(0, 0, 9.4f), new Vector3(11.1f, 21.2f, 7.9f)), ("LowerFront", new Vector3(0, 15.3f, 7.2f), new Vector3(7.4f, 9.6f, 3.4f)),
            ("Upper", new Vector3(0, 13f, 10.8f), new Vector3(7.4f, 4.9f, 3.4f)), ("Lobby", new Vector3(1.8f, 17.2f, 10.8f), new Vector3(7.4f, 3.5f, 3.4f)), ("Cryo", new Vector3(0, 19.9f, 10.8f), new Vector3(7.4f, 2.8f, 3.4f)),
            ("Reactor", new Vector3(2.6f, -12.4f, 9.3f), new Vector3(8.6f, 9f, 5.2f)), ("Aft", new Vector3(0.8f, -21.6f, 8.4f), new Vector3(7.4f, 6.5f, 3.4f)), ("Hab", new Vector3(0, 0.2f, 18.3f), new Vector3(6.2f, 11.6f, 3.4f)), ("Airlock", new Vector3(5.6f, 17.2f, 10.4f), new Vector3(4.2f, 3.1f, 2.6f)), ("Under", new Vector3(0, -9f, 2.4f), new Vector3(15f, 58f, 7f)),
        };

        private static Texture2D Tex(string file)
        {
            string path = $"{Dir}/{file}"; if (!(AssetImporter.GetAtPath(path) is TextureImporter ti)) throw new FileNotFoundException(path);
            bool normal = file.Contains("_normal"), mask = file.Contains("_mask"), screen = file.StartsWith("Screens"); int size = mask || screen || file.StartsWith("prop_") ? 2048 : 4096; var type = normal ? TextureImporterType.NormalMap : TextureImporterType.Default;
            if (ti.textureType != type || ti.maxTextureSize != size || ti.sRGBTexture != !(normal || mask) || ti.textureCompression != TextureImporterCompression.CompressedHQ)
            { ti.textureType = type; ti.maxTextureSize = size; ti.sRGBTexture = !(normal || mask); ti.anisoLevel = 8; ti.textureCompression = TextureImporterCompression.CompressedHQ; ti.SaveAndReimport(); }
            return AssetDatabase.LoadAssetAtPath<Texture2D>(path);
        }

        public static Material Mat(string name)
        {
            if (mats.TryGetValue(name, out var done) && done != null) return done;
            var m = new Material(Shader.Find("Universal Render Pipeline/Lit")) { enableInstancing = true };
            if (Emit.TryGetValue(name, out var e)) { m.SetColor("_BaseColor", e.color); m.SetFloat("_Smoothness", .5f); m.EnableKeyword("_EMISSION"); m.SetColor("_EmissionColor", e.color.linear * e.power); }
            else if (name == "Cable") { m.SetColor("_BaseColor", new Color(.10f, .10f, .10f)); m.SetFloat("_Metallic", .6f); m.SetFloat("_Smoothness", .45f); }
            else if (name.StartsWith("dmg_")) // 덧붙이는 자국(그을음, 긁힘, 흙): 외피 위에 살짝 뜬 투명 껍질
            {
                Clear(m, Color.white, 1f, name == "dmg_scrape" ? .45f : .08f); m.SetFloat("_Metallic", name == "dmg_scrape" ? .6f : 0f); m.SetFloat("_BlendModePreserveSpecular", 0f); m.renderQueue = (int)RenderQueue.Transparent - (name == "dmg_dirt" ? 30 : name == "dmg_scrape" ? 20 : 10);
                var t = Tex($"{name}_color.png"); var ti = (TextureImporter)AssetImporter.GetAtPath($"{Dir}/{name}_color.png"); if (!ti.alphaIsTransparency || ti.wrapMode != TextureWrapMode.Clamp) { ti.alphaIsTransparency = true; ti.wrapMode = TextureWrapMode.Clamp; ti.SaveAndReimport(); }
                m.SetTexture("_BaseMap", t);
            }
            else if (name == "flame") // 분사 불꽃: 위아래로 옅어지는 투명 그림 + 발광
            {
                Clear(m, Color.white, 1f, 0f); m.SetFloat("_BlendModePreserveSpecular", 0f); m.SetFloat("_Cull", (float)CullMode.Off);
                var t = Tex("pod_flame_color.png"); var ti = (TextureImporter)AssetImporter.GetAtPath($"{Dir}/pod_flame_color.png"); if (!ti.alphaIsTransparency || ti.wrapMode != TextureWrapMode.Clamp) { ti.alphaIsTransparency = true; ti.wrapMode = TextureWrapMode.Clamp; ti.SaveAndReimport(); }
                m.SetTexture("_BaseMap", t); m.EnableKeyword("_EMISSION"); m.SetTexture("_EmissionMap", t); m.SetColor("_EmissionColor", Color.white * 6f);
            }
            else if (name == "char" || name == "melt") // 탄 속과 녹은 가장자리: 추락 잔해의 탄 판 텍스처를 빌린다
            {
                Texture2D B(string k) => AssetDatabase.LoadAssetAtPath<Texture2D>($"Assets/World/Props/crash/ShipBurnt_{k}"); m.SetTexture("_BaseMap", B("color.jpg")); m.SetTexture("_BumpMap", B("normal.jpg")); m.EnableKeyword("_NORMALMAP"); m.SetTexture("_MetallicGlossMap", B("metallic.png")); m.EnableKeyword("_METALLICSPECGLOSSMAP");
                m.SetColor("_BaseColor", (name == "char" ? new Color(.07f, .062f, .058f) : new Color(.42f, .36f, .33f)).gamma); m.SetFloat("_Smoothness", name == "char" ? .35f : 1f); if (name == "char") m.SetFloat("_Cull", (float)CullMode.Off);
            }
            else if (name == "Glass") { Clear(m, new Color(.03f, .045f, .05f).gamma, .45f, .92f); m.SetFloat("_SpecularHighlights", 0f); m.EnableKeyword("_SPECULARHIGHLIGHTS_OFF"); } // 흰 등과 경보등이 유리에 둥근 빛점 셋으로 맺혀 창밖에 뜬 것처럼 보였다
            else if (name == "Frost") Clear(m, new Color(.45f, .62f, .68f).gamma, .35f, .75f);
            else if (name == "Screen") { var t = Tex("Screens.png"); m.SetColor("_BaseColor", Color.black); m.SetFloat("_Smoothness", .5f); m.EnableKeyword("_EMISSION"); m.SetTexture("_EmissionMap", t); m.SetColor("_EmissionColor", Color.white * 1.6f); }
            else
            {
                string set = name == "bay" || name == "raw" ? "plate" : name; if (name == "raw") m.SetColor("_BaseColor", new Color(1.9f, 1.9f, 1.85f).gamma); /* raw = 찢긴 단면의 맨 금속 */ if (name == "bay") m.SetColor("_BaseColor", new Color(.42f, .42f, .42f).gamma); // bay = 다리 칸 속: 그늘진 plate
                m.SetTexture("_BaseMap", Tex($"{set}_color.jpg")); m.SetTexture("_BumpMap", Tex($"{set}_normal.jpg")); m.EnableKeyword("_NORMALMAP");
                var mask = Tex($"{set}_mask.png"); m.SetTexture("_MetallicGlossMap", mask); m.EnableKeyword("_METALLICSPECGLOSSMAP"); m.SetFloat("_Smoothness", name == "door" ? .78f : 1f); if (name == "door") m.SetColor("_BaseColor", new Color(.57f, .57f, .57f).gamma); /* 석양이 바로 드는 문 안쪽 철판이 하얗게 뜨지 않게 */ m.SetTexture("_OcclusionMap", mask); m.EnableKeyword("_OCCLUSIONMAP"); m.SetFloat("_OcclusionStrength", set.StartsWith("kit_") || name.StartsWith("prop_") ? 1f : .6f);
            }
            string path = $"{Dir}/M_{name}.mat"; var old = AssetDatabase.LoadAssetAtPath<Material>(path); // 지우고 새로 만들면 이미 지어 둔 배가 재질을 잃어 분홍색이 된다
            if (old == null) AssetDatabase.CreateAsset(m, path); else { m.name = old.name; EditorUtility.CopySerialized(m, old); UnityEngine.Object.DestroyImmediate(m); m = old; EditorUtility.SetDirty(m); }
            if (m.GetColor("_EmissionColor").maxColorComponent > 0f) { m.globalIlluminationFlags = MaterialGlobalIlluminationFlags.BakedEmissive; m.EnableKeyword("_EMISSION"); EditorUtility.SetDirty(m); } // 저장할 때 URP가 발광을 끄므로 뒤에 켠다
            return mats[name] = m;
        }

        private static void Clear(Material e, Color c, float alpha, float smooth)
        {
            e.SetFloat("_Surface", 1f); e.SetFloat("_Blend", 0f); e.SetFloat("_SrcBlend", (float)BlendMode.SrcAlpha); e.SetFloat("_DstBlend", (float)BlendMode.OneMinusSrcAlpha); e.SetFloat("_ZWrite", 0f); e.SetFloat("_Smoothness", smooth);
            e.EnableKeyword("_SURFACE_TYPE_TRANSPARENT"); e.SetOverrideTag("RenderType", "Transparent"); e.renderQueue = (int)RenderQueue.Transparent; c.a = alpha; e.SetColor("_BaseColor", c);
        }

        /// <summary>외피 메시 이름 → 텍스처 세트.</summary>
        private static string HullSet(string mesh) => mesh.StartsWith("hull_") ? mesh.Substring(5) : mesh == "ramp_skin" ? "mid" : mesh == "side_skin" ? "bow" : mesh == "radar" ? "tower" : mesh.Split('_')[0];

        [Serializable] private class Shell { public Group[] groups; } [Serializable] private class Group { public string node; public Piece[] pieces; } [Serializable] private class Piece { public float[] v; public int[] t; }

        /// <summary>외판을 따라가는 볼록한 충돌 조각. 점은 tools/world/ship_solid.py가 보이는 외판에서 만든다. Pod0과 Turret0의 것은 같은 모양의 나머지에도 붙인다.</summary>
        private static void Solid(Dictionary<string, Transform> made)
        {
            string path = $"{Dir}/ship_solid.asset"; var shell = JsonUtility.FromJson<Shell>(File.ReadAllText($"{Dir}/Source~/ship_solid.json")); AssetDatabase.DeleteAsset(path); bool first = true; int count = 0;
            foreach (Group g in shell.groups)
            {
                var meshes = new List<Mesh>(); foreach (Piece p in g.pieces) { var v = new Vector3[p.v.Length / 3]; for (int i = 0; i < v.Length; i++) v[i] = new Vector3(p.v[i * 3], p.v[i * 3 + 1], p.v[i * 3 + 2]); var m = new Mesh { name = $"{g.node}_{meshes.Count}", vertices = v, triangles = p.t }; m.RecalculateBounds(); if (first) { AssetDatabase.CreateAsset(m, path); first = false; } else AssetDatabase.AddObjectToAsset(m, path); meshes.Add(m); }
                string kind = g.node.StartsWith("Pod0") ? "Pod" : g.node.StartsWith("Turret0") ? "Turret" : null; IEnumerable<string> to = kind == null ? new[] { g.node } : Enumerable.Range(0, 9).Select(i => kind + i + g.node.Substring(kind.Length + 1)).Where(made.ContainsKey);
                foreach (string node in to) { var o = new GameObject("Solid"); o.transform.SetParent(made[node], false); foreach (Mesh m in meshes) { var c = o.AddComponent<MeshCollider>(); c.convex = true; c.sharedMesh = m; count++; } }
            }
            AssetDatabase.SaveAssets(); Debug.Log($"[Region] 외판 충돌 조각 {count}");
        }

        /// <summary>
        /// 격납고 옆문의 틀과 경사판. 원래 자료는 맨판 한 칸을 벽 전체에 늘여 발라 방들보다 밋밋했다. 모양은 그대로 두고, 벽판과 같은 낡은 철판(door 세트)이 1.2 x 3.6m마다 이어지게 면의 방향에 따라 다시 바른다.
        /// </summary>
        private static Mesh Retile(Mesh from, string[] slots)
        {
            const float Wide = 1.2f, Tall = 3.6f; string path = $"{Dir}/door_{from.name}.asset"; var made = new Mesh { name = "door_" + from.name, indexFormat = IndexFormat.UInt32 };
            using (var all = MeshUtility.AcquireReadOnlyMeshData(from))
            {
                Mesh.MeshData d = all[0]; int n = d.vertexCount; using var v = new Unity.Collections.NativeArray<Vector3>(n, Unity.Collections.Allocator.TempJob); using var m = new Unity.Collections.NativeArray<Vector3>(n, Unity.Collections.Allocator.TempJob); using var w = new Unity.Collections.NativeArray<Vector2>(n, Unity.Collections.Allocator.TempJob); d.GetVertices(v); d.GetNormals(m); d.GetUVs(0, w);
                var at = new List<Vector3>(); var up = new List<Vector3>(); var uv = new List<Vector2>(); var parts = new List<int[]>();
                for (int s = 0; s < d.subMeshCount; s++)
                {
                    using var t = new Unity.Collections.NativeArray<int>((int)d.GetSubMesh(s).indexCount, Unity.Collections.Allocator.TempJob); d.GetIndices(t, s); var ids = new int[t.Length];
                    for (int i = 0; i < t.Length; i += 3)
                    {
                        Vector3 f = Vector3.Cross(v[t[i + 1]] - v[t[i]], v[t[i + 2]] - v[t[i]]), a = new Vector3(Mathf.Abs(f.x), Mathf.Abs(f.y), Mathf.Abs(f.z));
                        for (int k = 0; k < 3; k++) { Vector3 p = v[t[i + k]]; ids[i + k] = at.Count; at.Add(p); up.Add(m[t[i + k]]); uv.Add(slots[s] != "plate" ? w[t[i + k]] : a.y >= a.x && a.y >= a.z ? new Vector2(p.z / Wide, p.x / Tall) : a.x >= a.z ? new Vector2(p.z / Wide, p.y / Tall) : new Vector2(p.x / Wide, p.y / Tall)); }
                    }
                    parts.Add(ids);
                }
                made.SetVertices(at); made.SetNormals(up); made.SetUVs(0, uv); made.subMeshCount = parts.Count; for (int s = 0; s < parts.Count; s++) made.SetTriangles(parts[s], s); made.RecalculateTangents(); made.RecalculateBounds();
            }
            var old = AssetDatabase.LoadAssetAtPath<Mesh>(path); if (old == null) { AssetDatabase.CreateAsset(made, path); return made; } EditorUtility.CopySerialized(made, old); UnityEngine.Object.DestroyImmediate(made); EditorUtility.SetDirty(old); return old;
        }

        /// <summary>옆문과 승강판이 오르내리는 길(배 기준: 문 가운데 z -17.1, 판 너비 1.8m에 사람 반지름과 여유). 뱃머리 겉면의 모서리에 발이 걸려 판만 내려갔다. 그 자리는 볼록한 조각(Solid)이 막는다.</summary>
        private static Bounds SideWay { get { var b = new Bounds(); b.SetMinMax(new Vector3(-13f, -1f, -18.9f), new Vector3(-5f, 12.2f, -15.3f)); return b; } }
        /// <summary>격납고 지붕 위의 뒤쪽 겉면. 사람이 드나드는 문보다 높다.</summary>
        private static Bounds SternTop { get { var b = new Bounds(); b.SetMinMax(new Vector3(-7f, 13.5f, 18f), new Vector3(7f, 24f, 34f)); return b; } }
        /// <summary>겉면에서 상자에 걸치는 면만 남기거나(inside) 뺀 충돌용 메시.</summary>
        private static Mesh Part(MeshFilter from, Transform ship, Bounds way, bool inside)
        {
            Mesh.MeshDataArray all = MeshUtility.AcquireReadOnlyMeshData(from.sharedMesh);
            using (all)
            {
                Mesh.MeshData d = all[0]; using var v = new Unity.Collections.NativeArray<Vector3>(d.vertexCount, Unity.Collections.Allocator.TempJob); d.GetVertices(v); var at = v.ToArray(); var keep = new List<int>(); int cut = 0;
                for (int s = 0; s < d.subMeshCount; s++)
                {
                    using var t = new Unity.Collections.NativeArray<int>((int)d.GetSubMesh(s).indexCount, Unity.Collections.Allocator.TempJob); d.GetIndices(t, s);
                    for (int i = 0; i < t.Length; i += 3)
                    {
                        Vector3 P(int k) => ship.InverseTransformPoint(from.transform.TransformPoint(at[t[i + k]])); var b = new Bounds(P(0), Vector3.zero); b.Encapsulate(P(1)); b.Encapsulate(P(2)); if (b.Intersects(way) != inside) { cut++; continue; }
                        keep.Add(t[i]); keep.Add(t[i + 1]); keep.Add(t[i + 2]);
                    }
                }
                string path = $"{Dir}/solid_{from.name}.asset"; var made = new Mesh { name = "solid_" + from.name, indexFormat = IndexFormat.UInt32, vertices = at, triangles = keep.ToArray() }; made.RecalculateBounds(); Debug.Log($"[Region] {from.name} 겉면 충돌체: 뺀 면 {cut}, 남은 면 {keep.Count / 3}");
                var old = AssetDatabase.LoadAssetAtPath<Mesh>(path); if (old == null) { AssetDatabase.CreateAsset(made, path); return made; } EditorUtility.CopySerialized(made, old); UnityEngine.Object.DestroyImmediate(made); EditorUtility.SetDirty(old); return old;
            }
        }

        public static Dictionary<string, Mesh> Meshes()
        {
            var d = new Dictionary<string, Mesh>();
            foreach (string f in new[] { "ship_hull", "ship_extra", "ship_kit", "ship_open", "ship_open2", "vehicles" }) // ship_open은 여닫는 가구: ship_kit의 같은 이름을 덮는다
            {
                string path = $"{Dir}/{f}.fbx"; var mi = (ModelImporter)AssetImporter.GetAtPath(path);
                if (mi.materialImportMode != ModelImporterMaterialImportMode.None || mi.generateMeshLods != (f == "ship_hull"))
                { mi.materialImportMode = ModelImporterMaterialImportMode.None; mi.importAnimation = false; mi.animationType = ModelImporterAnimationType.None; mi.isReadable = false; mi.generateMeshLods = f == "ship_hull"; /* 단순화는 멀리서 보는 외피만. 실내 벽판과 얇은 판은 깨진다 */ mi.SaveAndReimport(); }
                foreach (var mf in AssetDatabase.LoadAssetAtPath<GameObject>(path).GetComponentsInChildren<MeshFilter>(true)) d[mf.name.Substring(2)] = mf.sharedMesh;
            }
            return d;
        }

        /// <summary>프리팹을 새로 만든다. 램프 각과 거주 모듈이 내릴 자리는 놓은 뒤에 정한다(RegionBuilder.PlaceCrash).</summary>
        public static GameObject BuildPrefab()
        {
            mats.Clear(); props.Clear(); var model = JsonUtility.FromJson<Model>(File.ReadAllText($"{Dir}/Source~/ship.json")); var meshes = Meshes(); var slots = model.meshes.ToDictionary(m => m.name, m => m.mats); var open = OpenSetup.Load(); foreach (var m in open.meshes) slots[m.name] = m.mats;
            var made = new Dictionary<string, Transform>(); var root = new GameObject("Ship"); made["Ship"] = root.transform; int asleep = 0;
            foreach (Node n in model.nodes)
            {
                if (n.name == "Ship") continue;
                Transform t = new GameObject(n.name).transform; made[n.name] = t; t.SetParent(made[n.parent], false); t.localPosition = n.pos; t.localRotation = n.rot; t.localScale = n.kind == "light" ? Vector3.one : n.scale;
                if (n.kind == "col" || n.kind == "btn") t.gameObject.AddComponent<BoxCollider>();
                if (n.kind == "light") Lamp(t, n);
                if (n.mesh.Length == 0 || n.mesh == "cryo" && Sleeper(t, asleep++)) continue;
                t.gameObject.AddComponent<MeshFilter>().sharedMesh = meshes[n.mesh]; var r = t.gameObject.AddComponent<MeshRenderer>(); bool kit = n.kind == "kit", ext = n.kind == "ext"; // ext = 바깥에 덧붙인 조각(받침, 다리 칸, 피해)
                r.sharedMaterials = kit || ext ? slots[n.mesh].Select(Mat).ToArray() : new[] { Mat(HullSet(n.mesh)) };
                if (n.mesh == "cargo_frame" || n.mesh == "cargo_back" || n.mesh.StartsWith("cargo_ramp")) { t.GetComponent<MeshFilter>().sharedMesh = Retile(meshes[n.mesh], slots[n.mesh]); r.sharedMaterials = slots[n.mesh].Select(m => Mat(m == "plate" ? "door" : m == "EmitWhite" ? "EmitSoft" : m)).ToArray(); }
                if (meshes[n.mesh].subMeshCount != r.sharedMaterials.Length) throw new InvalidOperationException($"재질 수가 다르다: {n.mesh} {meshes[n.mesh].subMeshCount} / {r.sharedMaterials.Length}");
                if (ext && slots[n.mesh].All(m => m.StartsWith("dmg_") || m == "flame" || m.StartsWith("Emit"))) r.shadowCastingMode = ShadowCastingMode.Off;
                if (kit) r.forceMeshLod = 0; /* 실내 부품은 단순화하면 벽판이 뿔처럼 깨진다(식당 문 옆). 가까이서만 보므로 원래 모양으로 그린다 */ if (n.name.StartsWith("Dmg_") || n.name.StartsWith("Pod") && n.name.EndsWith("_Mount")) r.forceMeshLod = 0; /* 찢긴 얇은 판도 같은 까닭 */ if (kit) r.shadowCastingMode = ShadowCastingMode.Off; // 실내는 외피가 해를 가린다
            }
            foreach (var r in made["BellyDeck"].GetComponentsInChildren<MeshRenderer>().Concat(made["Side"].GetComponentsInChildren<MeshRenderer>())) r.shadowCastingMode = ShadowCastingMode.On;

            int doors = 0; foreach (Node n in model.nodes) if (n.kind == "kit") doors += OpenSetup.Fit(made[n.name], n.mesh, open, meshes, Mat, doors * 31 + 7); Debug.Log($"[Ship] 여닫는 문과 서랍 {doors}개");

            // ---------- 움직이는 부품 ----------
            var rig = root.AddComponent<ShipRig>(); int Count(string p) => Enumerable.Range(0, 9).TakeWhile(i => made.ContainsKey(p + i)).Count();
            rig.legs = Enumerable.Range(0, Count("Leg")).Select(i => { Transform P(string n) => made[$"Leg{i}_{n}"]; return new ShipRig.Leg { mount = P("mount"), thigh = P("thigh"), link = P("link"), shin = P("shin"), foot = P("foot"), mainCylinder = P("pcyl"), mainRod = P("prod"), ankleCylinder = P("scyl"), ankleRod = P("srod"), up = model.gear[i].up, down = model.gear[i].down, sole = model.gear[i].sole }; }).ToArray();
            rig.covers = model.doors.Select(d => new ShipRig.Cover { part = made[d.node], lift = d.lift, slide = d.slide, axis = d.axis, angle = d.angle }).ToArray(); rig.podStow = model.podStow;
            rig.pods = Enumerable.Range(0, Count("Pod")).Select(i => made[$"Pod{i}_Body"]).ToArray(); rig.turrets = Enumerable.Range(0, Count("Turret")).Select(i => made[$"Turret{i}_Yaw"]).ToArray(); rig.guns = Enumerable.Range(0, rig.turrets.Length).Select(i => made[$"Turret{i}_Gun"]).ToArray(); rig.radar = made["Radar"];
            Transform[] Tilt(string part) => !made.ContainsKey($"Pod0_{part}0") ? new Transform[0] : Enumerable.Range(0, rig.pods.Length * 2).Select(k => made[$"Pod{k / 2}_{part}{k % 2}"]).ToArray(); rig.tiltCyls = Tilt("Cyl"); rig.tiltRods = Tilt("Rod"); rig.tiltEyes = rig.tiltRods.Select(t => t.localPosition).ToArray();
            rig.flames = Enumerable.Range(0, rig.pods.Length).Select(i => made[$"Pod{i}_Flame"]).ToArray();
            rig.brokenPod = Array.FindIndex(rig.pods, p => p.parent.localPosition.x > 0f && p.parent.localPosition.z > 0f); rig.CaptureHome(); // 왼쪽 뒤 추진기가 고장 나 있다

            var ship = root.AddComponent<ShipController>(); ship.rig = rig; ship.ramp = made["Cargo_Ramp"]; ship.leaf = made["Cargo_Leaf"]; ship.rampSlides = Enumerable.Range(0, 4).Select(i => made[$"Cargo_Slide{i}"]).ToArray();
            ship.leafCyls = new[] { made["Cargo_Strut0_Cyl"], made["Cargo_Strut1_Cyl"] }; ship.leafRods = new[] { made["Cargo_Strut0_Rod"], made["Cargo_Strut1_Rod"] }; ship.leafTops = ship.leafCyls.Select(t => t.localPosition).ToArray(); ship.leafEnds = new[] { new Vector3(-.45f, -.78f, 1.9f), new Vector3(-.45f, -.78f, -1.9f) };
            { var skin = ship.leaf.gameObject.AddComponent<MeshCollider>(); skin.convex = true; skin.sharedMesh = ship.leaf.GetComponent<MeshFilter>().sharedMesh; } // 외판은 비스듬한 판이다. 상자로 두르면 들어 올렸을 때 모서리가 1.4m 처져 탐사차가 걸린다
            foreach (Transform t in ship.rampSlides) { Bounds b = t.GetComponent<MeshFilter>().sharedMesh.bounds; var box = t.gameObject.AddComponent<BoxCollider>(); box.center = b.center; box.size = b.size; } // 경사판 첫 장은 Col.cargoramp
            ship.interior = made["Interior"].gameObject; ship.CaptureHome();
            Transform[] Named(string p) => made.Where(k => k.Key.StartsWith(p)).Select(k => k.Value).ToArray(); ship.damage = Named("Dmg_"); ship.sound = Named("Fix_"); foreach (Transform t in ship.sound) t.gameObject.SetActive(false); // 처음에는 부서진 모습

            for (int i = 0; i < rig.pods.Length; i++) { var c = made[$"Pod{i}_Mount"]; var box = c.gameObject.AddComponent<BoxCollider>(); Bounds b = c.GetComponent<MeshFilter>().sharedMesh.bounds; box.center = b.center; box.size = Vector3.Scale(b.size, new Vector3(1f, .75f, .75f)); } // 받침은 조각보다 상자가 겉면에 더 가깝다
            var lift = made["Lift"].gameObject.AddComponent<ShipLift>(); lift.gate = made["LiftGate"]; lift.lowHeight = model.nodes.First(n => n.name == "Lift").data; lift.CaptureHome();
            foreach (Node n in model.nodes.Where(n => n.kind == "door")) { var d = made[n.name].gameObject.AddComponent<ShipDoor>(); d.right = made[n.name + "_R"]; d.left = made[n.name + "_L"]; d.pads = new Renderer[] { made[n.name + "_Pad0"].GetComponent<MeshRenderer>(), made[n.name + "_Pad1"].GetComponent<MeshRenderer>() }; d.lampSlot = Array.IndexOf(slots["doorpad"], "EmitGreen"); d.lampMaterials = new[] { Mat("EmitGreen"), Mat("EmitAmber"), Mat("EmitRed") }; }
            var side = SideHatch(root.transform, made["Side"], made["SideGate"], new[] { made["Side_Ext0"], made["Side_Ext1"] }); side.ship = ship; ship.side = side; side.visor = made["Side_Visor"];
            side.strutCyls = new[] { made["Side_Strut0_Cyl"], made["Side_Strut1_Cyl"] }; side.strutRods = new[] { made["Side_Strut0_Rod"], made["Side_Strut1_Rod"] }; foreach (Transform t in side.strutCyls.Concat(side.strutRods)) t.SetParent(side.transform, true);
            side.strutTops = side.strutCyls.Select(t => t.localPosition).ToArray(); side.strutEnds = new[] { new Vector3(.06f, .95f, .86f), new Vector3(.06f, .95f, -.86f) }; side.CaptureHome();
            var gear = new GameObject("Btn.gear").transform; gear.SetParent(made["Btn.test"].parent, false); gear.gameObject.AddComponent<BoxCollider>(); made["Btn.gear"] = gear; // 점검 단추 자리를 둘로 나눠 가운데 쪽을 이륙 준비로 쓴다
            { Transform t = made["Btn.test"]; Vector3 size = t.localScale, at = t.localPosition; float half = size.x * .5f, dir = Mathf.Sign(at.x); size.x = half - .02f; t.localScale = gear.localScale = size; t.localPosition = at + Vector3.right * dir * half * .5f; gear.localPosition = at - Vector3.right * dir * half * .5f; }
            void Button(string node, ShipButton.Kind kind) { var b = made[node].gameObject.AddComponent<ShipButton>(); b.ship = ship; b.lift = lift; b.hatch = side; b.kind = kind; }
            Button("Cargo_Leaf", ShipButton.Kind.Door); Button("Col.cargoramp", ShipButton.Kind.Door); Button("RampConsole", ShipButton.Kind.Door); Button("Btn.deploy", ShipButton.Kind.Deploy); Button("Btn.test", ShipButton.Kind.Test); Button("Lift", ShipButton.Kind.Lift); Button("CallLow", ShipButton.Kind.CallLow); Button("CallHigh", ShipButton.Kind.CallHigh); Button("SidePad", ShipButton.Kind.SideHatch); Button("Btn.gear", ShipButton.Kind.Gear);
            {
                // 램프 곁 벽의 화면: 함교까지 올라가지 않고 여기서도 외부 장비 점검을 시작한다
                Transform like = made["monitors.462"], wall = UnityEngine.Object.Instantiate(like.gameObject, like.parent).transform; wall.name = "RampTest"; wall.localPosition = Local(-5.24f, -.22f, LowerFloor + 1.75f); if (wall.GetComponentInChildren<Collider>() == null) { Bounds b = wall.GetComponent<MeshFilter>().sharedMesh.bounds; var hit = wall.gameObject.AddComponent<BoxCollider>(); hit.center = b.center; hit.size = b.size; }
                made["RampTest"] = wall; Button("RampTest", ShipButton.Kind.Test);
            }
            for (int i = 0; i < rig.legs.Length; i++) // 다리: 부딪히는 상자. 바라보면 밖에서도 램프를 내릴 수 있다
            {
                foreach (Transform t in new[] { rig.legs[i].shin, rig.legs[i].foot, rig.legs[i].link })
                {
                    Bounds b = t.GetComponent<MeshFilter>().sharedMesh.bounds; var c = new GameObject("Col").transform; c.SetParent(t, false); c.localScale = new Vector3(Mathf.Sign(t.lossyScale.x), 1f, 1f); // 뒤집힌 쪽은 되돌려 크기를 양수로
                    var box = c.gameObject.AddComponent<BoxCollider>(); box.center = Vector3.Scale(b.center, c.localScale); box.size = b.size * 0.92f;
                }
                Button($"Leg{i}", ShipButton.Kind.Door);
            }

            // ---------- 거주 모듈 ----------
            var hab = made["Hab"].gameObject.AddComponent<HabModule>(); ship.hab = hab; hab.door = made["Hab_Door"]; hab.ramp = made["Hab_Ramp"]; hab.ext0 = made["Hab_Ext0"]; hab.ext1 = made["Hab_Ext1"]; hab.rampRest = model.rampTilt * Mathf.Rad2Deg;
            hab.anchors = Enumerable.Range(0, 4).Select(i => made[$"Hab_Anchor{i}"]).ToArray(); hab.jets = Enumerable.Range(0, 4).Select(i => made[$"Hab_Jet{i}"].gameObject).ToArray();
            var glow = new GameObject("Jet Glow").AddComponent<Light>(); glow.transform.SetParent(hab.transform, false); glow.transform.localPosition = Vector3.up * .3f; glow.type = LightType.Point; glow.color = new Color(.4f, .85f, 1f); glow.intensity = 9f; glow.range = 14f; hab.glow = glow;
            foreach (Transform t in new[] { hab.door, hab.ramp }) t.gameObject.AddComponent<HabControl>().module = hab;
            GrowthCapsuleMaker.Make(hab.transform, new Vector3(0f, 2.47f, 5.2f), Quaternion.Euler(0f, 180f, 0f)); // 신체 강화 캡슐(임시 모형)
            hab.CaptureHome(); hab.ResetState(true); ship.SetPose(0f);

            foreach (var (name, c, s) in Rooms)
            {
                var p = new GameObject($"Reflection {name}").AddComponent<ReflectionProbe>(); bool inHab = name == "Hab"; p.transform.SetParent(inHab ? hab.transform : root.transform, false); p.transform.localPosition = Local(c.x, c.y, c.z) - (inHab ? hab.transform.localPosition : Vector3.zero);
                Vector3 mid = name == "Under" ? new Vector3(0, 0, 2.4f) : name == "Lobby" || name == "Reactor" || name == "Aft" ? new Vector3(0, name == "Reactor" ? -15.06f : name == "Aft" ? -22.8f : c.y, c.z) : c; // 찍는 자리는 물체를 피하고 상자는 방에 맞춘다
                p.mode = ReflectionProbeMode.Custom; p.boxProjection = true; p.center = Local(mid.x, mid.y, mid.z) - Local(c.x, c.y, c.z); p.size = new Vector3(s.x, s.z, s.y); p.blendDistance = .15f; p.importance = name == "Under" ? 1 : 2; p.resolution = 128; p.hdr = true; p.nearClipPlane = .1f; p.farClipPlane = 60f;
            }
            foreach (BoxCollider b in made["Hab"].GetComponentsInChildren<BoxCollider>()) // 거주 모듈의 두꺼운 벽 상자는 비스듬한 외판 밖으로 1m 넘게 나온다: 안쪽 면은 두고 0.5m만 남긴다(그 바깥은 외판 조각이 막는다)
            {
                Transform t = b.transform; Vector3 s = t.localScale, p = t.localPosition; if (!t.name.StartsWith("Col.") || t.parent != made["Hab"] || s.y < 3f || Mathf.Min(s.x, s.z) < .9f) continue;
                if (s.x < s.z) { p.x -= Mathf.Sign(p.x) * (s.x - .5f) / 2f; s.x = .5f; } else { p.z -= Mathf.Sign(p.z) * (s.z - .5f) / 2f; s.z = .5f; } t.localScale = s; t.localPosition = p;
            }
            Solid(made); foreach (MeshFilter f in root.GetComponentsInChildren<MeshFilter>()) if ((f.name.StartsWith("Hull_bow") || f.name.StartsWith("Dmg_Nose")) && f.sharedMesh != null) { f.gameObject.AddComponent<MeshCollider>().sharedMesh = f.name.StartsWith("Hull_bow") ? Part(f, root.transform, SideWay, false) : f.sharedMesh; Debug.Log($"[Region] 겉면 그대로의 충돌체 {f.name}: 꼭짓점 {f.sharedMesh.vertexCount}"); } // 뱃머리는 볼록한 조각 사이가 비어 눈이 외판 속으로 들어갔다
            foreach (MeshFilter f in root.GetComponentsInChildren<MeshFilter>()) if (f.name.StartsWith("Hull_stern") && f.sharedMesh != null) f.gameObject.AddComponent<MeshCollider>().sharedMesh = Part(f, root.transform, SternTop, true); // 지붕 뒤쪽 볼록한 조각 사이로 총알이 지나갔다
            LockSetup.Attach(root.transform, ship, side); BenchDressing.Apply(root.transform);
            var prefab = PrefabUtility.SaveAsPrefabAsset(root, $"{Dir}/Ship.prefab"); UnityEngine.Object.DestroyImmediate(root);
            Debug.Log($"[Region] 개척함: 물체 {model.nodes.Length}, 조명 {model.nodes.Count(n => n.kind == "light")}, 문 {model.nodes.Count(n => n.kind == "door")}, 고장 난 추진기 {rig.brokenPod}"); return prefab;
        }

        /// <summary>동면 장치마다 누가 자는가. 빈 값은 서리가 짙어 안이 보이지 않는 경고 상태다(CHR-0003: 일부 장치는 경고 상태).</summary>
        private static readonly string[] Asleep = { "Crew_A", "Crew_B", "Crew_C", "Crew_D", "" };

        /// <summary>동면 장치 하나를 상태 조각으로 세우고 자는 크루를 넣는다. 원점과 방향은 옛 장치(cryo)와 같다. 크루는 움직이지 않는다. 프리팹이 없으면 false(옛 장치를 그대로 쓴다).</summary>
        private static bool Sleeper(Transform at, int i)
        {
            const string people = WeaponAssembler.Gear + "/people/"; string who = Asleep[i % Asleep.Length]; bool warn = who.Length == 0; var shell = AssetDatabase.LoadAssetAtPath<GameObject>(people + "cryo_pod_states/machines/cryo_pod_states.prefab"); var crew = warn ? null : AssetDatabase.LoadAssetAtPath<GameObject>($"{people}cryo_crew/machines/{who}.prefab");
            if (shell == null || !warn && crew == null) { Debug.LogWarning("[Region] 동면 장치나 크루 프리팹이 없다. MachineCatalog를 먼저 돌린다"); return false; }
            Transform Add(GameObject prefab, float cut) // 프리팹의 모형은 앞이 +Z가 되게 90도 돌아 있다. 되돌리면 장치와 맞는다. cut보다 작게 보이면 끈다
            {
                Transform t = UnityEngine.Object.Instantiate(prefab.transform.Find("Model").gameObject, at).transform; t.name = prefab.name; t.localPosition = Vector3.zero; t.localRotation = Quaternion.identity; foreach (Collider c in t.GetComponentsInChildren<Collider>(true)) UnityEngine.Object.DestroyImmediate(c);
                Renderer[] all = t.GetComponentsInChildren<Renderer>(true); foreach (Renderer r in all) r.shadowCastingMode = ShadowCastingMode.Off; var g = t.gameObject.AddComponent<LODGroup>(); g.SetLODs(new[] { new LOD(cut, all) }); g.RecalculateBounds(); return t;
            }
            foreach (Transform t in Add(shell, .05f).GetComponentsInChildren<Transform>(true)) switch (t.name) { case "Glass_Heavy": case "Sign_Warn": case "Strips_Warn": t.gameObject.SetActive(warn); break; case "Glass_Light": case "Sign_OK": t.gameObject.SetActive(!warn); break; case "Sign_Off": case "Bed_Empty": t.gameObject.SetActive(false); break; }
            if (!warn) Add(crew, .1f); return true;
        }

        /// <summary>옆 에어록 바깥문: 접히는 외판(plate)을 자식으로 두고 줄 넷을 단다. 판을 바라봐도 조작된다.</summary>
        private static ShipSideHatch SideHatch(Transform root, Transform plate, Transform gate, Transform[] slides)
        {
            var side = new GameObject("SideHatch").AddComponent<ShipSideHatch>(); side.transform.SetParent(root, false); side.plate = plate; side.gate = gate; plate.SetParent(side.transform, true);
            Vector3 hinge = plate.localPosition; side.cableTops = new Vector3[4]; side.cableEnds = new Vector3[4]; side.cables = new Transform[4];
            for (int i = 0; i < 4; i++) // 앞의 둘은 바깥 모서리, 뒤의 둘은 경첩 쪽
            {
                float z = i % 2 == 0 ? -.84f : .84f; bool outer = i < 2; side.cableTops[i] = hinge + new Vector3(outer ? .35f : .02f, outer ? 2f : .05f, z); side.cableEnds[i] = new Vector3(0f, outer ? 1.9f : .1f, z);
                var cable = GameObject.CreatePrimitive(PrimitiveType.Cylinder); UnityEngine.Object.DestroyImmediate(cable.GetComponent<Collider>()); cable.name = $"Cable{i}"; cable.transform.SetParent(side.transform, false); cable.GetComponent<MeshRenderer>().sharedMaterial = Mat("Cable"); side.cables[i] = cable.transform;
            }
            foreach (Transform t in slides) { Bounds b = t.GetComponent<MeshFilter>().sharedMesh.bounds; var box = t.gameObject.AddComponent<BoxCollider>(); box.center = b.center; box.size = b.size; }
            side.slides = slides; side.CaptureHome(); return side;
        }

        /// <summary>배 프리팹이 없거나 모델보다 오래됐는가. 다시 만들면 안쪽 물체의 번호가 바뀌어, 먼저 지은 장면이 배 안의 부품을 잃는다(동면 장치 뚜껑). 그래서 지역이 만들고 체험 장면은 그대로 쓴다. 환경 변수 RPG_SHIP=1이면 늘 다시 만든다.</summary>
        public static bool Stale()
        {
            string path = $"{Dir}/Ship.prefab"; if (!File.Exists(path) || Environment.GetEnvironmentVariable("RPG_SHIP") == "1") return true; DateTime made = File.GetLastWriteTimeUtc(path);
            return Directory.GetFiles(Dir, "ship*.fbx").Concat(Directory.GetFiles($"{Dir}/Source~", "*.json")).Any(f => File.GetLastWriteTimeUtc(f) > made) || LockSetup.Newer(made);
        }

        /// <summary>실내 모듈 메시 하나의 재질 목록.</summary>
        public static Material[] KitMaterials(string name) => JsonUtility.FromJson<Model>(File.ReadAllText($"{Dir}/Source~/ship.json")).meshes.First(m => m.name == name).mats.Select(Mat).ToArray();

        /// <summary>실내 모듈 하나를 바깥에 놓을 물건으로 만든다(짐 상자, 탱크). BuildPrefab 뒤에 부른다.</summary>
        public static GameObject KitProp(string name)
        {
            string path = $"{Dir}/Prop_{name}.prefab"; if (props.TryGetValue(name, out var done) && done != null) return done;
            var model = JsonUtility.FromJson<Model>(File.ReadAllText($"{Dir}/Source~/ship.json")); var go = new GameObject(name); var all = Meshes(); var mesh = all[name]; var open = OpenSetup.Load(); go.AddComponent<MeshFilter>().sharedMesh = mesh; go.AddComponent<MeshRenderer>().sharedMaterials = (open.meshes.FirstOrDefault(m => m.name == name)?.mats ?? model.meshes.First(m => m.name == name).mats).Select(Mat).ToArray(); if (OpenSetup.Fit(go.transform, name, open, all, Mat, 5) == 0) go.AddComponent<BoxCollider>();
            var prefab = PrefabUtility.SaveAsPrefabAsset(go, path); UnityEngine.Object.DestroyImmediate(go); return props[name] = prefab;
        }

        /// <summary>이름 규칙: Light.색.번호[.pulse|.hatch], 크기 = (거리, 세기). 세기는 블렌더 점광(와트 = 세기×11)과 밝기가 같게 바꾼다.</summary>
        private static void Lamp(Transform t, Node n)
        {
            var l = t.gameObject.AddComponent<Light>(); l.type = LightType.Point; l.color = LampColor[n.name.Split('.')[1]].gamma; l.range = n.scale.x * 1.5f; l.intensity = n.scale.z * 11f / (4f * Mathf.PI * Mathf.PI) * (n.name == "Light.warm.cargo" ? .5f : 1f); /* 문 안쪽 벽이 바깥 풍경보다 먼저 눈에 들지 않게 */ l.shadows = LightShadows.None;
            if (n.name.EndsWith(".pulse")) { var f = t.gameObject.AddComponent<LightFlicker>(); f.mode = LightFlicker.Mode.Pulse; f.speed = .8f; }
        }

        /// <summary>장면에 놓은 배의 방마다 비침을 찍어 둔다(하늘이 실내 바닥에 비치지 않게).</summary>
        public static void BakeReflections(GameObject ship, string dir)
        {
            Directory.CreateDirectory(dir);
            foreach (var p in ship.GetComponentsInChildren<ReflectionProbe>())
            {
                string path = $"{dir}/{p.name.Replace(' ', '_')}.exr"; bool ok = Lightmapping.BakeReflectionProbe(p, path); AssetDatabase.ImportAsset(path); if (AssetImporter.GetAtPath(path) is TextureImporter ti && ti.textureShape != TextureImporterShape.TextureCube) { ti.textureShape = TextureImporterShape.TextureCube; ti.SaveAndReimport(); } // 처음 굽는 폴더에서는 2D로 들어올 때가 있다
                p.customBakedTexture = AssetDatabase.LoadAssetAtPath<Texture>(path); EditorUtility.SetDirty(p); PrefabUtility.RecordPrefabInstancePropertyModifications(p); // 적어 두지 않으면 저장한 장면에서 빠진다
                Debug.Log($"[Region] 비침 {p.name}: {(ok && p.customBakedTexture != null ? "완료" : "실패")}");
            }
        }
    }
}
