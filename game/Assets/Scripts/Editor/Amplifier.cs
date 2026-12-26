using System.Collections.Generic;
using System.Linq;
using UnityEditor;
using UnityEngine;

namespace RPG.EditorTools
{
    /// <summary>
    /// 개척선 앞머리의 신호 증폭기: 벽 받침에 물린 기계 뭉치와 전선, 희미한 불. 떼면 뭉치와 불이 사라지고 빈 받침과 늘어진 전선이 남는다.
    /// 땅에 선 사람이 다가설 수 있고 겉면이 고른 자리를 보이는 모형에서 찾는다. 새 난파선으로 바꿔도 그대로 쓴다.
    /// </summary>
    public static class Amplifier
    {
        public const string Name = "Signal Amplifier"; private const string Parts = WeaponAssembler.Gear + "/parts/parts_elec/machines/";

        public static GameObject Mount(GameObject bow, Vector3 from, out GameObject held, out GameObject bare)
        {
            held = bare = null; if (!Seat(bow, from, out Vector3 at, out Vector3 face)) { Debug.LogWarning("[Story] 신호 증폭기를 붙일 벽이 없다"); return null; }
            var root = new GameObject(Name); root.transform.SetParent(bow.transform.parent, true); root.transform.SetPositionAndRotation(at, Quaternion.LookRotation(face)); var touch = root.AddComponent<BoxCollider>(); touch.center = new Vector3(0f, 0f, .24f); touch.size = new Vector3(.8f, .75f, .5f);
            Material burnt = AssetDatabase.LoadAssetAtPath<Material>("Assets/World/Props/crash/M_ShipBurnt.mat"), rubber = AssetDatabase.LoadAssetAtPath<Material>(CrashKit.Dir + "/M_Rubber.mat");
            Transform frame = Group("Bracket", root.transform); Box(frame, new Vector3(0f, 0f, .02f), new Vector3(.78f, .7f, .04f), burnt); Box(frame, new Vector3(0f, -.27f, .24f), new Vector3(.7f, .04f, .42f), burnt); foreach (float x in new[] { -.33f, .33f }) { Box(frame, new Vector3(x, -.12f, .22f), new Vector3(.035f, .28f, .36f), burnt); Box(frame, new Vector3(x, .28f, .1f), new Vector3(.05f, .06f, .16f), burnt); }
            held = Group("Unit", root.transform).gameObject; Part(held.transform, "Part_Transformer", new Vector3(-.1f, -.25f, .25f), .40f); Part(held.transform, "Part_Capacitor", new Vector3(.21f, -.25f, .22f), .30f); Part(held.transform, "Part_Sensor", new Vector3(.2f, .06f, .2f), .2f);
            for (int i = 0; i < 3; i++) Wire(held.transform, new Vector3(-.3f + i * .3f, .3f, .05f), new Vector3(-.16f + i * .14f, .02f, .3f), -.05f, rubber);
            Material glow = Lamp(); foreach (Vector3 p in new[] { new Vector3(-.2f, -.02f, .44f), new Vector3(-.13f, -.02f, .44f), new Vector3(.2f, -.02f, .38f) }) { var dot = GameObject.CreatePrimitive(PrimitiveType.Sphere); Object.DestroyImmediate(dot.GetComponent<Collider>()); dot.transform.SetParent(held.transform, false); dot.transform.localPosition = p; dot.transform.localScale = Vector3.one * .022f; dot.GetComponent<Renderer>().sharedMaterial = glow; }
            var shine = new GameObject("Shine").AddComponent<Light>(); shine.transform.SetParent(held.transform, false); shine.transform.localPosition = new Vector3(0f, .05f, .6f); shine.type = LightType.Point; shine.color = new Color(.45f, .8f, 1f); shine.range = 1.8f; shine.intensity = .8f; shine.shadows = LightShadows.None;
            bare = Group("Empty", root.transform).gameObject; for (int i = 0; i < 3; i++) Wire(bare.transform, new Vector3(-.3f + i * .3f, .3f, .05f), new Vector3(-.26f + i * .27f, -.14f - i % 2 * .07f, .16f + i * .05f), .1f, rubber); bare.SetActive(false);
            Physics.SyncTransforms(); Debug.Log($"[Story] 신호 증폭기 ({at.x:F1}, {at.y:F1}, {at.z:F1}), 바깥쪽 {face:F2}, 땅에서 {at.y - Land(at).y:F2}m"); return root;
        }

        private static Vector3 Land(Vector3 p) { Terrain t = Terrain.activeTerrain; p.y = t.SampleHeight(p) + t.transform.position.y; return p; }
        private static Transform Group(string name, Transform root) { Transform t = new GameObject(name).transform; t.SetParent(root, false); return t; }
        private static void Box(Transform root, Vector3 at, Vector3 size, Material m) { var g = GameObject.CreatePrimitive(PrimitiveType.Cube); Object.DestroyImmediate(g.GetComponent<Collider>()); g.transform.SetParent(root, false); g.transform.localPosition = at; g.transform.localScale = size; g.GetComponent<Renderer>().sharedMaterial = m; }

