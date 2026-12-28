using System;
using RPG.Core;
using RPG.Creatures;
using RPG.Interaction;
using RPG.Player;
using RPG.UI;
using RPG.Weapons;
using RPG.World;
using UnityEngine;
using UnityEngine.InputSystem;
using UnityEngine.Rendering;
using UnityEngine.Rendering.Universal;
using UnityEngine.UIElements;

namespace RPG.Story
{
    /// <summary>
    /// 오프닝(STY-0005)의 앞부분: 함교 좌석에서 겪는 불시착 → 암전 → 바닥에서 깨어남 → 비틀거리며 조작이 돌아옴.
    /// 그 뒤(계기판, 황무지, 점검, 거주 모듈)는 Resources/Story/opening.json의 목표가 이끌고, 여기서는 그 일에 맞춰 모듈을 분리하고 첫 저장을 한다.
    /// Space(게임패드 오른쪽 버튼)를 길게 누르면 건너뛴다. 불러온 게임에서는 나오지 않는다.
    /// </summary>
    public class Opening : MonoBehaviour
    {
        public enum Stage { Idle, Crash, Dark, Wake, Steady, Done }

        public ShipController ship;
        public FirstPersonController player;
        [Tooltip("불시착 때 눈이 있는 자리(함교 좌석). +Z가 창 쪽")] public Transform seat;
        [Tooltip("계기판에서 튀는 불꽃")] public ParticleSystem[] sparks;
        [Tooltip("창 바로 바깥을 두르는 상자(배 안 좌표). 그 안쪽에 창밖을 그린다")] public Bounds windows;
        [Tooltip("충격에 깜빡이는 함교 등")] public Light[] lamps;
        [Tooltip("끄면 오프닝 없이 시작한다")] public bool play = true;

        public const float CrashSeconds = 12.7f, DarkSeconds = 3.2f, WakeSeconds = 9f, SteadySeconds = 8f, HazeSeconds = 2.5f, SkipSeconds = 0.8f;
        private const float Contact = CrashView.Contact; // 땅에 닿는 순간
        private static readonly (float at, float power)[] Hits = { (1.6f, 0.3f), (3.7f, 0.7f), (5.1f, 0.35f), (6.4f, 0.5f), (8.1f, 0.3f), (10.2f, 0.4f), (11.3f, 0.65f), (Contact, 2f) };
        // 깨어남: 눈꺼풀, 눈높이(m), 고개 기울기(도), 고개 숙임(도)
        private static readonly AnimationCurve Lids = Curve(0, 0, 0.9f, 0.22f, 1.3f, 0, 2.4f, 0.5f, 2.8f, 0.08f, 3.9f, 0.8f, 4.2f, 0.55f, 5f, 1);
        private static readonly AnimationCurve Height = Curve(0, 0.28f, 3.6f, 0.3f, 5.2f, 0.95f, 6.6f, 0.9f, 8.4f, 1.68f, 9f, 1.65f);
        private static readonly AnimationCurve Roll = Curve(0, 62, 3.4f, 58, 5.2f, 12, 6.4f, 16, 8f, -5, 9f, 0);
        private static readonly AnimationCurve Nod = Curve(0, 8, 3.6f, 4, 5.2f, 38, 6.4f, 30, 8f, 0, 9f, 0);

        private float clock, held, kick, sway; private int nextHit;
        private Transform eye; private Vector3 eyeHome; private Interactor hands; private WeaponArsenal arms; private Camera cam; private InputAction skip;
        private AudioSource rumble, alarm, once; private Volume blur; private DepthOfField soft; private Vignette rim; private ChromaticAberration split; private float[] lampPower;
        private VisualElement top, bottom, skipBar, skipBox;
        private bool dressed;
        /// <summary>불시착 동안의 창밖. 연출이 끝나면 없다.</summary>
        public CrashView View { get; private set; }

        public Stage Now { get; private set; }

        private static AnimationCurve Curve(params float[] v) { var k = new Keyframe[v.Length / 2]; for (int i = 0; i < k.Length; i++) k[i] = new Keyframe(v[i * 2], v[i * 2 + 1], 0f, 0f); return new AnimationCurve(k); } // 기울기 0: 넘치지 않는다

        private void Awake() { StoryEvents.Raised += Heard; }
        private void OnDestroy() { StoryEvents.Raised -= Heard; if (Now != Stage.Idle && Now != Stage.Done) { PlayerFeel.Move = PlayerFeel.Look = 1f; Undress(); Save.Release(this); } skip?.Dispose(); if (blur != null) Destroy(blur.profile); }

        /// <summary>목표와 대사가 정한 때에 배를 움직이고 저장한다.</summary>
        private void Heard(string id, int n)
        {
            if (n != 1) return;
            if (id == "said.opening.protocol" && ship != null) ship.StartDeploy();
            else if (id == "opening.done") Save.Auto();
        }

