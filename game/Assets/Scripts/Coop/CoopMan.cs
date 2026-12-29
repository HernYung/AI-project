using System;
using RPG.Creatures;
using RPG.Player;
using RPG.Weapons;
using UnityEngine;
using UnityEngine.Animations;
using UnityEngine.Playables;

namespace RPG.Coop
{
    /// <summary>다른 사람의 몸. 알려 온 자리와 속도로 매끄럽게 움직이고 걷기, 달리기, 앉기, 총 들기를 섞어 튼다. 생물이 노릴 수 있다.</summary>
    [DefaultExecutionOrder(60)]
    public class CoopMan : MonoBehaviour
    {
        /// <summary>한 번 보내는 모습.</summary>
        internal struct Look
        {
            public Vector3 at, velocity; public float yaw, pitch, health; public bool grounded, crouch, aim, reload, dead, riding, bare, armor; public byte gun, shots;
            public void Write(Pack p) => p.V(at).Small(velocity).H(yaw).H(pitch).H(health).B((byte)((grounded ? 1 : 0) | (crouch ? 2 : 0) | (aim ? 4 : 0) | (reload ? 8 : 0) | (dead ? 16 : 0) | (riding ? 32 : 0) | (bare ? 64 : 0) | (armor ? 128 : 0))).B(gun).B(shots);
            public static Look From(Read r) { var l = new Look { at = r.V(), velocity = r.Small(), yaw = r.H(), pitch = r.H(), health = r.H() }; byte f = r.B(); l.grounded = (f & 1) != 0; l.crouch = (f & 2) != 0; l.aim = (f & 4) != 0; l.reload = (f & 8) != 0; l.dead = (f & 16) != 0; l.riding = (f & 32) != 0; l.bare = (f & 64) != 0; l.armor = (f & 128) != 0; l.gun = r.B(); l.shots = r.B(); return l; }
        }
        internal const byte NoGun = 255;

        private enum Do { Idle, Walk, WalkBack, StrafeL, StrafeR, Run, Sprint, CrouchIdle, CrouchWalk, JumpAir, RifleIdle, RifleAim, RifleWalk, RifleRun, RifleReload, DeathBack, SitIdle }
        private static readonly string[] Names = Enum.GetNames(typeof(Do));

        public int Number { get; private set; }
        public string Name { get; private set; }
        public PlayerHealth Body { get; private set; }
        public Vector3 Head => transform.position + Vector3.up * (now.dead ? 0.7f : now.crouch ? 1.45f : 2.05f);
        internal Look Now => now;
        /// <summary>검사용: 그 동작이 섞인 정도.</summary>
        public float Weight(string motion) => weight[Array.IndexOf(Names, motion)];

        private readonly AnimationClipPlayable[] clips = new AnimationClipPlayable[Names.Length]; private readonly float[] weight = new float[Names.Length], want = new float[Names.Length], length = new float[Names.Length], speed = new float[Names.Length], at = new float[Names.Length];
        private PlayableGraph graph; private AnimationMixerPlayable mixer; private Transform model, hips, spine, chest, hand, eye; private CharacterController shape; private GameObject gun; private WeaponModel barrel; private WeaponData held; private byte heldId = NoGun, shotsSeen; private bool heardOnce; private float heardAt, step, turnYaw; private Look now;

        internal static CoopMan Make(int number, string name, Vector3 at, float yaw)
        {
            var go = new GameObject($"Man {number}"); go.SetActive(false); go.transform.SetPositionAndRotation(at, Quaternion.Euler(0f, yaw, 0f)); var c = go.AddComponent<CharacterController>(); c.height = 1.8f; c.radius = 0.35f; c.center = Vector3.up * 0.9f; c.skinWidth = 0.03f; var m = go.AddComponent<CoopMan>(); m.shape = c; m.Number = number; m.Name = name;
            PlayerHealth.MakingRemote = true; try { m.Body = go.AddComponent<PlayerHealth>(); go.SetActive(true); } finally { PlayerHealth.MakingRemote = false; } m.now = new Look { at = at, yaw = yaw, health = 100f, grounded = true, gun = NoGun }; m.Dress(); return m;
        }

        /// <summary>검사용: 강화복을 입은 사람을 세운다.</summary>
        public static CoopMan Pose(Vector3 at, float yaw, bool armor) { CoopMan m = Make(0, "검사", at, yaw); m.Pose(armor, -1, false); return m; }
        /// <summary>검사용: 든 총(없으면 -1)과 조준을 바꾼다.</summary>
        public void Pose(bool armor, int weapon, bool aim) => Hear(new Look { at = transform.position, yaw = transform.eulerAngles.y, health = 100f, grounded = true, armor = armor, aim = aim, gun = weapon < 0 ? NoGun : (byte)weapon });

