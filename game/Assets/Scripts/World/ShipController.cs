using System;
using System.Collections.Generic;
using RPG.Core;
using UnityEngine;

namespace RPG.World
{
    /// <summary>
    /// 불시착한 개척함의 조작: 이륙 준비(다리로 일어서기), 격납고 옆문, 비상 정착 프로토콜, 피해와 수리.
    /// - 추락한 배는 배를 깔고 있다. 다리는 선체 속에 접혀 있다. 사람은 오른쪽 옆문(side)으로, 차와 들것은 왼쪽 격납고 옆문으로 드나든다. 배 밑에는 문이 없다.
    /// - 이륙 준비: 덮개가 열린다(0~0.17) → 다리가 나와 땅을 딛고 배를 밀어 올린다(~0.8) → 추진기가 아래로 돌고 불이 붙는다(~1). 착륙은 거꾸로다.
    /// - 격납고 옆문: 외판이 위로 접히고(0~0.3) → 속에 세워 둔 경사판이 밖으로 넘어오고(0.25~0.7) → 밑에 겹친 네 장이 땅에 닿을 만큼 나온다(0.68~1). 여는 순간 땅을 재므로 누운 자세와 선 자세에서 모두 쓴다.
    /// - 비상 정착: 거주 모듈이 등에서 떠올라 옆 평지로 날아가 앉는다(HabModule).
    /// - 피해: Dmg_*는 부서진 모습, Fix_*는 같은 자리의 성한 외판. 고치면 앞의 것을 끄고 뒤의 것을 켠다.
    /// 다리·추진기·포탑·레이더의 움직임은 ShipRig에 있다. 치수는 tools/world/ship_build.py와 같다(Unity 로컬 = Blender (-x, z, -y)).
    /// </summary>
    public class ShipController : MonoBehaviour, ISaved
    {
        [Tooltip("격납고 옆문의 경사판 첫 장")] public Transform ramp;
        [Tooltip("위로 접히는 외판")] public Transform leaf;
        [Tooltip("경사판 밑에서 나오는 연장판")] public Transform[] rampSlides = new Transform[0];
        [Tooltip("외판을 받치는 유압대: 통, 봉, 선체 귀(배 기준), 외판 귀(외판 기준)")] public Transform[] leafCyls = new Transform[0], leafRods = new Transform[0];
        public Vector3[] leafTops = new Vector3[0], leafEnds = new Vector3[0];
        public HabModule hab;
        public ShipRig rig;
        public ShipSideHatch side;
        [Tooltip("격납고 감압실. 있으면 옆문은 공기를 뺀 뒤에 열린다")] public ShipAirlock cargo;
        [Tooltip("멀리 있으면 그리지 않는 실내")] public GameObject interior;
        [Tooltip("펼친 경사판이 배 바닥보다 숙이는 각(도). 여는 순간 다시 잰다.")] public float rampAngle = 31f;
        [Tooltip("연장판이 나오는 정도(0~1). 여는 순간 다시 잰다.")] public float rampReach = 1f;
        [SerializeField, HideInInspector] private Vector3[] slideHome = new Vector3[0];
        [Header("추락 자리 (SetSite가 채운다)")] public bool hasSite;
        public Vector3 crashPosition, standPosition;
        public Quaternion crashRotation = Quaternion.identity, standRotation = Quaternion.identity;
        [Tooltip("다리마다 디딜 때의 발목 자리와 땅의 법선(월드). 오르내리는 동안 바뀌지 않으므로 발이 미끄러지지 않는다")] public Vector3[] ankles = new Vector3[0], footNormals = new Vector3[0];
        [Header("피해")] public Transform[] damage = new Transform[0], sound = new Transform[0];
        public const float DoorSeconds = 9f, LeafOpen = 118f, RampLean = 20f, RampBase = 3f, RampFull = 12.35f, SlideStep = 2.35f, GentleSlope = 18f, SteepestSlope = 36f, InteriorDistance = 160f, GearSeconds = 16f, CoversEnd = .17f, Touch = .27f, PushEnd = .8f, FootSink = .015f;
        /// <summary>추락 자세: 코 숙임 3도, 문 쪽(오른쪽) 기욺 2도, 땅이 배 좌표로 이 높이에 온다(아랫배 4.6 + 파묻힘 1.5). $S/crash/pose.json과 같다.</summary>
        public const float CrashPitch = 3f, CrashRoll = 2f, CrashWaterline = 6.1f;

