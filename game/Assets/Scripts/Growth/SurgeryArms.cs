using System;
using UnityEngine;

namespace RPG.Growth
{
    /// <summary>
    /// 시술 캡슐의 두 팔. 접힌 자세에서 펴져 플레이어의 아래팔에 닿고(왼쪽은 주입, 오른쪽은 훑어 살핌) 다시 접힌다. 닿을 자리를 프레임마다 받아 관절과 실린더를 함께 푼다.
    /// 치수는 가져온 모델의 접힌 자세에서 잰다. 앞은 +Z. 관절이 모두 어깨 축을 지나는 한 평면에서 움직인다.
    /// </summary>
    public class SurgeryArms : MonoBehaviour
    {
        [Serializable] public class Arm
        {
            public Transform yaw, upper, fore, tool, ramA, rodA, ramB, rodB;
            [Tooltip("손목 축에서 도구 끝까지(m)")] public float reach = 0.3f;
            [Tooltip("도구 끝의 등")] public Renderer[] tips = Array.Empty<Renderer>();
            [Tooltip("tips의 발광 재질 자리")] public int[] slots = Array.Empty<int>();
            public Light lamp;
            /// <summary>움직이는 빠르기 0~1(모터 소리).</summary>
            [NonSerialized] public float speed;
            /// <summary>도구 끝의 자리와 닿을 자리의 거리(검사용).</summary>
            [NonSerialized] public float miss;
            [NonSerialized] internal Vector3 s, e, w, p1, q1, p2, q2, last;
            [NonSerialized] internal Quaternion[] rest;
            [NonSerialized] internal float glow = -1f;
        }
        public Arm left = new Arm(), right = new Arm();

        /// <summary>전체 길이(초). 아래 때들은 이 길이를 바탕으로 적었다.</summary>
        public const float Seconds = 5.2f, LightAt = 1.65f, TouchAt = 2.1f, AwayAt = 3.55f, HomeAt = 4.95f;
        /// <summary>주입하는 때.</summary>
        public static readonly float[] Shots = { 2.35f, 2.8f, 3.25f };
        private const float Lean = 33f, Hover = 0.05f, Pump = 0.012f;
        private static readonly int Emission = Shader.PropertyToID("_EmissionColor");
        private MaterialPropertyBlock paint;

        private static Transform[] Parts(Arm a) => new[] { a.yaw, a.upper, a.fore, a.tool, a.ramA, a.rodA, a.ramB, a.rodB };
        private void Awake() { paint = new MaterialPropertyBlock(); Measure(left); Measure(right); Rest(); }

        private void Measure(Arm a)
        {
            Vector3 At(Transform t) => transform.InverseTransformPoint(t.position); a.s = At(a.upper); a.e = At(a.fore); a.w = a.last = At(a.tool); a.p1 = At(a.ramA); a.q1 = At(a.rodA); a.p2 = At(a.ramB); a.q2 = At(a.rodB);
            a.rest = Array.ConvertAll(Parts(a), p => Quaternion.Inverse(transform.rotation) * p.rotation);
        }

        /// <summary>접힌 자세. 등은 꺼진다.</summary>
        public void Rest() { foreach (Arm a in new[] { left, right }) { Solve(a, a.s.z, a.w.z, a.w.y, 0f, 0f); a.speed = 0f; Glow(a, 0f); } }

        /// <summary>t = 시술이 시작된 뒤(Seconds 길이로 잰 초). 닿을 자리는 월드.</summary>
        public void Tick(float t, Vector3 touchLeft, Vector3 touchRight, float dt)
        {
            float pump = 0f; foreach (float at in Shots) pump = Mathf.Max(pump, 1f - Mathf.Clamp01(Mathf.Abs(t - at) / 0.13f)); float press = Ease(t, TouchAt - 0.2f, TouchAt) - Ease(t, AwayAt - 0.12f, AwayAt + 0.1f);
            Move(left, touchLeft, t, 0f, press, Pump * (1f - pump), dt); Move(right, touchRight, t, 0.12f, press, 0.008f, dt);
            float on = Mathf.Clamp01((t - LightAt) / 0.12f) * (1f - Ease(t, AwayAt + 0.5f, AwayAt + 0.9f)); if (t < LightAt + 0.3f && t > LightAt + 0.14f && t < LightAt + 0.2f) on *= 0.3f; // 켜질 때 한 번 깜빡인다
            Glow(left, on * (0.55f + 0.9f * pump)); Glow(right, on * (0.75f + 0.15f * Mathf.Sin(t * 9f)));
        }

        private static float Ease(float t, float a, float b) { float k = Mathf.Clamp01((t - a) / (b - a)); return k * k * k * (k * (6f * k - 15f) + 10f); }

