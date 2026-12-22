using RPG.Core;
using RPG.Interaction;
using UnityEngine;

namespace RPG.World
{
    /// <summary>
    /// 옆 에어록 문 겸 승강판. 외판 한 장이 아래 경첩으로 접혀 나와 바닥판이 되고, 줄에 매달려 땅까지 내려간다.
    /// 문 옆 조작판: 펼치기 / 접기 / 부르기. 바닥판 위나 땅에서 판을 바라보고 E: 내리기 / 올리기.
    /// </summary>
    public class ShipSideHatch : MonoBehaviour, IInteractable, ISaved
    {
        public Transform gate, plate;
        [Tooltip("줄과 두 끝: 선체 쪽(이 물체 기준), 바닥판 쪽(판 기준)")] public Transform[] cables;
        public Vector3[] cableTops, cableEnds;
        [Tooltip("경첩에서 땅까지 내려갈 거리. 놓을 때 지형에 맞춘다.")] public float drop = 8.6f;
        public float speed = 1.6f, foldSeconds = 2.6f;
        [SerializeField, HideInInspector] private Vector3 home;
        [SerializeField, HideInInspector] private float gateHeight;
        private static readonly Collider[] hits = new Collider[128];
        private bool wantOpen, wantLow;

        public float Fold { get; private set; }
        public float Depth { get; private set; }
        public bool Moving { get; private set; }
        public bool Open => Fold == 1f;
        public bool AtTop => Depth == 0f;

        public void CaptureHome() { home = plate.localPosition; gateHeight = gate.localPosition.y; Apply(); }
        public string Prompt => Moving ? "승강판: 움직이는 중" : !Open ? "에어록 바깥문: 펼치기" : AtTop ? "승강판: 내려가기" : "승강판: 올리기";
        public string PadPrompt => Moving ? "에어록 바깥문: 움직이는 중" : !Open ? "에어록 바깥문: 펼치기" : AtTop ? "에어록 바깥문: 접어 닫기" : "승강판: 부르기";
        public bool CanInteract => !Moving;
        public void Interact(Interactor interactor) => Ride();

        public void Ride()
        {
            if (Moving) return;
            if (!Open) wantOpen = true; else wantLow = !wantLow;
        }

        public void Pad()
        {
            if (Moving) return;
            if (!Open) wantOpen = true;
            else if (!AtTop) wantLow = false;
            else if (On(1.05f) == null) wantOpen = false; // 사람이 서 있으면 접지 않는다
        }

        /// <summary>펼친 바닥판에서 up만큼 위(음수면 아래)에 있는 사람.</summary>
        public string State => $"펼침 {Fold:F2} 내림 {Depth:F2} 움직임 {Moving} 펼치려 함 {wantOpen} 판 위 {(On(1.05f) is CharacterController c ? c.name + c.transform.position : "없음")}";
        private CharacterController On(float up)
        {
            int n = Physics.OverlapBoxNonAlloc(plate.position - transform.right + transform.up * up, new Vector3(1f, Mathf.Abs(up) - 0.1f, 0.88f), hits, transform.rotation, ~0, QueryTriggerInteraction.Ignore);
            for (int i = 0; i < n; i++) if (hits[i] is CharacterController c) return c;
            return null;
        }

        [System.Serializable] private struct Saved { public bool open, low; public float fold, depth; }
        public string Capture() => JsonUtility.ToJson(new Saved { open = wantOpen, low = wantLow, fold = Fold, depth = Depth });
        public void Restore(string state) { var s = JsonUtility.FromJson<Saved>(state); wantOpen = s.open; wantLow = s.low; Fold = s.fold; Depth = s.depth; Apply(); }

        private void Update()
        {
            float dt = Time.deltaTime, f = Mathf.MoveTowards(Fold, wantOpen ? 1f : 0f, dt / foldSeconds), d = f == 1f ? Mathf.MoveTowards(Depth, wantLow ? drop : 0f, speed * dt) : 0f;
            Moving = f != Fold || d != Depth;
            if (!Moving) return;
            Vector3 step = transform.up * (Depth - d); var rider = d != Depth ? On(1.05f) : null;
            if (d > Depth && On(-1.1f) is CharacterController under && under != rider) return; // 밑에 사람이 있으면 멈춘다
            if (d < Depth && rider != null) rider.Move(step);
            bool lowering = d > Depth; Fold = f; Depth = d; Apply(); Physics.SyncTransforms();
            if (lowering && rider != null) rider.Move(step);
        }

        /// <summary>스크린샷용: 펼침과 내려간 정도(0~1).</summary>
        public void SetPose(float fold, float down) { Fold = fold; Depth = down * drop; Apply(); }

        private void Apply()
        {
            plate.localPosition = home + Vector3.down * (Depth + 0.07f * Fold * (1f - Mathf.Clamp01(Depth / drop))); // 펼친 판을 문턱보다 조금 낮춰 낮은 문틀에 머리가 걸리지 않게
            plate.localRotation = Quaternion.Euler(0f, 0f, 90f * Mathf.SmoothStep(0f, 1f, Fold));
            Vector3 g = gate.localPosition; g.y = gateHeight - (Open && Depth < 0.05f ? 1.15f : 0f); gate.localPosition = g;
            for (int i = 0; i < cables.Length; i++)
            {
                Vector3 a = cableTops[i], b = plate.localPosition + plate.localRotation * cableEnds[i], v = b - a; float length = v.magnitude;
                cables[i].gameObject.SetActive(Fold > 0.02f && length > 0.05f);
                cables[i].localPosition = (a + b) * 0.5f; cables[i].localRotation = Quaternion.FromToRotation(Vector3.up, v); cables[i].localScale = new Vector3(0.035f, length * 0.5f, 0.035f);
            }
        }
    }
}