        private bool wantOpen, wantStand;
        private string repaired = "";
        private readonly List<Transform> riders = new List<Transform>();
        private static readonly Collider[] hits = new Collider[64];
        public float DoorPhase { get; private set; }
        public bool DoorMoving => doorMoving || cargo != null && cargo.Busy;
        private bool doorMoving;
        public bool WantOpen => wantOpen || cargo != null && cargo.Want;
        /// <summary>문짝이 받은 명령. 감압실은 이것을 본다.</summary>
        internal bool DoorWanted => wantOpen;
        public bool DeployStarted => hab == null || hab.State != HabModule.Stage.Docked;

        /// <summary>이륙 준비 정도. 0 = 배를 깔고 있음, 1 = 다리로 섬. 추락 자리가 없는 배(시험 장면)는 늘 서 있다.</summary>
        public float Gear { get; private set; }
        public bool GearMoving { get; private set; }
        /// <summary>배를 깔고 있거나 오르내리는 중이다. </summary>
        public bool Grounded => hasSite && Gear < 1f;
        public bool WantStand => wantStand;
        /// <summary>고장 난 추진기를 고쳐야 일어설 수 있다.</summary>
        public bool CanRaise => hasSite && rig != null && rig.brokenPod < 0;

        /// <summary>닫힌 자세를 기억한다(에디터에서 조립할 때 한 번).</summary>
        public void CaptureHome() { slideHome = Array.ConvertAll(rampSlides, t => t.localPosition); SetPose(0f); }

        /// <summary>격납고 옆문을 열거나 닫는다. 배가 오르내리는 동안에는 받지 않는다. 경사판 위에 누가 있으면 닫지 않는다.</summary>
        public void ToggleDoor()
        {
            if (cargo != null && Application.isPlaying) cargo.Ask(!cargo.Want); else DriveDoor(!wantOpen);
        }
        /// <summary>문짝을 바로 움직인다. 감압실이 부른다. 받지 못하면 false.</summary>
        internal bool DriveDoor(bool open)
        {
            if (wantOpen == open) return true; if (GearMoving || !open && OnRamp()) return false;
            wantOpen = open; if (open && DoorPhase == 0f) MeasureRamp(); return true;
        }

        /// <summary>일어서기와 내려앉기를 바꾼다. 램프가 열려 있으면 받지 않는다. 옆문이 열려 있으면 먼저 닫는다.</summary>
        public bool ToggleGear()
        {
            if (!hasSite || GearMoving || WantOpen || cargo != null && cargo.Busy || DoorPhase > 0f || !wantStand && !CanRaise) return false;
            wantStand = !wantStand; if (side != null) side.Close();
            if (wantStand) LeaveDebris();
            return true;
        }

        /// <summary>코에서 떨어진 조각은 배를 따라 올라가지 않고 땅에 남는다.</summary>
        private void LeaveDebris() { foreach (Transform t in damage) if (t != null && t.name.StartsWith("Dmg_Debris") && t.IsChildOf(transform)) t.SetParent(transform.parent, true); }

