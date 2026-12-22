using UnityEngine;

namespace RPG.Weapons
{
    /// <summary>1인칭 화면의 무기 자세: 카메라 자식으로 들고, 걷기 흔들림·시점 관성·숨·반동·조준·장전·바꾸기를 겹친다. 조준하면 P_Sight가 눈에 온다.</summary>
    public class ViewModel : MonoBehaviour
    {
        [Tooltip("비워 두면 자식 Camera를 찾는다")] [SerializeField] private Camera cam;
        [Tooltip("팔 프리팹(ArmsRig). 없으면 무기만 보인다.")] [SerializeField] private GameObject armsPrefab;

        public Transform Eye { get; private set; }
        public Transform Mount { get; private set; }
        /// <summary>조준 정도 0~1(부드럽게).</summary>
        public float Aiming { get; private set; }
        /// <summary>조준경 화면을 덮을 정도 0~1.</summary>
        public float Scope { get; private set; }

        private ArmsRig arms;
        private Gun gun;
        private Vector3 sight, shift, hold;
        private float baseFov, aimLinear, phase, stride, sprint;
        private Vector2 sway, kickTarget, kick; // 도: x 좌우, y 위아래
        private float push, pushTarget, twist;
        private Quaternion clean, written, lastView;

        public void Configure(Camera c, GameObject armsAsset) { cam = c; armsPrefab = armsAsset; }

        public void Prepare()
        {
            if (Mount != null) return; if (cam == null) cam = GetComponentInChildren<Camera>(); Eye = cam.transform; baseFov = cam.fieldOfView; clean = written = Eye.localRotation; lastView = Eye.rotation;
            Mount = new GameObject("WeaponMount").transform; Mount.SetParent(Eye, false);
            if (armsPrefab != null) { arms = Instantiate(armsPrefab, Eye, false).GetComponent<ArmsRig>(); arms.Prepare(Eye); }
        }

        public void SetGun(Gun g) { gun = g; Transform root = g.transform; root.localPosition = Vector3.zero; root.localRotation = Quaternion.identity; sight = root.InverseTransformPoint(g.model.sight.position); hold = Hold(g.data.hip, sight); aimLinear = Aiming = Scope = 0f; }

        /// <summary>들고 있는 자리. 조준기 꼭대기가 눈보다 6cm 아래로 가게 낮추고, 큰 총은 몸 쪽으로 당겨 개머리판이 화면을 가리지 않게 한다.</summary>
        private static Vector3 Hold(Vector3 hip, Vector3 sight)
        {
            float size = Mathf.InverseLerp(0.06f, 0.18f, sight.y); return new Vector3(hip.x + 0.02f * size, Mathf.Min(hip.y, -sight.y - 0.062f), hip.z - 0.08f * size);
        }

        public void Kick(WeaponData d)
        {
            float k = Mathf.Lerp(1f, 0.65f, Aiming); kickTarget += new Vector2(Random.Range(-d.recoilSide, d.recoilSide), d.recoilUp * Random.Range(0.85f, 1.15f)) * k; kickTarget.y = Mathf.Min(kickTarget.y, 9f);
            pushTarget = Mathf.Min(pushTarget + d.kickBack, 0.09f); twist = Random.Range(-1f, 1f) * d.recoilSide;
        }

        /// <summary>반동을 카메라에 얹는다. 시점 조작이 이번 프레임에 회전을 새로 썼으면 그것을, 아니면 지난번 깨끗한 값을 기준으로 한다.</summary>
        public void Look(float dt)
        {
            Quaternion now = Eye.localRotation; if (now.x != written.x || now.y != written.y || now.z != written.z || now.w != written.w) clean = now;
            float rise = 1f - Mathf.Exp(-28f * dt), fall = 1f - Mathf.Exp(-7f * dt); kick = Vector2.Lerp(kick, kickTarget, rise); kickTarget = Vector2.Lerp(kickTarget, Vector2.zero, fall);
            Eye.localRotation = clean * Quaternion.Euler(-kick.y, kick.x, 0f); written = Eye.localRotation;
            push = Mathf.Lerp(push, pushTarget, rise); pushTarget = Mathf.Lerp(pushTarget, 0f, 1f - Mathf.Exp(-14f * dt)); twist = Mathf.Lerp(twist, 0f, fall);
        }

        public void Aim(bool want, WeaponData d, float dt)
        {
            aimLinear = Mathf.MoveTowards(aimLinear, want ? 1f : 0f, dt / Mathf.Max(0.05f, d.aimTime)); Aiming = Mathf.SmoothStep(0f, 1f, aimLinear); Scope = d.scope ? Mathf.InverseLerp(0.8f, 1f, Aiming) : 0f;
            cam.fieldOfView = Zoomed(baseFov, Mathf.Lerp(1f, d.zoom, Aiming));
        }

