using System.Collections.Generic;
using RPG.Growth;
using UnityEngine;

namespace RPG.Items
{
    /// <summary>
    /// 광맥의 결: 겉에 갈라진 틈 하나가 빛난다. 여기를 대고 캐면 빨리 떨어진다. 덩이가 떨어질 때마다 캐는 사람에게 보이는 다른 자리로 옮겨 간다.
    /// 덩이가 떨어질 때가 가까울수록 틈이 길게 벌어져, 막대 없이도 얼마나 남았는지 보인다.
    /// </summary>
    public class OreSeam : MonoBehaviour
    {
        private static readonly int Grown = Shader.PropertyToID("_Grow"), Hot = Shader.PropertyToID("_Hot"), Tint = Shader.PropertyToID("_Color");
        private static Mesh[] shapes; private static Material paint;
        private OreVein vein; private Collider hull; private MeshRenderer look; private MeshFilter form; private MaterialPropertyBlock block; private Light lamp;
        private float size, hot, hotWant, grow, open; private Color color;
        /// <summary>맞은 것으로 치는 반경(m).</summary>
        public float Reach => size * 0.62f * StatSheet.Player[Stat.SeamSize];

        [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.SubsystemRegistration)]
        private static void ClearStatics() { shapes = null; paint = null; Suction.InScript = false; }

        /// <summary>캐기 시작한 광맥에 결을 낸다. 낼 자리가 없으면 null.</summary>
        internal static OreSeam Open(OreVein v, Collider hull, Vector3 near)
        {
            if (hull == null) return null; if (paint == null) { Shader s = Resources.Load<Shader>("Fx/SeamGlow"); if (s == null) return null; paint = new Material(s) { name = "SeamGlow" }; } shapes ??= new[] { Shape(3), Shape(11), Shape(29), Shape(47) };
            var go = new GameObject("Seam") { layer = 2 }; go.transform.SetParent(v.transform, false); var o = go.AddComponent<OreSeam>(); o.vein = v; o.hull = hull; o.form = go.AddComponent<MeshFilter>(); o.look = go.AddComponent<MeshRenderer>(); o.look.sharedMaterial = paint; o.look.shadowCastingMode = UnityEngine.Rendering.ShadowCastingMode.Off; o.block = new MaterialPropertyBlock();
            o.size = Mathf.Clamp(hull.bounds.extents.magnitude * 0.3f, 0.25f, 0.42f); o.color = v.item.id switch { "ore_iron" => new Color(3.2f, 1.1f, 0.25f), "ore_copper" => new Color(3f, 1.6f, 0.5f), "ore_ice" => new Color(1.5f, 2.2f, 2.6f), _ => new Color(0.12f, 0.9f, 4.2f) };
            o.lamp = go.AddComponent<Light>(); o.lamp.type = LightType.Point; o.lamp.shadows = LightShadows.None; o.lamp.range = 1.5f; o.lamp.color = o.color / o.color.maxColorComponent; o.lamp.intensity = 0f;
            if (!o.Place(near, 0.3f)) { Destroy(go); return null; } o.LateUpdate(); return o; // 첫 장면에 제 크기보다 크게 번쩍이지 않게 바로 맞춘다
        }

        public bool Near(Vector3 at) => (at - transform.position).sqrMagnitude < Reach * Reach;
        internal void Aim(bool on) => hotWant = on ? 1f : 0f;
        internal void Grow(float crack) => grow = crack;
        /// <summary>지금 선 자리에서 채광기가 닿고 눈에 보이는가. 광맥이 줄거나 사람이 돌아서면 아닐 수 있다.</summary>
        public bool InSight()
        {
            Camera cam = Camera.main; if (cam == null || hull == null) return true; Vector3 eye = cam.transform.position, way = transform.position - eye; float d = way.magnitude; if (d > 3.1f) return false;
            return !RPG.Weapons.Area.Ray(eye, way / d, out RaycastHit h, d + 0.3f, cam.transform.root.gameObject) || h.collider == hull && Near(h.point) || h.collider.GetComponentInParent<Pickup>() != null;
        }
        /// <summary>다른 자리로 옮긴다.</summary>
        internal void Move(Vector3 from) { if (Place(from, size * 1.9f) || Place(from, size)) open = 0f; }

