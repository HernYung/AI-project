using System.Collections.Generic;
using System.Linq;
using RPG.Destruction;
using UnityEditor;
using UnityEngine;

namespace RPG.EditorTools
{
    /// <summary>부서지는 벽을 세운다(IDEA-0064). 이 별에는 사람 건물이 없으므로 바람에 깎인 얇은 바위벽과, 군체 둘레의 껍질벽으로 놓는다.</summary>
    public static class BreakSetup
    {
        private const string Dir = "Assets/World/Props/breakwall";

        private static Material Mat(string name, string color, string normal, Color tint, float smooth, float bump)
        {
            if (!AssetDatabase.IsValidFolder(Dir)) AssetDatabase.CreateFolder("Assets/World/Props", "breakwall"); string path = $"{Dir}/{name}.mat"; var m = AssetDatabase.LoadAssetAtPath<Material>(path); if (m == null) { m = new Material(Shader.Find("Universal Render Pipeline/Lit")) { name = name }; AssetDatabase.CreateAsset(m, path); }
            if (AssetImporter.GetAtPath(normal) is TextureImporter t && t.textureType != TextureImporterType.NormalMap) { t.textureType = TextureImporterType.NormalMap; t.SaveAndReimport(); }
            m.SetTexture("_BaseMap", AssetDatabase.LoadAssetAtPath<Texture2D>(color)); m.SetTexture("_BumpMap", AssetDatabase.LoadAssetAtPath<Texture2D>(normal)); m.EnableKeyword("_NORMALMAP"); m.SetFloat("_BumpScale", bump); m.SetColor("_BaseColor", tint); m.SetFloat("_Smoothness", smooth); m.SetFloat("_Metallic", 0f); EditorUtility.SetDirty(m); return m;
        }

        public static BreakWall Rock(Transform root, string name, Vector3 at, float yaw, float wide, float tall, int seed)
        {
            const string g = "Assets/World/Ground/"; BreakWall w = Wall(root, "BreakRock_" + name, at, yaw, wide, tall, seed); w.thick = .75f; w.toughness = 75f; w.bearing = 20f; w.dust = new Color(.56f, .48f, .38f);
            w.skin = Mat("M_break_rock_skin", g + "Rock061_color.jpg", g + "Rock061_normal.jpg", new Color(.86f, .76f, .66f), .12f, 1.2f); w.core = Mat("M_break_rock_core", Dir + "/fresh_color.jpg", Dir + "/fresh_normal.png", new Color(.92f, .86f, .80f), .08f, 1f); w.Make(); return w;
        }

        public static BreakWall Shell(Transform root, string name, Vector3 at, float yaw, float wide, float tall, int seed)
        {
            BreakWall w = Wall(root, "BreakHive_" + name, at, yaw, wide, tall, seed); w.thick = .6f; w.toughness = 55f; w.bearing = 26f; w.dust = new Color(.30f, .17f, .20f);
            w.skin = Mat("M_break_hive_skin", Dir + "/chitin_color.jpg", Dir + "/chitin_normal.png", Color.white, .52f, 1f); w.core = Mat("M_break_hive_core", Dir + "/flesh_color.jpg", Dir + "/flesh_normal.png", Color.white, .66f, 1f); w.Make(); return w;
        }

        private static BreakWall Wall(Transform root, string name, Vector3 at, float yaw, float wide, float tall, int seed)
        {
            var go = new GameObject(name); go.transform.SetParent(root, false); go.transform.SetPositionAndRotation(at, Quaternion.Euler(0f, yaw, 0f)); go.AddComponent<MeshFilter>(); go.AddComponent<MeshRenderer>(); go.AddComponent<MeshCollider>(); var w = go.AddComponent<BreakWall>(); w.width = wide; w.height = tall; w.seed = seed; w.buried = .8f;
            Terrain land = Object.FindFirstObjectByType<Terrain>(); if (land != null) { float H(float s) { Vector3 p = at + go.transform.right * s; return land.SampleHeight(p) + land.transform.position.y - at.y; } w.ground = new Vector2(H(-wide * .5f), H(wide * .5f)); w.buried = Mathf.Max(.8f, .5f - Mathf.Min(w.ground.x, w.ground.y)); } return w;
        }

        /// <summary>지역에 놓는다. 곳마다 길이와 방향이 다른 벽이 두셋씩 모여 숨을 자리가 된다.</summary>
        public static void Place(Transform root, IEnumerable<(string name, float x, float z)> sites)
        {
            var spots = new (string site, float turn, float far, int count, bool hive)[] { ("base", 160f, 70f, 3, false), ("mine", 200f, 48f, 3, false), ("relay", 160f, 45f, 2, false), ("farm", 110f, 48f, 2, false), ("nest", 230f, 52f, 3, true), ("spire", 210f, 60f, 3, true) }; int made = 0, seed = 11; var dice = new System.Random(64); float R(float a, float b) => a + (float)dice.NextDouble() * (b - a);
            foreach (var (site, turn, far, count, hive) in spots)
            {
                var s = sites.FirstOrDefault(o => o.name == site); if (s.name == null) continue; for (int i = 0; i < count; i++)
                {
                    float wide = R(2.8f, 5f), tall = i == 0 ? R(2.3f, 2.9f) : R(1.15f, 2.2f); if (!UseSetup.Spot(s.x, s.z, turn + i * 7f, far + i * 5f, wide * .5f, 16f, out Vector3 at, out _)) continue; float yaw = turn + 90f + R(-35f, 35f); if (hive) Shell(root, $"{site}_{i}", at, yaw, wide, tall, seed++); else Rock(root, $"{site}_{i}", at, yaw, wide, tall, seed++); made++;
                }
            }
            Debug.Log($"[Break] 부서지는 벽 {made}개");
        }
    }
}
