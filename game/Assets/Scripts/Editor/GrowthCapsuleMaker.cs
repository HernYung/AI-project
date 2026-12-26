using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using RPG.Growth;
using RPG.Machines;
using UnityEditor;
using UnityEngine;

namespace RPG.EditorTools
{
    /// <summary>시술 캡슐을 놓는다. 구운 모델(Props/growth_capsule)이 있으면 그것을, 없으면 상자와 원통의 임시 모델을 쓴다. 폭 1.5m, 깊이 1.4m, 높이 2.6m, 앞은 +Z.</summary>
    public static class GrowthCapsuleMaker
    {
        private const string Id = "growth_capsule", Dir = "Assets/World/Props/" + Id;
        private static bool Ready => new[] { ".fbx", "_color.jpg", "_normal.jpg", "_mask.png" }.All(e => File.Exists($"{Dir}/{Id}{e}"));

        public static GrowthCapsule Make(Transform parent, Vector3 at, Quaternion turn)
        {
            var root = new GameObject("GrowthCapsule").transform; root.SetParent(parent, false); root.SetLocalPositionAndRotation(at, turn);
            if (Ready) { try { return Real(root); } catch (Exception e) { Debug.LogError($"[Capsule] 모델을 놓지 못해 임시 모형을 쓴다: {e}"); foreach (Transform t in root.Cast<Transform>().ToList()) UnityEngine.Object.DestroyImmediate(t.gameObject); foreach (Component junk in root.GetComponents<Component>().Reverse()) if (!(junk is Transform)) UnityEngine.Object.DestroyImmediate(junk); } }
            Material dark = WeaponRangeBuilder.Mat("Dark", new Color32(48, 49, 45, 255), .45f, .1f), plate = WeaponRangeBuilder.Mat("Plate", new Color32(150, 146, 134, 255), .35f), light = Ship("EmitCyan") ?? plate, glass = Ship("Glass");
            Shape("Base", root, PrimitiveType.Cube, new Vector3(0, .09f, 0), new Vector3(1.5f, .18f, 1.4f), dark, true); Shape("Back", root, PrimitiveType.Cube, new Vector3(0, 1.3f, -.58f), new Vector3(1.3f, 2.3f, .24f), plate, true); Shape("Top", root, PrimitiveType.Cube, new Vector3(0, 2.46f, 0), new Vector3(1.5f, .28f, 1.4f), dark, true);
            foreach (int s in new[] { -1, 1 })
            {
                Shape("Wall", root, PrimitiveType.Cube, new Vector3(s * .65f, 1.25f, -.12f), new Vector3(.2f, 2.2f, 1.1f), plate, true); Shape("Pipe", root, PrimitiveType.Cylinder, new Vector3(s * .5f, 1.25f, -.42f), new Vector3(.09f, 1.08f, .09f), dark, false);
                Shape("Strip", root, PrimitiveType.Cube, new Vector3(s * .54f, 1.35f, .3f), new Vector3(.02f, 1.5f, .04f), light, false); Shape("Clamp", root, PrimitiveType.Cube, new Vector3(s * .68f, .5f, .35f), new Vector3(.22f, .3f, .3f), dark, false);
            }
            Shape("Bed", root, PrimitiveType.Cube, new Vector3(0, 1.1f, -.42f), new Vector3(.6f, 1.7f, .1f), dark, false);
            Transform lid = new GameObject("Lid").transform; lid.SetParent(root, false); lid.localPosition = new Vector3(-.6f, 1.25f, .5f); Material front = glass != null ? glass : plate; // 뚜껑은 왼쪽 경첩에서 열린다
            if (glass != null) Shape("Glass", lid, PrimitiveType.Cube, new Vector3(.6f, .15f, 0), new Vector3(1f, 1.7f, .03f), front, false); foreach (float y in new[] { -.95f, 1.05f }) Shape("Frame", lid, PrimitiveType.Cube, new Vector3(.6f, y, 0), new Vector3(1.2f, .14f, .08f), dark, false); foreach (float x in new[] { .06f, 1.14f }) Shape("Frame", lid, PrimitiveType.Cube, new Vector3(x, .05f, 0), new Vector3(.12f, 2.1f, .08f), dark, false);
            Transform seat = new GameObject("Seat").transform; seat.SetParent(root, false); seat.localPosition = new Vector3(0, .2f, -.05f); var fill = root.gameObject.AddComponent<BoxCollider>(); fill.center = new Vector3(0f, 1.25f, -.05f); fill.size = new Vector3(1.1f, 2.14f, .8f); /* 안을 채워 걸어 들어가 끼지 않고, 앞에 서서 보면 바로 잡힌다 */ var c = root.gameObject.AddComponent<GrowthCapsule>(); c.seat = seat; c.lid = lid; return c;
        }