        private static float Zoomed(float fov, float zoom) => 2f * Mathf.Atan(Mathf.Tan(fov * 0.5f * Mathf.Deg2Rad) / zoom) * Mathf.Rad2Deg;

        public void Pose(float dt, float equip, float toss, Vector3 velocity, bool grounded)
        {
            if (gun == null) return; WeaponData d = gun.data; float calm = Mathf.Lerp(1f, 0.12f, Aiming);
            // 걷기: 한 걸음에 좌우 한 번, 위아래 두 번
            velocity.y = 0f; float speed = velocity.magnitude; stride = Mathf.Lerp(stride, grounded ? Mathf.Clamp01(speed / 4.5f) : 0f, 1f - Mathf.Exp(-8f * dt)); phase = Mathf.Repeat(phase + dt * Mathf.Lerp(6f, 11f, Mathf.InverseLerp(2f, 7.5f, speed)), Mathf.PI * 2f);
            Vector3 bob = new Vector3(Mathf.Sin(phase) * 0.009f, -Mathf.Abs(Mathf.Cos(phase)) * 0.010f, 0f) * (stride * calm);
            sprint = Mathf.MoveTowards(sprint, speed > 6f && grounded && Aiming < 0.1f && !gun.Reloading && gun.Charge <= 0f ? 1f : 0f, dt * 5f);
            // 시점 관성: 고개를 돌린 만큼 무기가 늦게 따라온다
            Vector3 turn = (Quaternion.Inverse(lastView) * Eye.rotation).eulerAngles; lastView = Eye.rotation; var delta = new Vector2(Mathf.DeltaAngle(0f, turn.y), Mathf.DeltaAngle(0f, turn.x));
            sway = Vector2.ClampMagnitude(Vector2.Lerp(sway - delta * 0.35f, Vector2.zero, 1f - Mathf.Exp(-10f * dt)), 5f);
            float time = Time.time; Vector3 breath = new Vector3(Mathf.PerlinNoise(time * 0.7f, 0f) - 0.5f, Mathf.PerlinNoise(0f, time * 0.9f) - 0.5f, 0f) * (0.006f * calm);

            float t = gun.ReloadPhase, busy = gun.Reloading ? d.singleLoad ? 1f : Mathf.SmoothStep(0f, 1f, t / 0.12f) * (1f - Mathf.SmoothStep(0f, 1f, (t - 0.88f) / 0.12f)) : 0f; shift.x = Mathf.MoveTowards(shift.x, busy, dt * 7f); busy = shift.x;
            float low = Mathf.SmoothStep(1f, 0f, equip) + toss * 0.6f;
            Vector3 hip = hold + bob + breath + new Vector3(sway.x, -sway.y, 0f) * (0.0012f * calm) + new Vector3(-0.03f, -0.02f, -0.02f) * busy + new Vector3(-0.02f, -0.05f, -0.03f) * sprint + new Vector3(0.02f, -0.28f, -0.05f) * low;
            Vector3 eye = -sight + (bob + breath) * 0.4f; Quaternion hipTurn = Quaternion.Euler(sway.y * calm - busy * 14f + sprint * 16f + low * 35f, sway.x * calm - busy * 10f - sprint * 24f, -sway.x * 0.6f * calm + busy * 24f + twist * 3f);
            Mount.localPosition = Vector3.Lerp(hip, eye, Aiming) + Vector3.back * (push * Mathf.Lerp(1f, 0.6f, Aiming)); Mount.localRotation = Quaternion.Slerp(hipTurn, Quaternion.Euler(sway.y * 0.1f, sway.x * 0.1f, 0f), Aiming) * Quaternion.Euler(-push * 40f * Mathf.Lerp(1f, 0.15f, Aiming), 0f, 0f);
            ShowAll(Scope < 0.5f); if (arms != null && Scope < 0.5f) arms.Solve(gun, busy);
        }

        private void ShowAll(bool on) { if (Mount.gameObject.activeSelf != on) Mount.gameObject.SetActive(on); if (arms != null && arms.gameObject.activeSelf != on) arms.gameObject.SetActive(on); }

        /// <summary>멈춘 자세. 편집기에서 1인칭 사진을 찍을 때 쓴다.</summary>
        public void PoseStill(Gun g, bool aimed)
        {
            SetGun(g); Mount.localPosition = aimed ? -sight : hold; Mount.localRotation = Quaternion.identity; cam.fieldOfView = aimed ? Zoomed(baseFov, g.data.scope ? 1f : g.data.zoom) : baseFov; if (arms != null) arms.Solve(g, 0f);
        }
    }
}
