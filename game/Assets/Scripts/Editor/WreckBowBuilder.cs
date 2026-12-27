using System.Collections.Generic;
using System.IO;
using System.Linq;
using UnityEditor;
using UnityEngine;

namespace RPG.EditorTools
{
    /// <summary>
    /// 걸어 들어가는 개척선 앞머리(tools/world/wreck_bow.py)를 프리팹으로 만든다: 재질, 먼 거리 단계, 충돌체, 증폭기 묶음.
    /// 뿌리의 +Z가 뱃머리이고 원점은 땅 높이의 입구 가운데다. 증폭기는 AmpOn(붙어 있을 때)과 AmpOff(떼어 낸 뒤) 두 묶음이며 하나만 켠다.
    /// </summary>
    public static class WreckBowBuilder
    {
        public const string Dir = "Assets/World/Props/gear/landmarks/wreck_bow", Prefab = Dir + "/WreckBow.prefab";
        private const string Ship = "Assets/World/Props/ship", Crash = "Assets/World/Props/crash", Ground = "Assets/World/Ground/Ground080";
        private static readonly string[] Inside = { "_FrontProps", "_tray_", "_monitors_", "_Amp", "_Shaft" };

        [MenuItem("RPG/개척선 앞머리 만들기")]
        public static GameObject Build()
        {
            foreach (string t in new[] { "hull_wreck_data" }) Linear($"{Dir}/{t}.png");
            var fbx = AssetDatabase.LoadAssetAtPath<GameObject>($"{Dir}/wreck_bow.fbx"); if (fbx == null) { Debug.LogError($"[WreckBow] {Dir}/wreck_bow.fbx가 없다"); return null; }
            var root = new GameObject("WreckBow"); var body = Object.Instantiate(fbx, root.transform); body.name = "Body"; body.transform.localPosition = Vector3.zero;
            try
            {
                Transform[] all = body.GetComponentsInChildren<Transform>(true); Transform Find(string n) => all.FirstOrDefault(t => t.name == n);
                Vector3 nose = Find("P_WreckBow_Amp").position - Find("P_WreckBow_Entry").position; nose.y = 0f; body.transform.rotation = Quaternion.Euler(0f, Mathf.Abs(Vector3.SignedAngle(nose, Vector3.forward, Vector3.up)) > 90f ? 180f : 0f, 0f) * body.transform.rotation;
                var made = new Dictionary<string, Material>(); foreach (Renderer r in body.GetComponentsInChildren<Renderer>(true)) if (!r.name.StartsWith("COL_")) r.sharedMaterials = r.sharedMaterials.Select(m => Mat(r.name.Contains("_Dirt") ? "Dirt" : r.name.EndsWith("_Shaft") ? "Shaft" : r.name.EndsWith("_AmpLight") ? "AmpLight" : m.name.Split('.')[0], made)).ToArray();
                foreach (MeshFilter f in body.GetComponentsInChildren<MeshFilter>(true).Where(f => f.name.StartsWith("COL_")))
                {
                    var c = f.gameObject.AddComponent<MeshCollider>(); c.sharedMesh = f.sharedMesh; c.convex = f.name.Contains("_Box_"); Object.DestroyImmediate(f.GetComponent<MeshRenderer>()); Object.DestroyImmediate(f);
                }
                Renderer[] rs = body.GetComponentsInChildren<Renderer>(true); bool In(Renderer r) => Inside.Any(k => r.name.Contains(k)); Renderer[] Of(bool inside, int lv) => rs.Where(r => In(r) == inside && (r.name.EndsWith($"_LOD{lv}") || inside && !r.name.Contains("_LOD"))).ToArray();
                foreach (Renderer r in Of(false, 1)) if (r.TryGetComponent(out MeshFilter f) && f.sharedMesh != null) r.gameObject.AddComponent<MeshCollider>().sharedMesh = f.sharedMesh; // 겉껍데기: 상자 충돌체만으로는 바깥 벽을 총알과 몸이 지나간다
                Transform on = Group("AmpOn", root.transform), off = Group("AmpOff", root.transform);
                foreach (var (n, to) in new[] { ("Amp", on), ("AmpLight", on), ("AmpWireOn", on), ("AmpMount", on), ("AmpMountOpen", off), ("AmpWireOff", off) }) Find("WreckBow_" + n).SetParent(to, true);
                off.gameObject.SetActive(false);
                Lod(root, new[] { Of(false, 0), Of(false, 1), Of(false, 2) }, new[] { .50f, .20f, .008f }); var room = Group("Inside", root.transform); Lod(room.gameObject, new[] { Of(true, 0), Of(true, 1) }, new[] { .32f, .13f }); // 방 안 물건은 45m쯤부터 끈다
                var sun = new GameObject("SunSpot").AddComponent<Light>(); sun.transform.SetParent(root.transform, false); Vector3 a = Find("P_WreckBow_Sun").position, b = Find("P_WreckBow_SunSpot").position; sun.transform.SetPositionAndRotation(a, Quaternion.LookRotation(b - a)); sun.type = LightType.Spot; sun.spotAngle = 17f; sun.innerSpotAngle = 11f; sun.range = 6f; sun.color = new Color(1f, .94f, .83f); sun.intensity = 60f; sun.shadows = LightShadows.None;
                GameObject saved = PrefabUtility.SaveAsPrefabAsset(root, Prefab); Debug.Log($"[WreckBow] 프리팹 완성: 재질 {made.Count}개, 충돌체 {root.GetComponentsInChildren<Collider>(true).Length}개, 겉 {Of(false, 0).Length}/{Of(false, 1).Length}/{Of(false, 2).Length}, 방 {Of(true, 0).Length}/{Of(true, 1).Length}"); return saved;
            }
            finally { Object.DestroyImmediate(root); }
        }

