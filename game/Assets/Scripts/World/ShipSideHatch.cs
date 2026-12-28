using RPG.Core;
using RPG.Interaction;
using UnityEngine;

namespace RPG.World
{
    /// <summary>
    /// 옆 에어록 문: 배의 주 출입구. 외판 한 장이 아래 경첩으로 접혀 나온다.
    /// - 배를 깔고 있을 때: 판이 땅 쪽으로 더 눕고, 속에서 두 장이 미끄러져 나와 땅에 닿는 경사판이 된다. 여는 순간 땅을 재서 각을 맞춘다.
    /// - 다리로 서 있을 때: 판이 수평으로 펼쳐지고, 줄에 매달려 땅까지 내려가는 승강판이 된다.
    /// 문 옆 조작판: 펼치기 / 접기 / 부르기. 판을 바라보고 E: 경사판이면 접기, 승강판이면 내리기 / 올리기.
    /// </summary>
    public class ShipSideHatch : MonoBehaviour, IInteractable, ISaved
    {
        public Transform gate, plate;
        [Tooltip("문 위 덮개. 문이 펼쳐질 때 위로 들려 차양이 된다")] public Transform visor;
        [Tooltip("문 옆 유압대: 통은 선체 귀에, 봉은 판에 매달려 서로를 겨눈다")] public Transform[] strutCyls = new Transform[0], strutRods = new Transform[0];
        public Vector3[] strutTops = new Vector3[0], strutEnds = new Vector3[0];
        public ShipController ship;
        [Tooltip("이 문이 달린 감압실. 공기가 빠진 뒤에만 펼친다")] public ShipAirlock chamber;
        [Tooltip("경사판일 때 판 속에서 나오는 연장판")] public Transform[] slides = new Transform[0];
        [Tooltip("줄과 두 끝: 선체 쪽(이 물체 기준), 바닥판 쪽(판 기준)")] public Transform[] cables;
        public Vector3[] cableTops, cableEnds;
        [Tooltip("경첩에서 땅까지 내려갈 거리. 여는 순간 다시 잰다.")] public float drop = 8.6f;
        [Tooltip("경사판이 배 바닥보다 숙이는 각(도). 여는 순간 다시 잰다.")] public float slope = 20.3f;
        public float speed = 1.6f, foldSeconds = 2.6f, slideSeconds = 1.8f;
        public const float SlideTravel = 1.58f, RampLength = 5.1f, SteepestSlope = 38f;
        [SerializeField, HideInInspector] private Vector3 home;
        [SerializeField, HideInInspector] private Vector3[] slideHome = new Vector3[0];
        [SerializeField, HideInInspector] private float gateHeight;
        private static readonly Collider[] hits = new Collider[128];
        private static readonly RaycastHit[] rays = new RaycastHit[32];
        private bool wantOpen, wantLow, ramp;

        public float Fold { get; private set; }
        /// <summary>연장판이 나온 정도(경사판일 때만).</summary>
        public float Slide { get; private set; }
        public float Depth { get; private set; }
        public bool Moving { get; private set; }
        /// <summary>지금 펼친 것이 경사판인가(아니면 승강판).</summary>
        public bool IsRamp => ramp;
        public bool Open => Fold == 1f && (!ramp || Slide == 1f);
        public bool Shut => Fold == 0f && !wantOpen;
        internal bool Wanted => wantOpen;
        private bool Pumping => chamber != null && Fold == 0f && chamber.Busy;
        public bool AtTop => Depth == 0f;

        public void CaptureHome() { home = plate.localPosition; gateHeight = gate.localPosition.y; slideHome = System.Array.ConvertAll(slides, s => s.localPosition); Apply(); }
        [Tooltip("동력로를 고치기 전에는 사람이 펼칠 수 없다")] public bool needsPower;
        /// <summary>전력이 모자라 펼치지 못한다. 이미 펼친 문은 접을 수 있다.</summary>
        public bool Weak => needsPower && Fold == 0f && ShipReactor.I != null && !ShipReactor.I.Repaired;
        private const string WeakText = "옆 에어록: 전력이 모자라 지금은 열리지 않는다";
        public string Prompt => Weak ? WeakText : Pumping ? chamber.Prompt : Moving ? (ramp ? "옆문 경사판: 움직이는 중" : "승강판: 움직이는 중") : !Open ? "옆문: 펼치기" : ramp ? "옆문 경사판: 접어 닫기" : AtTop ? "승강판: 내려가기" : "승강판: 올리기";
        public string PadPrompt => Weak ? WeakText : Pumping ? chamber.Prompt : Moving ? "옆문: 움직이는 중" : !Open ? "옆문: 펼치기" : ramp || AtTop ? "옆문: 접어 닫기" : "승강판: 부르기";
        public bool CanInteract => !Weak && !Moving && !Pumping && (ship == null || !ship.GearMoving);
        public void Interact(Interactor interactor) { if (ramp && Open) Pad(); else Ride(); }