        private void Dress()
        {
            if (eye == null) { eye = new GameObject("Eye").transform; eye.SetParent(transform, false); eye.localPosition = Vector3.up * 1.65f; } if (graph.IsValid()) graph.Destroy(); if (model != null) { model.gameObject.SetActive(false); Destroy(model.gameObject); } CoopBank bank = CoopBank.I; if (bank == null || bank.bodies.Length == 0) { Debug.LogError("[Coop] CoopBank가 없다. CoopSetup을 돌린다"); return; }
            plated = now.armor && bank.armor != null; unsuited = !plated && now.bare && Number < bank.bare.Length && bank.bare[Number] != null; tall = plated ? 1f : unsuited ? bank.bareHips[Number] : Number < bank.hips.Length ? bank.hips[Number] : 1f; Array.Clear(weight, 0, weight.Length); Array.Clear(at, 0, at.Length); model = Instantiate(plated ? bank.armor : unsuited ? bank.Bare(Number) : bank.bodies[Mathf.Clamp(Number, 0, bank.bodies.Length - 1)], transform, false).transform; model.localPosition = Vector3.zero;
            foreach (Transform t in model.GetComponentsInChildren<Transform>(true)) { if (t.name == "Hips") hips = t; else if (t.name == "Spine") spine = t; else if (t.name == "Hand_R") hand = t; else if (t.name == "Neck") { for (Transform u = t.parent; u != null && u.name != "Spine"; u = u.parent) chest = u; } }
            var animator = model.GetComponentInChildren<Animator>(); graph = PlayableGraph.Create("CoopMan"); graph.SetTimeUpdateMode(DirectorUpdateMode.Manual); mixer = AnimationMixerPlayable.Create(graph, Names.Length);
            for (int i = 0; i < Names.Length; i++) { CoopBank.Motion m = Array.Find(plated ? bank.armorMotions : bank.motions, x => x.name == Names[i]); length[i] = 0f; if (m == null || m.clip == null) continue; length[i] = Mathf.Max(0.05f, m.clip.length); speed[i] = m.speed; clips[i] = AnimationClipPlayable.Create(graph, m.clip); clips[i].SetSpeed(0); graph.Connect(clips[i], 0, mixer, i); }
            weight[0] = 1f; mixer.SetInputWeight(0, 1f); AnimationPlayableOutput.Create(graph, "Man", animator).SetSourcePlayable(mixer); graph.Play();
        }
        private bool unsuited, plated; private float tall = 1f;
        private void OnDestroy() { if (graph.IsValid()) graph.Destroy(); }

        internal void Hear(in Look l)
        {
            if (!heardOnce) { heardOnce = true; shotsSeen = l.shots; } bool far = (l.at - transform.position).sqrMagnitude > 36f; bool changed = l.bare != now.bare || l.armor != now.armor; now = l; heardAt = Time.time; if (changed) { byte had = heldId; Hold(NoGun); Dress(); Hold(had); } if (far) Put(l.at);
            if (l.gun != heldId) Hold(l.gun); int fired = (byte)(l.shots - shotsSeen); shotsSeen = l.shots; if (fired > 0 && fired < 40) Fire(Mathf.Min(fired, 3)); Body.Mirror(l.health, l.dead, l.velocity, eye); shape.enabled = !l.dead && !l.riding; Lying(l.dead);
        }
        // ---------- 쓰러진 동료 일으키기 ----------
        private const float LiftSeconds = 4f, LiftReach = 2.4f; private BoxCollider lying; private bool lifting;
        public string Prompt => $"{Name} 일으키기";
        public bool CanInteract => now.dead && !lifting;
        public void Interact(RPG.Interaction.Interactor who) { if (CanInteract && PlayerHealth.I != null && !PlayerHealth.I.Dead) StartCoroutine(Lift()); }
        /// <summary>곁에 머물러야 한다. 멀어지거나 내가 쓰러지면 그만둔다.</summary>
        private System.Collections.IEnumerator Lift()
        {
            lifting = true; RPG.UI.Hud.Notice($"{Name} 님을 일으키는 중입니다. 곁에 머무르세요.", false, LiftSeconds); float t = 0f; PlayerHealth me = PlayerHealth.I;
            while (t < LiftSeconds && now.dead && me != null && !me.Dead && (me.transform.position - transform.position).sqrMagnitude < LiftReach * LiftReach) { t += Time.deltaTime; yield return null; }
            if (t >= LiftSeconds && now.dead) CoopSession.I?.Lift(this); else if (now.dead) RPG.UI.Hud.Notice("너무 멀어져 일으키지 못했습니다.", true); lifting = false;
        }
        /// <summary>쓰러져 있는 동안에만 시선에 잡히는 낮은 몸.</summary>
        private void Lying(bool down)
        {
            if (down && (lying == null || !lying.enabled)) RPG.UI.Hud.Notice($"{Name} 님이 쓰러졌습니다.", true); if (lying == null) { if (!down) return; var go = new GameObject("Fallen"); go.transform.SetParent(transform, false); go.AddComponent<CoopFallen>().man = this; lying = go.AddComponent<BoxCollider>(); lying.center = Vector3.up * 0.3f; lying.size = new Vector3(1.3f, 0.6f, 1.7f); }
            if (lying.enabled != down) lying.enabled = down;
        }

