using System.Collections.Generic;
using System.Linq;
using RPG.Items;
using UnityEditor;
using UnityEngine;

namespace RPG.EditorTools
{
    /// <summary>사이오닉 샘(IDEA-0061의 용액 형태): 돌로 둘러싸인 얕은 물에 사이오닉이 녹아 옅게 빛난다. 지역을 지을 때 UseSetup이 놓는다.</summary>
    public static class PsiPoolMaker
    {
        private const string Dir = "Assets/World/Props/gear/field/pool";

        public static PsiPool Place(Transform root, string name, Vector3 at, Vector3 up, int seed)
        {
            var dice = new System.Random(seed); float R(float a, float b) => a + (float)dice.NextDouble() * (b - a);
            var go = new GameObject("PsiPool " + name); go.transform.SetParent(root, false); go.transform.SetPositionAndRotation(at, Quaternion.FromToRotation(Vector3.up, up)); const float wide = 1.7f;
            var water = new GameObject("Water", typeof(MeshFilter), typeof(MeshRenderer)); water.transform.SetParent(go.transform, false); water.transform.localPosition = Vector3.up * .16f; Mesh disc = Disc(wide); water.GetComponent<MeshFilter>().sharedMesh = disc; var skin = water.GetComponent<MeshRenderer>(); skin.sharedMaterial = Water(); skin.shadowCastingMode = UnityEngine.Rendering.ShadowCastingMode.Off;
            var hit = go.AddComponent<BoxCollider>(); hit.center = Vector3.up * .06f; hit.size = new Vector3(wide * 1.5f, .16f, wide * 1.5f);
            Terrain land = Object.FindFirstObjectByType<Terrain>(); GameObject[] stones = AssetDatabase.FindAssets("t:GameObject", new[] { "Assets/World/Props/crash" }).Select(AssetDatabase.GUIDToAssetPath).Where(p => p.EndsWith(".prefab") && System.IO.Path.GetFileName(p).StartsWith("Rock_")).Select(AssetDatabase.LoadAssetAtPath<GameObject>).Where(p => p != null).ToArray(); if (stones.Length == 0) stones = AssetDatabase.FindAssets("boulder t:GameObject", new[] { "Assets/World/Props/boulder" }).Select(AssetDatabase.GUIDToAssetPath).Select(AssetDatabase.LoadAssetAtPath<GameObject>).Where(p => p != null).ToArray();
            void Put(GameObject prefab, float turn, float far, float size, float sink, bool solid)
            {
                var s = (GameObject)PrefabUtility.InstantiatePrefab(prefab, go.transform); s.name = solid ? "Stone" : "Shard"; s.transform.localPosition = Vector3.zero; s.transform.rotation = Quaternion.Euler(R(-14f, 14f), R(0f, 360f), R(-14f, 14f)); Bounds b = WeaponAssembler.BoundsOf(s.transform, null); s.transform.localScale *= size / Mathf.Max(.01f, Mathf.Max(b.size.x, b.size.z));
                Vector3 p = go.transform.position + Quaternion.Euler(0f, turn, 0f) * Vector3.forward * far; p.y = land != null ? land.SampleHeight(p) + land.transform.position.y : go.transform.position.y; b = WeaponAssembler.BoundsOf(s.transform, null); s.transform.position += p - new Vector3(b.center.x, b.min.y + b.size.y * sink, b.center.z); if (!solid) foreach (Collider c in s.GetComponentsInChildren<Collider>()) Object.DestroyImmediate(c);
            }
            Rim(go.transform, land, wide, seed); var dark = stones.Where(s => s.name.Contains("Boulder") || s.name.StartsWith("Rock_")).ToArray(); float heap = R(0f, 360f); for (int i = 0; i < 5 && dark.Length > 0; i++) Put(dark[dice.Next(dark.Length)], heap + R(-38f, 38f), wide * R(1.35f, 1.75f), R(.35f, 1.15f), R(.35f, .5f), true); // 돌은 한쪽에만 몰려 있다
            GameObject crystal = GearCatalog.Piece("field/ores", "Ore_CrystalVein"); for (int i = 0; i < 6; i++) Put(crystal, heap + 150f + R(-55f, 55f), wide * R(1.02f, 1.3f), R(.25f, .7f), .3f, false);
            foreach (Transform t in go.GetComponentsInChildren<Transform>()) if (t.name.StartsWith("Ore_")) t.name = "Shard";
            var lamp = new GameObject("Glow").AddComponent<Light>(); lamp.transform.SetParent(go.transform, false); lamp.transform.localPosition = Vector3.up * .9f; lamp.type = LightType.Point; lamp.color = new Color(.45f, .85f, 1f); lamp.range = 8f; lamp.intensity = 1.6f; lamp.shadows = LightShadows.None;
            var pool = go.AddComponent<PsiPool>(); pool.surface = water.transform; pool.water = skin; pool.lamp = lamp; pool.depth = .12f; return pool;
        }

