using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using UnityEditor;
using UnityEngine;
using UnityEngine.Rendering;
using Object = UnityEngine.Object;

namespace RPG.EditorTools
{
    /// <summary>
    /// 우주복을 벗은 몸(작업복 차림)의 프리팹. tools/world/crew_bare.py가 만든 뼈대 모델에 크루 재질을 입힌다.
    /// 사람 자료(Characters/Crew)는 공개 저장소에 없다. 없으면 null을 돌려주고, 부르는 쪽은 우주복 몸을 그대로 쓴다.
    /// </summary>
    public static class CrewBare
    {
        private const string Dir = "Assets/World/Characters/Crew";
        /// <summary>CoopBank 번호마다의 사람: 주인공, 기술자, 의무관, 남성 승무원, 조종사.</summary>
        public static readonly string[] Who = { "m1", "w2", "a1", "m2", "w1" };

        private static Material Mat(string id, string slot)
        {
            string n = slot.Split('.')[0]; if (n.StartsWith("Tied")) return Made(id, n); if (n.StartsWith(id + "_")) n = n.Substring(id.Length + 1) switch { "body" => "WearBody", "panel" => "WearPanel", "skin" => "WearSkin", string o => o };
            var m = AssetDatabase.LoadAssetAtPath<Material>($"{Dir}/{id}/M_{id}_{n}.mat"); if (m == null) throw new FileNotFoundException($"크루 재질이 없다: {id} {slot}"); return m;
        }

        /// <summary>허리에 묶은 차림의 살·윗옷·천. 살은 그 사람 얼굴과 같은 셰이더와 산란을 쓰고 색만 몸 그림으로 바꾼다.</summary>
        private static Material Made(string id, string n)
        {
            string path = $"{Dir}/{id}/M_{id}_{n}.mat"; bool skin = n == "TiedSkin"; var from = AssetDatabase.LoadAssetAtPath<Material>($"{Dir}/{id}/M_{id}_Head.mat"); var m = AssetDatabase.LoadAssetAtPath<Material>(path); if (m == null) { m = skin ? new Material(from) : new Material(Shader.Find("Universal Render Pipeline/Lit")); AssetDatabase.CreateAsset(m, path); }
            if (skin) { m.CopyPropertiesFromMaterial(from); foreach (string t in m.GetTexturePropertyNames()) if (t is "_RoughMap" or "_LidMap" or "_LidNorm" or "_LidMask") m.SetTexture(t, null); m.SetTexture("_BaseMap", Tex($"{Dir}/{id}/{id}_skin2_c.png", false)); m.SetTexture("_BumpMap", Tex($"{Dir}/Shared/body_n.png", true)); m.SetFloat("_RoughScale", 1f); m.SetFloat("_RoughAdd", .06f); foreach (string f in new[] { "_VertCol", "_Occ", "_Sheen", "_LashLine", "_HairOn", "_Wrinkle", "_Makeup", "_LidTwo", "_Blink" }) if (m.HasProperty(f)) m.SetFloat(f, 0f); /* 얼굴 그림에만 있는 것(그늘, 화장, 머리카락, 주름)을 끈다 */ if (m.HasProperty("_HairLift")) m.SetFloat("_HairLift", 1f); }
            else
            {
                bool top = n == "TiedTop"; Texture2D weave = Tex($"{Dir}/Shared/{(top ? "knit" : "canvas")}_n.png", true); m.SetFloat("_Smoothness", top ? .24f : .16f); m.SetFloat("_Metallic", 0f);
                if (top) { m.SetColor("_BaseColor", id[0] == 'm' ? new Color(.105f, .11f, .12f) : new Color(.075f, .08f, .09f)); m.SetTexture("_BumpMap", weave); m.SetTextureScale("_BaseMap", Vector2.one * 26f); m.SetFloat("_BumpScale", .55f); m.EnableKeyword("_NORMALMAP"); }
                else { m.SetTexture("_BaseMap", Tex($"{Dir}/{id}/{id}_tie_c.png", false)); m.SetTexture("_DetailNormalMap", weave); m.SetFloat("_DetailNormalMapScale", .7f); m.SetTextureScale("_DetailAlbedoMap", Vector2.one * 30f); m.EnableKeyword("_DETAIL_MULX2"); }
            }
            EditorUtility.SetDirty(m); return m;
        }
        private static Texture2D Tex(string path, bool normal) { var ti = (TextureImporter)AssetImporter.GetAtPath(path); if (normal && ti.textureType != TextureImporterType.NormalMap) { ti.textureType = TextureImporterType.NormalMap; ti.anisoLevel = 4; ti.SaveAndReimport(); } return AssetDatabase.LoadAssetAtPath<Texture2D>(path); }