        private void Start() { if (play && !Save.Restoring && player != null) Begin(); }

        private void Begin()
        {
            Save.Hold(this); cam = player.GetComponentInChildren<Camera>(); eye = cam.transform; eyeHome = eye.localPosition; hands = player.GetComponent<Interactor>(); if (hands != null) hands.enabled = false;
            if (PlayerHealth.I != null) PlayerHealth.I.Invulnerable = true;
            arms = player.GetComponent<WeaponArsenal>(); if (arms != null) arms.Show(false); RPG.FirstPerson.BodySuit.Set(false); /* 점프슈트 차림으로 깨어난다(IDEA-0073). 우주복은 탈의실에 걸려 있다 */ // 좌석과 바닥에서는 손이 어색하다. 몸이 다 돌아오면 보인다
            PlayerFeel.Move = PlayerFeel.Look = 0f; lampPower = Array.ConvertAll(lamps, l => l.intensity);
            skip = new InputAction("SkipOpening", InputActionType.Button, "<Keyboard>/space"); skip.AddBinding("<Gamepad>/buttonEast"); skip.Enable();
            rumble = Sound("rumble", true); alarm = Sound("alarm", true); once = Sound(null, false); rumble.Play();
            MakeBlur(); MakeScreen(); Dress(); Now = Stage.Crash; clock = 0f; nextHit = 0; Cover(0f);
        }

        private static float Loud => GameSettings.Volume(SoundGroup.Effects);
        private AudioSource Sound(string clip, bool loop) { var a = gameObject.AddComponent<AudioSource>(); a.playOnAwake = false; a.loop = loop; a.spatialBlend = 0f; a.volume = loop ? 0f : Loud; if (clip != null) a.clip = StorySounds.Clip(clip); return a; }

        // ---------- 진행 ----------
        private void Update()
        {
            if (Now == Stage.Idle || Now == Stage.Done) return;
            float dt = Time.deltaTime; clock += dt; kick = Mathf.MoveTowards(kick, 0f, dt * (0.6f + kick * 2.2f));
            if (Now != Stage.Steady) { held = skip.IsPressed() && !UiFocus.Busy ? held + Time.unscaledDeltaTime : 0f; if (skipBar != null) Ui.Fill(skipBar, held / SkipSeconds); if (held >= SkipSeconds) { Skip(); return; } }
            switch (Now)
            {
                case Stage.Crash:
                    once.volume = Loud; rumble.volume = Shake() * 0.75f * Loud; alarm.volume = Mathf.MoveTowards(alarm.volume, clock > 2f ? 0.22f * Loud : 0f, dt); if (clock > 2f && !alarm.isPlaying) alarm.Play();
                    while (nextHit < Hits.Length && clock >= Hits[nextHit].at) Hit(Hits[nextHit++].power);
                    float dim = Mathf.Clamp01(kick) * 0.9f; for (int i = 0; i < lamps.Length; i++) lamps[i].intensity = lampPower[i] * (1f - dim * (Mathf.PerlinNoise(clock * 17f, i * 7f) > 0.42f ? 1f : 0.2f)) * (Mathf.PerlinNoise(clock * 5.5f, i * 3f + 20f) > 0.70f ? 0.25f : 1f); // 충격이 없어도 이따금 깜박인다
                    Cover(clock < Contact + 0.12f ? Mathf.Clamp01(clock / 0.9f) : Mathf.Clamp01(1f - (clock - Contact - 0.12f) / 0.18f)); /* 닿는 순간 불꽃이 튀고 곧 캄캄하다 */ blur.weight = 0.25f + 0.3f * Mathf.Clamp01(kick);
                    if (clock < CrashSeconds) break;
                    Cover(0f); rumble.Stop(); alarm.volume = 0f; once.PlayOneShot(StorySounds.Clip("ring")); Undress(); Go(Stage.Dark); break;
                case Stage.Dark:
                    if (clock < DarkSeconds) break;
                    blur.weight = 1f; Haze(1f, true); Dialogue.Play("opening.wake"); Go(Stage.Wake); break;
                case Stage.Wake:
                    Cover(Lids.Evaluate(clock)); Settle(dt); Haze(1f - Mathf.SmoothStep(0f, 1f - Leftover, clock / WakeSeconds), true);
                    if (clock < WakeSeconds) break;
                    if (hands != null) hands.enabled = true; ShowSkip(false); Go(Stage.Steady); StoryEvents.Raise("opening.awake"); break;
                case Stage.Steady:
                    float t = clock / SteadySeconds; Settle(dt); Haze(Leftover * (1f - clock / HazeSeconds), false); PlayerFeel.Look = Mathf.SmoothStep(0.12f, 1f, t * 1.7f); PlayerFeel.Move = Mathf.SmoothStep(0f, 1f, (t - 0.1f) / 0.9f); // 시선이 먼저, 걸음이 나중
                    if (clock >= SteadySeconds || eye.parent != player.transform) End(); break;
            }
        }

