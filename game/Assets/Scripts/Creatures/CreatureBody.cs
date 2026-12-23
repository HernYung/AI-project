using System;
using RPG.Effects;
using UnityEngine;

namespace RPG.Creatures
{
    /// <summary>
    /// 생물의 몸: 동작 재생(Legacy Animation)과 이어짐, 머리가 대상을 보는 보정, 맞은 쪽으로 움찔하기, 보이기와 숨기.
    /// 뼈 축은 가정하지 않는다: 보정은 모두 뿌리(앞 +Z) 기준 회전을 덧씌운다. CreatureAssembler가 채운다.
    /// </summary>
    public class CreatureBody : MonoBehaviour
    {
        public Animation anim;
        [Header("기준점(뼈의 자식)")] public Transform head;
        public Transform mouth, chest, fire;
        [Tooltip("보정하는 뼈. 부모부터")] public Transform[] spine = Array.Empty<Transform>(), neck = Array.Empty<Transform>();
        public Collider[] parts = Array.Empty<Collider>();
        public Renderer[] skins = Array.Empty<Renderer>();
        [Tooltip("P_Head에서 이 거리 안이 급소")] public float headRadius = 0.2f;
        [Tooltip("머리가 돌아가는 각(도). 포탑은 180: neck의 첫째(받침)는 돌기만, 둘째는 위아래로만")] public float yawLimit = 70f, pitchLimit = 40f;

        /// <summary>덧씌우는 뼈. 화면 밖이라 동작이 자세를 새로 쓰지 않았으면 지난번 깨끗한 값으로 되돌린다(ViewModel.Look과 같은 방법).</summary>
        private struct Joint
        {
            public Transform t; private Quaternion clean, written;
            public Joint(Transform t) { this.t = t; clean = written = t.localRotation; }
            public void Restore() { Quaternion now = t.localRotation; if (now.x == written.x && now.y == written.y && now.z == written.z && now.w == written.w) t.localRotation = clean; else clean = now; }
            public void Keep() => written = t.localRotation;
        }

        private const int Clips = (int)CreatureClip.Hide + 1;
        private readonly AnimationState[] states = new AnimationState[Clips];
        private readonly string[] names = new string[Clips];
        private CreatureData data;
        private Joint[] joints = Array.Empty<Joint>();
        private int moving = -1;
        private float busyUntil, lookYaw, lookPitch, lookWeight, flinch, flinchSpeed;
        private Vector3 lookAt, flinchAxis;
        private bool looking, bent;

        public bool Visible { get; private set; } = true;
        public bool Busy => Time.time < busyUntil;
        public Vector3 Eye => head != null ? head.position : Chest;
        public Vector3 Chest => chest != null ? chest.position : transform.position + Vector3.up * (data != null && !data.centered ? data.height * 0.55f : 0f);
        public Vector3 Muzzle => fire != null ? fire.position : mouth != null ? mouth.position : Eye;
        public bool Has(CreatureClip c) => states[(int)c] != null;

        public void Prepare(CreatureData d)
        {
            data = d; joints = new Joint[spine.Length + neck.Length]; for (int i = 0; i < joints.Length; i++) joints[i] = new Joint(i < spine.Length ? spine[i] : neck[i - spine.Length]);
            if (anim == null) return;
            foreach (AnimationState s in anim)
            {
                string n = s.name; if (!Enum.TryParse(n.Substring(n.LastIndexOf('|') + 1), out CreatureClip c)) continue; states[(int)c] = s; names[(int)c] = n;
                s.wrapMode = c <= CreatureClip.Run || c == CreatureClip.Fly || c == CreatureClip.Dive ? WrapMode.Loop : WrapMode.ClampForever;
            }
            anim.playAutomatically = false; anim.cullingType = AnimationCullingType.BasedOnRenderers; Move(0f, false); if (moving >= 0) states[moving].normalizedTime = UnityEngine.Random.value;
        }

        /// <summary>없는 동작은 비슷한 것으로 대신한다. 그것도 없으면 -1.</summary>
        private int Find(CreatureClip c)
        {
            for (int guard = 0; guard < 4; guard++)
            {
                if (Has(c)) return (int)c;
                switch (c) { case CreatureClip.Dive: c = CreatureClip.Fly; break; case CreatureClip.Run: case CreatureClip.Fly: c = CreatureClip.Walk; break; case CreatureClip.Walk: c = CreatureClip.Idle; break; case CreatureClip.Attack2: c = CreatureClip.Attack1; break; default: return -1; }
            }
            return -1;
        }

        /// <summary>한 번 하는 동작. 길이(초)를 돌려준다. hold = 끝 자세로 남는다.</summary>
        public float Play(CreatureClip clip, float fade = 0.12f, bool hold = false)
        {
            int i = Find(clip); if (i < 0) { if (hold) busyUntil = float.PositiveInfinity; return 0.6f; }
            AnimationState s = states[i]; s.speed = 1f; s.time = 0f; anim.CrossFade(names[i], fade); moving = -1; busyUntil = hold ? float.PositiveInfinity : Time.time + s.length - 0.1f; return s.length;
        }

        /// <summary>하던 동작을 놓고 걷기·쉬기로 돌아간다.</summary>
        public void Release() => busyUntil = 0f;

