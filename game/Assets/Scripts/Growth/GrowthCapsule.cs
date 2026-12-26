using System;
using RPG.Creatures;
using RPG.Interaction;
using RPG.Player;
using RPG.UI;
using RPG.Weapons;
using UnityEngine;
using UnityEngine.InputSystem;
using UnityEngine.Rendering;
using UnityEngine.Rendering.Universal;
using UnityEngine.UIElements;

namespace RPG.Growth
{
    /// <summary>
    /// 거주 모듈의 시술 캡슐(SYS-0006). 바라보고 E: 들어가 서면 창이 열린다. 고르면 화면이 흐려지고 심장 소리가 난 뒤 효과가 붙는다. Esc나 '나가기'로 나온다.
    /// 안에 있는 동안은 조작이 멎고 다치지 않는다. 소리는 Cued를 듣는다. 물건의 앞은 +Z, 원점은 바닥.
    /// </summary>
    public class GrowthCapsule : MonoBehaviour, IInteractable
    {
        public enum Stage { Empty, Entering, Inside, Surgery, Leaving }
        public enum Cue { Enter, SurgeryStart, HeartBeat, SurgeryEnd, Leave, Lock, MotorLeft, MotorRight, Scan, Inject, Release }

        [Tooltip("서는 자리(발). 앞(+Z)을 본다")] public Transform seat;
        [Tooltip("닫히는 뚜껑. 없어도 된다")] public Transform lid;
        [Tooltip("열린 뚜껑의 각(도, 위 축)")] public float lidOpen = -105f;
        [Tooltip("시술 팔. 없으면 화면 연출만 한다")] public SurgeryArms arms;
        [Tooltip("등받이 양옆의 세로 등. 시술 때 한 번 짙어진다")] public Renderer[] strips = Array.Empty<Renderer>();
        [Tooltip("안을 비추는 작은 불")] public Light lamp;

        /// <summary>캡슐에 들어가기 전에 벗어야 하는 강화복. 강화복이 게임에 들어오면 입은 쪽이 Suit에 자신을 넣는다. 새 강화복은 폭이 1.26m라 안벽(1.1m)에 들어가지 않는다.</summary>
        public interface IPowerSuit
        {
            /// <summary>지금 입고 있는가.</summary>
            bool On { get; }
            /// <summary>곧바로 벗는다. 화면이 어두울 때 불린다. 벗지 못하면 false.</summary>
            bool TakeOff();
        }
        public static IPowerSuit Suit;
        private static bool Suited => Suit != null && Suit.On;

        /// <summary>연출 신호(무엇, 자리, 세기 0~1).</summary>
        public static event Action<Cue, Vector3, float> Cued;
        public Stage Now { get; private set; }
        public PlayerGrowth Guest { get; private set; }
        /// <summary>시술의 진행 0~1.</summary>
        public float Progress => Now == Stage.Surgery ? Mathf.Clamp01((Time.time - stageAt) / length) : 0f;

        private const float DoorSeconds = 1.1f;
        private static readonly int Emission = Shader.PropertyToID("_EmissionColor");
        private MaterialPropertyBlock paint;
        private Color stripColor;
        private float lampPower;
        private float stageAt, length, nextBeat, beat;
        private bool moved, wasInvulnerable, applied;
        private Func<bool> operation;
        private Vector3 backAt, eyeAt;
        private Quaternion backTurn;
        private int gunBefore;
        private Transform eye;
        private CharacterController body;
        private FirstPersonController look;
        private PlayerHealth health;
        private WeaponArsenal arsenal;
        private GrowthWindow window;
        private VisualElement black;
        private Volume blur;
        private VolumeProfile profile;
        private Vignette edge;
        private InputAction leave, skip;
        private VisualElement skipBox, skipBar;
        private float held, skipAt;
        private const float SkipSeconds = 0.8f, SkipFade = 0.3f;

        [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.SubsystemRegistration)]
        private static void ClearStatics() { Cued = null; Suit = null; }

