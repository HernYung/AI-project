using System.Linq;
using RPG.Items;
using RPG.World;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;

namespace RPG.EditorTools
{
    /// <summary>넓은 땅의 볼일(WildFind)을 놓고, 먼 결정 광맥 여섯을 다시 자라게 한다. 지역을 다시 만들면 다시 부른다. 명령줄: WildSetup.Run</summary>
    public static class WildSetup
    {
        private static readonly (WildFind.Kind kind, string id, float x, float z, string model, string note)[] Table =
        {
            (WildFind.Kind.Cargo, "cargo1", 620f, 820f, "Crate", "\"3번 상자. 못은 아껴 쓸 것. 여기선 새로 못 산다.\""), (WildFind.Kind.Cargo, "cargo2", 720f, 560f, "Crate", "\"온실용 씨앗이라고 적혀 있다. 안에는 탄이 들었다. 누가 바꿔 실었다.\""),
            (WildFind.Kind.Cargo, "cargo3", 980f, 700f, "Crate", "\"도착하면 제일 먼저 커피. 그다음이 울타리. 순서 바꾸지 말 것.\""), (WildFind.Kind.Cargo, "cargo4", 900f, 1050f, "Crate", "\"딸아이 사진은 여기 두지 않았다. 늘 몸에 지닌다.\""),
            (WildFind.Kind.Cargo, "cargo5", 1130f, 1180f, "Crate", "\"파손 주의. 이 말이 이렇게 우스울 줄이야.\""), (WildFind.Kind.Cargo, "cargo6", 1450f, 1250f, "Crate", "\"하역 순서: 포탑, 포탑, 포탑. 사람들이 겁을 먹은 모양이다.\""),
            (WildFind.Kind.Cargo, "cargo7", 1550f, 980f, "Crate", "\"받는 곳: 개척지 동쪽 창고. 거의 다 왔는데.\""), (WildFind.Kind.Cargo, "cargo8", 560f, 1060f, "Crate", "\"광맥 조사 장비. 결정 가까이에서는 오래 머물지 말 것. 이유는 적혀 있지 않다.\""),
            (WildFind.Kind.Hull, "hull1", 700f, 990f, "field/wreckage/prefabs/Wreck_HullA", "구멍 가장자리가 안쪽으로 녹아 있다. 밖에서 쏜 것이다."), (WildFind.Kind.Hull, "hull2", 1000f, 960f, "field/wreckage/prefabs/Wreck_HullB", "같은 높이에 같은 간격으로 셋. 겨누고 쏜 자리다."), (WildFind.Kind.Hull, "hull3", 1480f, 1420f, "field/wreckage/prefabs/Wreck_HullC", "비스듬히 들어온 각을 재면 한 점으로 모인다. 위에서, 멈춰 선 것이 쏘았다."),
            (WildFind.Kind.Perch, "perch1", 480f, 820f, "base/comm_dish/prefabs/comm_dish", ""), (WildFind.Kind.Perch, "perch2", 860f, 940f, "base/comm_dish/prefabs/comm_dish", ""), (WildFind.Kind.Perch, "perch3", 1180f, 1010f, "base/comm_dish/prefabs/comm_dish", ""), (WildFind.Kind.Perch, "perch4", 1600f, 1260f, "base/comm_dish/prefabs/comm_dish", ""),
            (WildFind.Kind.Herd, "herd1", 590f, 730f, "", ""), (WildFind.Kind.Herd, "herd2", 900f, 1210f, "", ""), (WildFind.Kind.Herd, "herd3", 1180f, 1070f, "", ""),
        };

        public static void Run() { EditorSceneManager.OpenScene("Assets/Scenes/Region01.unity"); Apply(); EditorSceneManager.SaveOpenScenes(); AssetDatabase.SaveAssets(); }

