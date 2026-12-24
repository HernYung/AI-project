using System;
using RPG.Machines;
using RPG.UI;
using UnityEngine;

namespace RPG.World
{
    /// <summary>
    /// 나는 차량의 조종. VehicleController가 바퀴 대신 이것을 부른다.
    /// Hover: 땅에서 낮게 떠서 바닥을 따라간다. 뜨고 내리는 것은 타고 내릴 때 저절로 한다.
    /// Lift: 수직으로 뜨고 내린다. 오르기·내리기 키를 놓으면 그 높이에 머문다. 추진기(Pod)가 떠 있을 때 아래를, 빠를수록 뒤를 본다. 낮아지면 다리를 편다.
    /// 운전자가 없으면 스스로 천천히 내려앉는다.
    /// </summary>
    public class CraftFlight : MonoBehaviour
    {
        public enum Kind { Hover, Lift }

        public Kind kind;
        public PartMotion motion;
        [Tooltip("Hover: 뜨는 높이(m). 모형의 Idle이 여기에 0.36m를 더 띄운다")] public float hover = 0.25f;
        [Tooltip("Lift: 오르내리는 속도(m/s)")] public float climb = 7f;
        [Tooltip("Lift: 땅에서 이보다 높이 오르지 않는다(m)")] public float ceiling = 160f;
        [Tooltip("켜서 뜨기까지(초)")] public float spinUp = 1.6f;
        [Tooltip("바닥을 재는 네 모서리의 반쪽 크기: x 옆, y 앞뒤")] public Vector2 half = new Vector2(1f, 1.5f);
        public string[] pods = Array.Empty<string>();
        public bool legs;

        /// <summary>바닥에서 떠 있는 높이(m).</summary>
        public float Height { get; private set; }
        public float Power { get; private set; }
        public bool Landed { get; private set; } = true;
        public bool LegsOut { get; private set; } = true;
        /// <summary>추진기가 뒤로 기운 정도 0(아래) ~ 1(뒤).</summary>
        public float Tilt { get; private set; }

        private const float Edge = 40f; // 지형 끝에서 이만큼 안쪽까지만
        private Rigidbody body; private int[] podParts; private float yawLean, podYaw, warnAt; private bool wasOn; private readonly RaycastHit[] hits = new RaycastHit[16];

        private void Awake() { body = GetComponent<Rigidbody>(); body.useGravity = false; motion.Prepare(); podParts = Array.ConvertAll(pods, p => motion.data.Part(p)); }
        private void Start() { if (legs) motion.Snap("Deploy", PartMotion.Hold, LegsOut ? 1f : 0f); }

        /// <summary>그 자리 바닥의 높이. 물도 바닥으로 친다. 없으면 false.</summary>
        private bool Ground(Vector3 from, float reach, out float y)
        {
            bool wet = WaterFlow.Still(from.x, from.z, out float water); y = wet ? water : -1e6f; int n = Physics.RaycastNonAlloc(from, Vector3.down, hits, reach, ~0, QueryTriggerInteraction.Ignore); bool any = wet && water > from.y - reach && water < from.y;
            for (int i = 0; i < n; i++) if (hits[i].rigidbody != body && !(hits[i].collider is CharacterController) && (hits[i].point.y > y || !any)) { y = hits[i].point.y; any = true; }
            return any;
        }

