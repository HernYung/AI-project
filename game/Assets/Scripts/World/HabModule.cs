using System;
using UnityEngine;

namespace RPG.World
{
    /// <summary>
    /// 거주 모듈의 기계 동작.
    /// - 다리: 위·아래 마디가 무릎에서 접히는 구조. 발판은 엉덩이축 바로 아래를 오르내리므로 땅에서 미끄러지지 않고 몸체가 들린다. 다리마다 땅 높이에 맞춘다.
    /// - 출입: 경사로가 밀려 나와 기울고 → 손잡이 바퀴가 돌며 빗장이 들어가고 → 문이 열린다. 닫을 때는 거꾸로.
    /// - 안전 순서: 다리를 펴야 문이 열리고, 문과 경사로를 거둬야 다리가 접힌다.
    /// 치수는 tools/world/hab_to_unity.py와 같다(유니티 축: 문이 -Z쪽).
    /// </summary>
    public class HabModule : MonoBehaviour
    {
        [Serializable]
        public struct Leg { public Transform upper, lower, foot, pistonBody, pistonRod; public Vector3 hip; public float ground; }

        public Transform body, door, wheel, ramp;
        public Transform[] bolts;
        public Leg[] legs;
        [Tooltip("문 앞쪽 땅 높이(모듈 기준)")] public float rampGround;
        public bool startDeployed = true, startOpen;

        private const float Link = 1.05f, FootHeight = 0.225f, RampLength = 4.2f, BoltTravel = 0.2f, DoorAngle = 112f;
        private const float FoldedHip = 0.47f, DeployedHip = 1.6f;

        private Vector3 doorHome, rampHome;
        private Vector3[] boltHome;
        private bool wantLegs, wantOpen, ready;

        public float LegPhase { get; private set; }
        public float RampPhase { get; private set; }
        public float DoorPhase { get; private set; }
        public bool Moving { get; private set; }
        public bool WantLegs => wantLegs;
        public bool WantOpen => wantOpen;

        private void Awake()
        {
            wantLegs = startDeployed || startOpen;
            wantOpen = startOpen;
            // 저장된 자세와 상관없이 기준 위치는 치수에서 정해진다.
            SetPose(wantLegs ? 1 : 0, wantOpen ? 1 : 0, wantOpen ? 1 : 0);
        }

        /// <summary>부품의 닫힌 위치(에디터에서 조립할 때 저장한다).</summary>
        [SerializeField, HideInInspector] private Vector3 savedDoor, savedRamp;
        [SerializeField, HideInInspector] private Vector3[] savedBolts;
        public void CaptureHome()
        {
            savedDoor = door.localPosition;
            savedRamp = ramp.localPosition;
            savedBolts = Array.ConvertAll(bolts, b => b.localPosition);
            ready = false;
        }

        private void Init()
        {
            if (ready) return;
            ready = true;
            doorHome = savedDoor; rampHome = savedRamp; boltHome = savedBolts;
        }

        public void ToggleDoor() { wantOpen = !wantOpen; if (wantOpen) wantLegs = true; }
        public void ToggleLegs() { wantLegs = !wantLegs; if (!wantLegs) wantOpen = false; }

        private void Update()
        {
            float dt = Time.deltaTime, l = LegPhase, r = RampPhase, d = DoorPhase;
            if (wantOpen)
            {
                if (l < 1f) l = Step(l, 1f, dt / 5f);
                else if (r < 1f) r = Step(r, 1f, dt / 3f);
                else d = Step(d, 1f, dt / 4f);
            }
            else if (d > 0f) d = Step(d, 0f, dt / 4f);
            else if (r > 0f) r = Step(r, 0f, dt / 3f);
            else l = Step(l, wantLegs ? 1f : 0f, dt / 5f);
            Moving = l != LegPhase || r != RampPhase || d != DoorPhase;
            if (Moving) SetPose(l, r, d);
        }

