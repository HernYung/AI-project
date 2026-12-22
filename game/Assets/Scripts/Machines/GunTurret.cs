using RPG.Creatures;
using RPG.Weapons;
using UnityEngine;

namespace RPG.Machines
{
    /// <summary>
    /// 스스로 겨누고 쏘는 포탑. Yaw(위 축)와 Pitch(옆 축)를 PartMotion.Drive로 돌리고, 총알은 총구에서 포신이 보는 쪽으로 나간다. 앞은 +Z.
    /// 군체와, 덤비는 야생만 쏜다. 벽·연막 뒤와 사람 너머는 쏘지 않는다. Machine이 함께 있으면 켜져 있을 때만 움직인다.
    /// </summary>
    [RequireComponent(typeof(PartMotion))]
    public class GunTurret : MonoBehaviour
    {
        public PartMotion motion;
        public Machine machine;
        public WeaponData gun;
        [Tooltip("총구들. 돌아가며 쏜다")] public Transform[] muzzles;
        [Tooltip("PartMotion.parts의 번호. 없으면 -1")] public int yaw = -1, pitch = -1;
        [Tooltip("도/초")] public float turnSpeed = 140f;
        public float pitchUp = 60f, pitchDown = 12f, yawLimit = 180f;
        [Tooltip("쉬는 자세에서 포신이 들린 각. 0보다 크면 박격포: 이 각 가까이 들고 거리에 맞춰 세기를 바꾼다")] public float tilt;
        [Tooltip("포신을 따라 움직이는 유압 막대: 부품 번호와, Pitch 각 → 막대 각")] public int[] followers = System.Array.Empty<int>();
        public AnimationCurve[] follow = System.Array.Empty<AnimationCurve>();
        [Tooltip("위아래 축에서 본 총구 가운데(앞 +Z). 쉬는 자세에서 잰다")] public Vector3 muzzleAt;

        /// <summary>검사와 연출: 생물 대신 이것을 쏜다.</summary>
        public Transform Forced { get; set; }
        public Transform Target { get; private set; }
        public int ShotsFired => barrage != null ? barrage.Fired : 0;
        /// <summary>포신이 과녁에서 벗어난 각(도).</summary>
        public float Error { get; private set; } = 180f;

        private const float LookEvery = 0.25f, TuckAfter = 6f;
        private Creature prey;
        private Barrage barrage;
        private float nextLook, idleSince, lostAt, yawNow, pitchNow, velocity, lob, airTime = 3f;
        private bool aiming;

        private bool Live => machine == null || machine.Active;
        private bool Tucked => machine != null && machine.Folded;
        private Transform Pivot => pitch >= 0 ? motion.parts[pitch] : yaw >= 0 ? motion.parts[yaw] : muzzles[0];
        /// <summary>돌지 않는 포탑(전격 탑): 끝에서 과녁으로 바로 쏜다.</summary>
        private bool Fixed => yaw < 0 && pitch < 0;
        private void Start() { barrage = new Barrage(motion, gun, muzzles, gameObject); idleSince = Time.time; nextLook = Time.time + Random.value * LookEvery; }

        private void Update()
        {
            float now = Time.time; bool on = Live; if (now >= nextLook) { nextLook = now + LookEvery; Pick(on || Tucked); Tuck(now); }
            if (!on || Target == null || barrage.Reloading)
            {
                Error = 180f; if (aiming && (!on || barrage.Reloading || now - lostAt > 2.5f)) Rest(); if (on) barrage.Tick(false, Ahead, true); else barrage.Abort(); return;
            }
            lostAt = now; if (!aiming) { aiming = true; if (yaw >= 0) yawNow = motion.Angle(yaw, 2); if (pitch >= 0) pitchNow = motion.Angle(pitch, 1); }
            Aim(Time.deltaTime); barrage.Tick(Error < 1.5f, Ahead, Forced == null, lob);
        }

        /// <summary>숨는 포탑: 쏠 것이 보이면 나오고, 한참 없으면 들어간다.</summary>
        private void Tuck(float now)
        {
            if (machine == null || !machine.Folds) return; if (Target != null) { idleSince = now; if (machine.Folded) machine.Fold(false); } else if (!aiming && now - idleSince > TuckAfter && machine.Active) machine.Fold(true);
        }

        private void Rest() { aiming = false; if (yaw >= 0) motion.Release(yaw, 1f); if (pitch >= 0) motion.Release(pitch, 1f); for (int i = 0; i < followers.Length; i++) motion.Release(followers[i], 1f); }
        private Vector3 Ahead => Fixed ? Target != null ? (AimPoint() - muzzles[0].position).normalized : transform.forward : transform.rotation * Quaternion.Euler((pitch >= 0 ? pitchNow : 0f) - tilt, -yawNow, 0f) * Vector3.forward;

