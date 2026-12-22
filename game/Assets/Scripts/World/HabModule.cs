using RPG.Core;
using UnityEngine;

namespace RPG.World
{
    /// <summary>
    /// 전개형 거주 모듈(HAB). 개척함 등에 실려 있다가 비상 정착 프로토콜로 분리된다.
    /// - 비행: 부양 추진기 넷이 켜지고 떠올라(0~3초) 옆 평지 위로 옮겨 가며 돌아서고(3~11초) 내려앉는다(11~16초).
    /// - 고정: 발마다 나사못이 돌며 땅에 박힌다(16~19초). 그 뒤에야 문을 열 수 있다.
    /// - 출입: 문 앞 발판이 눕고 연장판이 밀려 나와 땅에 닿은 뒤 → 문이 열린다. 닫을 때는 거꾸로.
    /// 원점은 네 발바닥 가운데, 문은 -Z쪽. 치수는 tools/world/ship_build.py와 같다.
    /// </summary>
    public class HabModule : MonoBehaviour, ISaved
    {
        public enum Stage { Docked, Flying, Landed }

        public Transform door, ramp, ext0, ext1;
        public Transform[] anchors;
        public GameObject[] jets;
        public Light glow;
        [Tooltip("땅에 내린 발판의 기울기(도). 지형에 맞춰 만들 때 정한다.")] public float rampAngle = 31f;
        [Tooltip("접힌 발판의 처음 기울기(도)")] public float rampRest = 50f;
        public Vector3 landPosition;
        public Quaternion landRotation = Quaternion.identity;
        public bool startDocked = true;

        public const float Lift = 11f, RampReach = 4.45f;
        private const float DoorAngle = 110f, AnchorTravel = 1.05f, Ext0 = 1.3f, Ext1 = 1.35f;
        private const float TLift = 3f, TTravel = 11f, TLand = 16f, TAnchor = 19f;

        [SerializeField, HideInInspector] private Vector3 homeExt0, homeExt1;
        [SerializeField, HideInInspector] private Vector3[] homeAnchors;
        private Vector3 dockPosition;
        private Quaternion dockRotation;
        private bool wantOpen;
        private float flight;

        public Stage State { get; private set; }
        public float AnchorPhase { get; private set; }
        public float RampPhase { get; private set; }
        public float DoorPhase { get; private set; }
        public bool Moving { get; private set; }
        public bool WantOpen => wantOpen;
        /// <summary>내릴 자리에 사람이나 차가 있어 그 위에 떠서 기다린다.</summary>
        public bool Waiting { get; private set; }

        /// <summary>부품의 접힌 위치(에디터에서 조립할 때 저장한다).</summary>
        public void CaptureHome() { homeExt0 = ext0.localPosition; homeExt1 = ext1.localPosition; homeAnchors = System.Array.ConvertAll(anchors, a => a.localPosition); }

        private void Awake() => ResetState(startDocked);

        /// <summary>처음 상태로: 실린 채(docked) 또는 나사못까지 박고 앉은 채.</summary>
        public void ResetState(bool docked)
        {
            if (docked) { dockPosition = transform.position; dockRotation = transform.rotation; }
            State = docked ? Stage.Docked : Stage.Landed; flight = docked ? 0f : TAnchor; wantOpen = false;
            if (!docked) transform.SetPositionAndRotation(landPosition, landRotation);
            SetJets(false);
            SetPose(docked ? 0f : 1f, 0f, 0f);
        }

        public void Deploy() { if (State == Stage.Docked) { dockPosition = transform.position; dockRotation = transform.rotation; State = Stage.Flying; flight = 0f; SetJets(true); } }
        public void ToggleDoor() { if (State == Stage.Landed) wantOpen = !wantOpen; }

        [System.Serializable] private struct Saved { public Stage stage; public float flight, ramp, door; public bool open; }
        public string Capture() => JsonUtility.ToJson(new Saved { stage = State, flight = flight, ramp = RampPhase, door = DoorPhase, open = wantOpen });
        public void Restore(string state)
        {
            var s = JsonUtility.FromJson<Saved>(state); if (s.stage == Stage.Docked) return; // 장면은 늘 실린 채로 열린다
            if (s.stage == Stage.Flying) { Deploy(); flight = s.flight; return; } // 날던 자리에서 이어 간다
            ResetState(false); wantOpen = s.open; SetPose(1f, s.ramp, s.door);
        }

