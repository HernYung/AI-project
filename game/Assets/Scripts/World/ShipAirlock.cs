using System;
using System.Collections.Generic;
using RPG.Audio;
using RPG.Core;
using RPG.Creatures;
using RPG.FirstPerson;
using RPG.Interaction;
using RPG.Player;
using RPG.UI;
using UnityEngine;

namespace RPG.World
{
    /// <summary>
    /// 배의 감압실(LVL-0007, SYS-0013). 안쪽 문을 막고 → 공기를 빼고 → 바깥문을 연다. 닫을 때는 거꾸로다. 두 문이 함께 열리는 일은 없다.
    /// - 옆 에어록(사람): 안쪽 문은 미닫이문(inner), 바깥문은 접히는 옆문(hatch).
    /// - 격납고(차량): 평소에는 격납고 전체가 한 방이다. 겹 격벽(leaves)이 내려와 뒤쪽 절반이 감압실이 되고, 바깥문은 격납고 옆문이다.
    /// 우주복을 벗은 사람이 안에 있으면 공기를 빼지 않는다. 바깥문이 다른 길로 열리면(옛 저장, 검사) 그 자리에서 공기 없는 방으로 친다.
    /// </summary>
    public class ShipAirlock : MonoBehaviour, IInteractable, ISaved
    {
        [Serializable] public class Leaf { public Transform part; public float shut, open; }
        public string title = "감압실";
        public ShipController ship;
        [Tooltip("사람용 바깥문. 비어 있으면 격납고 옆문을 쓴다")] public ShipSideHatch hatch;
        [Tooltip("공기를 빼는 동안 잠기는 미닫이문")] public ShipDoor[] inner = new ShipDoor[0];
        [Tooltip("내려오는 문짝: 높이(배 기준)")] public Leaf[] leaves = new Leaf[0];
        [Tooltip("감압실의 상자(배 기준)")] public Vector3 center, size;
        [Tooltip("격벽 문이 지나는 상자(배 기준)")] public Vector3 gateCenter, gateSize;
        public Transform[] vents = new Transform[0], beacons = new Transform[0];
        public ParticleSystem[] mist = new ParticleSystem[0];
        public Light[] warning = new Light[0];
        public float gateSeconds = 4f, pumpSeconds = 4.5f;

        private static readonly List<ShipAirlock> all = new List<ShipAirlock>();
        /// <summary>함께 하는 다른 사람 가운데 우주복을 벗은 사람이 그 감압실에 있는가. CoopSession이 채운다.</summary>
        public static Func<ShipAirlock, bool> BareMate;
        [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.SubsystemRegistration)] private static void ClearStatics() { all.Clear(); BareMate = null; }

        private bool want, sent, wasOut, told; private float stuck, parked;
        /// <summary>공기 0~1.</summary>
        public float Level { get; private set; } = 1f;
        /// <summary>격벽이 열린 정도. 1 = 다 열림.</summary>
        public float Gate { get; private set; } = 1f;
        /// <summary>밖으로 나가는 쪽으로 가고 있거나 나가 있다.</summary>
        public bool Want => want;
        /// <summary>공기가 다 빠졌다. 바깥문은 이때만 연다.</summary>
        public bool Vented => want && Level <= 0f && Sealed;
        public bool Sealed => (leaves.Length == 0 || Gate <= 0f) && Array.TrueForAll(inner, d => d.Phase <= 0f);
        /// <summary>공기가 차 있고 안쪽이 열려 있다.</summary>
        public bool Ready => !want && Level >= 1f && (leaves.Length == 0 || Gate >= 1f);
        public bool Busy => want ? !(sent && OuterOpen) : !Ready;
        private bool OuterOpen => hatch != null ? hatch.Open : ship.DoorPhase >= 1f;
        private bool OuterShut => hatch != null ? hatch.Shut : ship.DoorPhase <= 0f && !ship.DoorWanted;
        private bool OuterWanted => hatch != null ? !hatch.Shut && hatch.Wanted : ship.DoorWanted;

