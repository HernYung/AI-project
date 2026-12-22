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
        public enum Cue { Enter, SurgeryStart, HeartBeat, SurgeryEnd, Leave }

        [Tooltip("서는 자리(발). 앞(+Z)을 본다")] public Transform seat;
        [Tooltip("닫히는 뚜껑. 없어도 된다")] public Transform lid;
        [Tooltip("열린 뚜껑의 각(도, 위 축)")] public float lidOpen = -105f;

        /// <summary>연출 신호(무엇, 자리, 세기 0~1).</summary>
        public static event Action<Cue, Vector3, float> Cued;
        public Stage Now { get; private set; }
        public PlayerGrowth Guest { get; private set; }
        /// <summary>시술의 진행 0~1.</summary>
        public float Progress => Now == Stage.Surgery ? Mathf.Clamp01((Time.time - stageAt) / length) : 0f;

        private const float DoorSeconds = 1.1f;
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
        private InputAction leave;

        [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.SubsystemRegistration)]
        private static void ClearStatics() => Cued = null;

        private void Awake() { leave = new InputAction("LeaveCapsule", InputActionType.Button, "<Keyboard>/escape"); leave.AddBinding("<Gamepad>/buttonEast"); Lid(1f); }
        private void OnDisable() { if (Now != Stage.Empty) Free(); }
        private void OnDestroy() { leave.Dispose(); if (profile != null) Destroy(profile); }

        // ---------- 들어가고 나오기 ----------
        public string Prompt => "시술 캡슐: 들어가기";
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
            if (Now != Stage.Inside) return; operation = act; applied = false; length = Mathf.Max(0.5f, seconds); nextBeat = 0f; window.Show(false); Go(Stage.Surgery); Cued?.Invoke(Cue.SurgeryStart, eye.position, 1f);
        }

        private void Go(Stage next) { Now = next; stageAt = Time.time; }

        private void Build()
        {
            var ui = new GameObject("CapsuleFade"); ui.transform.SetParent(transform, false); black = Ui.Box(Ui.Root(ui, 9), "capsule-fade"); black.pickingMode = PickingMode.Ignore; IStyle s = black.style; s.position = Position.Absolute; s.left = s.right = s.top = s.bottom = 0f; s.backgroundColor = Color.black; s.opacity = 0f; // 창(10) 바로 아래
            window = new GrowthWindow(this); blur = new GameObject("CapsuleBlur").AddComponent<Volume>(); blur.transform.SetParent(transform, false); blur.isGlobal = true; blur.priority = 20f; blur.weight = 0f; profile = ScriptableObject.CreateInstance<VolumeProfile>(); blur.sharedProfile = profile;
            var depth = profile.Add<DepthOfField>(); depth.mode.Override(DepthOfFieldMode.Gaussian); depth.gaussianStart.Override(0f); depth.gaussianEnd.Override(0.3f); depth.gaussianMaxRadius.Override(1.5f); depth.highQualitySampling.Override(true);
            edge = profile.Add<Vignette>(); edge.color.Override(new Color(0.25f, 0.01f, 0.01f)); edge.intensity.Override(0.4f); edge.smoothness.Override(0.6f); profile.Add<ColorAdjustments>().saturation.Override(-55f);
        }

        private void Seat()
        {
            moved = true; Transform t = Guest.transform; backAt = t.position; backTurn = t.rotation; eyeAt = eye.localPosition; body.enabled = false; t.SetPositionAndRotation(seat.position, Quaternion.Euler(0f, seat.eulerAngles.y, 0f)); eye.localRotation = Quaternion.identity;
        }

        private void Unseat() { moved = true; eye.localPosition = eyeAt; Guest.transform.SetPositionAndRotation(backAt, backTurn); body.enabled = true; }

        /// <summary>모든 것을 되돌리고 놓아 준다. 도중에 캡슐이 꺼져도 플레이어가 갇히지 않는다.</summary>
        private void Free()
        {
            bool seated = Now == Stage.Inside || Now == Stage.Surgery || Now == Stage.Entering && moved || Now == Stage.Leaving && !moved; Now = Stage.Empty; operation = null; leave.Disable(); window.Show(false); black.style.opacity = 0f; if (blur != null) blur.weight = 0f; UiFocus.Pop(); RPG.Core.Save.Release(this); // 안에 앉은 자리가 저장되지 않게 붙들어 두었다
            if (Guest == null) return; if (seated) Unseat(); health.Invulnerable = wasInvulnerable; if (look != null) look.enabled = true; if (gunBefore >= 0) arsenal.Equip(gunBefore); Guest = null;
        }

        // ---------- 프레임마다 ----------
        private void Update()
        {
            if (Now == Stage.Empty) return; if (Guest == null) { Free(); return; } float t = Time.time - stageAt;
            switch (Now)
            {
                case Stage.Entering: case Stage.Leaving: // 어두워진 동안 자리를 옮긴다
                    float k = t / DoorSeconds; black.style.opacity = Mathf.Clamp01(1.6f - Mathf.Abs(k * 2f - 1f) * 1.6f); Lid(Now == Stage.Entering ? 1f - k : k);
                    if (k >= 0.5f && !moved) { if (Now == Stage.Entering) Seat(); else Unseat(); }
                    if (k < 1f) return; if (Now == Stage.Leaving) { Free(); return; }
                    Go(Stage.Inside); leave.Enable(); window.Show(true); break;
                case Stage.Inside: if (leave.WasPressedThisFrame()) Leave(); break;
                case Stage.Surgery: TickSurgery(t); break;
            }
        }

        private void TickSurgery(float t)
        {
            float k = t / length, deep = Mathf.SmoothStep(0f, 1f, Mathf.Clamp01(Mathf.Min(k, 1f - k) * 4f)); beat = Mathf.MoveTowards(beat, 0f, Time.deltaTime * 2.5f);
            if (t >= nextBeat && k < 0.95f) { nextBeat = t + Mathf.Lerp(0.62f, 1.05f, Mathf.Sin(Mathf.Clamp01(k) * Mathf.PI)); beat = 1f; Cued?.Invoke(Cue.HeartBeat, eye.position, 1f - 0.4f * deep); } // 잠들수록 느려진다
            blur.weight = deep; edge.intensity.value = 0.32f + 0.18f * beat; black.style.opacity = deep * 0.45f + beat * 0.08f * deep; eye.localPosition = eyeAt + Vector3.down * (0.05f * deep) + Vector3.up * (0.004f * beat); eye.localRotation = Quaternion.Euler(7f * deep, 0f, 1.5f * deep * Mathf.Sin(t * 1.3f));
            if (!applied && k >= 0.5f) { applied = true; Func<bool> act = operation; operation = null; window.Note(act != null && act() ? "" : "시술하지 못했다"); }
            if (k < 1f) return; blur.weight = 0f; black.style.opacity = 0f; eye.localPosition = eyeAt; eye.localRotation = Quaternion.identity; Go(Stage.Inside); window.Show(true); Cued?.Invoke(Cue.SurgeryEnd, eye.position, 1f);
        }

        private void Lid(float open) { if (lid != null) lid.localRotation = Quaternion.Euler(0f, lidOpen * Mathf.SmoothStep(0f, 1f, open), 0f); }

        /// <summary>검사용: 창.</summary>
        public GrowthWindow Window => window;
    }
}
