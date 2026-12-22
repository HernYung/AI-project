using RPG.Creatures;
using RPG.Interaction;
using RPG.Weapons;
using UnityEngine;

namespace RPG.Machines
{
    /// <summary>
    /// 따라다니는 로봇. 드론은 떠서 어깨 뒤를 따라오고, 걷는 로봇은 땅을 따라 걷는다. 발과 날개는 생물의 CreatureMover를 그대로 쓴다(앞 +Z, Ignore Raycast 층).
    /// 바라보고 E: 따라오기 → 기다리기 → 일하기(Work가 있을 때). 걷는 동작의 빠르기는 실제 속도에 맞춘다.
    /// </summary>
    [RequireComponent(typeof(PartMotion))]
    public class Robot : MonoBehaviour, IInteractable
    {
        public enum Order { Follow, Wait, Work }

        public string title = "로봇";
        public PartMotion motion;
        public bool flies;
        public float walkSpeed = 1.3f, topSpeed = 4.5f;
        [Tooltip("떠 있는 높이(m)")] public float altitude = 1.9f;
        public float height = 1f, length = 1f, radius = 0.4f;
        [Tooltip("이보다 가까우면 멈춘다(m)")] public float gap = 2.4f;
        [Tooltip("몸 원점에서 바닥까지. 나는 것은 가운데가 원점이라 0")] public float lift;

        [Tooltip("있으면 가까운 군체를 쏜다")] public WeaponData gun;
        public Transform[] muzzles = System.Array.Empty<Transform>();
        /// <summary>검사: 생물 대신 이것을 쏜다.</summary>
        public Transform Forced { get; set; }

        public Order Now { get; private set; }
        public float Speed => mover != null ? mover.Speed : 0f;
        private CreatureMover mover;
        private CreatureData body;
        private Barrage barrage;
        private Creature prey;
        private float nextLook;
        private bool moving, loops;
        private string sayWait, sayWork, sayFollow;

        private void Start()
        {
            RPG.Audio.WorldAudio.Track(this);
            body = ScriptableObject.CreateInstance<CreatureData>(); body.hideFlags = HideFlags.DontSave; body.id = name; body.flies = flies; body.altitude = altitude; body.height = height; body.length = length; body.radius = radius; body.walkSpeed = walkSpeed; body.runSpeed = topSpeed;
            body.acceleration = flies ? 7f : 5f; body.turnSpeed = flies ? 220f : 130f; body.tilt = flies ? 0.35f : 0.7f; mover = new CreatureMover(transform, body); loops = motion.Has("Work"); if (gun != null) barrage = new Barrage(motion, gun, muzzles, gameObject);
            sayWait = title + ": 기다리게 하기"; sayWork = title + ": 일 시키기"; sayFollow = title + ": 따라오게 하기"; Animate(true);
        }

        private void OnDestroy() { if (body != null) Destroy(body); }

        public string Prompt => Now == Order.Follow ? sayWait : Now == Order.Wait && Jobs ? sayWork : sayFollow;
        public bool CanInteract => true;
        public void Interact(Interactor interactor) => Set(Now == Order.Follow ? Order.Wait : Now == Order.Wait && Jobs ? Order.Work : Order.Follow);
        private bool Jobs => loops || motion.Has("Use");
        /// <summary>Work가 있으면 그만두랄 때까지, Use만 있으면 한 번 하고 다시 따라온다.</summary>
        public void Set(Order order) { if (order == Order.Work) barrage?.Abort(); if (order == Order.Work && !loops) { motion.Play("Use", PartMotion.Action, 1f, false, 0.25f, true); order = Order.Follow; } Now = order; Animate(true); }

        private void Update()
        {
            float dt = Mathf.Min(Time.deltaTime, 0.1f); CharacterController man = PartMotion.Man; Vector3 at = transform.position, goal = at, face = transform.forward; float wish = 0f;
            if (Now == Order.Follow && man != null)
            {
                Vector3 feet = man.transform.position, away = at - feet; away.y = 0f; float far = away.magnitude; face = -away;
                if (flies) { goal = feet + Vector3.up * altitude + man.transform.right * 1.1f - man.transform.forward * 0.9f; wish = topSpeed * Mathf.Clamp01((goal - at).magnitude / 2f); if (far < 2.5f) face = man.transform.forward; }
                else { goal = feet; if (far > gap + (moving ? 0f : 0.8f)) wish = Mathf.Lerp(walkSpeed, topSpeed, (far - gap - 1.5f) / 5f); }
            }
            if (barrage != null && Now != Order.Work) Fight(ref face); if (flies)
            {
                if (Now != Order.Follow && CreatureWorld.Ground(at, 0.5f, 30f, out RaycastHit g)) goal.y = g.point.y + altitude;
                goal.y += Mathf.Sin(Time.time * 1.7f) * 0.05f; mover.Fly(dt, goal, Mathf.Max(wish, 0.6f), face, height * 0.5f + 0.4f, false);
            }
            else if (mover.Airborne) mover.Fall(dt); else { Vector3 to = goal - at; to.y = 0f; mover.Walk(dt, wish > 0f ? to.normalized * wish : Vector3.zero, face, false); }
            Animate(false);
        }

        /// <summary>몸을 과녁 쪽으로 돌리고, 마주 보면 쏜다.</summary>
        private void Fight(ref Vector3 face)
        {
            if (Time.time >= nextLook) { nextLook = Time.time + 0.25f; prey = Forced != null ? null : Barrage.Nearest(transform.position, gun.range, true, length * 0.6f + 0.3f); }
            if (Forced == null && (prey == null || prey.Dead)) { barrage.Tick(false, transform.forward, true); return; }
            Collider c = Forced != null ? Forced.GetComponentInChildren<Collider>() : null; Vector3 at = c != null ? c.bounds.center : prey != null ? prey.body.Chest : Forced.position, to = at - muzzles[0].position, flat = at - transform.position, ahead = transform.forward; flat.y = ahead.y = 0f; face = flat;
            barrage.Tick(Vector3.Angle(ahead, flat) < 7f, to.normalized, Forced == null);
        }

        private void Animate(bool force)
        {
            if (mover == null) return; float v = mover.Speed; bool go = moving ? v > 0.08f : v > 0.2f;
            if (go != moving || force)
            {
                moving = go; string clip = Now == Order.Work && !go ? "Work" : go ? flies ? "Fly" : "Walk" : "Idle"; if (!motion.Play(clip, PartMotion.Base, 1f, false, 0.3f) && !motion.Play("Idle", PartMotion.Base, 1f, false, 0.3f)) motion.Stop(PartMotion.Base);
            }
            if (moving && !flies) motion.SetSpeed(PartMotion.Base, Mathf.Clamp(v / walkSpeed, 0.3f, 3f));
        }
    }
}
