using System.Linq;
using UnityEditor;
using UnityEngine;
using UnityEngine.Rendering;

namespace RPG.EditorTools
{
    /// <summary>배 작업대와 공구 수레 위에 고치다 만 부품을 놓는다. 모양은 이미 있는 물건 모델을 그대로 쓰고, 줍거나 부딪히는 기능은 뗀다.</summary>
    public static class BenchDressing
    {
        // 놓을 가구, 물건, 가구 기준 자리(m), 돌림
        private static readonly (string on, string item, Vector3 at, float yaw)[] Things =
        {
            ("bench.311", "part_pump", new Vector3(-.55f, .98f, .05f), 25f), ("bench.311", "part_valve", new Vector3(.15f, .98f, .12f), -40f),
            ("bench.377", "part_motor", new Vector3(-.62f, .98f, .02f), 65f), ("bench.377", "part_boltbox", new Vector3(.05f, .98f, .1f), -12f),
            ("bench.378", "part_gearbox", new Vector3(.45f, .98f, .02f), 110f), ("bench.378", "part_bearing", new Vector3(-.1f, .98f, .14f), 0f), ("bench.378", "toolbox", new Vector3(-.72f, .98f, 0f), 8f),
            ("cart.387", "part_shock", new Vector3(0f, .96f, 0f), 80f),
        };

        public static void Apply(Transform ship)
        {
            foreach (var (on, item, at, yaw) in Things)
            {
                Transform seat = ship.GetComponentsInChildren<Transform>(true).FirstOrDefault(t => t.name == on); var prefab = AssetDatabase.LoadAssetAtPath<GameObject>($"Assets/Resources/Items/World/{item}.prefab"); if (seat == null || prefab == null) { Debug.LogWarning($"[Region] 작업대에 놓을 것이 없다: {on}, {item}"); continue; }
                var go = (GameObject)PrefabUtility.InstantiatePrefab(prefab); PrefabUtility.UnpackPrefabInstance(go, PrefabUnpackMode.Completely, InteractionMode.AutomatedAction); go.name = "Deco " + item;
                foreach (var c in go.GetComponentsInChildren<MonoBehaviour>(true)) Object.DestroyImmediate(c); foreach (var c in go.GetComponentsInChildren<Collider>(true)) Object.DestroyImmediate(c); foreach (var c in go.GetComponentsInChildren<Rigidbody>(true)) Object.DestroyImmediate(c);
                foreach (var r in go.GetComponentsInChildren<Renderer>(true)) r.shadowCastingMode = ShadowCastingMode.Off; // 실내는 외피가 해를 가린다
                go.transform.SetParent(seat.parent, false); go.transform.SetPositionAndRotation(seat.position, seat.rotation * Quaternion.Euler(0f, yaw, 0f)); Bounds b = WeaponAssembler.BoundsOf(go.transform, null); Vector3 to = seat.TransformPoint(at); go.transform.position += new Vector3(to.x - b.center.x, to.y - b.min.y, to.z - b.center.z);
                Debug.Log($"[Region] 작업대 {on}: {item} 크기 {b.size:F2}");
            }
        }
    }
}
