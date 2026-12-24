using System;
using RPG.World;
using UnityEditor;
using UnityEngine;

namespace RPG.EditorTools
{
    /// <summary>착륙 다리 점검: 평지, 기운 땅, 울퉁불퉁한 땅에서 이륙 과정 전체를 훑어 발이 뜨거나 미끄러지지 않는지 잰다. Unity -batchmode -executeMethod RPG.EditorTools.ShipFootCheck.Run</summary>
    public static class ShipFootCheck
    {
        [MenuItem("RPG/Ship Foot Check")]
        public static void Run()
        {
            var ship = ((GameObject)PrefabUtility.InstantiatePrefab(AssetDatabase.LoadAssetAtPath<GameObject>("Assets/World/Props/ship/Ship.prefab"))).GetComponent<ShipController>(); bool ok = true;
            float Slope(float x, float z, float ax, float az) => x * Mathf.Tan(ax * Mathf.Deg2Rad) + z * Mathf.Tan(az * Mathf.Deg2Rad);
            foreach (var (name, h, bumpy) in new (string, Func<float, float, float>, bool)[] { ("평지", (x, z) => 3f, false), ("앞뒤 3도", (x, z) => Slope(x, z, 0, 3), false), ("옆 5도", (x, z) => Slope(x, z, 5, 0), false), ("엇갈린 4도", (x, z) => Slope(x, z, -4, 4), false), ("앞뒤 6도", (x, z) => Slope(x, z, 0, 6), false), ("앞뒤 -3도", (x, z) => Slope(x, z, 0, -3), false), ("앞뒤 -6도", (x, z) => Slope(x, z, 0, -6), false), ("옆 -5도", (x, z) => Slope(x, z, -5, 0), false), ("엇갈린 -4도", (x, z) => Slope(x, z, 4, -4), false), ("울퉁불퉁", (x, z) => .25f * Mathf.Sin(x * .31f) + .2f * Mathf.Cos(z * .27f) + .03f * Mathf.Sin(x * 2.1f + z * 1.7f), true) })
            {
                ship.SetSite(new Vector3(0, h(0, 0), 0), 0f, h); int n = ship.rig.legs.Length; float gap = -9f, deep = 0f, slip = 0f;
                for (float g = ShipController.Touch; g <= 1.0001f; g += .01f)
                {
                    ship.SetGear(Mathf.Min(1f, g));
                    for (int i = 0; i < n; i++) { Vector2 d = ship.FootGap(i, h); gap = Mathf.Max(gap, d.x); if (g > ShipController.PushEnd) deep = Mathf.Min(deep, d.y); /* 코가 묻힌 동안 앞발은 흙 속에서 시작한다 */ Vector3 p = ship.rig.legs[i].foot.position; if (Mathf.Abs(p.y - ship.ankles[i].y) < .01f) slip = Mathf.Max(slip, (p - ship.ankles[i]).magnitude); /* 땅을 딛은 뒤로는 그 자리에 있어야 한다 */ }
                }
                bool pass = gap < .02f && slip < .01f && (bumpy || deep > -.03f); ok &= pass;
                Debug.Log($"[FootCheck] {name}: 가장 큰 틈 {gap * 100f:F1}cm, 가장 깊이 박힘 {-deep * 100f:F1}cm, 미끄러짐 {slip * 100f:F1}cm, 선 배의 기울기 {Vector3.Angle(ship.transform.up, Vector3.up):F1}도 {(pass ? "통과" : "실패")}");
            }
            UnityEngine.Object.DestroyImmediate(ship.gameObject); Debug.Log($"[FootCheck] {(ok ? "모두 통과" : "실패 있음")}"); if (Application.isBatchMode) RunMany.Exit(ok ? 0 : 1);
        }
    }
}