        /// <summary>1인칭 맨팔의 겉모습. 뼈는 우주복 팔과 이름이 같아 메시만 바꿔 단다(ViewModel.Dress).</summary>
        public static GameObject Arms(string id)
        {
            string fbx = $"{Dir}/{id}/{id}_arms.fbx", path = $"{Dir}/{id}/Arms_{id}.prefab"; if (!File.Exists(fbx)) return null; Same(ViewSetup.Rig(fbx), AssetDatabase.LoadAssetAtPath<GameObject>("Assets/World/Props/gear/hands/arms_fp/arms_fp.fbx")); GameObject g = Object.Instantiate(ViewSetup.Rig(fbx)); try { foreach (var r in g.GetComponentsInChildren<SkinnedMeshRenderer>(true)) r.sharedMaterials = r.sharedMaterials.Select(m => Mat(id, m.name)).ToArray(); if (g.TryGetComponent(out Animator a)) Object.DestroyImmediate(a); return PrefabUtility.SaveAsPrefabAsset(g, path); } finally { Object.DestroyImmediate(g); }
        }

        /// <summary>두 팔 모델의 쉬는 자세가 같은지 본다. 다르면 맨팔이 뼈에 엉뚱하게 붙는다.</summary>
        internal static void Same(GameObject mine, GameObject suit)
        {
            var at = new Dictionary<string, Matrix4x4>(); foreach (var r in suit.GetComponentsInChildren<SkinnedMeshRenderer>(true)) for (int i = 0; i < r.bones.Length; i++) at[r.bones[i].name] = r.sharedMesh.bindposes[i];
            var skin = mine.GetComponentInChildren<SkinnedMeshRenderer>(true); Matrix4x4? first = null; float worst = 0f; int lost = 0;
            for (int i = 0; i < skin.bones.Length; i++) { if (!at.TryGetValue(skin.bones[i].name, out Matrix4x4 b)) { lost++; continue; } Matrix4x4 d = b.inverse * skin.sharedMesh.bindposes[i]; first ??= d; for (int k = 0; k < 16; k++) worst = Mathf.Max(worst, Mathf.Abs(d[k] - first.Value[k])); }
            Debug.Log($"[Bare] 맨팔: 뼈 {skin.bones.Length}, 짝 없는 뼈 {lost}, 쉬는 자세 차이 {worst:F4}, 첫 행렬 {first?.GetRow(0)} {first?.GetRow(1)} {first?.GetRow(2)}"); if (lost > 0 || worst > .02f) throw new InvalidOperationException("맨팔과 우주복 팔의 뼈가 맞지 않는다");
        }