        private void Go(Stage next) { Now = next; clock = 0f; }
        private void Settle(float dt) { if (alarm.isPlaying) { alarm.volume = Mathf.MoveTowards(alarm.volume, StoryEvents.Has("said.opening.wake") ? 0f : 0.07f * Loud, dt * 0.1f); if (alarm.volume <= 0f && StoryEvents.Has("said.opening.wake")) alarm.Stop(); } } // 말이 들리게 경보를 낮춘다

        private void Hit(float power)
        {
            kick = Mathf.Max(kick, power); once.PlayOneShot(StorySounds.Clip("impact"), Mathf.Clamp01(0.35f + power * 0.4f));
            for (int i = 0; i < sparks.Length; i++) if ((nextHit + i) % 2 == 0 || power > 1f) sparks[i].Emit(Mathf.RoundToInt(20f + 45f * power));
        }

        /// <summary>불시착 동안의 떨림: 불길 속에서는 잘게 자라고, 구름에서는 덜컹거리고, 구름 밑에서는 잠잠하다 다시 자라며, 닿을 때 가장 크다.</summary>
        private float Shake()
        {
            float buffet = Mathf.PerlinNoise(clock * 1.7f, 60f); // 구름 속에서는 덜컹거림이 몰려왔다 빠진다
            if (clock < CrashView.Peel) return Mathf.Lerp(0.30f, 0.62f, clock / CrashView.Peel); if (clock < CrashView.Below) return Mathf.Lerp(0.18f, 0.85f, buffet); return clock < Contact ? Mathf.Lerp(0.22f, 0.7f, Mathf.InverseLerp(CrashView.Below, Contact, clock)) : 1.5f;
        }

        /// <summary>연출이 끝난 자리로 바로 간다.</summary>
        public void Skip()
        {
            if (Now == Stage.Idle || Now == Stage.Done || Now == Stage.Steady) return;
            Undress(); rumble.Stop(); once.Stop(); alarm.Stop(); Cover(1f); if (hands != null) hands.enabled = true; Dialogue.Play("opening.wake"); End(); StoryEvents.Raise("opening.awake");
        }

        private void End()
        {
            Now = Stage.Done; PlayerFeel.Move = PlayerFeel.Look = 1f; if (eye.parent == player.transform) { eye.localPosition = eyeHome; Vector3 e = eye.localEulerAngles; eye.localRotation = Quaternion.Euler(e.x, 0f, 0f); }
            for (int i = 0; i < lamps.Length; i++) lamps[i].intensity = lampPower[i];
            if (PlayerHealth.I != null) PlayerHealth.I.Invulnerable = false; if (arms != null) arms.Show(true);
            if (blur != null) blur.gameObject.SetActive(false); if (top != null) { Ui.Show(top, false); Ui.Show(bottom, false); } ShowSkip(false); skip.Disable(); alarm.Stop(); Save.Release(this);
        }

        // ---------- 눈 ----------
        private void LateUpdate()
        {
            if (Now == Stage.Idle || Now == Stage.Done || eye.parent != player.transform) return;
            float s = PlayerFeel.Shake;
            if (Now == Stage.Crash)
            {
                float a = (Shake() + kick * 0.9f) * s, f = clock * 11f; float N(float row) => Mathf.PerlinNoise(f, row) * 2f - 1f;
                float lean = Mathf.Sin(clock * 0.55f) * 7f * Mathf.Clamp01(clock / 3f) * s; // 배가 기우뚱한다
                eye.SetPositionAndRotation(seat.TransformPoint(new Vector3(N(1.5f) * 0.035f, N(8.5f) * 0.045f, N(15.5f) * 0.03f + kick * 0.06f * s) * a), seat.rotation * Quaternion.Euler(N(22.5f) * 1.7f * a + kick * 5f * s, N(29.5f) * 1.5f * a, N(36.5f) * 2f * a + lean)); if (View != null) View.Step(clock, Mathf.Clamp01(kick)); return;
            }
            if (Now == Stage.Dark) { eye.localPosition = new Vector3(eyeHome.x, Height.Evaluate(0f), eyeHome.z); eye.localRotation = Quaternion.Euler(Nod.Evaluate(0f), 0f, Roll.Evaluate(0f)); return; }
            // 비틀거림: 잦아드는 느린 흔들림
            float left = Now == Stage.Wake ? Mathf.Clamp01((clock - 5f) / 2f) : 1f - clock / SteadySeconds; sway += Time.deltaTime; float side = (Mathf.Sin(sway * 1.35f) + 0.5f * Mathf.Sin(sway * 2.3f + 1f)) * left * s;
            float up = Now == Stage.Wake ? Height.Evaluate(clock) : eyeHome.y; eye.localPosition = new Vector3(eyeHome.x + side * 0.05f, up - Mathf.Abs(side) * 0.03f, eyeHome.z);
            float roll = (Now == Stage.Wake ? Roll.Evaluate(clock) : 0f) + side * 3.2f, nod = Now == Stage.Wake ? Nod.Evaluate(clock) : 0f;
            // 깨어나는 동안은 고개를 정해 주고, 시선이 돌아온 뒤에는 보는 쪽에 기울기만 더한다(더해도 쌓이지 않는다)
            eye.localRotation = Quaternion.Euler(Now == Stage.Wake ? nod : eye.localEulerAngles.x, 0f, roll);
        }