        /// <summary>구운 모델: 부품과 등을 잇고, 걸리는 것은 상자로만 두고, 먼 거리 단계를 묶는다.</summary>
        private static GrowthCapsule Real(Transform root)
        {
            var inst = WeaponAssembler.Spawn($"{Dir}/{Id}.fbx"); WeaponAssembler.Paint(inst, Dir, Id); var skin = AssetDatabase.LoadAssetAtPath<Material>($"{Dir}/M_{Id}.mat"); skin.SetColor("_BaseColor", new Color(.82f, .82f, .80f)); EditorUtility.SetDirty(skin); /* 배 벽은 빛을 구워 어둡다. 그 옆에서 희게 뜨지 않게 */ Transform model = inst.transform; model.SetParent(root, false); model.SetLocalPositionAndRotation(Vector3.zero, Quaternion.identity);
            var by = new Dictionary<string, Transform>(); foreach (Transform t in model.GetComponentsInChildren<Transform>(true)) if (t != model) by[t.name] = t;
            Material strip = Own("Strip", m => { Color c = new Color32(196, 226, 255, 255); m.SetColor("_BaseColor", c); m.SetColor("_EmissionColor", c.linear * 7f); m.globalIlluminationFlags = MaterialGlobalIlluminationFlags.BakedEmissive; m.EnableKeyword("_EMISSION"); }), glass = Own("Glass", m =>
            {
                m.SetFloat("_Surface", 1f); m.SetFloat("_Blend", 0f); m.SetFloat("_SrcBlend", 5f); m.SetFloat("_DstBlend", 10f); m.SetFloat("_ZWrite", 0f); m.SetOverrideTag("RenderType", "Transparent"); m.EnableKeyword("_SURFACE_TYPE_TRANSPARENT"); m.renderQueue = 3000; m.SetColor("_BaseColor", new Color(.10f, .13f, .13f, .10f)); m.SetFloat("_Smoothness", .94f); m.SetFloat("_SpecularHighlights", 0f); m.EnableKeyword("_SPECULARHIGHLIGHTS_OFF"); // 안의 작은 불이 유리에 점으로 비치지 않게
            });
            Renderer[] all = model.GetComponentsInChildren<Renderer>(true); foreach (Renderer r in all) { bool lit = r.name.StartsWith("Strips"); r.sharedMaterials = r.sharedMaterials.Select(m => lit ? strip : m.name == "M_Glass" ? glass : m).ToArray(); if (lit) r.shadowCastingMode = UnityEngine.Rendering.ShadowCastingMode.Off; }
            // 뚜껑: 코드는 곧은 축을 돌리므로 경첩 자리에 빈 물체를 두고 그 아래에 단다
            Transform lid = Empty("Lid", root, new Vector3(-.6f, 1.25f, .5f)), seat = Empty("Seat", root, new Vector3(0, .2f, -.05f)); if ((by["Lid"].position - lid.position).magnitude > .02f) throw new InvalidOperationException($"뚜껑 원점이 다르다: {root.InverseTransformPoint(by["Lid"].position)}"); by["Lid"].SetParent(lid, true);
            var arms = root.gameObject.AddComponent<SurgeryArms>(); arms.left = Arm("ArmL", .285f); arms.right = Arm("ArmR", .298f);
            SurgeryArms.Arm Arm(string n, float reach)
            {
                Transform T(string k) => by[$"{n}_{k}"]; var a = new SurgeryArms.Arm { yaw = T("Yaw"), upper = T("Upper"), fore = T("Fore"), tool = T("Tool"), ramA = T("RamA"), rodA = T("RodA"), ramB = T("RamB"), rodB = T("RodB"), reach = reach }; var tips = new List<Renderer>(); var slots = new List<int>();
                foreach (Renderer r in a.tool.GetComponentsInChildren<Renderer>(true)) for (int i = 0; i < r.sharedMaterials.Length; i++) if (r.sharedMaterials[i].name.StartsWith("M_Emit")) { tips.Add(r); slots.Add(i); } a.tips = tips.ToArray(); a.slots = slots.ToArray(); if (tips.Count == 0) throw new InvalidOperationException($"{n}: 도구 끝의 등이 없다");
                var l = new GameObject("TipLight").AddComponent<Light>(); l.transform.SetParent(a.tool, true); l.transform.SetPositionAndRotation(a.tool.position + root.up * -.19f + root.forward * .06f, Quaternion.identity); l.type = LightType.Point; l.color = new Color32(222, 236, 255, 255); l.range = .32f; l.intensity = 0f; l.shadows = LightShadows.None; l.enabled = false; a.lamp = l; return a;
            }
            // 걸리는 것: 임시 모형과 같은 상자들
            Block(root, new Vector3(0, .09f, 0), new Vector3(1.5f, .18f, 1.4f)); Block(root, new Vector3(0, 1.3f, -.58f), new Vector3(1.5f, 2.3f, .24f)); Block(root, new Vector3(0, 2.42f, 0), new Vector3(1.4f, .36f, 1.2f)); foreach (int s in new[] { -1, 1 }) Block(root, new Vector3(s * .66f, 1.25f, 0), new Vector3(.2f, 2.2f, .92f));
            var fill = root.gameObject.AddComponent<BoxCollider>(); fill.center = new Vector3(0f, 1.25f, -.05f); fill.size = new Vector3(1.1f, 2.14f, .8f); // 안을 채워 걸어 들어가 끼지 않고, 앞에 서서 보면 바로 잡힌다
            var levels = root.gameObject.AddComponent<LODGroup>(); Renderer[] At(int n) => all.Where(r => n == 0 ? !r.name.Contains("_LOD") : r.name.EndsWith("_LOD" + n)).ToArray(); levels.SetLODs(new[] { new LOD(.42f, At(0)), new LOD(.14f, At(1)), new LOD(.02f, At(2)) }); levels.RecalculateBounds();
            var lamp = Empty("Lamp", root, new Vector3(0f, 1.45f, -.12f)).gameObject.AddComponent<Light>(); lamp.type = LightType.Point; lamp.color = new Color32(218, 234, 255, 255); lamp.intensity = .06f; lamp.range = 1.5f; lamp.shadows = LightShadows.None;
            // 문 뒤쪽 가장자리의 고무 띠: 경첩 쪽 문과 틀 사이 틈으로 빛이 새지 않게 막는다. 문과 함께 돈다
            Material rubber = Own("Seal", m => { m.SetColor("_BaseColor", new Color(.035f, .035f, .036f)); m.SetFloat("_Smoothness", .25f); m.SetFloat("_Metallic", 0f); });
            foreach (int s in new[] { -1, 1 }) { var g = GameObject.CreatePrimitive(PrimitiveType.Cube); g.name = "Seal"; UnityEngine.Object.DestroyImmediate(g.GetComponent<Collider>()); g.transform.SetParent(root, false); g.transform.localPosition = new Vector3(s * .5395f, 1.25f, .453f); g.transform.localScale = new Vector3(.019f, 1.70f, .034f); g.GetComponent<MeshRenderer>().sharedMaterial = rubber; g.transform.SetParent(lid, true); }
            var c = root.gameObject.AddComponent<GrowthCapsule>(); c.seat = seat; c.lid = lid; c.arms = arms; c.strips = all.Where(r => r.name.StartsWith("Strips")).ToArray(); c.lamp = lamp; AssetDatabase.SaveAssets(); return c;
        }