        private void Awake() { leave = new InputAction("LeaveCapsule", InputActionType.Button, "<Keyboard>/escape"); leave.AddBinding("<Gamepad>/buttonEast"); skip = new InputAction("SkipSurgery", InputActionType.Button, "<Keyboard>/space"); skip.AddBinding("<Gamepad>/buttonEast"); Lid(1f); }
        private void OnDisable() { if (Now != Stage.Empty) Free(); }
        private void OnDestroy() { leave.Dispose(); skip.Dispose(); if (profile != null) Destroy(profile); }

        // ---------- 들어가고 나오기 ----------
        public string Prompt => Suited ? "시술 캡슐: 강화복을 벗어야 한다. 벗고 들어가기" : "시술 캡슐: 들어가기";
        public bool CanInteract => Now == Stage.Empty;
        public void Interact(Interactor interactor) { if (CanInteract && interactor.TryGetComponent(out PlayerGrowth g)) Enter(g); }

        public void Enter(PlayerGrowth g)
        {
            if (Now != Stage.Empty) return; Guest = g; body = g.GetComponent<CharacterController>(); look = g.GetComponent<FirstPersonController>(); health = g.GetComponent<PlayerHealth>(); arsenal = g.GetComponent<WeaponArsenal>(); eye = g.GetComponentInChildren<Camera>().transform;
            wasInvulnerable = health.Invulnerable; health.Invulnerable = true; if (look != null) look.enabled = false; gunBefore = arsenal != null ? arsenal.Index : -1; if (gunBefore >= 0) arsenal.EquipBare();
            if (black == null) Build(); UiFocus.Push(); RPG.Core.Save.Hold(this); moved = false; Go(Stage.Entering); Cued?.Invoke(Cue.Enter, transform.position, 1f);
        }

        /// <summary>나온다. 시술 중에는 끝날 때까지 기다린다.</summary>
        public void Leave() { if (Now != Stage.Inside) return; window.Show(false); leave.Disable(); moved = false; Go(Stage.Leaving); Cued?.Invoke(Cue.Leave, transform.position, 1f); }

        /// <summary>시술한다. act가 재료를 쓰고 효과를 붙이며, 가장 깊이 잠든 때 한 번 불린다.</summary>
        public void Operate(Func<bool> act, float seconds)
        {
            if (Now != Stage.Inside) return; operation = act; applied = false; length = Mathf.Max(0.5f, seconds); nextBeat = 0f; window.Show(false); if (Armed) { length = Mathf.Max(length, SurgeryArms.Seconds); played = 0f; if (arsenal != null) arsenal.View.Act(Offer, length); } held = 0f; skipAt = -1f; if (Guest.State.surgeries > 0) { skip.Enable(); Ui.Fill(skipBar, 0f); Ui.Show(skipBox, true); } Go(Stage.Surgery); Cued?.Invoke(Cue.SurgeryStart, eye.position, Armed ? 0f : 1f);
        }

        private void Go(Stage next) { Now = next; stageAt = Time.time; }

        private void Build()
        {
            var ui = new GameObject("CapsuleFade"); ui.transform.SetParent(transform, false); black = Ui.Box(Ui.Root(ui, 9), "capsule-fade"); black.pickingMode = PickingMode.Ignore; IStyle s = black.style; s.position = Position.Absolute; s.left = s.right = s.top = s.bottom = 0f; s.backgroundColor = Color.black; s.opacity = 0f; // 창(10) 바로 아래
            skipBox = Ui.Box(black.parent, "skip"); skipBox.pickingMode = PickingMode.Ignore; var b = skipBox.style; b.position = Position.Absolute; b.right = 48; b.bottom = 40; b.width = 260; Ui.Text(skipBox, "Space 길게: 건너뛰기", "text"); skipBar = Ui.Bar(skipBox); Ui.Show(skipBox, false);
            window = new GrowthWindow(this); blur = new GameObject("CapsuleBlur").AddComponent<Volume>(); blur.transform.SetParent(transform, false); blur.isGlobal = true; blur.priority = 20f; blur.weight = 0f; profile = ScriptableObject.CreateInstance<VolumeProfile>(); blur.sharedProfile = profile;
            var depth = profile.Add<DepthOfField>(); depth.mode.Override(DepthOfFieldMode.Gaussian); depth.active = !Armed; // 시술 팔이 있으면 흐리지 않고 보여 준다
            depth.gaussianStart.Override(0f); depth.gaussianEnd.Override(0.3f); depth.gaussianMaxRadius.Override(1.5f); depth.highQualitySampling.Override(true);
            edge = profile.Add<Vignette>(); edge.color.Override(Armed ? new Color(0.01f, 0.03f, 0.05f) : new Color(0.25f, 0.01f, 0.01f)); edge.intensity.Override(0.4f); edge.smoothness.Override(0.6f); profile.Add<ColorAdjustments>().saturation.Override(-55f);
        }