        private void Update() { if (State != Stage.Docked) Tick(Time.deltaTime); }

        private static float Ease(float a, float b, float t) => Mathf.SmoothStep(0f, 1f, Mathf.InverseLerp(a, b, t));
        private void SetJets(bool on) { foreach (var j in jets) j.SetActive(on); if (glow != null) glow.enabled = on; }

        /// <summary>한 걸음 진행(에디터 영상 만들 때도 직접 부른다).</summary>
        public void Tick(float dt)
        {
            float a = AnchorPhase, r = RampPhase, d = DoorPhase;
            if (State == Stage.Flying)
            {
                Waiting = flight >= TTravel && flight < TLand && ShipController.Someone(landPosition + landRotation * new Vector3(0f, 1.4f, -0.2f), new Vector3(3.4f, 1.2f, 5.9f), landRotation);
                if (!Waiting) flight += dt;
                Vector3 up = Vector3.up, p1 = dockPosition + up * Lift, p3 = landPosition;
                Vector3 p2 = new Vector3(p3.x, Mathf.Max(p1.y, p3.y + 9f), p3.z);
                Vector3 pos; Quaternion rot;
                if (flight < TLift) { pos = Vector3.Lerp(dockPosition, p1, Ease(0f, TLift, flight)); rot = dockRotation; }
                else if (flight < TTravel) { float u = Ease(TLift, TTravel, flight); pos = Vector3.Lerp(p1, p2, u) + up * Mathf.Sin(u * Mathf.PI) * 1.5f; rot = Quaternion.Slerp(dockRotation, landRotation, u); }
                else { pos = Vector3.Lerp(p2, p3, Ease(TTravel, TLand, flight)); rot = landRotation; }
                pos += new Vector3(Mathf.Sin(flight * 1.7f), Mathf.Sin(flight * 2.3f) * 0.6f, Mathf.Cos(flight * 1.3f)) * (0.06f * Ease(0f, 2f, flight) * (1f - Ease(TLand - 1.5f, TLand, flight)));
                transform.SetPositionAndRotation(pos, rot);
                a = Mathf.InverseLerp(TLand + 0.4f, TAnchor, flight);
                if (flight > TLand + 0.4f) SetJets(false);
                if (flight >= TAnchor) { State = Stage.Landed; transform.SetPositionAndRotation(landPosition, landRotation); }
            }
            else if (State == Stage.Landed)
            {
                if (wantOpen) { if (r < 1f) r = Mathf.MoveTowards(r, 1f, dt / 3f); else d = Mathf.MoveTowards(d, 1f, dt / 2.5f); }
                else if (d > 0f) d = Mathf.MoveTowards(d, 0f, dt / 2.5f);
                else r = Mathf.MoveTowards(r, 0f, dt / 3f);
            }
            Moving = a != AnchorPhase || r != RampPhase || d != DoorPhase;
            if (Moving) SetPose(a, r, d);
        }

        /// <summary>각 단계 0~1을 바로 자세에 반영한다(에디터 확인용으로도 쓴다).</summary>
        public void SetPose(float anchorPhase, float rampPhase, float doorPhase)
        {
            AnchorPhase = anchorPhase; RampPhase = rampPhase; DoorPhase = doorPhase;
            float drill = Ease(0f, 1f, anchorPhase);
            for (int i = 0; i < anchors.Length; i++) { anchors[i].localPosition = homeAnchors[i] + Vector3.down * (AnchorTravel * drill); anchors[i].localRotation = Quaternion.Euler(0f, drill * 1080f, 0f); }
            // 발판: 0~0.5 각을 맞추고, 0.5~1 연장판이 밀려 나온다
            ramp.localRotation = Quaternion.AngleAxis((rampRest - rampAngle) * Ease(0f, 0.5f, rampPhase), Vector3.right);
            float slide = Ease(0.5f, 1f, rampPhase); ext0.localPosition = homeExt0 + Vector3.back * (Ext0 * slide); ext1.localPosition = homeExt1 + Vector3.back * (Ext1 * slide);
            door.localRotation = Quaternion.Euler(0f, -DoorAngle * Ease(0f, 1f, doorPhase), 0f);
        }
    }
}