        /// <summary>부품 모형만 가져와 가장 긴 쪽을 size로 맞추고 밑면을 at에 놓는다.</summary>
        private static void Part(Transform root, string name, Vector3 at, float size)
        {
            var prefab = AssetDatabase.LoadAssetAtPath<GameObject>(Parts + name + ".prefab"); if (prefab == null) { Debug.LogWarning($"[Story] {name}가 없다"); return; } var go = Object.Instantiate(prefab); go.name = name;
            foreach (MonoBehaviour b in go.GetComponentsInChildren<MonoBehaviour>(true)) Object.DestroyImmediate(b); foreach (Joint j in go.GetComponentsInChildren<Joint>(true)) Object.DestroyImmediate(j); foreach (Rigidbody r in go.GetComponentsInChildren<Rigidbody>(true)) Object.DestroyImmediate(r); foreach (Collider c in go.GetComponentsInChildren<Collider>(true)) Object.DestroyImmediate(c);
            go.transform.SetPositionAndRotation(Vector3.zero, Quaternion.identity); Bounds b0 = WeaponAssembler.BoundsOf(go.transform, null); float k = size / Mathf.Max(b0.size.x, b0.size.y, b0.size.z); go.transform.localScale *= k; Vector3 foot = new Vector3(b0.center.x, b0.min.y, b0.center.z) * k; go.transform.SetParent(root, false); go.transform.localPosition = at - foot; go.transform.localRotation = Quaternion.identity;
        }

        private static void Wire(Transform root, Vector3 a, Vector3 b, float sag, Material m)
        {
            var l = Group("Wire", root).gameObject.AddComponent<LineRenderer>(); l.useWorldSpace = false; l.sharedMaterial = m; l.widthMultiplier = .022f; l.numCapVertices = 3; l.positionCount = 14; l.generateLightingData = true; for (int i = 0; i < 14; i++) { float t = i / 13f; l.SetPosition(i, Vector3.Lerp(a, b, t) + new Vector3(0f, -sag, .12f) * Mathf.Sin(t * Mathf.PI)); }
        }

        private static Material Lamp()
        {
            const string path = "Assets/World/Story/M_AmplifierLamp.mat"; var m = AssetDatabase.LoadAssetAtPath<Material>(path); if (m == null) { m = new Material(Shader.Find("Universal Render Pipeline/Unlit")); AssetDatabase.CreateAsset(m, path); } m.SetColor("_BaseColor", new Color(.55f, 1.25f, 1.6f)); EditorUtility.SetDirty(m); return m;
        }

        /// <summary>사람이 설 수 있는 땅에서 1.3m 높이로 바라본 겉면 가운데 가장 고르고 배에서 오는 쪽에 가까운 곳.</summary>
        private static bool Seat(GameObject bow, Vector3 from, out Vector3 at, out Vector3 face)
        {
            at = face = default; var skin = new List<Collider>(); var temp = new GameObject("Seat Test"); LODGroup lod = bow.GetComponentInChildren<LODGroup>(); IEnumerable<Renderer> seen = lod != null ? lod.GetLODs()[0].renderers : bow.GetComponentsInChildren<Renderer>();
            foreach (Renderer r in seen) if (r != null && r.TryGetComponent(out MeshFilter f) && f.sharedMesh != null) { var g = new GameObject(r.name); g.transform.SetParent(temp.transform); g.transform.SetPositionAndRotation(r.transform.position, r.transform.rotation); g.transform.localScale = r.transform.lossyScale; var c = g.AddComponent<MeshCollider>(); c.sharedMesh = f.sharedMesh; skin.Add(c); }
            Physics.SyncTransforms(); Bounds b = WeaponAssembler.BoundsOf(bow.transform, null); Vector3 side = Vector3.ProjectOnPlane(from - b.center, Vector3.up).normalized; float best = float.MaxValue, wide = new Vector2(b.extents.x, b.extents.z).magnitude + 2f;
            bool Skin(Vector3 e, Vector3 d, float far, out RaycastHit hit) { hit = default; float near = far; bool any = false; foreach (Collider c in skin) if (c.Raycast(new Ray(e, d), out RaycastHit h, near)) { near = h.distance; hit = h; any = true; } return any; }
            for (int a = 0; a < 360; a += 5) for (float r = wide; r > 1f; r -= .4f)
            {
                Vector3 p = Land(b.center + Quaternion.Euler(0f, a, 0f) * Vector3.forward * r), e = p + Vector3.up * 1.3f; if (Physics.CheckCapsule(p + Vector3.up * .5f, p + Vector3.up * 1.6f, .36f, ~0, QueryTriggerInteraction.Ignore)) continue;
                for (int turn = 0; turn < 360; turn += 15)
                {
                    Vector3 d = Quaternion.Euler(0f, turn, 0f) * Vector3.forward; if (!Skin(e, d, 1.7f, out RaycastHit mid) || mid.distance < .95f) continue; Vector3 n = Vector3.Dot(mid.normal, d) > 0f ? -mid.normal : mid.normal; if (Mathf.Abs(n.y) > .3f || Vector3.Dot(n, -d) < .9f) continue;
                    Vector3 across = Vector3.Cross(Vector3.up, d); float rough = 0f; int on = 0; foreach (var (x, y) in new[] { (-.38f, 0f), (.38f, 0f), (0f, .33f), (0f, -.33f), (-.36f, .3f), (.36f, .3f), (-.36f, -.3f), (.36f, -.3f) }) if (Skin(e + across * x + Vector3.up * y, d, 2.2f, out RaycastHit h)) { on++; rough = Mathf.Max(rough, Mathf.Abs(h.distance - mid.distance)); } if (on < 7) continue;
                    if (Physics.Raycast(mid.point + n * .6f, Vector3.down, .45f, ~0, QueryTriggerInteraction.Ignore)) continue; float score = rough * 14f + (8 - on) * 2f - Vector3.Dot(Vector3.ProjectOnPlane(mid.point - b.center, Vector3.up).normalized, side) * 2f - Vector3.Dot(n, side); if (score < best) { best = score; at = mid.point; face = Vector3.ProjectOnPlane(n, Vector3.up).normalized; }
                }
            }
            Object.DestroyImmediate(temp); return best < float.MaxValue;
        }
    }
}