        private static float Step(float v, float to, float by) => Mathf.MoveTowards(v, to, by);
        private static float Ease(float a, float b, float t) => Mathf.SmoothStep(0f, 1f, Mathf.InverseLerp(a, b, t));

        /// <summary>각 단계 0~1을 바로 자세에 반영한다(에디터 확인용으로도 쓴다).</summary>
        public void SetPose(float legPhase, float rampPhase, float doorPhase)
        {
            Init();
            LegPhase = legPhase; RampPhase = rampPhase; DoorPhase = doorPhase;
            float highest = 0f;
            foreach (Leg g in legs) highest = Mathf.Max(highest, g.ground);
            float hipY = legs[0].hip.y, hipHeight = highest + Mathf.Lerp(FoldedHip, DeployedHip, Ease(0f, 1f, legPhase));
            body.localPosition = new Vector3(0f, hipHeight - hipY, 0f);

            foreach (Leg g in legs)
            {
                float outward = Mathf.Sign(g.hip.z), side = Mathf.Sign(g.hip.x);
                float sin = Mathf.Clamp((hipHeight - FootHeight - g.ground) / (2f * Link), 0.04f, 0.97f), cos = Mathf.Sqrt(1f - sin * sin);
                var dirU = new Vector3(0f, -sin, outward * cos);
                var dirL = new Vector3(0f, -sin, -outward * cos);
                var upU = new Vector3(0f, cos, outward * sin);
                Vector3 knee = g.hip + dirU * Link;
                g.upper.localPosition = g.hip;
                g.upper.localRotation = Quaternion.LookRotation(-dirU, upU);
                g.lower.localPosition = knee;
                g.lower.localRotation = Quaternion.LookRotation(-dirL, Vector3.up);
                g.foot.localPosition = knee + dirL * Link;
                // 유압 실린더: 몸통 받침(a)과 위 마디의 핀(b)을 잇는다
                Vector3 a = g.hip + new Vector3(side * 0.42f, 0.45f, outward * 0.1f);
                Vector3 b = g.hip + dirU * (Link * 0.62f) + upU * 0.12f + Vector3.right * (side * 0.42f);
                Vector3 along = (b - a).normalized;
                g.pistonBody.localPosition = a;
                g.pistonRod.localPosition = b;
                g.pistonBody.localRotation = g.pistonRod.localRotation = Quaternion.LookRotation(-along, Vector3.forward);
            }

            // 경사로: 0~0.6 밀려 나옴, 0.6~1 땅에 닿을 때까지 기울어짐
            float slide = Ease(0f, 0.6f, rampPhase), tilt = Ease(0.6f, 1f, rampPhase);
            ramp.localPosition = rampHome + Vector3.forward * ((1f - slide) * (RampLength + 0.15f));
            float drop = body.localPosition.y + rampHome.y - rampGround - 0.04f;
            float angle = Mathf.Asin(Mathf.Clamp(drop / RampLength, 0f, 0.9f)) * Mathf.Rad2Deg;
            ramp.localRotation = Quaternion.Euler(-angle * tilt, 0f, 0f);

            // 문: 0~0.35 바퀴가 돌고 빗장이 들어감, 0.35~1 경첩으로 열림
            float unlock = Ease(0f, 0.35f, doorPhase), swing = Ease(0.35f, 1f, doorPhase);
            wheel.localRotation = Quaternion.Euler(0f, 0f, unlock * 400f);
            for (int i = 0; i < bolts.Length; i++)
            {
                float t = Mathf.PI / 4f * (i + 0.5f);
                bolts[i].localPosition = boltHome[i] - new Vector3(-Mathf.Cos(t), Mathf.Sin(t), 0f) * (BoltTravel * unlock);
            }
            // 경첩이 +X쪽이고 문짝은 -X로 뻗어 있다. 바깥(-Z)으로 열리려면 Y축 음의 방향으로 돈다.
            door.localRotation = Quaternion.Euler(0f, -Mathf.Sign(doorHome.x) * DoorAngle * swing, 0f);
        }
    }
}