        /// <summary>지금 서 있는 사람의 눈에서 바로 보이고, 방금 자리에서 apart만큼 떨어진 겉면을 찾는다.</summary>
        private bool Place(Vector3 from, float apart)
        {
            Camera cam = Camera.main; if (cam == null || hull == null) return false; Vector3 eye = cam.transform.position; Bounds b = hull.bounds; Vector3 to = b.center - eye, side = Vector3.Cross(Vector3.up, to).normalized, up = Vector3.Cross(to, side).normalized; float wide = Mathf.Min(Mathf.Max(b.extents.x, b.extents.z) * 0.8f, 0.9f), tall = Mathf.Min(b.extents.y * 0.8f, 0.8f);
            float best = float.NegativeInfinity; RaycastHit pick = default; // 눈높이에서 너무 위나 아래는 피한다
            for (int i = 0; i < 24; i++)
            {
                Vector3 aim = b.center + side * (Random.Range(-1f, 1f) * wide) + up * (Random.Range(-1f, 1f) * tall), way = aim - eye; if (!hull.Raycast(new Ray(eye, way.normalized), out RaycastHit h, way.magnitude + 3f)) continue; if (h.distance > 3.1f) continue;
                float facing = Vector3.Dot(h.normal, -way.normalized), gap = Vector3.Distance(h.point, from); if (facing < 0.3f) continue; if (RPG.Weapons.Area.Ray(eye, way.normalized, out RaycastHit first, h.distance - 0.05f, cam.transform.root.gameObject) && first.collider.GetComponentInParent<Pickup>() == null) continue;
                float score = facing + (gap >= apart ? 1f : gap / apart - 0.5f) - Mathf.Max(0f, gap - 0.9f) + Random.value * 0.3f; if (score > best) { best = score; pick = h; }
            }
            if (best < 0.2f) return false; transform.SetPositionAndRotation(pick.point + pick.normal * 0.018f, Quaternion.LookRotation(pick.normal) * Quaternion.Euler(0f, 0f, Random.value * 360f)); form.sharedMesh = shapes[Random.Range(0, shapes.Length)]; return true;
        }

        private void LateUpdate()
        {
            float dt = Time.deltaTime; open = Mathf.MoveTowards(open, 1f, dt * 5f); hot = Mathf.MoveTowards(hot, hotWant, dt * 7f); float whole = transform.parent.lossyScale.x; transform.localScale = Vector3.one * (size / Mathf.Max(0.01f, whole));
            block.SetColor(Tint, color); block.SetFloat(Grown, Mathf.Lerp(0.55f, 1f, grow) * open); block.SetFloat(Hot, hot); look.SetPropertyBlock(block); lamp.intensity = open * (0.8f + 1.6f * hot + 0.3f * Mathf.Sin(Time.time * (4f + 9f * hot)));
        }

