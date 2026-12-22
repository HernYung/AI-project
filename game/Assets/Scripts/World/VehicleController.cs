using System;
using RPG.Interaction;
using RPG.Machines;
using RPG.Player;
using RPG.UI;
using RPG.Weapons;
using UnityEngine;
using UnityEngine.InputSystem;

namespace RPG.World
{
    /// <summary>
    /// 몰 수 있는 우주용 차량. 바라보고 E로 타고, 다시 E로 내린다.
    /// - W/S 앞뒤, A/D 돌기(제자리에서도 돈다), Shift+A/D 옆걸음, Space 멈추기, L 전조등, F 우주선 램프 원격, R 작업 팔
    /// - 게임패드: 왼쪽 스틱 이동, 오른쪽 스틱 시점, 왼쪽 버튼 내리기
    /// 바퀴마다 바닥을 재어 용수철로 받치고, 바퀴 자리의 속도를 바라는 속도에 맞추는 마찰력을 준다. 바퀴가 모두 따로 돌아 좁은 격납고에서도 옆으로 빠져나온다.
    /// </summary>
    [RequireComponent(typeof(Rigidbody))]
    public class VehicleController : MonoBehaviour, IInteractable
    {
        [Serializable] public class Wheel { public Transform hub, spin; public Vector3 rest; [NonSerialized] public float steer, angle, lift; [NonSerialized] public bool grounded; }
        [Serializable] public class Arm { public Transform shoulder, elbow; }

        public string displayName = "차량";
        public Wheel[] wheels;
        public Arm[] arms;
        public Transform seat;
        public Light[] lamps;
        [Tooltip("세워 둔 동안에만 켜는 바퀴 충돌체")] public Collider[] parkedColliders;
        [Tooltip("격납고에서 묶어 둔 사슬. 처음 타면 풀린다.")] public GameObject tie;
        public ShipController ship;
        public float radius = 0.55f, travel = 0.16f, topSpeed = 9f, acceleration = 4f, turnRate = 1.1f, halfWidth = 1.6f;
        public const float RemoteRange = 70f;

        private Rigidbody body;
        private FirstPersonController driver;
        private Interactor driverHands;
        private WeaponArsenal driverArms;
        private Transform cam, camParent;
        private Vector3 camHome, homeAt;
        private Quaternion camTurn, homeTurn;
        private InputAction move, mouse, stick, exit, crab, brake, lamp, remote, reach;
        private float yaw, pitch, still, armPhase, boardedAt, spinRate, noticeUntil;
        private Vector2 speed;
        private bool armsOut;
        private string notice, hint;
        private int hintSpeed = -1, styledFor;
        private GUIStyle style;
        private readonly RaycastHit[] hits = new RaycastHit[16];

        /// <summary>시험과 영상용: 값이 있으면 키 대신 쓴다. x 돌기, y 앞뒤, z 옆걸음.</summary>
        public Vector3? Command { get; set; }
        public bool Driven => driver != null;
        public bool Parked => body.isKinematic;
        public int GroundedWheels { get; private set; }
        public float Speed => Vector3.Dot(body.linearVelocity, transform.forward);
        public string Prompt => $"{displayName}: 타기";
        public bool CanInteract => !Driven;

        private void Awake()
        {
            body = GetComponent<Rigidbody>(); body.isKinematic = true; body.interpolation = RigidbodyInterpolation.Interpolate; SetLamps(false); homeAt = transform.position; homeTurn = transform.rotation; useGUILayout = false;
            move = new InputAction("Move", InputActionType.Value);
            move.AddCompositeBinding("2DVector").With("Up", "<Keyboard>/w").With("Down", "<Keyboard>/s").With("Left", "<Keyboard>/a").With("Right", "<Keyboard>/d"); move.AddBinding("<Gamepad>/leftStick");
            mouse = new InputAction("Look", InputActionType.Value, "<Mouse>/delta"); stick = new InputAction("LookStick", InputActionType.Value, "<Gamepad>/rightStick");
            InputAction Key(string name, string key, string pad) { var a = new InputAction(name, InputActionType.Button, $"<Keyboard>/{key}"); a.AddBinding($"<Gamepad>/{pad}"); return a; }
            exit = Key("Exit", "e", "buttonWest"); crab = Key("Crab", "leftShift", "leftShoulder"); brake = Key("Brake", "space", "buttonSouth");
            lamp = Key("Lamp", "l", "dpad/up"); remote = Key("Ramp", "f", "buttonNorth"); reach = Key("Arms", "r", "buttonEast");
        }

        private InputAction[] Keys => new[] { move, mouse, stick, exit, crab, brake, lamp, remote, reach };
        private void OnDestroy() { foreach (var k in Keys) k?.Dispose(); }