        private void Unfold() { if (chamber != null && Application.isPlaying && Fold == 0f && !chamber.Vented) { chamber.Ask(true); return; } Release(); }
        /// <summary>감압실이 공기를 다 뺀 뒤에 부른다.</summary>
        internal void Release() { if (Fold == 0f) Measure(); wantOpen = true; }

        /// <summary>승강판을 내리거나 올린다. 경사판이면 할 일이 없다.</summary>
        public void Ride()
        {
            if (Moving) return;
            if (!Open) Unfold(); else if (!ramp) wantLow = !wantLow;
        }

        public void Pad()
        {
            if (Moving) return;
            if (!Open) Unfold();
            else if (!AtTop) wantLow = false;
            else if (Rider(1.05f) == null) wantOpen = false; // 사람이 서 있으면 접지 않는다
        }

        /// <summary>배가 움직이기 전에 닫는다. 판 위의 사람이 내려설 때까지 기다린다.</summary>
        public void Close() { wantLow = false; wantOpen = false; }

        /// <summary>판이 닿을 땅을 재서 경사 각(배를 깔고 있을 때)이나 내려갈 거리(서 있을 때)를 정한다.</summary>
        public void Measure()
        {
            ramp = ship != null && ship.Grounded; Vector3 hinge = transform.TransformPoint(home), out1 = -transform.right, up = transform.up;
            if (!ramp)
            {
                float high = float.MaxValue; foreach (float u in new[] { .3f, 1f, 1.9f }) foreach (float v in new[] { -.8f, 0f, .8f }) if (Below(hinge + out1 * u + transform.forward * v, 14f, out float d)) high = Mathf.Min(high, d);
                if (high < float.MaxValue) drop = Mathf.Max(.5f, high - .12f); return;
            }
            // 어느 자리든 판이 땅에 닿을 때까지 숙인다. 흙더미가 있으면 그 위에 걸친다
            for (slope = 2f; slope < SteepestSlope; slope += .5f)
                foreach (float s in new[] { 2.6f, 3.4f, 4.2f, RampLength }) foreach (float v in new[] { -.6f, .6f })
                { Vector3 p = hinge + Quaternion.AngleAxis(slope, transform.forward) * out1 * s + transform.forward * v; if (Below(p, .06f, out _)) return; }
        }

        /// <summary>p 바로 아래 range 안에 배가 아닌 바닥이 있는가. 땅속에 있어도 참(거리 0).</summary>
        private bool Below(Vector3 p, float range, out float distance)
        {
            distance = float.MaxValue; int n = Physics.RaycastNonAlloc(p + Vector3.up * 3f, Vector3.down, rays, 3f + range, ~0, QueryTriggerInteraction.Ignore);
            for (int i = 0; i < n; i++) if (!rays[i].transform.IsChildOf(transform.root) && !(rays[i].collider is CharacterController)) distance = Mathf.Min(distance, Mathf.Max(0f, rays[i].distance - 3f));
            return distance < float.MaxValue;
        }

        public string State => $"펼침 {Fold:F2} 연장 {Slide:F2} 내림 {Depth:F2} 경사판 {ramp} 각 {slope:F1} 움직임 {Moving} 펼치려 함 {wantOpen} 판 위 {(Rider(1.05f) is CharacterController c ? c.name + c.transform.position : "없음")}";

        /// <summary>펼친 바닥판에서 up만큼 위(음수면 아래)에 있는 사람. 경사판은 판 전체를 본다.</summary>
        private CharacterController Rider(float up)
        {
            float long1 = ramp ? 1f + Slide * SlideTravel : 1f; Quaternion turn = ramp ? transform.rotation * Quaternion.AngleAxis(slope, Vector3.forward) : transform.rotation;
            int n = Physics.OverlapBoxNonAlloc(plate.position + turn * new Vector3(-long1, up, 0f), new Vector3(long1, Mathf.Abs(up) - 0.1f, 0.88f), hits, turn, ~0, QueryTriggerInteraction.Ignore);
            for (int i = 0; i < n; i++) if (hits[i] is CharacterController c) return c;
            return null;
        }

