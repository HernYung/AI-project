using RPG.Core;
using UnityEngine;

namespace RPG.World
{
    /// <summary>
    /// 불시착한 개척함의 조작: 배 밑 하강 램프와 비상 정착 프로토콜.
    /// - 하강 램프: 격납고 바닥의 문이 앞끝 경첩을 축으로 뒤끝부터 내려가고(0~0.65), 끝에서 연장판이 밀려 나와 땅에 닿는다(0.65~1).
    /// - 비상 정착: 거주 모듈이 등에서 떠올라 옆 평지로 날아가 앉는다(HabModule).
    /// 다리·추진기·포탑·레이더의 움직임은 ShipRig에 있다. 치수는 tools/world/ship_build.py와 같다(Unity 로컬 = Blender (-x, z, -y)).
    /// </summary>
    public class ShipController : MonoBehaviour, ISaved
    {
        public Transform ramp, rampExt;
        public HabModule hab;
        public ShipRig rig;
        public ShipSideHatch side;
        [Tooltip("멀리 있으면 그리지 않는 실내")] public GameObject interior;
        [Tooltip("열린 램프가 바닥과 이루는 각(도). 지형에 맞춰 만들 때 정한다.")] public float rampAngle = 34.5f;
        [SerializeField, HideInInspector] private Vector3 extHome;
        public const float ExtTravel = 3.75f, DoorSeconds = 5f, InteriorDistance = 160f;

        private bool wantOpen;
        private static readonly Collider[] hits = new Collider[64];
        public float DoorPhase { get; private set; }
        public bool DoorMoving { get; private set; }
        public bool WantOpen => wantOpen;
        public bool DeployStarted => hab == null || hab.State != HabModule.Stage.Docked;

        /// <summary>닫힌 자세를 기억한다(에디터에서 조립할 때 한 번).</summary>
        public void CaptureHome() => extHome = rampExt.localPosition;

        public void ToggleDoor() => wantOpen = !wantOpen;
        public void StartDeploy() { if (hab != null) hab.Deploy(); }

        [System.Serializable] private struct Saved { public bool open; public float phase; }
        public string Capture() => JsonUtility.ToJson(new Saved { open = wantOpen, phase = DoorPhase });
        public void Restore(string state) { var s = JsonUtility.FromJson<Saved>(state); wantOpen = s.open; SetPose(s.phase); }

        private void Update()
        {
            Tick(Time.deltaTime);
            Camera cam = Camera.main;
            if (interior == null || cam == null) return;
            float d = (cam.transform.position - transform.position).magnitude;
            if (interior.activeSelf ? d > InteriorDistance + 10f : d < InteriorDistance) interior.SetActive(!interior.activeSelf);
        }

        /// <summary>한 걸음 진행. 에디터에서 영상을 만들 때는 driveAll로 거주 모듈과 외부 장비도 함께 진행한다(실행 중에는 스스로 움직인다).</summary>
        public void Tick(float dt, bool driveAll = false)
        {
            float d = Mathf.MoveTowards(DoorPhase, wantOpen ? 1f : 0f, dt / DoorSeconds);
            DoorMoving = d != DoorPhase;
            if (DoorMoving && !(d > DoorPhase && UnderRamp())) SetPose(d); // 내려가는 램프 밑에 누가 있으면 비킬 때까지 멈춘다
            if (!driveAll) return;
            if (hab != null && hab.State != HabModule.Stage.Docked) hab.Tick(dt);
            if (rig != null) rig.Tick(dt);
        }

        private bool UnderRamp()
        {
            float length = 8.4f + ExtTravel * Ease(0.65f, 1f, DoorPhase);
            return Someone(ramp.TransformPoint(new Vector3(0f, -0.6f, length * 0.5f + 0.2f)), new Vector3(2f, 0.42f, length * 0.5f), ramp.rotation);
        }

        /// <summary>상자 안에 사람이나 차가 있는가. 무거운 것이 내려올 자리를 볼 때 쓴다.</summary>
        internal static bool Someone(Vector3 center, Vector3 half, Quaternion turn)
        {
            int n = Physics.OverlapBoxNonAlloc(center, half, hits, turn, ~0, QueryTriggerInteraction.Ignore);
            for (int i = 0; i < n; i++) if (hits[i] is CharacterController || hits[i].attachedRigidbody != null && hits[i].attachedRigidbody.TryGetComponent(out VehicleController _)) return true;
            return false;
        }

        private static float Ease(float a, float b, float t) => Mathf.SmoothStep(0f, 1f, Mathf.InverseLerp(a, b, t));

        public void SetPose(float door)
        {
            DoorPhase = door;
            ramp.localRotation = Quaternion.AngleAxis(rampAngle * Ease(0f, 0.65f, door), Vector3.right); // 경첩이 앞끝, 뒤끝(+Z)이 내려간다
            rampExt.localPosition = extHome + Vector3.forward * (ExtTravel * Ease(0.65f, 1f, door));
        }
    }
}