        private void Seat()
        {
            if (Suited && !Suit.TakeOff()) { Lid(1f); Free(); return; } // 벗지 못했으면 들어가지 않는다
            moved = true; Transform t = Guest.transform; backAt = t.position; backTurn = t.rotation; eyeAt = eye.localPosition; body.enabled = false; t.SetPositionAndRotation(seat.position, Quaternion.Euler(0f, seat.eulerAngles.y, 0f)); eye.localRotation = Quaternion.identity;
        }

        private void Unseat() { moved = true; eye.localPosition = eyeAt; Guest.transform.SetPositionAndRotation(backAt, backTurn); body.enabled = true; }

        /// <summary>모든 것을 되돌리고 놓아 준다. 도중에 캡슐이 꺼져도 플레이어가 갇히지 않는다.</summary>
        private void Free()
        {
            bool seated = Now == Stage.Inside || Now == Stage.Surgery || Now == Stage.Entering && moved || Now == Stage.Leaving && !moved; Now = Stage.Empty; operation = null; leave.Disable(); skip.Disable(); Ui.Show(skipBox, false); fadeIn = 0f; window.Show(false); black.style.opacity = 0f; if (blur != null) blur.weight = 0f; UiFocus.Pop(); RPG.Core.Save.Release(this); // 안에 앉은 자리가 저장되지 않게 붙들어 두었다
            if (Guest == null) return; if (seated) Unseat(); if (paint != null) Shine(0f); if (Armed) { arms.Rest(); StopOffer(); } health.Invulnerable = wasInvulnerable; if (look != null) look.enabled = true; if (gunBefore >= 0) arsenal.Equip(gunBefore); Guest = null;
        }

        // ---------- 프레임마다 ----------
        private void Update()
        {
            if (Now == Stage.Empty) return; if (Guest == null) { Free(); return; } float t = Time.time - stageAt;
            switch (Now)
            {
                case Stage.Entering: case Stage.Leaving: // 어두워진 동안 자리를 옮긴다
                    float k = t / DoorSeconds; black.style.opacity = Mathf.Clamp01(1.6f - Mathf.Abs(k * 2f - 1f) * 1.6f); Lid(Now == Stage.Entering ? 1f - k : k);
                    if (k >= 0.5f && !moved) { if (Now == Stage.Entering) Seat(); else Unseat(); if (Now == Stage.Empty) return; }
                    if (k < 1f) return; if (Now == Stage.Leaving) { Free(); return; }
                    Go(Stage.Inside); leave.Enable(); window.Show(true); break;
                case Stage.Inside: black.style.opacity = Mathf.Clamp01(1f - t / SkipFade) * fadeIn; if (leave.WasPressedThisFrame()) Leave(); break;
                case Stage.Surgery: TickSurgery(t); break;
            }
        }

        private float fadeIn;

        /// <summary>시술을 마친다. 건너뛰어도 효과는 똑같이 붙는다.</summary>
        private void Finish(bool cut)
        {
            Work(); fadeIn = cut ? 1f : 0f; skip.Disable(); Ui.Show(skipBox, false); if (paint != null) Shine(0f); if (Armed) { arms.Rest(); if (cut) StopOffer(); } Guest.State.surgeries++;
            blur.weight = 0f; black.style.opacity = fadeIn; eye.localPosition = eyeAt; eye.localRotation = Quaternion.identity; Go(Stage.Inside); window.Show(true); Cued?.Invoke(Cue.SurgeryEnd, eye.position, 1f);
        }
        private void Work() { if (applied) return; applied = true; Func<bool> act = operation; operation = null; window.Note(act != null && act() ? "" : "시술하지 못했다"); }

