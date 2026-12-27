using System;
using RPG.Core;
using RPG.Weapons;
using UnityEngine;

namespace RPG.Player
{
    /// <summary>
    /// 엄폐물 타 넘기와 올라서기(IDEA-0064). 앞으로 가며 점프를 누르면 앞의 물건 윗면을 재서, 얇으면 넘어가고 두꺼우면 올라선다.
    /// 물건에 표시를 달지 않는다. 그때의 모양을 재므로 부서져 낮아진 벽도 그 높이대로 넘는다.
    /// </summary>
    public partial class FirstPersonController
    {
        public const float LowVault = 0.42f, HighVault = 1.5f;
        public bool Vaulting { get; private set; }
        /// <summary>타 넘기 시작했다: 높이(m), 넘어가는가(거짓이면 올라선다).</summary>
        public static event Action<float, bool> Vaulted;
        private Vector3 vaultFrom, vaultOver, vaultTo, vaultWay; private float vaultAt, vaultFor, vaultLean, vaultSpeed; private bool vaultOnto;

        [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.SubsystemRegistration)] private static void ClearVault() => Vaulted = null;

        private static bool Solid(Collider c) => !(c is CharacterController) && c.GetComponentInParent<RPG.Creatures.Creature>() == null && (c.attachedRigidbody == null || c.attachedRigidbody.isKinematic || c.attachedRigidbody.mass > 150f);
        private bool Cast(Vector3 from, Vector3 dir, float far, out RaycastHit hit) => Area.Ray(from, dir, out hit, far, gameObject) && Solid(hit.collider);
        private bool Room(Vector3 feet, float tall) { float r = controller.radius * 0.85f; int n = Physics.OverlapCapsuleNonAlloc(feet + Vector3.up * (r + 0.06f), feet + Vector3.up * (tall - r), r, vaultHits, ~0, QueryTriggerInteraction.Ignore); for (int i = 0; i < n; i++) if (!vaultHits[i].transform.IsChildOf(transform) && !(vaultHits[i].attachedRigidbody != null && vaultHits[i].attachedRigidbody.mass < 60f)) return false; return true; }
        private readonly Collider[] vaultHits = new Collider[24];

        /// <summary>앞에 넘을 것이 있으면 넘기 시작한다.</summary>
        public bool TryVault()
        {
            if (Vaulting || !controller.enabled || cameraPivot == null || cameraPivot.parent != transform) return false; Vector3 way = transform.forward, feet = transform.TransformPoint(controller.center) - Vector3.up * (controller.height * 0.5f); float reach = controller.radius + 0.55f + Mathf.Clamp(horizontalVelocity.magnitude * 0.06f, 0f, 0.45f); RaycastHit wall = default; bool found = false;
            foreach (float h in new[] { 0.35f, 0.65f, 0.95f, 1.25f }) if (Cast(feet + Vector3.up * h, way, reach, out RaycastHit k) && k.normal.y < 0.55f && Vector3.Dot(k.normal, way) < -0.4f && (!found || k.distance < wall.distance)) { wall = k; found = true; } if (!found) return false;
            Vector3 into = Vector3.ProjectOnPlane(-wall.normal, Vector3.up).normalized; into = (way + into).normalized; float top = float.MinValue, edge = Vector3.Dot(wall.point - feet, into); float roof = feet.y + standHeight + 0.35f; float far = 0f; bool past = false;
            for (float d = 0.06f; d < 1.6f; d += 0.12f) // 앞에서부터 윗면을 훑는다. 뚝 떨어지면 거기가 뒤쪽 끝이다
            {
                Vector3 p = feet + into * (edge + d); p.y = roof; if (!Area.Ray(p, Vector3.down, out RaycastHit t, roof - feet.y + 1.6f, gameObject)) { past = true; far = d; break; } if (d < 0.5f || t.point.y > top) { if (t.point.y > top) { if (t.point.y - feet.y > HighVault && d < 0.5f) return false; top = Mathf.Max(top, t.point.y); } } if (t.point.y < top - 0.35f && d > 0.1f) { past = true; far = d; break; }
            }
            float high = top - feet.y; if (high < LowVault || high > HighVault) return false; vaultFrom = transform.position; vaultWay = into; Vector3 lift = transform.position - feet; bool over = false; Vector3 land = default;
            if (past && far < 1.3f) { Vector3 p = feet + into * (edge + far + controller.radius + 0.18f); p.y = top + 0.3f; if (Area.Ray(p, Vector3.down, out RaycastHit g, high + 1.9f, gameObject) && g.normal.y > 0.6f && g.point.y < top - 0.25f) { land = g.point + Vector3.up * 0.03f; over = Room(land + Vector3.up * 0.05f, standHeight) && Room(new Vector3(p.x, top + 0.04f, p.z) - into * (far * 0.5f + controller.radius), crouchHeight * 0.85f); } }
            if (!over) { Vector3 p = feet + into * (edge + controller.radius + 0.12f); p.y = roof; if (!Area.Ray(p, Vector3.down, out RaycastHit g, roof - feet.y, gameObject) || g.normal.y < 0.6f || g.point.y - feet.y < LowVault || g.point.y - feet.y > HighVault) return false; land = g.point + Vector3.up * 0.03f; if (!Room(land + Vector3.up * 0.05f, crouchHeight)) return false; vaultOnto = !Room(land + Vector3.up * 0.05f, standHeight); } else vaultOnto = false;
            vaultTo = land + lift; vaultOver = feet + into * (over ? edge + far * 0.5f : edge) + lift; vaultOver.y = top + lift.y + (over ? 0.04f : 0.02f); vaultSpeed = Mathf.Clamp(horizontalVelocity.magnitude, 2.2f, sprintSpeed); vaultFor = Mathf.Lerp(0.42f, 0.78f, Mathf.InverseLerp(LowVault, HighVault, high)) * Mathf.Lerp(1.12f, 0.88f, Mathf.InverseLerp(2f, 7f, vaultSpeed)); vaultAt = 0f; vaultLean = over ? 7f : 3f; Vaulting = true; controller.enabled = false; lastJumpPressedTime = float.NegativeInfinity;
            if (TryGetComponent(out ViewModel arms) && !arms.Act("Vault", vaultFor)) arms.Jolt(new Vector3(-0.5f, -1.3f, -0.3f), new Vector3(60f, -40f, 90f)); if (RPG.Audio.Sound.Ready) RPG.Audio.Sound.Play("step/sand_run", transform.position, 0.8f, 0.9f); Vaulted?.Invoke(high, over); return true;
        }