        private void Move(Arm a, Vector3 touch, float t, float lag, float press, float lift, float dt)
        {
            Vector3 to = transform.InverseTransformPoint(touch); float turn = Mathf.Atan2(to.x - a.s.x, to.z - a.s.z) * Mathf.Rad2Deg, far = new Vector2(to.x - a.s.x, to.z - a.s.z).magnitude, tilt = Lean * Mathf.Deg2Rad, length = a.reach + Hover * (1f - press) + lift * press;
            float go = Ease(t, 0.35f + lag, TouchAt - 0.15f) - Ease(t, AwayAt + lag, HomeAt), side = Ease(t, 0.35f + lag, 1.7f) - Ease(t, AwayAt + 0.15f + lag, HomeAt);
            float z0 = a.w.z, y0 = a.w.y, z1 = a.s.z + far - Mathf.Sin(tilt) * length, y1 = to.y + Mathf.Cos(tilt) * length; float bow = 0.06f * 4f * go * (1f - go);
            Solve(a, a.s.z, Mathf.Lerp(z0, z1, go) + bow, Mathf.Lerp(y0, y1, go), turn * side, Lean * go);
            Vector3 now = transform.InverseTransformPoint(a.tool.position), tip = a.tool.position + transform.rotation * (Quaternion.Euler(0f, turn * side, 0f) * new Vector3(0f, -Mathf.Cos(tilt * go), Mathf.Sin(tilt * go))) * a.reach;
            a.speed = Mathf.MoveTowards(a.speed, dt > 0f ? Mathf.Clamp01((now - a.last).magnitude / dt / 0.45f) : 0f, dt * 6f); a.last = now; a.miss = Vector3.Distance(tip, touch);
        }

        /// <summary>손목을 평면 위의 (z, y)에 둔다. turn = 어깨가 도는 각, lean = 도구 끝이 앞으로 나가는 각.</summary>
        private void Solve(Arm a, float sz, float z, float y, float turn, float lean)
        {
            Vector2 S = new Vector2(sz, a.s.y), E = P(a.e), W = P(a.w), w = new Vector2(z, y); float one = (E - S).magnitude, two = (W - E).magnitude; Vector2 d = w - S; float l = Mathf.Clamp(d.magnitude, Mathf.Abs(one - two) + 0.02f, (one + two) * 0.985f); d = d.normalized * l; w = S + d;
            float bend = Mathf.Acos(Mathf.Clamp((one * one + l * l - two * two) / (2f * one * l), -1f, 1f)), at = Angle(d); Vector2 e = S + Dir(at - bend) * one, e2 = S + Dir(at + bend) * one; if (e2.y < e.y) e = e2; // 팔꿈치는 늘 아래
            float u = Angle(e - S) - Angle(E - S), f = Angle(w - e) - Angle(W - E); Vector2 qA = S + Spin(P(a.q1) - S, u), pB = S + Spin(P(a.p2) - S, u), qB = e + Spin(P(a.q2) - E, f), pA = P(a.p1);
            float ra = Angle(qA - pA) - Angle(P(a.q1) - P(a.p1)), rb = Angle(qB - pB) - Angle(P(a.q2) - P(a.p2)); Quaternion side = Quaternion.Euler(0f, turn, 0f); Transform[] parts = Parts(a);
            float[] by = { 0f, u, f, lean * Mathf.Deg2Rad, ra, ra, rb, rb }; for (int i = 0; i < parts.Length; i++) parts[i].rotation = transform.rotation * side * Quaternion.AngleAxis(-by[i] * Mathf.Rad2Deg, Vector3.right) * a.rest[i];
        }
        private static Vector2 P(Vector3 v) => new Vector2(v.z, v.y);
        private static float Angle(Vector2 d) => Mathf.Atan2(d.y, d.x);
        private static Vector2 Dir(float a) => new Vector2(Mathf.Cos(a), Mathf.Sin(a));
        private static Vector2 Spin(Vector2 v, float a) { float c = Mathf.Cos(a), s = Mathf.Sin(a); return new Vector2(v.x * c - v.y * s, v.x * s + v.y * c); }

        /// <summary>끝의 등. 0이면 꺼져 있다.</summary>
        private void Glow(Arm a, float k)
        {
            if (Mathf.Approximately(a.glow, k)) return; a.glow = k; if (a.lamp != null) { a.lamp.intensity = 0.015f * k; a.lamp.enabled = k > 0.01f; }
            for (int i = 0; i < a.tips.Length; i++) { paint.SetColor(Emission, a.tips[i].sharedMaterials[a.slots[i]].GetColor(Emission) * Mathf.Lerp(0.02f, 1.2f, k)); a.tips[i].SetPropertyBlock(paint, a.slots[i]); }
        }
    }
}