        /// <summary>추락 자리를 정하고 추락 자세로 둔다(장면을 지을 때 한 번). ground = 배 가운데의 평지, yaw = 배의 방향, height = 땅 높이.</summary>
        public void SetSite(Vector3 ground, float yaw, Func<float, float, float> height)
        {
            hasSite = true; Quaternion turn = Quaternion.Euler(0f, yaw, 0f); standRotation = turn; crashRotation = turn * Quaternion.Euler(-CrashPitch, 0f, CrashRoll); // 배의 앞은 -Z, 오른쪽은 -X
            crashPosition = ground - crashRotation * new Vector3(0f, CrashWaterline, 0f);
            int n = rig.legs.Length; ankles = new Vector3[n]; footNormals = new Vector3[n]; var spot = new Vector3[n]; Vector3 middle = Vector3.zero, layout = Vector3.zero;
            for (int i = 0; i < n; i++) // 추락 자세에서 다리가 곧게 내려와 땅에 닿는 자리의 평균 = 네 발의 가운데
            {
                Vector3 l = rig.legs[i].home, p = crashPosition + crashRotation * new Vector3(l.x, CrashWaterline, l.z), down = crashRotation * Vector3.down; l.y = 0f; layout += turn * l / n;
                for (int k = 0; k < 6; k++) p += down * ((p.y - height(p.x, p.z) - rig.legs[i].sole) / -down.y);
                middle += p / n;
            }
            for (int i = 0; i < n; i++) { Vector3 l = rig.legs[i].home; l.y = 0f; spot[i] = middle - layout + turn * l; Foothold(i, spot[i], turn, height); }
            // 배는 수평으로 선다. 어느 다리가 닿지 못하면 먼저 배를 조금 낮추고, 그래도 모자라면 땅의 기울기를 나눠 가진다
            float mean = 0f, sx = 0f, sz = 0f, xx = 0f, zz = 0f; for (int i = 0; i < n; i++) mean += (ankles[i].y - rig.legs[i].sole) / n;
            for (int i = 0; i < n; i++) { Vector3 l = Quaternion.Inverse(turn) * (spot[i] - middle); float d = ankles[i].y - rig.legs[i].sole - mean; sx += l.x * d; sz += l.z * d; xx += l.x * l.x; zz += l.z * l.z; }
            for (float share = 0f; share <= 1.001f; share += .1f)
            {
                standRotation = turn * Quaternion.FromToRotation(Vector3.up, new Vector3(-sx / xx * share, 1f, -sz / zz * share).normalized); standPosition = Settle(standRotation, mean); float lower = 0f;
                for (int i = 0; i < n; i++) lower = Mathf.Max(lower, rig.LowestAnkle(i) - Local(standPosition, standRotation, ankles[i]).y);
                standPosition = Settle(standRotation, mean - lower); if (lower < .6f) break;
            }
            SetGear(0f);
        }

        private static Vector3 Local(Vector3 at, Quaternion turn, Vector3 world) => Quaternion.Inverse(turn) * (world - at);

        /// <summary>발 밑 땅에 평면을 맞춘다. 울퉁불퉁하면 가장 낮은 곳에 맞춰 뜨는 곳이 없게 한다(높은 곳은 박힌다).</summary>
        private void Foothold(int i, Vector3 at, Quaternion turn, Func<float, float, float> height)
        {
            const int N = 7; Transform foot = rig.legs[i].foot; Bounds b = foot.GetComponent<MeshFilter>().sharedMesh.bounds; float k = Mathf.Abs(foot.localScale.x), side = Mathf.Sign(rig.legs[i].Root.localScale.x), hx = b.extents.x * k, hz = b.extents.z * k;
            Vector3 mid = new Vector3(b.center.x * side, 0f, b.center.z) * k; Quaternion q = turn * rig.legs[i].Root.localRotation; Vector3 right = q * Vector3.right, front = q * Vector3.forward, c = at + q * mid;
            var h = new float[N, N]; float mean = 0f, gx = 0f, gz = 0f, sum = 0f, low = float.MaxValue;
            for (int x = 0; x < N; x++) for (int z = 0; z < N; z++) { float u = x * 2f / (N - 1) - 1f, v = z * 2f / (N - 1) - 1f; Vector3 p = c + right * u * hx + front * v * hz; h[x, z] = height(p.x, p.z); mean += h[x, z] / (N * N); gx += h[x, z] * u; gz += h[x, z] * v; sum += u * u; }
            gx /= sum; gz /= sum; for (int x = 0; x < N; x++) for (int z = 0; z < N; z++) low = Mathf.Min(low, h[x, z] - (gx * (x * 2f / (N - 1) - 1f) + gz * (z * 2f / (N - 1) - 1f)));
            Vector3 up = (Vector3.up - right * gx / hx - front * gz / hz).normalized; footNormals[i] = up;
            float y = low - FootSink + Vector3.Dot(at - c, -up + Vector3.up * up.y) / up.y; ankles[i] = new Vector3(at.x, y + rig.legs[i].sole / up.y, at.z);
        }