        /// <summary>top = 동작 길의 첫 마디 이름. own = 1인칭용(머리는 그림자만 진다). hips = 골반 높이(m).</summary>
        public static GameObject Prefab(string id, string top, bool own, out float hips, bool tied = false)
        {
            hips = 1f; string kind = own ? "Own" : tied ? "Tied" : "Bare", fbx = $"{Dir}/{id}/{id}_{(tied || own ? "tied" : "bare")}.fbx", path = $"{Dir}/{id}/{kind}_{id}.prefab"; if (!File.Exists(fbx)) { Debug.LogWarning($"[Bare] {id}: 사람 자료가 없어 우주복 몸을 쓴다"); return null; }
            foreach (string t in Directory.GetFiles($"{Dir}/{id}", "*.png")) if (AssetImporter.GetAtPath(t.Replace('\\', '/')) is TextureImporter ti && ti.maxTextureSize > 2048) { ti.maxTextureSize = 2048; ti.SaveAndReimport(); }
            GameObject inst = Object.Instantiate(ViewSetup.Rig(fbx)); inst.name = "Model"; var root = new GameObject((own ? "Own_" : "Bare_") + id);
            try
            {
                inst.transform.SetPositionAndRotation(Vector3.zero, inst.transform.rotation); Dictionary<string, Transform> bones = ViewSetup.Bones(inst); Transform up = bones["Hips"]; while (up.parent != inst.transform) up = up.parent; if (!string.IsNullOrEmpty(top)) up.name = top; hips = bones["Hips"].localPosition.magnitude;
                Vector3 toe = bones["Toe_L"].position - bones["Foot_L"].position; toe.y = 0f; inst.transform.rotation = Quaternion.Euler(0f, -Mathf.Round(Mathf.Atan2(toe.x, toe.z) * Mathf.Rad2Deg / 90f) * 90f, 0f) * inst.transform.rotation; inst.transform.SetParent(root.transform, true);
                var animator = inst.TryGetComponent(out Animator had) ? had : inst.AddComponent<Animator>(); animator.avatar = null; animator.runtimeAnimatorController = null; animator.applyRootMotion = false; animator.cullingMode = AnimatorCullingMode.AlwaysAnimate;
                SkinnedMeshRenderer[] all = inst.GetComponentsInChildren<SkinnedMeshRenderer>(true); foreach (SkinnedMeshRenderer r in all) { r.sharedMaterials = r.sharedMaterials.Select(m => Mat(id, m.name)).ToArray(); r.updateWhenOffscreen = own; r.shadowCastingMode = own && !r.name.StartsWith("Mesh_Wear") ? ShadowCastingMode.ShadowsOnly : ShadowCastingMode.On; }
                SkinnedMeshRenderer far = all.FirstOrDefault(r => r.name.EndsWith("_LOD1"));
                if (own) foreach (string s in new[] { "UpperArm_L", "UpperArm_R" }) bones[s].localScale = Vector3.one * .001f; // 1인칭 팔은 따로 그린다
                if (own) { if (far != null) Object.DestroyImmediate(far.gameObject); foreach (SkinnedMeshRenderer r in all) if (r != null && (r.name.Contains("Eyes") || r.name.Contains("Mouth") || r.name.Contains("Lash") || r.name.Contains("Tear") || r.name.Contains("Wisps") || r.name.Contains("Bag"))) Object.DestroyImmediate(r.gameObject); }
                else { Renderer[] near = all.Where(r => r != far).ToArray(), thin = near.Where(r => r.name is "Mesh_Head" or "Mesh_Hair" or "Mesh_HairCap" or "Mesh_HeadUnder").Append(far).Where(r => r != null).ToArray(); var g = root.AddComponent<LODGroup>(); g.SetLODs(new[] { new LOD(.22f, near), new LOD(.012f, thin) }); g.RecalculateBounds(); }
                var made = PrefabUtility.SaveAsPrefabAsset(root, path); Debug.Log($"[Bare] {id}{(own ? " 1인칭" : "")}: 골반 {hips:F2}m, 면 {all.Where(r => r != null).Sum(r => (int)(r.sharedMesh.GetIndexCount(0) / 3))}, 재질 {all.Where(r => r != null).SelectMany(r => r.sharedMaterials).Distinct().Count()}"); return made;
            }
            finally { Object.DestroyImmediate(root); if (inst != null) Object.DestroyImmediate(inst); }
        }
    }
}