        /// <summary>속도에 맞는 걸음. 발이 미끄러지지 않게 재생 속도를 맞춘다.</summary>
        public void Move(float speed, bool dive)
        {
            if (Busy) return; float native; CreatureClip c;
            if (data.flies) { c = dive ? CreatureClip.Dive : CreatureClip.Fly; native = data.walkSpeed; }
            else
            {
                float middle = (data.clipWalk + data.clipRun) * (moving == (int)CreatureClip.Run ? 0.42f : 0.55f); // 걷기와 달리기 사이에서 떨지 않게
                c = speed < 0.12f ? CreatureClip.Idle : speed < middle ? CreatureClip.Walk : CreatureClip.Run; native = c == CreatureClip.Run ? data.clipRun : data.clipWalk;
            }
            int i = Find(c); if (i < 0) return;
            if (i != moving) { if (moving < 0) states[i].time = 0f; moving = i; anim.CrossFade(names[i], 0.22f); }
            states[i].speed = c == CreatureClip.Idle ? 1f : Mathf.Clamp(speed / Mathf.Max(0.1f, native), data.flies ? 0.8f : 0.4f, 1.9f);
        }

        // ---------- 덧씌우기 ----------
        public void Look(Vector3 at) { lookAt = at; looking = true; }
        public void LookAway() => looking = false;

        /// <summary>맞은 쪽으로 몸이 꺾인다. strength 1 = 크게(약 14도).</summary>
        public void Flinch(Vector3 direction, float strength)
        {
            Vector3 axis = Vector3.Cross(Vector3.up, direction); if (axis.sqrMagnitude < 0.01f) axis = transform.right; flinchAxis = axis.normalized; flinchSpeed = Mathf.Min(flinchSpeed + strength * 260f, 380f);
        }

        private void LateUpdate()
        {
            float dt = Time.deltaTime; bool mount = yawLimit >= 180f && neck.Length == 2; lookWeight = Mathf.MoveTowards(lookWeight, looking ? 1f : 0f, dt * 2.5f);
            if (flinch != 0f || flinchSpeed != 0f) { flinchSpeed += (-flinch * 220f - flinchSpeed * 18f) * Mathf.Min(dt, 0.03f); flinch += flinchSpeed * Mathf.Min(dt, 0.03f); if (Mathf.Abs(flinch) < 0.05f && Mathf.Abs(flinchSpeed) < 1f) flinch = flinchSpeed = 0f; }
            bool bend = Visible && (lookWeight > 0f && head != null && neck.Length > 0 || flinch != 0f); if (!bend && !bent || joints.Length == 0) return;
            for (int i = 0; i < joints.Length; i++) joints[i].Restore(); bent = bend; if (!bend) return;
            Transform root = transform; Quaternion tip = Quaternion.identity, hurt = spine.Length > 0 ? Quaternion.AngleAxis(flinch / spine.Length, flinchAxis) : Quaternion.identity, turn = Quaternion.identity;
            if (lookWeight > 0f && head != null && neck.Length > 0)
            {
                Vector3 to = root.InverseTransformDirection(lookAt - head.position); float yaw = Mathf.Atan2(to.x, to.z) * Mathf.Rad2Deg, rise = Mathf.Atan2(to.y, new Vector2(to.x, to.z).magnitude) * Mathf.Rad2Deg;
                if (Mathf.Abs(yaw) > yawLimit + 40f) yaw = rise = 0f; float k = 1f - Mathf.Exp(-6f * dt); // 뒤에 있으면 억지로 돌리지 않는다
                lookYaw = yawLimit >= 180f ? Mathf.MoveTowardsAngle(lookYaw, yaw, 140f * dt) : Mathf.Lerp(lookYaw, Mathf.Clamp(yaw, -yawLimit, yawLimit), k); lookPitch = Mathf.Lerp(lookPitch, Mathf.Clamp(rise, -pitchLimit, pitchLimit), k);
                float part = lookWeight / neck.Length; if (mount) { turn = Quaternion.AngleAxis(lookYaw * lookWeight, root.up); tip = Quaternion.AngleAxis(-lookPitch * lookWeight, turn * root.right); } else turn = Quaternion.AngleAxis(lookYaw * part, root.up) * Quaternion.AngleAxis(-lookPitch * part, root.right);
            }
            for (int i = 0; i < joints.Length; i++) { Transform t = joints[i].t; t.rotation = (i < spine.Length ? hurt : mount && i > spine.Length ? tip : turn) * t.rotation; joints[i].Keep(); }
        }

        // ---------- 보이기 ----------
        /// <summary>veil = 그리기를 끄는 대신 위장한다(풍경이 휘어 보인다).</summary>
        public void Show(bool on, bool veil = false)
        {
            if (Visible == on) return; Visible = on; if (!on && veil && FxCore.I != null) { SurfaceFx.On(gameObject, skins).Cloak(true); return; } if (on && TryGetComponent(out SurfaceFx fx)) fx.Cloak(false, 0.25f);
            for (int i = 0; i < skins.Length; i++) skins[i].enabled = on;
        }
        public void Solid(bool on) { for (int i = 0; i < parts.Length; i++) parts[i].enabled = on; }
    }
}