        // ---------- 고르기 ----------
        private void Pick(bool on)
        {
            prey = null; Target = null; if (!on) return; if (Forced != null) { Target = Forced; return; }
            prey = Barrage.Nearest(Tucked ? transform.position + transform.up * 1.5f : Pivot.position, gun.range, tilt <= 0f, Mathf.Max(0.3f, muzzleAt.magnitude + 0.1f), this); if (prey != null) Target = prey.transform;
        }

        /// <summary>돌고 들 수 있는 각 안인가.</summary>
        public bool Reachable(Vector3 at)
        {
            if (tilt > 0f || Fixed) return true; Vector3 d = transform.InverseTransformDirection(at - Pivot.position); float up = Mathf.Atan2(d.y, new Vector2(d.x, d.z).magnitude) * Mathf.Rad2Deg; return up < pitchUp && up > -pitchDown && Mathf.Abs(Mathf.Atan2(d.x, d.z) * Mathf.Rad2Deg) <= yawLimit;
        }

        // ---------- 겨누고 쏘기 ----------
        private Vector3 AimPoint()
        {
            if (prey == null) { Collider c = Target.GetComponentInChildren<Collider>(); return c != null ? c.bounds.center : Target.position; }
            Vector3 at = tilt > 0f ? prey.transform.position : prey.body.Chest; if (tilt > 0f) return at + prey.Mover.Heading * (prey.Mover.Speed * airTime); float speed = gun.shot == ShotKind.Launch ? Mathf.Max(gun.projectile.speed, gun.projectile.thrustSpeed) : gun.shot == ShotKind.Bullet ? gun.speed : 1e4f; return at + prey.Mover.Heading * (prey.Mover.Speed * Vector3.Distance(at, Pivot.position) / speed); // 앞질러 겨눈다
        }

        private void Aim(float dt)
        {
            Transform root = transform; Vector3 at = AimPoint(), d = root.InverseTransformVector(at - (yaw >= 0 ? motion.parts[yaw] : Pivot).position);
            float flat = Mathf.Max(0.1f, new Vector2(d.x, d.z).magnitude), wantYaw = -Mathf.Atan2(d.x, d.z) * Mathf.Rad2Deg + Mathf.Asin(Mathf.Clamp(muzzleAt.x / flat, -1f, 1f)) * Mathf.Rad2Deg; // Blender의 z 회전은 왼쪽이 +
            Vector3 p = root.InverseTransformVector(at - Pivot.position); flat = Mathf.Max(0.1f, new Vector2(p.x, p.z).magnitude); float rise = Mathf.Atan2(p.y, flat) - Mathf.Asin(Mathf.Clamp(muzzleAt.y / Mathf.Max(0.1f, p.magnitude), -1f, 1f));
            if (tilt > 0f) rise = Lob(p.y, flat); else if (gun.shot == ShotKind.Launch && gun.projectile.thrustSpeed <= 0f) rise += 0.5f * Mathf.Asin(Mathf.Clamp01(-Physics.gravity.y * flat / (gun.projectile.speed * gun.projectile.speed))); // 떨어지는 탄
            float wantPitch = -Mathf.Clamp(rise * Mathf.Rad2Deg - tilt, -pitchDown, pitchUp); wantYaw = Mathf.Clamp(Mathf.DeltaAngle(0f, wantYaw), -yawLimit, yawLimit);
            if (yaw >= 0) { yawNow = yawLimit >= 180f ? Mathf.SmoothDampAngle(yawNow, wantYaw, ref velocity, 0.08f, turnSpeed, dt) : Mathf.SmoothDamp(yawNow, wantYaw, ref velocity, 0.08f, turnSpeed, dt); motion.Drive(yaw, new Vector3(0f, 0f, yawNow)); }
            if (pitch >= 0) { pitchNow = Mathf.MoveTowards(pitchNow, wantPitch, turnSpeed * 0.7f * dt); motion.Drive(pitch, new Vector3(0f, pitchNow, 0f)); for (int i = 0; i < followers.Length; i++) motion.Drive(followers[i], new Vector3(0f, follow[i].Evaluate(pitchNow), 0f)); }
            Error = Mathf.Max(yaw >= 0 ? Mathf.Abs(Mathf.DeltaAngle(yawNow, wantYaw)) : 0f, pitch >= 0 ? Mathf.Abs(pitchNow - wantPitch) : 0f);
        }

        /// <summary>박격포: 높이 up, 거리 flat에 떨어질 세기를 정하고 들 각(라디안)을 준다.</summary>
        private float Lob(float up, float flat)
        {
            float a = Mathf.Clamp(65f, tilt - pitchDown, tilt + pitchUp) * Mathf.Deg2Rad, c = Mathf.Cos(a), fall = flat * Mathf.Tan(a) - up; lob = Mathf.Sqrt(-Physics.gravity.y * flat * flat / (2f * c * c * Mathf.Max(0.5f, fall))); airTime = flat / (lob * c); return a;
        }
    }
}