        // ---------- 창밖과 화면 ----------
        /// <summary>불시착 동안 창밖을 바꾼다. 배는 이미 땅에 서 있다.</summary>
        private void Dress()
        {
            dressed = true; View = CrashView.Make(cam, seat, ship.transform, seat.parent, windows);
        }

        private void Undress()
        {
            if (!dressed) return; dressed = false; if (View != null) { View.gameObject.SetActive(false); Destroy(View.gameObject); View = null; }
            for (int i = 0; i < lamps.Length; i++) if (lamps[i] != null) lamps[i].intensity = lampPower[i];
        }

        private const float Leftover = 0.2f; // 조작이 돌아오는 순간 남은 흐림
        /// <summary>지금 눈이 흐린 정도 0~1(점검용).</summary>
        public float Blurred { get; private set; }
        /// <summary>눈의 흐림. 무게를 줄이면 초점 흐림이 끝까지 켜져 있다가 툭 꺼지므로, 흐려지는 거리를 멀리 밀어 가까운 것부터 또렷해지게 한다. tint는 색 갈라짐.</summary>
        private void Haze(float k, bool tint)
        {
            Blurred = k = Mathf.Clamp01(k); float clear = 1f - k; soft.active = k > 0.01f; soft.gaussianStart.value = 60f * clear * clear * clear; soft.gaussianEnd.value = 0.6f + 120f * clear * clear;
            rim.intensity.value = 0.5f * k; split.active = tint; split.intensity.value = 0.35f * k;
        }

        private void MakeBlur()
        {
            blur = new GameObject("Opening Blur").AddComponent<Volume>(); blur.transform.SetParent(transform, false); blur.isGlobal = true; blur.priority = 50f; blur.weight = 0f; var p = blur.profile = ScriptableObject.CreateInstance<VolumeProfile>();
            var d = p.Add<DepthOfField>(); d.mode.Override(DepthOfFieldMode.Gaussian); d.gaussianStart.Override(0f); d.gaussianEnd.Override(0.6f); d.gaussianMaxRadius.Override(1.5f);
            var v = p.Add<Vignette>(); v.intensity.Override(0.5f); v.smoothness.Override(0.6f); var c = p.Add<ChromaticAberration>(); c.intensity.Override(0.7f); soft = d; rim = v; split = c;
        }

        private void MakeScreen()
        {
            if (Resources.Load<PanelSettings>("UI/Panel") == null) { Debug.LogWarning("[Story] UI/Panel이 없어 눈꺼풀과 건너뛰기 안내를 그리지 못한다"); return; }
            var root = Ui.Root(gameObject, 25); top = Lid(root, true); bottom = Lid(root, false);
            skipBox = Ui.Box(root, "skip"); skipBox.pickingMode = PickingMode.Ignore; var st = skipBox.style; st.position = Position.Absolute; st.right = 48; st.bottom = 40; st.width = 260; Ui.Text(skipBox, "Space 길게: 건너뛰기", "text"); skipBar = Ui.Bar(skipBox);
        }

        private static VisualElement Lid(VisualElement root, bool upper)
        {
            var e = Ui.Box(root, "lid"); e.pickingMode = PickingMode.Ignore; var s = e.style; s.position = Position.Absolute; s.left = 0; s.right = 0; s.backgroundColor = Color.black; if (upper) s.top = 0; else s.bottom = 0; return e;
        }

        /// <summary>눈이 열린 정도: 0 = 캄캄함, 1 = 다 뜸.</summary>
        private void Cover(float open) { if (top != null) top.style.height = bottom.style.height = Length.Percent(open >= 1f ? 0f : 50.5f * (1f - open)); }
        private void ShowSkip(bool on) { if (skipBox != null) Ui.Show(skipBox, on); }
    }
}