        private void TickSurgery(float t)
        {
            if (skipAt >= 0f) { float gone = Time.time - skipAt; black.style.opacity = Mathf.Max(black.style.opacity.value, Mathf.Clamp01(gone / SkipFade)); if (gone >= SkipFade) Finish(true); return; }
            if (skip.enabled) { held = skip.IsPressed() ? held + Time.unscaledDeltaTime : 0f; Ui.Fill(skipBar, held / SkipSeconds); if (held >= SkipSeconds) { skipAt = Time.time; return; } }
            float k = t / length, deep = Armed ? Mathf.SmoothStep(0f, 1f, Mathf.InverseLerp(0.40f, 0.49f, k)) * Mathf.SmoothStep(1f, 0f, Mathf.InverseLerp(0.56f, 0.72f, k)) : Mathf.SmoothStep(0f, 1f, Mathf.Clamp01(Mathf.Min(k, 1f - k) * 4f)); /* 팔이 있으면 다가오는 것을 보다가 닿을 때 잠들고, 접힐 때 깬다 */ Shine(k); beat = Mathf.MoveTowards(beat, 0f, Time.deltaTime * 2.5f);
            if (t >= nextBeat && k < 0.95f) { nextBeat = t + Mathf.Lerp(0.62f, 1.05f, Mathf.Sin(Mathf.Clamp01(k) * Mathf.PI)); beat = 1f; Cued?.Invoke(Cue.HeartBeat, eye.position, 1f - 0.4f * deep); } // 잠들수록 느려진다
            if (Armed) { float s = t / length * SurgeryArms.Seconds; blur.weight = 0.3f * deep; edge.intensity.value = 0.2f + 0.12f * beat; black.style.opacity = 0f; eye.localPosition = eyeAt + Vector3.up * (0.003f * beat); eye.localRotation = Quaternion.Euler(GazeAt(s), 0f, 0f); if (k >= 0.5f) Work(); if (k >= 1f) Finish(false); return; }
            blur.weight = deep; edge.intensity.value = 0.32f + 0.18f * beat; black.style.opacity = deep * 0.45f + beat * 0.08f * deep; eye.localPosition = eyeAt + Vector3.down * (0.05f * deep) + Vector3.up * (0.004f * beat); eye.localRotation = Quaternion.Euler(7f * deep, 0f, 1.5f * deep * Mathf.Sin(t * 1.3f));
            if (k >= 0.5f) Work();
            if (k >= 1f) Finish(false);
        }

        private bool Armed => arms != null;

        // ---------- 시술 팔이 있을 때의 연출 ----------
        /// <summary>두 아래팔을 앞에 내민다. 손목은 눈 기준(cm)이고 고개가 Gaze만큼 숙은 때의 자리다.</summary>
        private static readonly HandClip Offer = new HandClip("Surgery", SurgeryArms.Seconds).L(0f, "Rest").LE(1.45f, -16.5f, -11.5f, 40f, 16f, -14f, -48f, "Relax", true).LE(4.0f, -16.5f, -11.5f, 40f, 16f, -14f, -48f, "Relax", true).L(5.2f, "Rest").R(0f, "Rest").RE(1.5f, 16.5f, -12.5f, 39f, 16f, -14f, -48f, "Relax", true).RE(4.05f, 16.5f, -12.5f, 39f, 16f, -14f, -48f, "Relax", true).R(5.2f, "Rest");
        private const float Gaze = 31f;
        private float played;
        private void StopOffer() { if (arsenal != null && arsenal.View.Acting == Offer.name) arsenal.View.StopAct(); }

        /// <summary>고개가 천천히 아래팔로 내려갔다가 끝날 때 돌아온다.</summary>
        private static float GazeAt(float t) => Gaze * (Mathf.SmoothStep(0f, 1f, Mathf.InverseLerp(0.15f, 1.6f, t)) - Mathf.SmoothStep(0f, 1f, Mathf.InverseLerp(3.9f, 5.1f, t)));