        /// <summary>이 기울기와 높이에서 네 발목이 가장 덜 어긋나는 배의 자리. y = 배 원점의 높이.</summary>
        private Vector3 Settle(Quaternion turn, float y)
        {
            Vector3 shift = Vector3.zero, up = turn * Vector3.up; int n = ankles.Length;
            for (int i = 0; i < n; i++) { Vector3 l = rig.legs[i].home; l.y = 0f; Vector3 r = turn * l; shift += (ankles[i] - r - up * ((ankles[i].y - y - r.y) / up.y)) / n; }
            shift.y = y; return shift;
        }

        /// <summary>추락 자리의 땅 높이. 배 밑은 파여 있어 지형에서 바로 재면 낮게 나온다.</summary>
        public float SiteGround => (crashPosition + crashRotation * new Vector3(0f, CrashWaterline, 0f)).y;
        public void StartDeploy() { if (hab != null) hab.Deploy(); }

        [Serializable] private struct Saved { public bool open, stand; public float phase, gear, angle, reach; public string repaired; }
        public string Capture() => JsonUtility.ToJson(new Saved { angle = rampAngle, reach = rampReach, open = wantOpen, phase = DoorPhase, stand = wantStand, gear = Gear, repaired = repaired });
        public void Restore(string state)
        {
            var s = JsonUtility.FromJson<Saved>(state); wantOpen = s.open; if (s.phase > 0f) { rampAngle = s.angle; rampReach = s.reach; } wantStand = s.stand; if (wantStand) LeaveDebris(); repaired = "";
            if (!string.IsNullOrEmpty(s.repaired)) foreach (string k in s.repaired.Split(',')) Repair(k);
            if (hasSite) SetGear(s.gear);
            SetPose(s.phase);
        }

        private void Update()
        {
            Tick(Time.deltaTime); if (hasSite) GearTick(Time.deltaTime);
            Camera cam = Camera.main;
            if (interior == null || cam == null) return;
            float d = (cam.transform.position - transform.position).magnitude;
            if (interior.activeSelf ? d > InteriorDistance + 10f : d < InteriorDistance) interior.SetActive(!interior.activeSelf);
        }

        /// <summary>한 걸음 진행. 에디터에서 영상을 만들 때는 driveAll로 거주 모듈과 외부 장비도 함께 진행한다(실행 중에는 스스로 움직인다).</summary>
        public void Tick(float dt, bool driveAll = false)
        {
            float d = Mathf.MoveTowards(DoorPhase, wantOpen ? 1f : 0f, dt / DoorSeconds);
            doorMoving = d != DoorPhase;
            if (doorMoving && !(d > DoorPhase && UnderRamp())) SetPose(d); // 내려가는 경사판 밑에 누가 있으면 비킬 때까지 멈춘다
            if (!driveAll) return;
            if (hab != null && hab.State != HabModule.Stage.Docked) hab.Tick(dt);
            if (rig != null) rig.Tick(dt);
        }

        private void GearTick(float dt)
        {
            float g = Mathf.MoveTowards(Gear, wantStand ? 1f : 0f, dt / GearSeconds); bool start = g != Gear && !GearMoving; GearMoving = g != Gear;
            if (!GearMoving || side != null && !side.Shut) return; // 옆문이 다 닫힌 뒤에 움직인다
            if (start || riders.Count == 0) FindRiders();
            Matrix4x4 was = transform.localToWorldMatrix; Vector3 at = transform.position; bool rising = g > Gear;
            if (!rising) { SetGear(g); Carry(was); return; }
            // 오를 때는 탄 사람을 먼저 올려야 바닥에 박히지 않는다
            Quaternion turn = transform.rotation; Place(g); Matrix4x4 now = transform.localToWorldMatrix; transform.SetPositionAndRotation(at, turn); Carry(was, now); SetGear(g); Physics.SyncTransforms();
        }