        private void StepVault()
        {
            vaultAt += Time.deltaTime / vaultFor; float k = Mathf.Clamp01(vaultAt), rise = Mathf.SmoothStep(0f, 1f, Mathf.Clamp01(k / 0.55f)), go = Mathf.SmoothStep(0f, 1f, Mathf.Clamp01((k - 0.12f) / 0.88f)) * 0.6f + k * 0.4f;
            Vector3 flat = Vector3.Lerp(vaultFrom, vaultTo, go); float y; if (k < 0.55f) y = Mathf.Lerp(vaultFrom.y, vaultOver.y, rise); else { float d = (k - 0.55f) / 0.45f; y = Mathf.Lerp(vaultOver.y, vaultTo.y, vaultTo.y < vaultOver.y - 0.1f ? d * d : Mathf.SmoothStep(0f, 1f, d)); } transform.position = new Vector3(flat.x, y, flat.z);
            float bell = Mathf.Sin(k * Mathf.PI); cameraPivot.localRotation = Quaternion.Euler(pitch + bell * 4f * PlayerFeel.Shake, 0f, -vaultLean * bell * PlayerFeel.Shake); Vector3 eye = cameraPivot.localPosition; eye.y = standEye - crouchEye * Mathf.SmoothStep(0f, 1f, sunk) - bell * 0.3f; cameraPivot.localPosition = eye;
            if (k >= 1f) { EndVault(); horizontalVelocity = vaultWay * (vaultSpeed * 0.9f); verticalVelocity = -2f; grounded = true; lastGroundedTime = Time.time; if (vaultOnto) { low = true; Sink(1f); } if (RPG.Audio.Sound.Ready) RPG.Audio.Sound.Play("step/sand_land", transform.position, 0.7f); }
        }

        private void EndVault()
        {
            if (!Vaulting) return; Vaulting = false; controller.enabled = true; if (cameraPivot == null || cameraPivot.parent != transform) return; cameraPivot.localRotation = Quaternion.Euler(pitch, 0f, 0f); Vector3 eye = cameraPivot.localPosition; eye.y = standEye - crouchEye * Mathf.SmoothStep(0f, 1f, sunk); cameraPivot.localPosition = eye;
        }
    }
}
