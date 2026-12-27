using System;
using System.Linq;
using RPG.Audio;
using RPG.Destruction;
using RPG.Effects;
using UnityEngine;

namespace RPG.World
{
    /// <summary>바퀴의 바람(IDEA-0064). 구멍 난 바퀴는 바람이 새며 주저앉고, 차체가 그쪽으로 기운다. 접지력과 최고 속도도 준다. 용접기로 때우면 다시 부푼다.</summary>
    public partial class VehicleController
    {
        private const float FlatDrop = 0.27f; // 바람이 다 빠지면 바퀴 반지름의 이만큼 내려앉는다
        /// <summary>바퀴가 터지거나 뚫렸다.</summary>
        public static event Action<VehicleController, int> Punctured;
        public int Flat { get { int n = 0; foreach (Wheel w in wheels) if (w.air < 0.5f) n++; return n; } }
        private bool Leaking { get { foreach (Wheel w in wheels) if (w.hole > 0f && w.air > 0f) return true; return patched > Time.time; } }
        private float patched;
        [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.SubsystemRegistration)] private static void ClearTires() => Punctured = null;

        private float[] Tires() => wheels.SelectMany(w => new[] { w.air, w.hole }).ToArray();
        private void Tires(float[] s) { if (s == null || s.Length != wheels.Length * 2) return; for (int i = 0; i < wheels.Length; i++) { wheels[i].air = s[i * 2]; wheels[i].hole = s[i * 2 + 1]; } }
        private float Round(Wheel w) => radius * (1f - FlatDrop * (1f - w.air));
        private static float Grip(Wheel w) => 0.5f + 0.5f * w.air;
        private static void Squash(Wheel w) { float k = 1f - w.air; Vector3 s = new Vector3(1f + 0.14f * k, 1f - 0.10f * k, 1f + 0.04f * k); if (w.hub.localScale != s) w.hub.localScale = s; }

        /// <summary>차에 맞은 총알. 지나는 길에 바퀴나 유리가 있으면 처리하고 true(보통 탄착을 내지 않는다).</summary>
        public bool Shot(Vector3 at, Vector3 dir, float damage)
        {
            if (flight == null || flight.kind != CraftFlight.Kind.Lift) for (int i = 0; i < wheels.Length; i++)
            {
                Wheel w = wheels[i]; if (w.spin == null) continue; Vector3 c = w.spin.position, axle = w.hub.right, p = at; float along = Vector3.Dot(dir, axle); if (Mathf.Abs(along) > 0.2f) p = at + dir * Mathf.Clamp(Vector3.Dot(c - at, axle) / along, -0.1f, radius); // 바퀴의 가운데 면까지 따라간다
                Vector3 off = p - c; if (Mathf.Abs(Vector3.Dot(off, axle)) > radius * 0.55f || Vector3.ProjectOnPlane(off, axle).magnitude > radius * 1.04f) continue; if (Vector3.ProjectOnPlane(off, axle).magnitude < radius * 0.45f) return false; // 가운데 쇠바퀴는 뚫리지 않는다
                bool burst = damage > 90f; w.hole = Mathf.Min(2.5f, w.hole + (burst ? 2.5f : Mathf.Clamp(damage / 100f, 0.12f, 0.6f))); if (burst) w.air = Mathf.Min(w.air, 0.15f);
                Vector3 n = -dir; for (int k = 0; k < 4; k++) Fx.Puff(at, n * UnityEngine.Random.Range(1f, 2.6f), 0.05f, 0.7f, new Color(0.62f, 0.6f, 0.57f, 0.5f)); FxCore f = FxCore.I; if (f != null) for (int k = f.Some(burst ? 10 : 3, at); k > 0; k--) f.Toss(Piece.Shard, at, (n + UnityEngine.Random.insideUnitSphere) * UnityEngine.Random.Range(1f, 3.5f), UnityEngine.Random.Range(0.01f, burst ? 0.05f : 0.02f), 6f, new Color(0.03f, 0.03f, 0.032f), FxCore.Floor(at));
                if (Sound.Ready) Sound.Play(burst ? "impact/tire_burst" : "impact/tire", at, burst ? 1.4f : 1f, 1f, transform); if (Parked) Wake(); Punctured?.Invoke(this, i); return true;
            }
            return false;
        }

        private void Leak(float dt)
        {
            for (int i = 0; i < wheels.Length; i++)
            {
                Wheel w = wheels[i]; if (w.hole <= 0f || w.air <= 0f) continue; w.air = Mathf.Max(0f, w.air - dt * w.hole * (0.25f + 0.75f * w.air) * 0.5f); if (w.air < 0.01f) w.air = 0f;
                if (UnityEngine.Random.value < dt * 14f * w.air) Fx.Puff(w.spin.position - transform.up * radius * 0.7f, UnityEngine.Random.insideUnitSphere * 0.6f, 0.06f, 0.6f, new Color(0.6f, 0.55f, 0.48f, 0.3f)); if (Sound.Ready) Sound.Keep(700 + i, "machine/tire_leak_loop", w.spin, Mathf.Clamp01(w.air * w.hole + 0.15f), 0.85f + 0.3f * w.air);
            }
        }

        /// <summary>가장 가까운 상한 바퀴를 때운다. 때울 것이 있으면 true.</summary>
        public bool Patch(Vector3 at, float seconds)
        {
            Wheel best = null; float near = radius * 1.8f; foreach (Wheel w in wheels) { float d = Vector3.Distance(w.spin.position, at); if ((w.hole > 0f || w.air < 1f) && d < near) { near = d; best = w; } } if (best == null) return false;
            if (best.hole > 0f) { best.hole = Mathf.Max(0f, best.hole - seconds * 0.6f); return true; } best.air = Mathf.Min(1f, best.air + seconds * 0.35f); patched = Time.time + 1.5f; if (Parked) Wake(); return true;
        }
    }
}
