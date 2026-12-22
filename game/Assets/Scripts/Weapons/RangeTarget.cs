using UnityEngine;

namespace RPG.Weapons
{
    /// <summary>사격장 과녁. 피해 숫자를 띄우고, 버틸 만큼 맞으면 넘어졌다가 다시 선다. 좌우로 움직일 수 있고 마비되면 멈춘다.</summary>
    public class RangeTarget : MonoBehaviour, IDamageable
    {
        public float maxHealth = 300f, riseAfter = 2f;
        [Tooltip("넘어지는 부분. 축은 바닥.")] public Transform board;
        [Tooltip("받은 피해 합계를 적는 글자")] public TextMesh label;
        [Tooltip("좌우로 움직이는 폭(m). 0이면 서 있다.")] public float travel;
        public float speed = 3f;

        /// <summary>지금까지 받은 피해: 전부와 종류별(DamageType 순서).</summary>
        public float Taken { get; private set; }
        public readonly float[] ByType = new float[5];
        public StatusEffects Status => status != null || TryGetComponent(out status) ? status : null;

        private float health, downAt = float.NegativeInfinity, tilt, path, pending, nextNumber;
        private DamageType pendingType;
        private Vector3 pendingAt, home;
        private bool down;
        private StatusEffects status;

        private void Awake() { health = maxHealth; home = transform.position; }

        public void TakeDamage(in DamageInfo hit)
        {
            Taken += hit.amount; ByType[(int)hit.type] += hit.amount; if (pending > 0f && pendingType != hit.type) ShowPending();
            pending += hit.amount; pendingType = hit.type; pendingAt = hit.point; health -= hit.amount;
            if (health <= 0f && !down) { down = true; downAt = Time.time; }
        }

        public void ResetCount() { Taken = 0f; System.Array.Clear(ByType, 0, ByType.Length); health = maxHealth; pending = 0f; if (Status != null) Status.Clear(); if (label != null) label.text = "0"; }

        private void ShowPending() { if (WeaponFx.I != null) WeaponFx.I.ShowNumber(pendingAt, pending, pendingType); pending = 0f; nextNumber = Time.time + 0.12f; if (label != null) label.text = Mathf.RoundToInt(Taken).ToString(); }

        private void LateUpdate()
        {
            if (pending > 0f && Time.time >= nextNumber) ShowPending(); // 산탄과 화염은 모아서 한 숫자로
            if (down && Time.time - downAt > riseAfter) { down = false; health = maxHealth; }
            float want = down ? 80f : 0f; if (tilt != want && board != null) { tilt = Mathf.MoveTowards(tilt, want, Time.deltaTime * (down ? 420f : 160f)); board.localRotation = Quaternion.Euler(tilt, 0f, 0f); }
            if (travel > 0f && !down && (Status == null || !Status.Has(StatusKind.Stunned))) { path += Time.deltaTime * speed; transform.position = home + transform.right * (Mathf.PingPong(path, travel * 2f) - travel); }
        }
    }
}
