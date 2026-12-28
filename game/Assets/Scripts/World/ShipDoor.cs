using RPG.Core;
using RPG.Interaction;
using UnityEngine;

namespace RPG.World
{
    /// <summary>
    /// 실내 미닫이문. 사람이 다가오면 문짝 둘이 벽 속으로 들어간다.
    /// 옆 조작판이나 문짝에서 E를 누르면 자동 → 열어 두기 → 잠금으로 바뀌고, 조작판 불이 초록·주황·빨강으로 알려 준다.
    /// </summary>
    public class ShipDoor : MonoBehaviour, IInteractable, ISaved
    {
        public enum Mode { Auto, Open, Locked }
        public Transform left, right;
        public Renderer[] pads;
        [Tooltip("자동, 열어 두기, 잠금일 때 조작판 불 재질")] public Material[] lampMaterials;
        public int lampSlot;
        public float reach = 2.1f, seconds = 0.45f;
        private const float Travel = 0.76f;
        private static readonly Collider[] hits = new Collider[256]; // 방 안의 물건까지 다 걸리므로 넉넉하게. 모자라면 사람을 놓친다
        private float nextLook; private bool near;
        public float Phase { get; private set; }
        public Mode State { get; private set; }
        /// <summary>감압실이 붙들고 있다. 안팎의 공기가 다른 동안 열리지 않는다.</summary>
        public bool Held { get => held; set { if (held == value) return; held = value; Set(State); } }
        private bool held;

        public string Prompt => Held ? "문: 감압실의 공기가 찰 때까지 잠겨 있다" : State switch { Mode.Auto => "문(자동): 열어 두기", Mode.Open => "문(열어 둠): 잠그기", _ => "문(잠김): 자동으로" };
        public bool CanInteract => !Held;
        public void Interact(Interactor interactor) => Set((Mode)(((int)State + 1) % 3));

        public void Set(Mode mode)
        {
            State = mode;
            foreach (var r in pads) { var m = r.sharedMaterials; m[lampSlot] = lampMaterials[Held ? 2 : (int)mode]; r.sharedMaterials = m; }
        }

        public string Capture() => ((int)State).ToString();
        public void Restore(string state) { Set((Mode)int.Parse(state)); SetPose(State == Mode.Open ? 1f : 0f); }

        private void Update()
        {
            if (Time.time >= nextLook && State == Mode.Auto)
            {
                nextLook = Time.time + 0.12f; near = false;
                int n = Physics.OverlapSphereNonAlloc(transform.position + Vector3.up, reach, hits, ~0, QueryTriggerInteraction.Ignore);
                for (int i = 0; i < n && !near; i++) near = hits[i] is CharacterController;
            }
            float p = Mathf.MoveTowards(Phase, !Held && (State == Mode.Open || State == Mode.Auto && near) ? 1f : 0f, Time.deltaTime / seconds);
            if (p != Phase) SetPose(p);
        }

        public void SetPose(float phase)
        {
            Phase = phase; float x = Travel * Mathf.SmoothStep(0f, 1f, phase);
            right.localPosition = new Vector3(-x, 0f, 0f); left.localPosition = new Vector3(x, 0f, 0f);
        }
    }
}