        /// <summary>물에서 나온 광물이 굳어 층층이 쌓인 낮은 둔덕. 안쪽은 물속으로 내려가고 바깥은 땅으로 스며든다.</summary>
        private static void Rim(Transform root, Terrain land, float wide, int seed)
        {
            const int n = 96; float[] far = { .55f, .86f, .97f, 1.03f, 1.10f, 1.22f, 1.27f, 1.42f, 1.48f, 1.70f, 1.95f }, high = { -.12f, .06f, .21f, .25f, .22f, .20f, .12f, .11f, .04f, .02f, -.14f }; var v = new List<Vector3>(); var uv = new List<Vector2>(); var t = new List<int>(); float Noise(float a, float k, int o) => Mathf.PerlinNoise(Mathf.Cos(a) * k + 20f + seed + o, Mathf.Sin(a) * k + 40f + o) * 2f - 1f;
            for (int j = 0; j < far.Length; j++) for (int i = 0; i <= n; i++)
            {
                float a = i % n * Mathf.PI * 2f / n, edge = 1f + .07f * Mathf.Sin(a * 3f + 1f) + .04f * Mathf.Sin(a * 7f), r = wide * edge * (far[j] + (j > 3 ? .10f * Noise(a, 2.2f, j / 2) + .03f * Noise(a, 9f, j) : .012f * Noise(a, 9f, j))); Vector3 p = root.position + root.rotation * new Vector3(Mathf.Sin(a) * r, 0f, Mathf.Cos(a) * r); float ground = land != null ? land.SampleHeight(p) + land.transform.position.y : root.position.y; float mix = Mathf.InverseLerp(3f, far.Length - 1, j); p.y = Mathf.Lerp(root.position.y, ground, mix) + high[j] * (1f + .3f * Noise(a, 3f, 7)) + .02f * Noise(a, 14f, j); v.Add(root.InverseTransformPoint(p)); uv.Add(new Vector2(p.x, p.z) * .8f);
            }
            for (int j = 0; j < far.Length - 1; j++) for (int i = 0; i < n; i++) { int q = j * (n + 1) + i; t.Add(q); t.Add(q + n + 1); t.Add(q + 1); t.Add(q + 1); t.Add(q + n + 1); t.Add(q + n + 2); }
            string path = $"{Dir}/psi_pool_rim_{seed}.asset"; var m = AssetDatabase.LoadAssetAtPath<Mesh>(path); bool fresh = m == null; if (fresh) m = new Mesh { name = "psi_pool_rim" }; m.Clear(); m.SetVertices(v); m.SetUVs(0, uv); m.SetTriangles(t, 0); m.RecalculateNormals(); if (m.normals[n * 5].y < 0f) { t.Reverse(); m.SetTriangles(t, 0); m.RecalculateNormals(); } m.RecalculateTangents(); m.RecalculateBounds(); if (fresh) AssetDatabase.CreateAsset(m, path); else EditorUtility.SetDirty(m);
            string skin = $"{Dir}/M_psi_rim.mat"; var k = AssetDatabase.LoadAssetAtPath<Material>(skin); if (k == null) { k = new Material(Shader.Find("Universal Render Pipeline/Lit")) { name = "M_psi_rim" }; AssetDatabase.CreateAsset(k, skin); } k.SetTexture("_BaseMap", AssetDatabase.LoadAssetAtPath<Texture2D>("Assets/World/Ground/Rock061_color.jpg")); k.SetTexture("_BumpMap", AssetDatabase.LoadAssetAtPath<Texture2D>("Assets/World/Ground/Rock061_normal.jpg")); k.EnableKeyword("_NORMALMAP"); k.SetFloat("_BumpScale", 1.3f); k.SetColor("_BaseColor", new Color(.78f, .74f, .68f)); k.SetFloat("_Smoothness", .38f); EditorUtility.SetDirty(k);
            var go = new GameObject("Rim_rock", typeof(MeshFilter), typeof(MeshRenderer), typeof(MeshCollider)); go.transform.SetParent(root, false); go.GetComponent<MeshFilter>().sharedMesh = m; go.GetComponent<MeshRenderer>().sharedMaterial = k; go.GetComponent<MeshCollider>().sharedMesh = m;
        }

        /// <summary>가장자리가 들쭉날쭉한 수면.</summary>
        private static Mesh Disc(float wide)
        {
            string path = $"{Dir}/psi_pool_water.asset"; var old = AssetDatabase.LoadAssetAtPath<Mesh>(path); if (old != null) return old; const int n = 40; var v = new List<Vector3> { Vector3.zero }; var uv = new List<Vector2> { Vector2.one * .5f }; var t = new List<int>();
            for (int i = 0; i < n; i++) { float a = i * Mathf.PI * 2f / n, r = wide * (1f + .07f * Mathf.Sin(a * 3f + 1f) + .04f * Mathf.Sin(a * 7f)); v.Add(new Vector3(Mathf.Sin(a) * r, 0f, Mathf.Cos(a) * r)); uv.Add(new Vector2(.5f + Mathf.Sin(a) * .48f, .5f + Mathf.Cos(a) * .48f)); t.Add(0); t.Add(i + 1); t.Add((i + 1) % n + 1); }
            var m = new Mesh { name = "psi_pool_water" }; m.SetVertices(v); m.SetUVs(0, uv); m.SetTriangles(t, 0); m.RecalculateNormals(); m.RecalculateTangents(); m.RecalculateBounds(); AssetDatabase.CreateAsset(m, path); return m;
        }

        private static Material Water()
        {
            string path = $"{Dir}/M_psi_pool.mat"; var m = AssetDatabase.LoadAssetAtPath<Material>(path); if (m == null) { m = new Material(Shader.Find("Universal Render Pipeline/Lit")) { name = "M_psi_pool" }; AssetDatabase.CreateAsset(m, path); }
            m.SetColor("_BaseColor", new Color(.012f, .05f, .065f).gamma); m.SetFloat("_Smoothness", .94f); m.SetFloat("_Metallic", 0f); m.EnableKeyword("_EMISSION"); m.globalIlluminationFlags = MaterialGlobalIlluminationFlags.None; m.SetTexture("_EmissionMap", AssetDatabase.LoadAssetAtPath<Texture2D>($"{Dir}/psi_pool_glow.png")); m.SetColor("_EmissionColor", new Color(.55f, .9f, 1f) * 3.2f); m.SetFloat("_SpecularHighlights", 0f); m.EnableKeyword("_SPECULARHIGHLIGHTS_OFF"); EditorUtility.SetDirty(m); return m;
        }
    }
}
