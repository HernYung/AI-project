using System;
using RPG.Creatures;
using RPG.Machines;
using RPG.Weapons;
using UnityEngine;

namespace RPG.Growth
{
    /// <summary>
    /// 기계가 누구 편인가. 적대이면 포탑과 로봇이 플레이어를 쏜다. 조종을 빼앗기면(Seize) 플레이어 편이 되어 원래 하던 대로 군체를 쏘고, 로봇은 따라온다.
    /// 총이 없는 기계(문, 승강기)는 빼앗을 때마다 멀리서 한 번 작동한다. GunTurret, Robot, Machine이 있는 물체에 붙인다.
    /// </summary>
    public class MachineSide : MonoBehaviour
    {
        public enum Side { Hostile, Free, Player }

        public Side side = Side.Hostile;
        [Tooltip("적대일 때 플레이어를 알아채는 거리(m)")] public float sight = 40f;
        /// <summary>조종이 넘어갔다.</summary>
        public static event Action<MachineSide> Seized;

        private GunTurret turret;
        private Robot robot;
        private Machine machine;
        private float nextLook;

        /// <summary>내 것이어도 다시 이어서 작동시킬 수 있다.</summary>
        public bool Operable => turret == null && robot == null && machine != null;

        [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.SubsystemRegistration)]
        private static void ClearStatics() => Seized = null;

        private void Awake() { turret = GetComponent<GunTurret>(); robot = GetComponent<Robot>(); machine = GetComponent<Machine>(); }
        private void Start() { if (side == Side.Hostile && robot != null) robot.Set(Robot.Order.Wait); }

        private void Update()
        {
            if (side != Side.Hostile || Time.time < nextLook) return; nextLook = Time.time + 0.25f; PlayerHealth p = PlayerHealth.Nearest(transform.position); Vector3 from = transform.position + Vector3.up;
            Aim(p != null && !p.Dead && (p.Center - from).sqrMagnitude < sight * sight && Sees(p, from) ? p.transform : null);
        }

        private bool Sees(PlayerHealth p, Vector3 from) => Area.Sees(from, p.Center, p, gameObject) && (AreaZones.I == null || !AreaZones.I.Blocks(from, p.Center));
        private void Aim(Transform at) { if (turret != null) turret.Forced = at; if (robot != null) robot.Forced = at; }

        public void Seize()
        {
            bool mine = side == Side.Player; side = Side.Player; Aim(null); if (robot != null) robot.Set(Robot.Order.Follow);
            if (Operable) machine.Use(); else if (machine != null && !machine.Active) machine.Power(true); if (!mine) Seized?.Invoke(this);
        }
    }
}