        [MenuItem("RPG/넓은 땅의 볼일 놓기")]
        public static void Apply()
        {
            var old = GameObject.Find("Wild Finds"); if (old != null) Object.DestroyImmediate(old); Physics.SyncTransforms(); var root = new GameObject("Wild Finds").transform; Terrain land = Terrain.activeTerrain; float water = Object.FindObjectsByType<Transform>(FindObjectsSortMode.None).Where(t => t.name.Contains("Lake")).Select(t => t.position.y).DefaultIfEmpty(0f).Max(); int n = 0;
            foreach (var w in Table)
            {
                Vector3 best = default; float score = float.MinValue; for (int k = 0; k < 400; k++) { float r = Mathf.Sqrt(k / 400f) * 75f; Vector3 p = new Vector3(w.x, 0f, w.z) + Quaternion.Euler(0f, k * 137.5f, 0f) * Vector3.forward * r; float y = land.SampleHeight(p) + land.transform.position.y; if (WaterFlow.Still(p.x, p.z, out float wet) && y < wet + 0.5f) continue; Vector3 up = land.terrainData.GetInterpolatedNormal(p.x / land.terrainData.size.x, p.z / land.terrainData.size.z); p.y = y; if (up.y < 0.9f || Physics.CheckSphere(p + Vector3.up * 2.4f, 1.9f, ~0, QueryTriggerInteraction.Ignore)) continue; float s = w.kind == WildFind.Kind.Perch ? y : up.y * 60f - r * 0.4f; if (s > score) { score = s; best = p; } }
                if (score == float.MinValue) { Debug.LogError("[Wild] 자리 없음: " + w.id); continue; } var g = new GameObject(w.id); g.transform.SetParent(root, false); g.transform.position = best; var f = g.AddComponent<WildFind>(); f.kind = w.kind; f.id = w.id; f.note = w.note; n++; if (w.model.Length == 0) continue;
                string file = w.model == "Crate" ? "Assets/World/Items/Crate_Large.prefab" : $"Assets/World/Props/gear/{w.model}.prefab"; var src = AssetDatabase.LoadAssetAtPath<GameObject>(file); if (src == null) { Debug.LogError("[Wild] 없음: " + file); continue; } var m = (GameObject)PrefabUtility.InstantiatePrefab(src, g.transform); m.transform.SetPositionAndRotation(best, Quaternion.Euler(w.kind == WildFind.Kind.Cargo ? 7f : 0f, n * 77f, w.kind == WildFind.Kind.Cargo ? -5f : 0f));
                foreach (MonoBehaviour b in m.GetComponentsInChildren<MonoBehaviour>(true)) if (b != null && (b is RPG.Interaction.IInteractable || b is RPG.Core.ISaved || b is RPG.Core.SaveId)) Object.DestroyImmediate(b); // 상자와 접시는 모양만 빌린다. 조작은 WildFind가 받는다
                Bounds box = default; bool any = false; foreach (Renderer r in m.GetComponentsInChildren<Renderer>()) { if (any) box.Encapsulate(r.bounds); else { box = r.bounds; any = true; } } m.transform.position += Vector3.up * (best.y - box.min.y - 0.12f); foreach (Rigidbody r in m.GetComponentsInChildren<Rigidbody>()) Object.DestroyImmediate(r); if (m.GetComponentInChildren<Collider>() == null) { box.center += Vector3.up * (best.y - box.min.y - 0.12f); var c = g.AddComponent<BoxCollider>(); c.center = g.transform.InverseTransformPoint(box.center); c.size = box.size * 0.9f; }
                Debug.Log($"[Wild] {w.id}: {best}, {box.size:F1}");
            }
            Vector3 home = RegionHome(); int beds = 0; foreach (OreVein v in Object.FindObjectsByType<OreVein>(FindObjectsInactive.Include, FindObjectsSortMode.None).Where(v => v.item != null && v.item.id == "ore_crystal").OrderByDescending(v => v.chunks).ThenByDescending(v => Vector3.Distance(v.transform.position, home)).Take(6)) { v.regrowDays = 3; EditorUtility.SetDirty(v); PrefabUtility.RecordPrefabInstancePropertyModifications(v); beds++; Debug.Log($"[Wild] 다시 자라는 광맥 {v.transform.position}, {v.chunks}덩이"); }
            EditorSceneManager.MarkSceneDirty(root.gameObject.scene); Debug.Log($"[Wild] 볼일 {n}곳, 다시 자라는 광맥 {beds}곳");
        }
        private static Vector3 RegionHome() { var s = Object.FindFirstObjectByType<ShipController>(); return s != null ? s.transform.position : Vector3.zero; }
    }
}