        // ---------- 타고 내리기 ----------
        public void Interact(Interactor who) => Board(who.GetComponent<FirstPersonController>(), who);

        public void Board(FirstPersonController player, Interactor hands)
        {
            if (Driven || player == null || PlayerState.Riding != null || PlayerState.Down) return;
            if (HeldTool.InHand != null) HeldTool.InHand.Drop();
            Holster(player.GetComponent<WeaponArsenal>()); PlayerState.Riding = this; driver = player; driverHands = hands; cam = player.GetComponentInChildren<Camera>().transform; camParent = cam.parent; camHome = cam.localPosition; camTurn = cam.localRotation;
            player.enabled = false; player.GetComponent<CharacterController>().enabled = false; if (hands != null) hands.enabled = false;
            player.transform.SetParent(transform); player.transform.position = seat.position - transform.up * camHome.y; // 몸도 운전석에 앉힌다. 탔던 자리에 두면 생물이 빈자리로 몰린다
            cam.SetParent(seat, false); cam.localPosition = Vector3.zero; cam.localRotation = Quaternion.identity; yaw = pitch = 0f; boardedAt = Time.time; Lock(true);
            foreach (var k in Keys) k.Enable();
            if (tie != null) tie.SetActive(false);
            Wake();
        }

        /// <summary>운전하는 동안 무기를 넣어 둔다. 내리면(GetOut) 다시 꺼낸다.</summary>
        private void Holster(WeaponArsenal arms)
        {
            driverArms = arms; if (arms == null) return;
            if (arms.Current != null) { arms.View.Aim(false, arms.Current.data, 9f); arms.Current.Holster(); } // 조준하던 화각을 되돌린다
            ShowArms(false);
        }

        private void ShowArms(bool on)
        {
            if (driverArms == null) return;
            driverArms.enabled = on; driverArms.View.Mount.gameObject.SetActive(on); if (driverArms.View.Arms != null) driverArms.View.Arms.gameObject.SetActive(on);
            if (driverArms.TryGetComponent(out WeaponHud hud)) hud.enabled = on;
        }

        /// <summary>옆, 뒤, 앞 차례로 설 자리를 찾아 내린다. 설 자리가 없으면 내리지 않는다. force면 지붕 위로라도 내린다(운전하다 쓰러졌을 때).</summary>
        public bool Leave(bool force = false)
        {
            if (!Driven) return false;
            float side = halfWidth + 0.55f; Vector3 r = transform.right, f = transform.forward;
            foreach (Vector3 d in new[] { -r * side, r * side, -f * 3.2f, f * 3.4f, (-r - f) * side, (r - f) * side })
            {
                Vector3 top = transform.position + d + Vector3.up * 1.9f;
                if (!Physics.Raycast(top, Vector3.down, out var hit, 4f, ~0, QueryTriggerInteraction.Ignore) || hit.rigidbody == body || hit.normal.y < 0.7f) continue;
                if (Physics.CheckCapsule(hit.point + Vector3.up * 0.45f, hit.point + Vector3.up * 1.5f, 0.33f, ~0, QueryTriggerInteraction.Ignore)) continue;
                if (Physics.Linecast(hit.point + Vector3.up * 1.2f, transform.position + Vector3.up * 1.4f, out var wall, ~0, QueryTriggerInteraction.Ignore) && wall.rigidbody != body) continue; // 벽 너머로 내리지 않는다
                GetOut(hit.point + Vector3.up * 0.05f); return true;
            }
            if (force) { GetOut(transform.position + Vector3.up * 3.1f); return true; }
            Say("내릴 자리가 없다"); return false;
        }

        private void GetOut(Vector3 spot)
        {
            foreach (var k in Keys) k.Disable();
            Transform p = driver.transform; cam.SetParent(camParent, false); cam.localPosition = camHome; cam.localRotation = camTurn;
            p.SetParent(null); p.SetPositionAndRotation(spot, Quaternion.Euler(0f, transform.eulerAngles.y + yaw, 0f));
            driver.GetComponent<CharacterController>().enabled = true; driver.enabled = true; if (driverHands != null) driverHands.enabled = true;
            ShowArms(true); PlayerState.Riding = null; driver = null; driverHands = null; driverArms = null; Command = null;
        }

        private void Wake() { still = 0f; foreach (var c in parkedColliders) c.enabled = false; body.isKinematic = false; body.WakeUp(); }
        private void Park() { body.linearVelocity = body.angularVelocity = Vector3.zero; body.isKinematic = true; foreach (var c in parkedColliders) c.enabled = true; speed = Vector2.zero; spinRate = 0f; }
        private void SetLamps(bool on) { foreach (var l in lamps) l.enabled = on; }
        private void Say(string text) { notice = text; noticeUntil = Time.time + 2f; }
        private static void Lock(bool on) { if (UiFocus.Busy) return; Cursor.lockState = on ? CursorLockMode.Locked : CursorLockMode.None; Cursor.visible = !on; }