        private static Transform Group(string name, Transform parent) { var g = new GameObject(name).transform; g.SetParent(parent, false); return g; }
        private static void Lod(GameObject on, Renderer[][] levels, float[] screen) { var g = on.AddComponent<LODGroup>(); g.SetLODs(levels.Select((r, i) => new LOD(screen[i], r)).ToArray()); g.RecalculateBounds(); }
        private static void Linear(string path) { if (AssetImporter.GetAtPath(path) is TextureImporter t && (t.sRGBTexture || t.maxTextureSize > 1024)) { t.sRGBTexture = false; t.maxTextureSize = 1024; t.SaveAndReimport(); } }
        private static Texture2D Tex(string path) { foreach (string e in new[] { ".jpg", ".png" }) { var t = AssetDatabase.LoadAssetAtPath<Texture2D>(path + e); if (t != null) return t; } Debug.LogWarning($"[WreckBow] 텍스처가 없다: {path}"); return null; }
        private static Color Lin(float r, float g, float b) => new Color(r, g, b, 1f).gamma; // Blender의 선형 값

        private static Material Mat(string name, Dictionary<string, Material> made)
        {
            name = name.StartsWith("WR_") ? name.Substring(3) : name; if (made.TryGetValue(name, out Material had)) return had;
            string path = $"{Dir}/M_{name}.mat"; string shader = name == "AmpLight" ? "Universal Render Pipeline/Lit" : name == "Shaft" ? "RPG/WreckShaft" : "RPG/Wreck"; var m = AssetDatabase.LoadAssetAtPath<Material>(path); if (m == null) { m = new Material(Shader.Find(shader)); AssetDatabase.CreateAsset(m, path); } m.shader = Shader.Find(shader); m.enableInstancing = true; made[name] = m;
            if (name == "Shaft") { m.SetColor("_Color", Lin(1f, .86f, .62f)); m.SetFloat("_Strength", .06f); EditorUtility.SetDirty(m); return m; }
            if (name == "AmpLight") { m.SetColor("_BaseColor", Lin(.05f, .16f, .30f)); m.EnableKeyword("_EMISSION"); m.globalIlluminationFlags = MaterialGlobalIlluminationFlags.RealtimeEmissive; m.SetColor("_EmissionColor", new Color(.05f, .30f, 1f) * 1.25f); EditorUtility.SetDirty(m); return m; } // 숨 쉬는 불: _EmissionColor에 0.35~1을 곱한다
            void Set(float kind, float metal, float smooth, Color? color = null, float sat = 1f) { m.SetFloat("_Kind", kind); m.SetFloat("_Metallic", metal); m.SetFloat("_Smoothness", smooth); m.SetColor("_BaseColor", color ?? Color.white); m.SetFloat("_Sat", sat); m.SetFloat("_HasMask", 0f); }
            m.SetTexture("_WreckMap", Tex($"{Dir}/hull_wreck_data")); m.SetColor("_DustColor", Lin(.36f, .27f, .165f)); string plain = name.Replace("_dead", "");
            var paint = new Dictionary<string, Color> { ["bow"] = Lin(.086f, .086f, .072f), ["mid"] = Lin(.082f, .081f, .066f), ["tower"] = Lin(.092f, .092f, .080f), ["turret"] = Lin(.080f, .080f, .068f), ["stern"] = Lin(.080f, .079f, .067f), ["leg"] = Lin(.080f, .079f, .067f) };
            switch (name)
            {
                case "primer": Set(2f, 0f, .3f); break;
                case "insul": Set(3f, 0f, .12f); m.SetTexture("_BumpMap", Tex($"{Crash}/ShipBurnt_normal")); m.SetFloat("_BumpScale", 1.4f); break;
                case "cable": Set(4f, 0f, .45f, Lin(.012f, .012f, .013f)); break;
                case "dead": Set(4f, .1f, .65f, Lin(.018f, .020f, .022f)); break;
                case "melt": Set(4f, .55f, .70f, Lin(.020f, .019f, .021f)); break;
                case "stencil": Set(5f, 0f, .25f, Lin(.50f, .485f, .44f)); break;
                case "stripe": Set(5f, 0f, .25f, Lin(.125f, .026f, .017f)); break;
                case "burnt": Set(0f, .7f, .45f, Lin(.62f, .62f, .62f), .22f); m.SetTexture("_BaseMap", Tex($"{Crash}/ShipBurnt_color")); m.SetTexture("_BumpMap", Tex($"{Crash}/ShipBurnt_normal")); m.SetFloat("_BumpScale", 1.4f); break;
                case "bow_tint": Set(0f, 0f, .28f, Lin(.50f, .50f, .50f), .74f); m.SetTexture("_BaseMap", Tex($"{Dir}/bow_tint_color")); break;
                case "Dirt": Set(0f, 0f, .05f); m.SetTexture("_BaseMap", Tex(Ground + "_color")); m.SetTexture("_BumpMap", Tex(Ground + "_normal")); break; // 능선의 땅과 같은 그림으로 바꿔 끼운다
                default:
                    Set(paint.ContainsKey(plain) ? 1f : 0f, 1f, 1f); if (paint.TryGetValue(plain, out Color p)) m.SetColor("_BasePaint", p); m.SetTexture("_BaseMap", name.EndsWith("_dead") ? Tex($"{Dir}/{name}_color") : Tex($"{Ship}/{plain}_color")); m.SetTexture("_BumpMap", Tex($"{Ship}/{plain}_normal")); m.SetTexture("_MetallicGlossMap", Tex($"{Ship}/{plain}_mask")); m.SetFloat("_HasMask", 1f); break;
            }
            EditorUtility.SetDirty(m); return m;
        }
    }
}