        /// <summary>want: x 돌기, y 앞뒤, z 옆. lift: 오르내리기(-1~1). 물리 한 걸음마다 한 번.</summary>
        public void Fly(VehicleController car, Vector3 want, float lift, bool on, float dt)
        {
            Power = Mathf.MoveTowards(Power, on || kind == Kind.Lift && !Landed ? 1f : 0f, dt / spinUp); Vector3 v = body.linearVelocity, flat = Vector3.ProjectOnPlane(transform.forward, Vector3.up).normalized, side = Vector3.Cross(Vector3.up, flat), at = body.position; if (flat.sqrMagnitude < 0.5f) flat = Vector3.forward;
            var plane = new Vector3(v.x, 0f, v.z); float speed = Vector3.Dot(plane, flat), reach = kind == Kind.Hover ? 12f : ceiling + 200f, up = kind == Kind.Hover ? 2f : 1f;
            // 바닥: 네 모서리와 가는 앞쪽
            float front = at.y - reach, back = front, left = front, right = front, top = float.MinValue; bool any = false;
            for (int i = 0; i < 5; i++)
            {
                Vector3 p = at + Vector3.up * up; float sx = i == 1 || i == 3 ? 1f : -1f, sz = i < 2 ? 1f : -1f; if (i < 4) p += side * (sx * half.x) + flat * (sz * half.y); else { if (plane.sqrMagnitude < 4f) break; p += plane * (kind == Kind.Hover ? 0.4f : 1.6f) + Vector3.up * (kind == Kind.Hover ? 1f : 40f); }
                if (!Ground(p, reach + up, out float y)) continue; any = true; if (i == 4) { if (kind == Kind.Hover) top = Mathf.Max(top, Mathf.Lerp(top, y, 0.6f)); else ahead = y; continue; }
                top = Mathf.Max(top, y); if (sz > 0f) front = Mathf.Max(front, y); else back = Mathf.Max(back, y); if (sx > 0f) right = Mathf.Max(right, y); else left = Mathf.Max(left, y);
            }
            Height = any && top > float.MinValue ? at.y - top : reach; bool flying = Power >= 1f || kind == Kind.Hover && Power > 0.35f;

            // 위아래
            float push; const float g = 9.81f;
            if (kind == Kind.Hover)
            {
                float gap = Height - hover * Power; push = Power <= 0f && gap < 0.03f ? -v.y / dt * 0.5f : gap > 1.2f ? -g : Mathf.Clamp(-gap * 34f - v.y * 10f, -g, 45f); Landed = Power <= 0f && gap < 0.12f && Mathf.Abs(v.y) < 0.2f;
            }
            else
            {
                float vy = on ? lift * climb : Landed ? 0f : -2.2f; if (Height < 4f && vy < 0f) vy = Mathf.Max(vy, -Mathf.Lerp(0.7f, climb, Height / 4f)); if (Height > ceiling && vy > 0f) vy = 0f;
                if (plane.sqrMagnitude > 16f && ahead > at.y - 6f) vy = Mathf.Max(vy, Mathf.Min(climb * 1.6f, (ahead + 6f - at.y) * 1.2f)); ahead = float.MinValue; // 앞 땅이 높아지면 스스로 오른다
                if (Landed && lift > 0.1f && on && Power >= 1f) Landed = false; else if (!Landed && Height < 0.18f && vy <= 0f) Landed = true;
                push = Landed ? -g : Mathf.Clamp((vy - v.y) * 4f, -g, 16f);
            }
            body.AddForce(Vector3.up * push, ForceMode.Acceleration);

            // 앞뒤와 옆. 땅에 앉아 있으면 미끄러지지 않는다
            bool free = flying && !Landed; Vector3 aim = free ? flat * (want.y * (want.y < 0f ? 0.4f : 1f) * car.topSpeed) + side * (want.z * car.topSpeed * 0.3f) : Vector3.zero;
            if (free) Keep(at, ref aim);
            Vector3 change = Vector3.MoveTowards(plane, aim, car.acceleration * (aim.sqrMagnitude < plane.sqrMagnitude ? 1.6f : 1f) * dt) - plane; if (free || kind == Kind.Hover) body.AddForce(change, ForceMode.VelocityChange);

            // 기울기: 바닥을 따라 눕고, 돌면 안으로, 빨라지면 앞으로
            yawLean = Mathf.MoveTowards(yawLean, free ? want.x : 0f, 2.5f * dt); float quick = Mathf.Clamp(speed / Mathf.Max(1f, car.topSpeed), -1f, 1f); Vector3 stand = Vector3.up;
            if (any && (kind == Kind.Hover && Height < 1.5f)) stand = Vector3.Cross(flat * (half.y * 2f) + Vector3.up * Mathf.Clamp(front - back, -2f, 2f), side * (half.x * 2f) + Vector3.up * Mathf.Clamp(right - left, -1.4f, 1.4f)).normalized;
            float lean = kind == Kind.Hover ? 16f * Mathf.Abs(quick) + 4f : 14f * Mathf.Abs(quick) + 3f; Quaternion to = Quaternion.LookRotation(Vector3.ProjectOnPlane(flat, stand), stand) * Quaternion.Euler(free ? quick * (kind == Kind.Hover ? 4f : 9f) : 0f, 0f, -yawLean * lean);
            if (!(Landed && kind == Kind.Lift)) // 땅에 앉으면 다리가 바닥에 맞춘다
            {
                (to * Quaternion.Inverse(body.rotation)).ToAngleAxis(out float deg, out Vector3 axis); if (deg > 180f) deg -= 360f; Vector3 spin = float.IsInfinity(axis.x) ? Vector3.zero : axis * (Mathf.Clamp(deg, -60f, 60f) * Mathf.Deg2Rad * 5f); spin += Vector3.up * ((free ? yawLean * car.turnRate : 0f) * (speed < -1f ? -1f : 1f));
                body.AddTorque((spin - body.angularVelocity) * Mathf.Min(1f, 9f * dt), ForceMode.VelocityChange);
            }
            Tilt = Mathf.MoveTowards(Tilt, free ? Mathf.Clamp(want.y * 0.45f + quick * 0.45f, -0.25f, 0.85f) : 0f, 0.7f * dt); podYaw = Mathf.MoveTowards(podYaw, free ? want.x : 0f, 3f * dt);
        }
        private float ahead = float.MinValue;