        private static Transform Empty(string name, Transform parent, Vector3 at) { var t = new GameObject(name).transform; t.SetParent(parent, false); t.localPosition = at; return t; }
        private static void Block(Transform root, Vector3 at, Vector3 size) { var b = Empty("Block", root, at).gameObject.AddComponent<BoxCollider>(); b.size = size; }
        private static Material Own(string name, Action<Material> set)
        {
            string path = $"{Dir}/M_{Id}_{name}.mat"; var m = AssetDatabase.LoadAssetAtPath<Material>(path); if (m == null) { m = new Material(Shader.Find("Universal Render Pipeline/Lit")); AssetDatabase.CreateAsset(m, path); }
            set(m); EditorUtility.SetDirty(m); return m;
        }

        private static Material Ship(string name) => AssetDatabase.LoadAssetAtPath<Material>($"Assets/World/Props/ship/M_{name}.mat");
        private static void Shape(string name, Transform parent, PrimitiveType type, Vector3 at, Vector3 size, Material mat, bool solid)
        {
            var g = GameObject.CreatePrimitive(type); g.name = name; g.transform.SetParent(parent, false); g.transform.localPosition = at; g.transform.localScale = size; g.GetComponent<MeshRenderer>().sharedMaterial = mat; if (!solid) UnityEngine.Object.DestroyImmediate(g.GetComponent<Collider>());
        }
    }
}