        private void Update()
        {
            armPhase = Mathf.MoveTowards(armPhase, armsOut ? 1f : 0f, Time.deltaTime / 1.8f); float a = Mathf.SmoothStep(0f, 1f, armPhase);
            foreach (var arm in arms) { arm.shoulder.localRotation = Quaternion.Euler(62f * a, 0f, 0f); arm.elbow.localRotation = Quaternion.Euler(-38f * a, 0f, 0f); }
            foreach (var w in wheels) { w.hub.localPosition = w.rest + Vector3.up * w.lift; w.hub.localRotation = Quaternion.Euler(0f, w.steer, 0f); w.spin.localRotation = Quaternion.Euler(w.angle, 0f, 0f); }
            if (transform.position.y < PlayerState.Abyss) // 세상 밖으로 떨어졌다: 운전자는 깨어난 자리로, 차는 처음 자리로
            {
                if (Driven) { PlayerState.Fell(transform.position); Leave(true); }
                Park(); transform.SetPositionAndRotation(homeAt, homeTurn); body.position = homeAt; body.rotation = homeTurn;
            }
            if (!Driven) return;
            if (PlayerState.Down) { Leave(true); return; }
            if (!PlayerState.CanDrive) return;
            if (Keyboard.current != null && Keyboard.current.escapeKey.wasPressedThisFrame) Lock(false);
            else if (Mouse.current != null && Mouse.current.leftButton.wasPressedThisFrame) Lock(true);
            if (Cursor.lockState == CursorLockMode.Locked)
            {
                Vector2 look = mouse.ReadValue<Vector2>() * 0.1f + stick.ReadValue<Vector2>() * (150f * Time.deltaTime);
                yaw = Mathf.Clamp(yaw + look.x, -150f, 150f); pitch = Mathf.Clamp(pitch - look.y, -60f, 60f); cam.localRotation = Quaternion.Euler(pitch, yaw, 0f);
            }
            if (lamp.WasPressedThisFrame()) SetLamps(lamps.Length > 0 && !lamps[0].enabled);
            if (reach.WasPressedThisFrame()) ToggleArms();
            if (remote.WasPressedThisFrame()) RemoteRamp();
            if (exit.WasPressedThisFrame() && Time.time > boardedAt + 0.3f) { if (Mathf.Abs(Speed) > 1.5f) Say("멈춘 뒤에 내린다"); else Leave(); }
        }

        public void ToggleArms() { if (arms.Length > 0) armsOut = !armsOut; }

        public bool RemoteRamp()
        {
            if (ship == null || (ship.transform.position - transform.position).magnitude > RemoteRange) { Say("램프: 우주선이 너무 멀다"); return false; }
            if (!ship.DoorMoving) ship.ToggleDoor();
            return true;
        }