        /// <summary>가운데에서 뻗는 꺾인 가지들. 반지름 1. 가운데 줄과 양 가장자리로 이루어진 띠다.</summary>
        private static Mesh Shape(int seed)
        {
            var dice = new System.Random(seed); float R(float a, float b) => a + (float)dice.NextDouble() * (b - a); var v = new List<Vector3>(); var c = new List<Color>(); var t = new List<int>();
            void Branch(Vector2 at, float turn, float length, float thick, float from, int steps)
            {
                int start = v.Count; for (int i = 0; i <= steps; i++)
                {
                    float k = i / (float)steps, w = thick * (1f - k) * R(0.7f, 1.25f); var way = new Vector2(Mathf.Cos(turn), Mathf.Sin(turn)); var nor = new Vector2(-way.y, way.x); float far = from + (1f - from) * k;
                    v.Add(at + nor * w); v.Add(at); v.Add(at - nor * w); c.Add(new Color(1f, far, 0f)); c.Add(new Color(0f, far, 0f)); c.Add(new Color(1f, far, 0f));
                    if (i < steps) { at += way * (length / steps); turn += R(-0.65f, 0.65f); if (i == steps / 2 && thick > 0.05f) Branch(at, turn + (dice.Next(2) == 0 ? 0.9f : -0.9f), length * 0.45f, thick * 0.55f, Mathf.Lerp(from, 1f, 0.5f), 3); }
                }
                for (int i = 0; i < steps; i++) { int a = start + i * 3; t.AddRange(new[] { a, a + 3, a + 1, a + 1, a + 3, a + 4, a + 1, a + 4, a + 2, a + 2, a + 4, a + 5 }); }
            }
            float first = R(0f, 6.28f); for (int i = 0; i < 5; i++) Branch(Vector2.zero, first + i * 1.257f + R(-0.3f, 0.3f), R(0.75f, 1.05f), 0.11f, 0f, 6);
            int hub = v.Count; v.Add(Vector3.zero); c.Add(new Color(0f, 0f, 1f)); for (int i = 0; i <= 20; i++) { float a = i / 20f * 6.2832f; v.Add(new Vector3(Mathf.Cos(a), Mathf.Sin(a)) * 1.1f); c.Add(new Color(1f, 0f, 1f)); } var halo = new List<int>(); for (int i = 0; i < 20; i++) halo.AddRange(new[] { hub, hub + 1 + i, hub + 2 + i }); t.InsertRange(0, halo); // 그을린 둘레를 먼저 그려 흰 결정 위에서도 금이 보인다
            var m = new Mesh { name = "Seam" }; m.SetVertices(v); m.SetColors(c); m.SetTriangles(t, 0); m.RecalculateBounds(); return m;
        }
    }

    /// <summary>캔 덩이를 채광기의 집진구로 빨아들인다. 짐이 꽉 찼거나 도구를 내리면 그대로 떨어진다.</summary>
    public class Suction : MonoBehaviour
    {
        private Pickup item; private Transform mouth; private float born; private Rigidbody body;
        /// <summary>점검이 도구를 대신 쥘 때도 빨아들인다.</summary>
        public static bool InScript;
        /// <summary>지금 빨려 오는 덩이: 줍기 안내를 띄우지 않는다.</summary>
        internal static bool Flying(Component c) => c != null && c.TryGetComponent(out Suction s) && s.enabled;
        private const float Wait = 0.38f, Life = 3.5f, Reach = 7f, Close = 0.55f;
        internal static void Pull(Pickup p, Transform mouth) { var s = p.gameObject.AddComponent<Suction>(); s.item = p; s.mouth = mouth; s.born = Time.time; s.body = p.GetComponent<Rigidbody>(); }

        private void FixedUpdate()
        {
            float t = Time.time - born; if (t < Wait) return; RPG.Machines.HeldTool tool = RPG.Machines.HeldTool.InHand; if (tool == null || tool.kind != RPG.Machines.HeldTool.Kind.Miner || mouth == null || item == null || t > Life || !item.CanInteract) { Destroy(this); return; }
            Vector3 to = mouth.position - body.worldCenterOfMass; float d = to.magnitude; if (d > Reach) { Destroy(this); return; }
            if (d < Close) { var hands = tool.GetComponentInParent<RPG.Interaction.Interactor>(); if (hands == null) { Destroy(this); return; } tool.Jolt(new Vector3(0f, -0.1f, -0.3f), new Vector3(-10f, 0f, 0f)); hands.Press(item); enabled = false; return; }
            body.linearVelocity = Vector3.Lerp(body.linearVelocity, to / d * Mathf.Lerp(3f, 11f, (t - Wait) / 0.5f), 0.3f); // 점점 빨라진다
        }
    }
}