        /// <summary>pad는 바닥 넓이에만 준다(차의 기준점은 바닥에 있다).</summary>
        public bool Contains(Vector3 p, float pad = 0f) { Vector3 q = transform.InverseTransformPoint(p) - center; return Mathf.Abs(q.x) * 2f < size.x + pad && Mathf.Abs(q.y) * 2f < size.y + Mathf.Max(0f, pad) && Mathf.Abs(q.z) * 2f < size.z + pad; }
        /// <summary>감압실 안이고 공기가 숨 쉴 만큼 없다.</summary>
        public static bool Thin(Vector3 p) { foreach (ShipAirlock a in all) if (a.Level < 0.5f && a.Contains(p)) return true; return false; }
        public static ShipAirlock Around(Vector3 p) { foreach (ShipAirlock a in all) if (a.Contains(p)) return a; return null; }

        // ---------- 조작 ----------
        public string Prompt
        {
            get
            {
                if (hatch != null && hatch.Weak) return hatch.PadPrompt; if (ship.GearMoving) return title + ": 배가 멈춘 뒤에 쓴다";
                if (want) return !Sealed ? title + ": 안쪽 문을 닫는 중" : Level > 0f ? title + ": 감압 중" : !OuterOpen ? title + ": 바깥문을 여는 중" : title + ": 닫고 공기 채우기";
                return !OuterShut ? title + ": 바깥문을 닫는 중" : Level < 1f ? title + ": 가압 중" : !Ready ? title + ": 안쪽 문을 여는 중" : title + ": 감압하고 바깥문 열기";
            }
        }
        /// <summary>바깥문이 움직이는 동안만 받지 않는다. 공기를 빼는 중에 누르면 되돌린다.</summary>
        public bool CanInteract => !ship.GearMoving && !(hatch != null && hatch.Weak) && (want ? !sent || OuterOpen : OuterShut);
        public void Interact(Interactor who) => Ask(!want);

        /// <summary>열어 달라거나(out) 닫아 달라고 한다. 받지 못하면 까닭을 띄우고 false.</summary>
        public bool Ask(bool open)
        {
            if (open == want) return true; if (!CanInteract) return false;
            if (open && Bare()) { Deny(title + ": 우주복을 벗은 사람이 있어 공기를 빼지 않는다"); return false; }
            if (open && hatch == null && PlayerState.Riding != null && InFront(PlayerState.Riding.transform.position)) { Deny("차를 뒤쪽 감압실에 넣은 뒤 연다"); return false; }
            if (!open && sent && !Outer(false)) { Deny(title + ": 바깥문 위에 누가 있어 닫지 못한다"); return false; }
            want = open; stuck = 0f; told = false; Sound.Play("ui/confirm", transform.TransformPoint(center), 0.6f); return true;
        }
        private static void Deny(string why) { Hud.Notice(why, true); Sound.Flat("ui/deny"); }
        private bool Bare() => !BodySuit.Sealed && PlayerHealth.I != null && Contains(PlayerHealth.I.transform.position + Vector3.up) || BareMate != null && BareMate(this);
        /// <summary>격벽 앞쪽 격납고 안인가. 여기서 격벽을 내리면 차가 갇힌다.</summary>
        private bool InFront(Vector3 p) { Vector3 q = transform.InverseTransformPoint(p); return Mathf.Abs(q.x) < 5.6f && q.z < gateCenter.z + 1.6f && q.z > -10.6f && !ship.GearMoving; }

        /// <summary>바깥문에 시킨다. 받지 않으면 false.</summary>
        private bool Outer(bool open) { if (hatch != null) { if (open) hatch.Release(); else hatch.Close(); return true; } return ship.DriveDoor(open); }

        // ---------- 진행 ----------
        private void OnEnable() { if (!all.Contains(this)) all.Add(this); }
        private void OnDisable() => all.Remove(this);
        private void Start() => Pose();