        private void FindRiders()
        {
            riders.Clear(); bool Aboard(Transform t) { Vector3 p = transform.InverseTransformPoint(t.position); return !t.IsChildOf(transform) && Mathf.Abs(p.x) < 8.2f && p.y > 5f && p.y < 26f && p.z > -31f && p.z < 30f; }
            foreach (var c in FindObjectsByType<CharacterController>(FindObjectsSortMode.None)) if (c.enabled && Aboard(c.transform)) riders.Add(c.transform);
            foreach (var v in FindObjectsByType<VehicleController>(FindObjectsSortMode.None)) if (Aboard(v.transform)) riders.Add(v.transform);
        }

        private void Carry(Matrix4x4 was) { Physics.SyncTransforms(); Carry(was, transform.localToWorldMatrix); }
        private void Carry(Matrix4x4 was, Matrix4x4 now)
        {
            Matrix4x4 step = now * was.inverse;
            foreach (Transform t in riders)
            {
                if (t == null) continue; Vector3 to = step.MultiplyPoint3x4(t.position);
                if (t.TryGetComponent(out CharacterController c)) { if (c.enabled) c.Move(to - t.position); }
                else t.SetPositionAndRotation(to, step.rotation * t.rotation);
            }
        }

        private void Place(float g)
        {
            float u = Ease(Touch, PushEnd, g); if (u <= 0f) { transform.SetPositionAndRotation(crashPosition, crashRotation); return; }
            Quaternion turn = Quaternion.Slerp(crashRotation, standRotation, u); Vector3 slack = crashPosition - Settle(crashRotation, crashPosition.y); // 고르지 않은 땅에서 남는 몇 cm는 오르며 없앤다
            transform.SetPositionAndRotation(Settle(turn, Mathf.Lerp(crashPosition.y, standPosition.y, u)) + slack * (1f - u), turn);
        }

        /// <summary>이륙 준비의 한 순간. 발목의 월드 자리는 그대로 두고, 배가 올라간 만큼 다리가 펴진다.</summary>
        public void SetGear(float g)
        {
            Gear = g; Place(g); rig.SetCovers(Mathf.Clamp01(g / CoversEnd)); float reach = Mathf.InverseLerp(CoversEnd, Touch, g); // 배가 움직이기 전에 네 발이 먼저 땅을 딛는다
            for (int i = 0; i < rig.legs.Length; i++)
            {
                if (reach <= 0f) { rig.SetLeg(i, float.MaxValue); continue; }
                Vector3 stowed = rig.legs[i].home; stowed.y = rig.StowedSole(i) + rig.legs[i].sole; Vector3 at = Local(transform.position, transform.rotation, ankles[i]), up = Quaternion.Inverse(transform.rotation) * footNormals[i];
                rig.SetLeg(i, Vector3.Lerp(stowed, at, reach), Vector3.Slerp(Vector3.up, up, reach));
            }
            rig.SetPods(Ease(PushEnd, .93f, g)); rig.SetBurn(0.35f * Mathf.InverseLerp(.93f, 1f, g));
        }

        /// <summary>점검용: 발판 밑면 네 귀와 땅 사이의 가장 큰 틈(m, + = 뜸)과 가장 깊이 박힌 값.</summary>
        public Vector2 FootGap(int i, Func<float, float, float> height)
        {
            Transform f = rig.legs[i].foot; Bounds b = f.GetComponent<MeshFilter>().sharedMesh.bounds; float up = -9f, down = 9f;
            for (int x = -1; x <= 1; x++) for (int z = -1; z <= 1; z++) { Vector3 p = f.TransformPoint(new Vector3(b.center.x + x * b.extents.x, b.min.y, b.center.z + z * b.extents.z)); float d = p.y - height(p.x, p.z); up = Mathf.Max(up, d); down = Mathf.Min(down, d); }
            return new Vector2(up, down);
        }