        // ---------- 달리기 ----------
        private void FixedUpdate()
        {
            if (body.isKinematic) // 램프 위에 세워 둔 차는 램프를 따라 움직인다
            {
                if (ship != null && ship.DoorMoving && (tie == null || !tie.activeSelf) && (ship.ramp.position - transform.position).sqrMagnitude < 200f) Wake();
                return;
            }
            float dt = Time.fixedDeltaTime; Vector3 want = Vector3.zero; bool stop = !Driven;
            if (Driven)
            {
                if (Command.HasValue) want = Command.Value;
                else if (!PlayerState.CanDrive) stop = true; // 창을 열면 멈춰 선다
                else { Vector2 m = Vector2.ClampMagnitude(move.ReadValue<Vector2>(), 1f); bool side = crab.IsPressed(); want = new Vector3(side ? 0f : m.x, m.y, side ? m.x : 0f); stop = brake.IsPressed(); }
            }
            if (stop) want = Vector3.zero;
            float go = want.y * (want.y < 0f ? 0.5f : 1f) * topSpeed, rate = acceleration * (stop || Mathf.Abs(go) < Mathf.Abs(speed.y) ? 2.5f : 1f);
            speed.y = Mathf.MoveTowards(speed.y, go, rate * dt); speed.x = Mathf.MoveTowards(speed.x, want.z * topSpeed * 0.3f, rate * dt);
            float turn = want.x * Mathf.Min(turnRate, 6f / Mathf.Max(0.1f, Mathf.Abs(speed.y)));
            if (speed.y < -0.3f) turn = -turn;
            spinRate = Mathf.MoveTowards(spinRate, turn, 3f * dt);

            int n = wheels.Length, down = 0; float share = body.mass / n, g = Physics.gravity.magnitude, k = share * g / travel, c = 1.2f * Mathf.Sqrt(k * share); Vector3 up = transform.up;
            foreach (var w in wheels)
            {
                const float probe = 0.18f, above = 0.5f;
                Vector3 top = transform.TransformPoint(w.rest) + up * (travel + above); float length = above + travel * 2f + radius - probe, near = float.MaxValue; RaycastHit best = default;
                int count = Physics.SphereCastNonAlloc(top, probe, -up, hits, length, ~0, QueryTriggerInteraction.Ignore);
                for (int i = 0; i < count; i++)
                    if (hits[i].distance > 0f && hits[i].distance < near && hits[i].rigidbody != body && !(hits[i].collider is CharacterController)) { best = hits[i]; near = hits[i].distance; }
                w.grounded = near < float.MaxValue;
                Vector3 flow = new Vector3(speed.x, 0f, speed.y) + Vector3.Cross(Vector3.up * spinRate, new Vector3(w.rest.x, 0f, w.rest.z)); // 이 바퀴가 내야 할 속도(차 기준)
                float gap = near - above + probe, hang = w.grounded ? Mathf.Clamp(gap - radius, 0f, travel * 2f) : travel * 2f;
                w.lift = Mathf.Lerp(w.lift, travel - hang, 0.5f); Turn(w, flow, dt);
                if (!w.grounded) continue;
                down++;
                Vector3 v = body.GetPointVelocity(best.point); float load = Mathf.Max(0f, k * (travel * 2f - hang) + k * 5f * Mathf.Max(0f, radius - gap) - c * Vector3.Dot(v, up));
                body.AddForceAtPosition(up * load, transform.TransformPoint(w.rest));
                Vector3 slip = Vector3.ProjectOnPlane(transform.TransformDirection(flow) - v, best.normal), pull = slip * (share * 0.45f / dt) - Vector3.ProjectOnPlane(Physics.gravity, best.normal) * share;
                body.AddForceAtPosition(Vector3.ClampMagnitude(pull, Mathf.Max(load, share * g * 0.5f) * 1.5f), best.point + up * (radius * 0.6f));
            }
            GroundedWheels = down;
            if (down < 2) body.AddTorque(Vector3.Cross(up, Vector3.up) * (body.mass * 6f)); // 뜬 동안 뒤집히지 않게 세운다
            bool rest = !Driven && down >= n - 1 && body.linearVelocity.sqrMagnitude < 0.01f && body.angularVelocity.sqrMagnitude < 0.01f && (ship == null || !ship.DoorMoving);
            still = rest ? still + dt : 0f; if (still > 1f) Park();
        }

        /// <summary>바퀴를 가야 할 쪽으로 돌리고 굴린다. 뒤로 가는 쪽이면 반대로 굴린다.</summary>
        private void Turn(Wheel w, Vector3 flow, float dt)
        {
            if (flow.sqrMagnitude < 0.01f) return;
            float a = Mathf.Atan2(flow.x, flow.z) * Mathf.Rad2Deg, sign = 1f;
            if (a > 90f) { a -= 180f; sign = -1f; } else if (a < -90f) { a += 180f; sign = -1f; }
            w.steer = Mathf.MoveTowards(w.steer, a, 220f * dt); w.angle = Mathf.Repeat(w.angle + sign * flow.magnitude / radius * Mathf.Rad2Deg * dt, 360f);
        }

        private void OnGUI()
        {
            if (!Driven || Event.current.type != EventType.Repaint) return;
            float s = Screen.height / 1080f; if (styledFor != Screen.height) { styledFor = Screen.height; style = new GUIStyle(GUI.skin.label) { fontSize = Mathf.RoundToInt(20 * s), alignment = TextAnchor.LowerCenter }; style.normal.textColor = new Color(1f, 1f, 1f, 0.85f); }
            int kmh = Mathf.RoundToInt(Mathf.Abs(Speed) * 3.6f); if (kmh != hintSpeed) { hintSpeed = kmh; hint = $"{displayName}   {kmh} km/h\nW/S 앞뒤 · A/D 돌기 · Shift+A/D 옆걸음 · L 전조등 · F 램프{(arms.Length > 0 ? " · R 작업 팔" : "")} · E 내리기"; }
            GUI.Label(new Rect(0, Screen.height - 90 * s, Screen.width, 75 * s), hint, style);
            if (Time.time < noticeUntil) GUI.Label(new Rect(0, Screen.height * 0.6f, Screen.width, 40 * s), notice, style);
        }
    }
}