        private void Update()
        {
            float dt = Time.deltaTime, gate = Gate, level = Level; Vector3 here = transform.TransformPoint(center);
            if (!OuterShut && !sent) { want = sent = true; Level = level = 0f; Gate = gate = 0f; Pose(); } // 바깥문이 다른 길로 열렸다: 안쪽을 막고 공기 없는 방으로 친다
            else if (sent && want && !OuterWanted && !OuterShut) want = false; // 바깥문을 밖에서 접었다
            if (want)
            {
                Hold(true); if (leaves.Length > 0 && gate > 0f) { if (Blocked()) Stuck(dt); else gate = Mathf.MoveTowards(gate, 0f, dt / gateSeconds); }
                if (Sealed && (leaves.Length == 0 || gate <= 0f)) { if (level > 0f) level = Mathf.MoveTowards(level, 0f, dt / pumpSeconds); else if (!sent) { sent = Outer(true); } }
            }
            else
            {
                if (sent) { if (OuterWanted) Outer(false); else if (OuterShut) { sent = false; Sound.Play("ship/clunk", here, 0.8f); } }
                if (!sent) { if (level < 1f && Sealed) level = Mathf.MoveTowards(level, 1f, dt / pumpSeconds); else { if (level < 1f && !Sealed) level = 1f; /* 다 막히기 전에 되돌렸다 */ Hold(false); gate = Mathf.MoveTowards(gate, 1f, dt / gateSeconds); } }
            }
            bool pumping = level != Level, moving = gate != Gate; if (moving && gate <= 0f) Sound.Play("ship/clunk", transform.TransformPoint(gateCenter), 1f); if (pumping && (Level == 1f || Level == 0f)) foreach (Transform v in vents) Sound.Play("machine/steam", v.position, 0.9f);
            Gate = gate; Level = level; if (moving) Pose(); Show(pumping, moving); Drive(dt);
        }

        private void Hold(bool on) { foreach (ShipDoor d in inner) if (d.Held != on && (!on || !Standing(d))) d.Held = on; }
        /// <summary>문틀에 사람이 서 있으면 비킬 때까지 기다린다.</summary>
        private static bool Standing(ShipDoor d) => d.Phase > 0f && ShipController.Someone(d.transform.position + d.transform.up, new Vector3(0.6f, 0.9f, 0.08f), d.transform.rotation);
        private bool Blocked() => ShipController.Someone(transform.TransformPoint(gateCenter), gateSize * 0.5f, transform.rotation);
        private void Stuck(float dt) { stuck += dt; if (stuck > 0.6f && !told) { told = true; Deny(title + ": 격벽 아래를 비워야 닫힌다"); } }

        private void Pose() { foreach (Leaf l in leaves) { Vector3 p = l.part.localPosition; p.y = Mathf.Clamp(l.shut + (l.open - leaves[0].shut) * Mathf.SmoothStep(0f, 1f, Gate), l.shut, l.open); l.part.localPosition = p; } }

        private bool lit = true;
        private void Show(bool pumping, bool moving)
        {
            bool on = Busy; Vector3 here = transform.TransformPoint(center);
            if (pumping && vents.Length > 0) { Sound.Keep(GetInstanceID(), "machine/pump_loop", vents[0].position, 0.9f, 0.8f + 0.35f * Level); } if (moving) Sound.Keep(GetInstanceID() ^ 0x55, "ship/ramp_loop", transform.TransformPoint(gateCenter), 0.8f, 1.15f);
            foreach (ParticleSystem m in mist) { if (pumping && !m.isEmitting) m.Play(); else if (!pumping && m.isEmitting) m.Stop(true, ParticleSystemStopBehavior.StopEmitting); }
            if (on != lit) { lit = on; foreach (Light l in warning) l.enabled = on; foreach (Transform b in beacons) b.gameObject.SetActive(on); }
            if (on) foreach (Transform b in beacons) b.localRotation = Quaternion.Euler(0f, Time.time * 260f % 360f, 0f);
        }

        /// <summary>밖에서 몰고 들어온 차가 감압실 안에 멈추면 저절로 닫고 공기를 채운다.</summary>
        private void Drive(float dt)
        {
            if (hatch != null) return; VehicleController car = PlayerState.Riding; if (car == null || !want || !OuterOpen) { parked = 0f; if (car == null || !want) wasOut = false; return; }
            Vector3 p = car.transform.position; if (!Contains(p, 4f)) wasOut = true; if (!wasOut || !Contains(p, -4.4f) || Mathf.Abs(car.Speed) > 0.35f) { parked = 0f; return; }
            parked += dt; if (parked < 1.2f) return; parked = 0f; if (Ask(false)) { wasOut = false; Hud.Notice(title + ": 바깥문을 닫고 공기를 채운다"); }
        }

        // ---------- 저장 ----------
        [Serializable] private struct Saved { public bool want, sent; public float level, gate; }
        public string Capture() => JsonUtility.ToJson(new Saved { want = want, sent = sent, level = Level, gate = Gate });
        public void Restore(string state) { var s = JsonUtility.FromJson<Saved>(state); want = s.want; sent = s.sent; Level = s.level; Gate = s.gate; bool hold = want || Level < 1f; foreach (ShipDoor d in inner) { d.Held = hold; if (hold) d.SetPose(0f); } Pose(); }
    }
}