        /// <summary>지형 끝에서는 바깥으로 가지 않는다.</summary>
        private void Keep(Vector3 at, ref Vector3 aim)
        {
            Terrain land = Terrain.activeTerrain; if (land == null) return; Vector3 a = land.transform.position, b = a + land.terrainData.size; Vector3 was = aim;
            if (at.x < a.x + Edge) aim.x = Mathf.Max(aim.x, 3f); if (at.x > b.x - Edge) aim.x = Mathf.Min(aim.x, -3f); if (at.z < a.z + Edge) aim.z = Mathf.Max(aim.z, 3f); if (at.z > b.z - Edge) aim.z = Mathf.Min(aim.z, -3f);
            if (aim != was && Time.time > warnAt) { warnAt = Time.time + 6f; Hud.Notice("여기서 더 나갈 수 없다", true, 3f); }
        }

        private void Update()
        {
            bool on = Power > 0f; if (on != wasOn) { wasOn = on; if (on) { motion.Play("Idle", PartMotion.Base, 1f, false, 0.6f); if (kind == Kind.Hover) motion.Play("Start", PartMotion.Action, motion.Length("Start") / Mathf.Max(0.1f, spinUp)); } else { motion.Stop(PartMotion.Base, 0.4f); if (kind == Kind.Hover) motion.Play("Stop", PartMotion.Action, 1.6f); } }
            if (legs) { bool want = Height < (LegsOut ? 9f : 7f) || Power < 1f; if (want != LegsOut) { LegsOut = want; motion.Play("Deploy", PartMotion.Hold, want ? 1.4f : -1.4f, true); } }
            for (int i = 0; i < podParts.Length; i++) if (podParts[i] >= 0) { float turn = (pods[i].EndsWith("L") ? 1f : -1f) * podYaw * 9f, a = -90f * Power * (1f - Tilt) + turn * Power; motion.Drive(podParts[i], new Vector3(0f, a, 0f)); } // 0 = 뒤로, -90 = 아래로
        }

        /// <summary>저장한 자리에서 떠 있었으면 다리를 접은 채 이어서 난다.</summary>
        public void Resume(bool flying) { if (!flying) return; Power = 1f; Landed = false; }
    }
}