        private void Put(Vector3 p) { bool on = shape.enabled; shape.enabled = false; transform.position = p; shape.enabled = on; }

        private void Hold(byte id)
        {
            heldId = id; if (gun != null) Destroy(gun); gun = null; barrel = null; held = null; WeaponArsenal mine = PlayerHealth.I != null ? PlayerHealth.I.GetComponent<WeaponArsenal>() : null; if (id == NoGun || mine == null || id >= mine.WeaponCount || hand == null) return;
            held = mine.DataAt(id); gun = Instantiate(held.prefab, hand, false); if (gun.TryGetComponent(out Gun logic)) Destroy(logic); barrel = gun.GetComponent<WeaponModel>(); if (barrel != null) barrel.Prepare(); foreach (Collider c in gun.GetComponentsInChildren<Collider>(true)) c.enabled = false;
            CoopBank b = CoopBank.I; Vector3 s = hand.lossyScale, at_ = plated ? b.armorGunAt : b.gunAt; gun.transform.localPosition = new Vector3(at_.x / s.x, at_.y / s.y, at_.z / s.z); gun.transform.localRotation = plated ? Quaternion.LookRotation(b.armorGunAhead, b.armorGunUp) : Quaternion.LookRotation(b.gunAhead, b.gunUp); gun.transform.localScale = new Vector3(1f / s.x, 1f / s.y, 1f / s.z);
        }

        /// <summary>쏘는 모습과 소리. 피해는 쏜 사람 쪽에서 셈한다.</summary>
        private void Fire(int n)
        {
            if (held == null || barrel == null || barrel.muzzle == null) return; Vector3 dir = Quaternion.Euler(now.pitch, now.yaw, 0f) * Vector3.forward, from = barrel.muzzle.position; barrel.Shot(held.Interval); CoopSession.Quietly(() => WeaponSounds.Play(SoundCue.Shot, from, held.loudness, held)); if (WeaponFx.I == null) return; WeaponFx.I.Muzzle(barrel.muzzle, held);
            if (held.shot == ShotKind.Flame) { WeaponFx.I.FlameJet(from, dir, held.range); return; } Vector3 to = Area.Ray(eye.position, dir, out RaycastHit hit, Mathf.Min(held.range, 300f), gameObject) ? hit.point : eye.position + dir * Mathf.Min(held.range, 300f); if (held.shot == ShotKind.Arc) WeaponFx.I.Arc(from, to); else if (held.shot == ShotKind.Bullet) for (int i = 0; i < n; i++) WeaponFx.I.Tracer(from, to, held);
        }

