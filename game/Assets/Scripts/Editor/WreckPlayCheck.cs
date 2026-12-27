using System.Collections;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using UnityEditor;
using UnityEngine;
using static RPG.EditorTools.CheckKit;

namespace RPG.EditorTools
{
    /// <summary>점검 5(잔해): 배치 정보의 조각이 모두 있고, 먼 거리 모형과 충돌 모양이 붙었고, 지형 위에 놓인 이야기 자리의 조각에 손이 닿는다.</summary>
    public static class WreckPlayCheck
    {
        [MenuItem("RPG/점검/난파선 잔해")] public static void Run() => CheckKit.Run("Wreck", () =>
        {
            var data = new TerrainData { heightmapResolution = 129, size = new Vector3(400f, 60f, 400f) }; var h = new float[129, 129]; for (int y = 0; y < 129; y++) for (int x = 0; x < 129; x++) h[y, x] = .2f + Mathf.PerlinNoise(x * .04f, y * .04f) * .1f; data.SetHeights(0, 0, h); GameObject land = Terrain.CreateTerrainGameObject(data); land.transform.position = new Vector3(-200f, 0f, -200f); AssetDatabase.CreateAsset(data, DataPath); // 장면과 함께 읽히게
            MakePlayer(new Vector3(0f, 25f, -30f), 0f, PlayerKit.Arms.Owned); WreckPlacer.NearPiece(new Vector3(0f, 0f, 0f)); float x2 = -150f; foreach (string p in WreckPlacer.Rows($"{WeaponAssembler.Gear}/{WreckPlacer.Set}", WreckPlacer.Layout).Select(r => r.piece).Distinct()) { GameObject a = WreckPlacer.Piece(WreckPlacer.Set, p); if (a == null) continue; var g = (GameObject)PrefabUtility.InstantiatePrefab(a); g.name = "Show_" + p; g.transform.position = new Vector3(x2, 40f, 120f); x2 += 45f; }
        }, false);
        private const string DataPath = "Assets/Scenes/_WreckCheckTerrain.asset";

        internal static IEnumerator Script()
        {
            yield return .5f; List<string> names = WreckPlacer.Rows($"{WeaponAssembler.Gear}/{WreckPlacer.Set}", WreckPlacer.Layout).Select(r => r.piece).Distinct().ToList(); Report("배치 정보를 읽었다", names.Count > 0, string.Join(", ", names)); bool lods = File.Exists($"{WeaponAssembler.Gear}/{WreckPlacer.Set}/{Path.GetFileName(WreckPlacer.Set)}_lod.fbx");
            foreach (string n in names) { GameObject g = GameObject.Find("Show_" + n); LODGroup l = g != null ? g.GetComponent<LODGroup>() : null; Collider[] c = g != null ? g.GetComponentsInChildren<Collider>() : new Collider[0]; Report($"{n}: 조각, 먼 거리 모형, 충돌", l != null && (!lods || l.lodCount == 3) && c.Length > 0, l != null ? $"단계 {l.lodCount}, 충돌체 {c.Length}, 충돌 면 {c.OfType<MeshCollider>().Where(m => m.sharedMesh != null).Sum(m => m.sharedMesh.triangles.Length / 3)}" : ""); }
            GameObject comm = GameObject.Find(WreckPlacer.NearName); Report("이야기 자리의 개척선 조각", comm != null); if (comm != null) { Terrain t = Terrain.activeTerrain; foreach (Transform p in comm.transform) { if (p.GetComponentInChildren<MeshFilter>() == null) continue; Bounds b = WeaponAssembler.BoundsOf(p, null); float y = t.SampleHeight(b.center) + t.transform.position.y; Report($"{p.name}: 땅에 놓였다", b.min.y < y + .4f && b.max.y > y + .1f, $"아래 {b.min.y - y:F1}m, 위 {b.max.y - y:F1}m"); } Report("손이 닿는 충돌체가 있다", comm.GetComponentInChildren<Collider>() != null); }
            AssetDatabase.DeleteAsset(DataPath);
        }
    }
}