        /// <summary>이름에 key가 들어간 피해를 고친다("Aft", "Nose", "Panel_FL"). "Pod" = 고장 난 추진기, "*" = 모두.</summary>
        public void Repair(string key)
        {
            bool all = key == "*"; if (all || key == "Pod") { rig.brokenPod = -1; rig.SetPods(rig.Hover); }
            foreach (Transform t in damage) if (t != null && !t.name.StartsWith("Dmg_Debris")) if (all || t.name.Contains(key)) t.gameObject.SetActive(false);
            foreach (Transform t in sound) if (all || t.name.Contains(key)) t.gameObject.SetActive(true);
            repaired = repaired.Length == 0 ? key : repaired + "," + key;
        }

        private bool UnderRamp()
        {
            if (DoorPhase < .25f) return false; float length = RampLength(Ease(.68f, 1f, DoorPhase) * rampReach);
            return Someone(ramp.TransformPoint(new Vector3(.75f, length * .5f + .4f, 0f)), new Vector3(.4f, length * .5f, 1.9f), ramp.rotation);
        }

        /// <summary>경사판 위나 문턱에 사람이나 차가 있는가.</summary>
        private bool OnRamp()
        {
            if (DoorPhase < .5f) return false; float length = RampLength(Ease(.68f, 1f, DoorPhase) * rampReach);
            return Someone(ramp.TransformPoint(new Vector3(-1f, length * .5f, 0f)), new Vector3(.8f, length * .5f, 1.8f), ramp.rotation);
        }

        private static float RampLength(float reach) => Mathf.Lerp(RampBase, RampFull, reach);

        /// <summary>짧은 길이부터 시험해 완만하게(18도 안) 땅에 닿으면 그 길이로, 아니면 끝까지 펴서 닿는 각으로 정한다.</summary>
        private void MeasureRamp()
        {
            Vector3 hinge = ramp.position, side = transform.forward; // 문은 배의 왼쪽(+X)
            for (int k = 0; k <= 10; k++)
            {
                rampReach = k * .1f; float length = RampLength(rampReach); bool touch = false;
                for (rampAngle = -6f; rampAngle < SteepestSlope; rampAngle += .5f)
                {
                    Vector3 along = transform.rotation * Quaternion.Euler(0f, 0f, -rampAngle) * Vector3.right;
                    foreach (float f in new[] { .25f, .5f, .75f, 1f }) foreach (float v in new[] { -1.8f, -.9f, 0f, .9f, 1.8f }) touch |= OnLand(hinge + along * (length * f) + side * v, .06f);
                    if (touch) break;
                }
                if (touch && rampAngle <= GentleSlope) return;
            }
        }

        private static readonly RaycastHit[] rays = new RaycastHit[32];
        /// <summary>p 바로 아래 range 안에 배, 사람, 차가 아닌 바닥이 있는가. 땅속에 있어도 참.</summary>
        private bool OnLand(Vector3 p, float range)
        {
            int n = Physics.RaycastNonAlloc(p + Vector3.up * 3f, Vector3.down, rays, 3f + range, ~0, QueryTriggerInteraction.Ignore);
            for (int i = 0; i < n; i++) if (!rays[i].transform.IsChildOf(transform) && !(rays[i].collider is CharacterController) && rays[i].rigidbody == null) return true;
            return false;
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
            if (leaf != null) leaf.localRotation = Quaternion.Euler(0f, 0f, LeafOpen * Ease(0f, .3f, door)); // 위 경첩: 아래 끝이 바깥(+X)으로 들린다
            ramp.localRotation = Quaternion.Euler(0f, 0f, -Mathf.Lerp(RampLean, 90f + rampAngle, Ease(.25f, .7f, door)));
            float reach = rampReach * Ease(.68f, 1f, door); for (int i = 0; i < rampSlides.Length; i++) rampSlides[i].localPosition = slideHome[i] + Vector3.up * (SlideStep * (i + 1) * reach);
            for (int i = 0; i < leafCyls.Length; i++)
            {
                Vector3 end = leaf.localPosition + leaf.localRotation * leafEnds[i]; Quaternion aim = Quaternion.FromToRotation(Vector3.up, end - leafTops[i]);
                leafCyls[i].localPosition = leafTops[i]; leafCyls[i].localRotation = aim; leafRods[i].localPosition = end; leafRods[i].localRotation = aim;
            }
        }
    }
}