        private void LateUpdate()
        {
            if (model == null) return; float dt = Mathf.Min(Time.deltaTime, 0.1f), k = 1f - Mathf.Exp(-16f * dt); Vector3 to = now.at + now.velocity * Mathf.Min(Time.time - heardAt, 0.15f); Put(Vector3.Lerp(transform.position, to, k)); transform.rotation = Quaternion.Slerp(transform.rotation, Quaternion.Euler(0f, now.yaw, 0f), k);
            eye.localPosition = Vector3.up * Mathf.Lerp(eye.localPosition.y, now.dead ? 0.3f : (now.crouch ? 1.05f : 1.65f) + (plated ? RPG.FirstPerson.PowerSuit.Rise : 0f), k); eye.localRotation = Quaternion.Euler(now.pitch, 0f, 0f);
            Vector3 go = transform.InverseTransformDirection(new Vector3(now.velocity.x, 0f, now.velocity.z)); float pace = go.magnitude, dir = pace > 0.4f ? Mathf.Atan2(go.x, go.z) * Mathf.Rad2Deg : 0f; bool back = Mathf.Abs(dir) > 100f; if (back) dir = Mathf.DeltaAngle(180f, dir); turnYaw = Mathf.MoveTowards(turnYaw, now.dead || now.riding ? 0f : Mathf.Clamp(dir, -65f, 65f), 420f * dt);
            Mix(pace, back, dt); model.localRotation = Quaternion.Euler(0f, turnYaw, 0f); model.localPosition = Vector3.up * -Sole(dt); graph.Evaluate(0f); if (hips != null) hips.localPosition *= tall; if (now.dead || now.riding) return;
            Quaternion half = Quaternion.AngleAxis(-turnYaw * 0.45f, transform.up) , lean = Quaternion.AngleAxis(Mathf.Clamp(now.pitch, -60f, 60f) * 0.45f, transform.right); if (spine != null) spine.rotation = lean * half * spine.rotation; if (chest != null) chest.rotation = lean * half * chest.rotation; // 몸통과 총은 보는 쪽으로
        }

        private float drop;
        private float Sole(float dt) { float gap = now.grounded && Physics.Raycast(transform.position + Vector3.up * 0.5f, Vector3.down, out RaycastHit f, 1f, ~0, QueryTriggerInteraction.Ignore) ? Mathf.Clamp(f.distance - 0.5f, 0f, 0.16f) : 0f; return drop = Mathf.Lerp(drop, gap, 1f - Mathf.Exp(-20f * dt)); }

        private void Want(Do d, float w) { int i = (int)d; if (length[i] <= 0f) i = 0; want[i] += w; }
        private void Mix(float pace, bool back, float dt)
        {
            Array.Clear(want, 0, want.Length); bool armed = held != null; float move = Mathf.InverseLerp(0.2f, 0.9f, pace), run = Mathf.InverseLerp(1.6f, 3.4f, pace), dash = plated ? Mathf.InverseLerp(2.15f, 4.69f, pace) : Mathf.InverseLerp(5f, 6.8f, pace);
            if (now.dead) Want(Do.DeathBack, 1f); else if (now.riding) Want(Do.SitIdle, 1f); else if (!now.grounded) Want(Do.JumpAir, 1f); else if (now.reload && armed && pace < 1.5f) Want(Do.RifleReload, 1f);
            else if (now.crouch) { Want(Do.CrouchIdle, 1f - move); Want(Do.CrouchWalk, move); }
            else { Want(!armed ? Do.Idle : now.aim ? Do.RifleAim : Do.RifleIdle, 1f - move); Want(armed ? Do.RifleWalk : back ? Do.WalkBack : Do.Walk, move * (1f - run)); Want(armed ? Do.RifleRun : Do.Run, move * run * (1f - (armed ? 0f : dash))); if (!armed) Want(Do.Sprint, move * run * dash); }
            float rate = 0f, sum = 0f, soft = 1f - Mathf.Exp(-11f * dt); for (int i = 0; i < want.Length; i++) if (want[i] > 0f && speed[i] > 0f) rate += want[i] * Mathf.Clamp(pace / speed[i], 0.5f, 2f) / length[i]; bool turned = back && (armed || pace > 1.6f); step = Mathf.Repeat(step + (turned ? -rate : rate) * dt, 1f);
            for (int i = 0; i < want.Length; i++) { weight[i] = Mathf.Lerp(weight[i], want[i], soft); if (weight[i] < 0.001f) weight[i] = 0f; sum += weight[i]; }
            for (int i = 0; i < want.Length; i++)
            {
                if (length[i] <= 0f) continue; mixer.SetInputWeight(i, sum > 0f ? weight[i] / sum : i == 0 ? 1f : 0f); if (weight[i] <= 0f) { at[i] = 0f; continue; }
                at[i] = speed[i] > 0f ? step * length[i] : (Do)i == Do.DeathBack ? Mathf.Min(at[i] + dt, length[i] - 0.01f) : Mathf.Repeat(at[i] + dt, length[i]); clips[i].SetTime(at[i]);
            }
        }
    }

    /// <summary>쓰러진 동료의 몸에만 붙는 손잡이. 서 있는 동료를 볼 때는 "일으키기"가 뜨지 않는다.</summary>
    public class CoopFallen : MonoBehaviour, RPG.Interaction.IInteractable
    {
        public CoopMan man;
        public string Prompt => man.Prompt;
        public bool CanInteract => man.CanInteract;
        public void Interact(RPG.Interaction.Interactor who) => man.Interact(who);
    }
}