        /// <summary>손 자세가 정해진 뒤에 시술 팔을 맞춘다.</summary>
        private void LateUpdate()
        {
            if (Now != Stage.Surgery || !Armed || Guest == null) return; ArmsRig rig = arsenal != null ? arsenal.View.Arms : null; float t = (Time.time - stageAt) / length * SurgeryArms.Seconds, along = Mathf.Lerp(0.95f, 0.68f, Mathf.InverseLerp(SurgeryArms.TouchAt, SurgeryArms.AwayAt, t));
            Vector3 l = Touch(rig != null ? rig.left : null, -1f, 0.84f), r = Touch(rig != null ? rig.right : null, 1f, along); arms.Tick(t, l, r, Time.deltaTime);
            if (arms.left.speed > 0.03f) Cued?.Invoke(Cue.MotorLeft, arms.left.fore.position, arms.left.speed); if (arms.right.speed > 0.03f) Cued?.Invoke(Cue.MotorRight, arms.right.fore.position, arms.right.speed);
            if (Past(0.12f, t)) Cued?.Invoke(Cue.Lock, transform.TransformPoint(-0.45f, 2f, -0.3f), 1f); if (Past(0.26f, t)) Cued?.Invoke(Cue.Lock, transform.TransformPoint(0.45f, 2f, -0.3f), 0.9f); if (Past(SurgeryArms.LightAt, t)) Cued?.Invoke(Cue.Scan, r, 1f);
            foreach (float at in SurgeryArms.Shots) if (Past(at, t)) { Cued?.Invoke(Cue.Inject, l, 0.8f); if (rig != null) arsenal.View.Jolt(new Vector3(0f, -0.035f, 0f), Vector3.zero); }
            if (Past(SurgeryArms.AwayAt, t)) Cued?.Invoke(Cue.Release, l, 1f); if (Past(SurgeryArms.HomeAt, t)) Cued?.Invoke(Cue.Lock, transform.TransformPoint(0f, 2f, -0.3f), 0.8f); played = t;
        }
        private bool Past(float at, float t) => played < at && t >= at;

        /// <summary>아래팔 윗면의 닿을 자리. along = 팔꿈치 0, 손목 1.</summary>
        private Vector3 Touch(ArmsRig.Side s, float side, float along)
        {
            if (s == null || !s.lower.gameObject.activeInHierarchy) return transform.TransformPoint(side * 0.2f, 1.56f, 0.18f); Vector3 a = s.lower.position, b = s.hand.position, d = (b - a).normalized; return Vector3.Lerp(a, b, along) + Vector3.ProjectOnPlane(Vector3.up, d).normalized * Skin;
        }
        /// <summary>아래팔 가운데에서 옷 겉까지(m).</summary>
        private const float Skin = 0.055f;

        /// <summary>안의 등: 팔이 닿을 때 한 번 짙어졌다가 돌아온다. k = 시술의 진행.</summary>
        private void Shine(float k)
        {
            float up = 1f + 1.6f * Mathf.SmoothStep(0f, 1f, Mathf.InverseLerp(0.31f, 0.50f, k)) * Mathf.SmoothStep(1f, 0f, Mathf.InverseLerp(0.60f, 0.85f, k));
            if (paint == null) { paint = new MaterialPropertyBlock(); if (strips.Length > 0) stripColor = strips[0].sharedMaterial.GetColor(Emission); if (lamp != null) lampPower = lamp.intensity; }
            paint.SetColor(Emission, stripColor * up); foreach (Renderer r in strips) r.SetPropertyBlock(up > 1f ? paint : null); if (lamp != null) lamp.intensity = lampPower * Mathf.Lerp(1f, up, 0.3f);
        }

        private void Lid(float open) { if (lid != null) lid.localRotation = Quaternion.Euler(0f, lidOpen * Mathf.SmoothStep(0f, 1f, open), 0f); }

        /// <summary>검사용: 창.</summary>
        public GrowthWindow Window => window;
    }
}
