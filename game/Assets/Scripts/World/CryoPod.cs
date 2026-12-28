using System;
using RPG.Audio;
using RPG.Core;
using RPG.Growth;
using RPG.Interaction;
using RPG.Machines;
using RPG.Story;
using RPG.UI;
using UnityEngine;

namespace RPG.World
{
    /// <summary>
    /// 동면 장치 하나(CHR-0003). 동력로를 고치면 살아나고, 한 사람을 깨울 때마다 사이오닉 광석이 든다(양은 임시 값). 경고 상태인 장치는 아직 깨울 수 없다.
    /// 깨어난 사람은 장치가 열린 뒤, 플레이어가 보지 않을 때 제 자리(awake)로 옮겨 선다. 말과 역할은 정해지지 않아 넣지 않았다.
    /// </summary>
    public class CryoPod : MonoBehaviour, IInteractable, ISaved
    {
        public enum State { Asleep, Waking, Leaving, Awake }

        [Tooltip("이야기에 알릴 이름: crew.이름")] public string crew = "";
        [Tooltip("경고 상태: 서리가 짙어 안이 보이지 않는다")] public bool warning;
        [Tooltip("드는 사이오닉 광석(ore_crystal). 임시 값")] public int cost = 5;
        public string fuel = "ore_crystal";
        public PartMotion motion;
        public GameObject sleeper, bed, glass, signOn, signOff;
        [Tooltip("깨어난 뒤 서 있는 모습. 처음에는 꺼 둔다")] public GameObject awake;

        public State Now { get; private set; }
        /// <summary>깨어난 사람 수.</summary>
        public static int Crew => StoryEvents.Count("crew.awake");
        private const float Thaw = 2.6f, Open = 4.4f, Away = 5f;
        private float clock; private bool lit = true, opened;

        private static bool Powered => ShipReactor.I == null || ShipReactor.I.Repaired;
        private int Have => GrowthStock.InBag(fuel);
        public string Prompt => Now == State.Awake || Now == State.Leaving ? "동면 장치: 비어 있음" : Now == State.Waking ? "동면 장치: 깨어나는 중" : warning ? "동면 장치: 경고. 지금은 깨울 수 없다" : !Powered ? "동면 장치: 동력이 모자라 깨울 수 없다" : Have >= cost ? $"승무원 깨우기: 사이오닉 광석 {cost}" : $"승무원 깨우기: 사이오닉 광석 {Have}/{cost}";
        public bool CanInteract => Now == State.Asleep && !warning && Powered && Have >= cost;
        public void Interact(Interactor interactor)
        {
            if (!CanInteract || GrowthStock.Pull(fuel, cost) < cost) return; Thawing();
        }
        private void Thawing() { Now = State.Waking; clock = 0f; opened = false; Sound.Play("machine/power_on", transform.position + Vector3.up, 0.7f); Sound.Play("machine/steam", transform.position + Vector3.up); }
        /// <summary>깨어난 사람을 센다. 함께 할 때는 저마다 제 장치를 보고 세므로 한 사람을 두 번 세지 않는다.</summary>
        private void Tell() { if (crew.Length == 0) StoryEvents.Raise("crew.awake"); else if (!StoryEvents.Has("crew." + crew)) { StoryEvents.Raise("crew.awake"); StoryEvents.Raise("crew." + crew); } }

        private void Start() { Look(); if (Now == State.Awake && crew.Length > 0) Tell(); }
        private void Update()
        {
            bool on = warning || Powered; if (on != lit) { lit = on; Look(); }
            if (Now == State.Waking)
            {
                clock += Time.deltaTime; if (!opened && clock >= Thaw) { opened = true; Sound.Play("body/capsule_open", transform.position + Vector3.up); if (motion != null) motion.Play("Open", PartMotion.Hold, 1f, true); }
                if (clock >= Thaw + Open) { Now = State.Leaving; Hud.Notice("승무원 한 사람이 깨어났다"); Tell(); }
            }
            else if (Now == State.Leaving && Unseen()) { Now = State.Awake; Look(); }
        }

        /// <summary>장치도, 설 자리도 플레이어에게 보이지 않는다.</summary>
        private bool Unseen()
        {
            Camera c = Camera.main; if (c == null) return true; return Hidden(c, transform.position + transform.up * 1.4f) && (awake == null || Hidden(c, awake.transform.position + Vector3.up));
        }
        private static bool Hidden(Camera c, Vector3 at) { Vector3 to = at - c.transform.position; return to.magnitude > Away * 5f || to.magnitude > Away && Vector3.Angle(c.transform.forward, to) > c.fieldOfView; }

        /// <summary>함께 하는 사람이 이 승무원의 몸을 쓴다. 장치는 비고, 서 있는 모습은 나오지 않는다. 그 사람이 나가면 몸은 배에 남는다.</summary>
        internal void Lend(bool on) { if (lent == on) return; lent = on; if (on && Now != State.Awake) { Now = State.Awake; opened = true; if (motion != null) motion.Snap("Open", PartMotion.Hold, 1f); if (crew.Length > 0) Tell(); } Look(); }
        private bool lent;

        private void Look()
        {
            bool gone = Now == State.Awake; if (sleeper != null) sleeper.SetActive(!warning && !gone); if (bed != null) bed.SetActive(gone); if (awake != null) awake.SetActive(gone && !lent);
            if (warning) return; if (signOn != null) signOn.SetActive(lit); if (signOff != null) signOff.SetActive(!lit);
        }

        [Serializable] private struct Saved { public bool awake; }
        /// <summary>깨우는 도중에 저장하면 광석은 이미 썼으므로 깨어난 것으로 적는다.</summary>
        public string Capture() => JsonUtility.ToJson(new Saved { awake = Now != State.Asleep });
        public void Restore(string state)
        {
            if (!JsonUtility.FromJson<Saved>(state).awake || Now != State.Asleep) return; if (Coop.CoopSession.Quiet && !Save.Restoring) { Thawing(); return; } // 함께 하는 사람이 방금 깨웠다. 여기서도 깨어나는 과정이 보인다
            Now = State.Awake; opened = true; if (motion != null) motion.Snap("Open", PartMotion.Hold, 1f); Look();
        }
    }
}