        [System.Serializable] private struct Saved { public bool open, low, ramp; public float fold, depth, slide, slope, drop; }
        public string Capture() => JsonUtility.ToJson(new Saved { open = wantOpen, low = wantLow, ramp = ramp, fold = Fold, depth = Depth, slide = Slide, slope = slope, drop = drop });
        public void Restore(string state) { var s = JsonUtility.FromJson<Saved>(state); wantOpen = s.open; wantLow = s.low; ramp = s.ramp; Fold = s.fold; Depth = s.depth; Slide = s.slide; if (s.slope > 0f) slope = s.slope; if (s.drop > 0f) drop = s.drop; Apply(); }

        private void Update()
        {
            float dt = Time.deltaTime; bool close = !wantOpen;
            // 닫을 때: 승강판을 올리고 → 연장판을 넣고 → 판을 접는다. 펼칠 때는 거꾸로다
            float d = Fold == 1f ? Mathf.MoveTowards(Depth, wantLow && !close && !ramp ? drop : 0f, speed * dt) : 0f;
            float s = Mathf.MoveTowards(Slide, ramp && wantOpen && Fold == 1f ? 1f : 0f, dt / slideSeconds), f = close && (Slide > 0f || Depth > 0f) ? Fold : Mathf.MoveTowards(Fold, wantOpen ? 1f : 0f, dt / foldSeconds);
            Moving = f != Fold || d != Depth || s != Slide;
            if (!Moving) return;
            var rider = Rider(1.05f); if (rider != null && (close && Depth == 0f || s != Slide)) return; // 판 위에 사람이 있으면 접거나 밀지 않는다
            if (ramp && f > Fold && f > .5f && ShipController.Someone(plate.position + transform.rotation * Quaternion.AngleAxis(slope, Vector3.forward) * new Vector3(-1.2f, -.7f, 0f), new Vector3(1f, .5f, .85f), transform.rotation)) return; // 내려오는 판 밑에 사람이 있다
            Vector3 step = transform.up * (Depth - d); if (d == Depth) rider = null;
            if (d > Depth && Rider(-1.1f) is CharacterController under && under != rider) return; // 밑에 사람이 있으면 멈춘다
            if (d < Depth && rider != null) rider.Move(step);
            bool lowering = d > Depth; Fold = f; Depth = d; Slide = s; Apply(); Physics.SyncTransforms();
            if (lowering && rider != null) rider.Move(step);
        }

        /// <summary>스크린샷용: 펼침과 내려간 정도(0~1). 배를 깔고 있으면 down은 연장판이 나온 정도다.</summary>
        public void SetPose(float fold, float down) { if (fold > 0f) Measure(); Fold = fold; Slide = ramp ? down : 0f; Depth = ramp ? 0f : down * drop; Apply(); }

        private void Apply()
        {
            plate.localPosition = home + Vector3.down * (Depth + 0.07f * Fold * (1f - Mathf.Clamp01(Depth / drop))); // 펼친 판을 문턱보다 조금 낮춰 낮은 문틀에 머리가 걸리지 않게
            plate.localRotation = Quaternion.Euler(0f, 0f, (90f + (ramp ? slope : 0f)) * Mathf.SmoothStep(0f, 1f, Fold));
            if (visor != null) visor.localRotation = Quaternion.Euler(0f, 0f, -62f * Mathf.SmoothStep(0f, 1f, Mathf.Clamp01(Fold * 2f)));
            for (int i = 0; i < slides.Length; i++) { float s = Mathf.SmoothStep(0f, 1f, Slide); slides[i].localPosition = slideHome[i] + Vector3.up * (SlideTravel * (i + 1) * s); slides[i].localScale = new Vector3(1f, Mathf.Lerp(.68f, 1f, s), 1f); } // 접히면 짧아져 비스듬한 외피 위로 나오지 않는다
            for (int i = 0; i < strutCyls.Length; i++) // 승강판으로 내려갈 때는 봉이 펼친 자리에 남는다
            {
                Vector3 end = plate.localPosition + Vector3.up * Depth + plate.localRotation * strutEnds[i]; Quaternion aim = Quaternion.FromToRotation(Vector3.up, end - strutTops[i]);
                strutCyls[i].localPosition = strutTops[i]; strutCyls[i].localRotation = aim; strutRods[i].localPosition = end; strutRods[i].localRotation = aim;
            }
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
