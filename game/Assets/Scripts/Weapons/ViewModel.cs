using System;
using UnityEngine;
using Random = UnityEngine.Random;

namespace RPG.Weapons
{
    /// <summary>
    /// 1인칭 화면의 손과 든 물건. 카메라 자식으로 들고, 걷기·달리기·점프·착지·시점 관성·숨·반동·조준을 겹친 자리에 손동작(HandClip)을 더한다.
    /// 순서: 물건 자리 → 움직이는 부품과 소품 → 그 위의 잡는 자리에 두 손(ArmsRig가 팔을 잇는다). 조준하면 P_Sight가 눈에 온다.
    /// 총은 WeaponArsenal이, 도구·근접 무기·맨손은 SetItem·SetBare로 들리고 Act("Primary") 같은 이름으로 움직인다.
    /// </summary>
    public class ViewModel : MonoBehaviour
    {
        [Tooltip("비워 두면 자식 Camera를 찾는다")] [SerializeField] private Camera cam;
        [Tooltip("팔 프리팹(ArmsRig). 없으면 무기만 보인다.")] [SerializeField] private GameObject armsPrefab;

        public Transform Eye { get; private set; }
        public Transform Mount { get; private set; }
        public ArmsRig Arms => arms;
        /// <summary>조준 정도 0~1(부드럽게).</summary>
        public float Aiming { get; private set; }
        /// <summary>조준경 화면을 덮을 정도 0~1.</summary>
        public float Scope { get; private set; }
        /// <summary>지금 하는 동작의 이름(없으면 null).</summary>
        public string Acting => act?.name;
        /// <summary>든 물건 갈래를 뺀 지금 동작: Block, Inspect …</summary>
        public string ActingKind => act?.kind;
        /// <summary>끝없이 도는 동작(뚫기, 자르기)인가. StopAct을 부를 때까지 이어진다.</summary>
        public bool ActLoops => act != null && act.loop;
        /// <summary>동작 갈래: 든 물건의 Handholds.style, 맨손은 "Bare".</summary>
        public string Style { get; private set; } = "Bare";
        /// <summary>동작의 박자(탄창 빠짐, 맞음, 놓음 등)가 지날 때 이름을 알린다.</summary>
        public event Action<string> Beat;

        private const float FadeSeconds = 0.13f;
        /// <summary>손 하나의 결과(눈 기준).</summary>
        private sealed class Hand { public Vector3 pos; public Quaternion rot = Quaternion.identity; public Quaternion[] fingers = new Quaternion[15]; public void Copy(Hand h) { pos = h.pos; rot = h.rot; Array.Copy(h.fingers, fingers, fingers.Length); } }

        private ArmsRig arms;
        private Gun gun;
        private Handholds holds;
        private WeaponModel model;
        private Transform root;
        private Vector3 sight, hold, holdTurn;
        private float aimLinear, phase, stride, sprint, air, tired, clock;
        private static float baseFov => RPG.Core.GameSettings.Now.fov;
        private bool wasGrounded = true;
        private float fallSpeed;
        private Vector2 sway, kickTarget, kick; // 도: x 좌우, y 위아래
        private float push, pushTarget, twist;
        private Quaternion clean, written, lastView;
        private Vector3 bump, bumpSpeed, tilt, tiltSpeed; // 충격을 받는 용수철: 자리(m)와 각(도)

        private HandClip act, shown; // act = 따로 시킨 동작, shown = 이번 프레임에 보인 동작
        private float actAt, actRate = 1f, shownAt, fade; private bool posed;
        private readonly Hand right = new Hand(), left = new Hand(), oldRight = new Hand(), oldLeft = new Hand();
        private Vector3 clipPos, oldPos; private Quaternion clipTurn = Quaternion.identity, oldTurn = Quaternion.identity;
        private string propId; private GameObject prop; private Handholds propHolds; private WeaponModel.Part pin; private Vector3 propPos; private Quaternion propTurn = Quaternion.identity;
        private Vector3 at; private Quaternion turn = Quaternion.identity; // 물건 뿌리(눈 기준)

        public void Configure(Camera c, GameObject armsAsset) { cam = c; armsPrefab = armsAsset; }

        public void Prepare()
        {
            if (Mount != null) return; if (cam == null) cam = GetComponentInChildren<Camera>(); Eye = cam.transform; clean = written = Eye.localRotation; lastView = Eye.rotation;
            Near = new GameObject("ViewNear").transform; Near.SetParent(Eye, false); Mount = new GameObject("WeaponMount").transform; Mount.SetParent(Near, false);
            if (armsPrefab != null) { arms = Instantiate(armsPrefab, Near, false).GetComponent<ArmsRig>(); arms.Prepare(Eye); }
        }

        private Renderer[] sleeves; private readonly System.Collections.Generic.Dictionary<GameObject, GameObject> skins = new System.Collections.Generic.Dictionary<GameObject, GameObject>();
        /// <summary>우주복 팔과 맨팔을 바꾼다. 맨팔 모델은 뼈 이름이 같아, 메시를 지금 팔의 뼈에 묶는다. 자료가 없으면 우주복 팔 그대로다.</summary>
        private bool bulky; private static readonly Vector3 BulkyHold = new Vector3(0.015f, -0.03f, 0.07f);
        /// <summary>팔의 겉모습을 바꾼다. null이면 우주복. big = 팔이 굵어 총을 조금 멀리 든다(강화복).</summary>
        public void DressArms(GameObject look, bool big = false)
        {
            bulky = big;
            if (arms == null) return; sleeves ??= arms.GetComponentsInChildren<Renderer>(true);
            GameObject skin = null; if (look != null && !skins.TryGetValue(look, out skin))
            {
                var bones = new System.Collections.Generic.Dictionary<string, Transform>(); foreach (Transform t in arms.GetComponentsInChildren<Transform>(true)) bones[t.name] = t; skins[look] = skin = new GameObject(look.name); skin.transform.SetParent(arms.transform, false);
                foreach (SkinnedMeshRenderer from in look.GetComponentsInChildren<SkinnedMeshRenderer>(true))
                {
                    var r = new GameObject(from.name).AddComponent<SkinnedMeshRenderer>(); r.transform.SetParent(skin.transform, false); r.gameObject.layer = arms.gameObject.layer; r.sharedMesh = from.sharedMesh; r.sharedMaterials = from.sharedMaterials; r.shadowCastingMode = UnityEngine.Rendering.ShadowCastingMode.Off; r.updateWhenOffscreen = true; r.receiveShadows = false; /* 보이지 않는 내 머리의 그림자가 손에 얼룩지지 않게 */
                    r.bones = System.Array.ConvertAll(from.bones, b => b != null && bones.TryGetValue(b.name, out Transform t) ? t : arms.transform); r.rootBone = bones.TryGetValue("Hand_R", out Transform hand) ? hand : arms.transform;
                }
            }
            foreach (GameObject s in skins.Values) s.SetActive(s == skin); foreach (Renderer r in sleeves) if (r != null) r.enabled = skin == null;
        }

        // ---------- 총과 팔의 시야각 ----------
        /// <summary>총과 팔만 이 세로 시야각으로 본 것처럼 그린다(세상은 설정의 시야각). 넓은 시야각에서 총이 길게 늘어나고 개머리판이 눈앞에 뜨는 것을 막는다.</summary>
        public static float NearFov = 50f;
        /// <summary>팔과 든 물건을 담는 마디. 눈 쪽으로 납작하게 눌러 좁은 시야각과 같은 그림을 만든다. 총구 같은 자리도 함께 눌려 보이는 곳과 맞는다. 자세를 셈하는 동안만 원래 크기로 돌린다.</summary>
        public Transform Near { get; private set; }
        private void Unpress() => Near.localScale = Vector3.one;
        private void Press() => Near.localScale = new Vector3(1f, 1f, Mathf.Min(1f, Mathf.Tan(NearFov * 0.5f * Mathf.Deg2Rad) / Mathf.Tan(cam.fieldOfView * 0.5f * Mathf.Deg2Rad)));

        // ---------- 숫자창 빛 ----------
        /// <summary>숫자창과 잔량등이 총과 손에 비치는 빛의 세기: 뒤(창 위), 앞(총열 위 가장자리). 밤에만 다 켜지고 실내는 반, 낮의 바깥은 끈다. 1m 안쪽만 닿아 밤 풍경은 밝아지지 않는다.</summary>
        public static Vector2 Glow = new Vector2(0.020f, 0.020f);
        private Light glowBack, glowFront; private float glowDark;
        private static readonly int GlowId = Shader.PropertyToID("_EmissionColor");
        private Light MakeGlow(string n, float range) { var l = new GameObject(n).AddComponent<Light>(); l.transform.SetParent(Mount, false); l.type = LightType.Point; l.range = range; l.shadows = LightShadows.None; l.enabled = false; return l; }
        private void PlaceGlow()
        {
            if (glowBack == null) { glowBack = MakeGlow("GlowBack", 0.7f); glowFront = MakeGlow("GlowFront", 0.6f); } bool on = model != null && (model.pips.Length > 0 || model.display != null); glowBack.enabled = glowFront.enabled = on; if (!on) return;
            Vector3 c = Vector3.zero; if (model.display != null) c = root.InverseTransformPoint(model.display.transform.position); else foreach (Renderer p in model.pips) c += root.InverseTransformPoint(p.transform.position) / model.pips.Length;
            Color tint = Color.white; if (model.pipOn != null && model.pipOn.HasProperty(GlowId)) { tint = model.pipOn.GetColor(GlowId); tint /= Mathf.Max(0.001f, tint.maxColorComponent); tint = Color.Lerp(tint, Color.white, 0.55f); tint.a = 1f; } glowBack.color = glowFront.color = tint;
            Vector3 tip = model.muzzle != null ? root.InverseTransformPoint(model.muzzle.position) : c + Vector3.forward * 0.4f; glowBack.transform.localPosition = c + new Vector3(-0.05f, 0.09f, -0.05f); glowFront.transform.localPosition = new Vector3(-0.10f, tip.y + 0.16f, Mathf.Lerp(c.z, tip.z, 0.75f));
        }
        private void GlowNow() { if (glowBack == null || !glowBack.enabled) return; glowDark = Mathf.MoveTowards(glowDark, RPG.World.DayCycle.I != null && RPG.World.DayCycle.I.Night ? 1f : 0.5f * Mathf.Clamp01(RPG.World.Indoor.Amount), Time.deltaTime); float seen = glowDark * (1f - 0.7f * Aiming); glowBack.intensity = Glow.x * seen; glowFront.intensity = Glow.y * seen; }

        // ---------- 무엇을 들었나 ----------
        public void SetGun(Gun g)
        {
            Take(g.transform, g.TryGetComponent(out Handholds h) ? h : null); gun = g; model = g.model; if (holds == null) Style = "Rifle"; sight = root.InverseTransformPoint(model.sight.position); hold = Hold(g.data.hip, sight); holdTurn = Vector3.zero; Handholds.Hold fore = holds != null ? holds.Find("Fore", true) : null; under = fore != null && fore.toward.x > 0.9f && Style != "Pistol" && Style != "Smg"; if (under) hold += new Vector3(0f, 0.012f, 0f); PlaceGlow();
        }

        /// <summary>도구·근접 무기를 든다. item은 Mount의 자식으로 옮겨지고, Handholds가 있어야 손이 맞는다(없으면 기본 손잡이로 쥔다).</summary>
        public void SetItem(GameObject item)
        {
            Take(item.transform, item.GetComponentInChildren<Handholds>()); sight = Vector3.up * 0.1f; hold = holds != null && holds.restAt != Vector3.zero ? holds.restAt : new Vector3(0.16f, -0.20f, 0.40f); holdTurn = holds != null ? holds.restTurn : Vector3.zero; if (holds == null) Style = "Tool";
        }

        /// <summary>맨손.</summary>
        public void SetBare() { Take(null, null); Style = "Bare"; hold = new Vector3(0.14f, -0.2f, 0.35f); holdTurn = Vector3.zero; }

        private void Take(Transform t, Handholds h)
        {
            if (model != null) model.RestParts(); gun = null; model = null; if (glowBack != null) glowBack.enabled = glowFront.enabled = false; root = t; holds = h; Style = h != null && !string.IsNullOrEmpty(h.style) ? h.style : Style; act = null; aimLinear = Aiming = Scope = 0f; if (cam != null) cam.fieldOfView = baseFov;
            if (t != null) { if (t.parent != Mount) t.SetParent(Mount, false); t.localPosition = Vector3.zero; t.localRotation = Quaternion.identity; }
        }

        // ---------- 동작 시키기 ----------
        /// <summary>든 물건에 맞는 동작을 한다. action: Primary, Heavy, Thrust, Block, Look, Work, Inject, Bash, Inspect, Press, Grab, Climb … 없는 동작이면 false. seconds = 0이면 적힌 길이.</summary>
        public bool Act(string action, float seconds = 0f) => Act(HandClips.Action(Style, action), seconds);
        public bool Act(HandClip clip, float seconds = 0f)
        {
            if (clip == null) return false; act = clip; actAt = stall = 0f; actRate = seconds > 0f ? clip.length / seconds : 1f; if (shown == clip) Freeze(); shownAt = shown == clip ? 0f : shownAt; return true;
        }
        /// <summary>반복하거나 버티는 동작(막기, 뚫기)을 끝낸다.</summary>
        public void StopAct() => act = null;
        /// <summary>닿는 박자("Hit")에서 멈칫하는 길이(초). 0이면 멈추지 않는다. 맞을 것이 앞에 있을 때 든 도구가 정한다.</summary>
        public float Stop { get; set; }
        private float stall;
        /// <summary>지금 동작에서 그 박자가 오는 때(초). 없으면 -1.</summary>
        public float BeatAt(string beat) { if (act != null) foreach (HandClip.Beat b in act.beats) if (b.name == beat) return b.t / actRate; return -1f; }
        /// <summary>지금 동작의 진행 0~1.</summary>
        public float ActPhase => act != null ? Mathf.Clamp01(actAt / act.length) : 1f;

        /// <summary>채광기를 바위에 밀어 대는 정도 0~1(바라는 값). 손과 도구가 함께 앞으로 나간다.</summary>
        public float Bear { get; set; }
        private float bear; private Vector3 rattle;
        /// <summary>손과 든 물건을 툭 친다. push = m/s, turn = 도/s(눈 축).</summary>
        public void Jolt(Vector3 push, Vector3 turnSpeed) { bumpSpeed += push; tiltSpeed += turnSpeed; }

        /// <summary>들고 있는 자리. 조준기 꼭대기가 눈보다 5cm 아래로 가게 낮추고, 큰 총은 몸 쪽으로 당겨 개머리판이 화면을 가리지 않게 한다.</summary>
        /// <summary>자리를 고를 때만 쓰는 옮김(HandShots).</summary>
        public static Vector3 Shift = Vector3.zero;
        private static Vector3 Hold(Vector3 hip, Vector3 sight)
        {
            float size = Mathf.InverseLerp(0.06f, 0.18f, sight.y); return new Vector3(hip.x * 0.74f + 0.01f * size, Mathf.Min(hip.y + 0.015f, -sight.y - 0.046f), hip.z - 0.03f * size) + Shift;
        }

        public void Kick(WeaponData d)
        {
            float burden = RPG.FirstPerson.BodySuit.Burden(d); slump = Mathf.Min(1f, slump + burden * d.recoilUp * 0.3f);
            // 이어 쏘면 총마다 정해진 길로 튄다(익히면 누를 수 있다). 첫 발이 가장 세게 튀고, 이어질수록 팔이 받아 내 조금 준다
            string id = d.id ?? ""; streak = Time.time - kickedAt < Mathf.Max(0.26f, d.Interval * 1.7f) ? streak + 1 : 0; kickedAt = Time.time; float path = id.Length * 1.7f + (id.Length > 0 ? id[0] : 0), first = d.mode == FireMode.Spray ? 1f : streak == 0 ? 1.25f : Mathf.Lerp(1.05f, 0.82f, streak / 9f), side = d.recoilSide * (0.75f * Mathf.Sin(path + streak * 0.55f) + Random.Range(-0.35f, 0.35f));
            float k = Mathf.Lerp(1f, 0.65f, Aiming) * RPG.Growth.StatSheet.Player[RPG.Growth.Stat.Recoil] * (1f + 1.4f * burden); kickTarget += new Vector2(side, d.recoilUp * first * Random.Range(0.92f, 1.08f)) * k; kickTarget.y = Mathf.Min(kickTarget.y, 9f + 5f * burden);
            pushTarget = Mathf.Min(pushTarget + d.kickBack, 0.09f); twist = side + Random.Range(-0.3f, 0.3f) * d.recoilSide;
            if (d.mode == FireMode.Spray) { RPG.Core.Feel.Hum(0.35f); return; } float big = Mathf.Clamp01(d.recoilUp / 5f) * (0.5f + 0.5f * Mathf.Clamp01(d.loudness)); RPG.Core.Feel.Shake((0.16f + 0.4f * big) * first * k, 0.42f + 0.4f * big); RPG.Core.Feel.Punch((0.35f + 1.9f * big) * first); RPG.Core.Feel.Rumble(0.25f + 0.6f * big, 0.45f + 0.3f * big, 0.05f + 0.1f * big);
        }

        /// <summary>반동을 카메라에 얹는다. 시점 조작이 이번 프레임에 회전을 새로 썼으면 그것을, 아니면 지난번 깨끗한 값을 기준으로 한다.</summary>
        private Vector3 lean;
        private int streak; private float kickedAt = float.NegativeInfinity;
        /// <summary>이어 쏜 수(검사용).</summary>
        public int Streak => streak;
        private bool under; // 왼손이 총 아래의 세로 손잡이를 쥔다. 총을 조금 더 뉘어야 그 손이 보인다
        /// <summary>권총을 쉬며 들 때 더 내리고 밀어 두는 만큼(m). 두 팔뚝이 화면 아래를 가리지 않게. PistolArm = 그때 어깨를 옮기는 만큼(팔꿈치가 내려가 팔뚝이 화면 밖으로 빠진다). 조준과 장전 때는 0으로 돌아간다.</summary>
        public static Vector3 PistolRest = new Vector3(0.012f, -0.022f, 0.05f), PistolArm = new Vector3(0f, -0.12f, 0.06f);
        private float low;
        public void Look(float dt)
        {
            Quaternion now = Eye.localRotation; if (now.x != written.x || now.y != written.y || now.z != written.z || now.w != written.w) clean = now;
            float rise = 1f - Mathf.Exp(-28f * dt), fall = 1f - Mathf.Exp(-7f * dt); kick = Vector2.Lerp(kick, kickTarget, rise); kickTarget = new Vector2(Mathf.Lerp(kickTarget.x, 0f, 1f - Mathf.Exp(-10f * dt)), Mathf.Lerp(kickTarget.y, 0f, fall)); // 옆으로 튄 것은 위로 튄 것보다 먼저 돌아온다
            lean = Vector3.Lerp(lean, act != null ? act.Head(actAt) * RPG.Core.PlayerFeel.Shake : Vector3.zero, rise); // 크게 휘두를 때 몸통이 따라 돈다
            Eye.localRotation = clean * Quaternion.Euler(lean.x - kick.y, lean.y + kick.x, lean.z) * RPG.Core.Feel.Step(dt); written = Eye.localRotation;
            push = Mathf.Lerp(push, pushTarget, rise); pushTarget = Mathf.Lerp(pushTarget, 0f, 1f - Mathf.Exp(-14f * dt)); twist = Mathf.Lerp(twist, 0f, fall);
        }

        private float slump;
        public void Aim(bool want, WeaponData d, float dt)
        {
            float burden = RPG.FirstPerson.BodySuit.Burden(d); slump = burden > 0f ? Mathf.MoveTowards(slump, 0f, dt * 0.4f) : 0f; // 맨몸으로 쏘면 총이 처져 조준이 풀리고, 쉬면 돌아온다
            aimLinear = Mathf.MoveTowards(aimLinear, want ? 1f - slump : 0f, dt / Mathf.Max(0.05f, d.aimTime * (1f + 1.2f * burden))); Aiming = Mathf.SmoothStep(0f, 1f, aimLinear); Scope = d.scope ? Mathf.InverseLerp(0.8f, 1f, Aiming) : 0f;
            cam.fieldOfView = Zoomed(baseFov, Mathf.Lerp(1f, d.zoom, Aiming)) + RPG.Core.Feel.Fov / Mathf.Lerp(1f, d.zoom, Aiming);
        }

        private static float Zoomed(float fov, float zoom) => 2f * Mathf.Atan(Mathf.Tan(fov * 0.5f * Mathf.Deg2Rad) / zoom) * Mathf.Rad2Deg;

        // ---------- 프레임마다 ----------
        /// <summary>equip = 든 정도 0~1, stowing = 넣는 중.</summary>
        public void Pose(float dt, float equip, bool stowing, Vector3 velocity, bool grounded) { Unpress(); Posed(dt, equip, stowing, velocity, grounded); Press(); }
        private void Posed(float dt, float equip, bool stowing, Vector3 velocity, bool grounded)
        {
            clock += dt; bool busy = act != null || gun != null && gun.Reloading || equip < 1f; Move(dt, velocity, grounded, busy, out Vector3 hip, out Vector3 hipTurn);
            HandClip clip = Choose(dt, equip, stowing, out float t);
            if (clip != shown) { if (shown != null || clip != null) Freeze(); if (model != null) model.RestParts(); shown = clip; shownAt = 0f; Dress(clip); } if (!posed) { posed = true; fade = 0f; } // 처음에는 섞어 올 자세가 없다. 섞으면 손이 눈앞에서 나온다
            Beats(clip, shownAt, t); shownAt = t; fade = Mathf.MoveTowards(fade, 0f, dt / FadeSeconds); float keep = fade * fade * (3f - 2f * fade);

            Vector3 move = Vector3.zero, spin = Vector3.zero; clip?.Body(t, out move, out spin); if (gun != null && clip != null && clip.name.Contains("Reload")) move += new Vector3(-0.012f, Style == "Pistol" ? 0.055f : 0.02f, 0.03f) * Mathf.SmoothStep(0f, 1f, Mathf.Min(t, clip.length - t) / 0.3f); // 탄창을 갈아 끼우는 손이 화면 안에 들어오게 if (clip != null && clip.shake > 0f) Shake(clip.shake, ref move, ref spin); clipPos = Vector3.Lerp(move, oldPos, keep); clipTurn = Quaternion.Slerp(Quaternion.Euler(spin), oldTurn, keep);
            float calm = Mathf.Lerp(1f, 0.12f, Aiming); Vector3 eye = -sight + (hip - hold) * 0.05f + Vector3.forward * (gun != null && !gun.data.scope ? Style == "Smg" || Style == "Shotgun" || Style == "Rifle" ? 0.03f : 0.055f : 0f);
            at = Vector3.Lerp(hip, eye, Aiming) + clipPos + bump * calm + Vector3.back * (push * Mathf.Lerp(1f, 0.6f, Aiming)); bear = Mathf.Lerp(bear, gun == null ? Bear : 0f, 1f - Mathf.Exp(-(Bear > bear ? 14f : 7f) * dt)); at += new Vector3(-0.035f, 0.035f, 0.13f) * bear; rattle = Vector3.zero; if (bear > 0.05f) Shake(bear * 0.7f, ref at, ref rattle);
            turn = Quaternion.Slerp(Quaternion.Euler(hipTurn), Quaternion.Euler(sway.y * 0.1f, sway.x * 0.1f, 0f), Aiming) * Quaternion.Euler(tilt * calm + rattle + new Vector3(-3f, -5f, 0f) * bear) * clipTurn * Quaternion.Euler(holdTurn) * Quaternion.Euler(-push * 40f * Mathf.Lerp(1f, 0.15f, Aiming), 0f, 0f);
            Mount.localPosition = at; Mount.localRotation = turn; ShowAll(Scope < 0.5f); if (model != null) model.LookThrough(Aiming > 0.7f); GlowNow(); if (Scope >= 0.5f) return;
            if (clip != null) MoveParts(clip, t); if (arms == null) return;
            Solve(clip, clip?.right, t, false, right, oldRight, keep); Solve(clip, clip?.left, t, true, left, oldLeft, keep); PullTrigger();
            arms.Place(false, right.pos, right.rot, right.fingers); arms.Place(true, left.pos, left.rot, left.fingers);
        }

        /// <summary>걷기·달리기·점프·착지·숨·시점 관성.</summary>
        private void Move(float dt, Vector3 velocity, bool grounded, bool busy, out Vector3 hip, out Vector3 hipTurn)
        {
            float calm = Mathf.Lerp(1f, 0.12f, Aiming), rise = velocity.y; velocity.y = 0f; float speed = velocity.magnitude;
            if (!grounded) fallSpeed = Mathf.Max(fallSpeed, -rise);
            if (wasGrounded && !grounded && rise > 1f) Jolt(new Vector3(0, -0.34f, -0.05f), new Vector3(38f, 0, 6f)); // 뛰는 순간 손은 뒤처져 내려간다
            if (!wasGrounded && grounded) { float hit = Mathf.Clamp(fallSpeed, 0f, 14f); if (hit > 1.5f) Jolt(new Vector3(0, -0.09f * hit, 0), new Vector3(9f * hit, 0, 2.5f * hit)); fallSpeed = 0f; }
            wasGrounded = grounded; air = Mathf.Lerp(air, grounded ? 0f : Mathf.Clamp(-rise * 0.006f, -0.02f, 0.045f), 1f - Mathf.Exp(-6f * dt)); // 떨어지는 동안 손이 떠오른다
            for (float left = Mathf.Min(dt, 0.1f); left > 0f; left -= 0.01f) { float h = Mathf.Min(left, 0.01f); bumpSpeed += (-170f * bump - 17f * bumpSpeed) * h; bump += bumpSpeed * h; tiltSpeed += (-150f * tilt - 15f * tiltSpeed) * h; tilt += tiltSpeed * h; }

            float before = phase; stride = Mathf.Lerp(stride, grounded ? Mathf.Clamp01(speed / 4.5f) : 0f, 1f - Mathf.Exp(-8f * dt)); phase = Mathf.Repeat(phase + dt * Mathf.Lerp(6f, 11f, Mathf.InverseLerp(2f, 7.5f, speed)), Mathf.PI * 2f);
            sprint = Mathf.MoveTowards(sprint, speed > RPG.FirstPerson.PowerSuit.RunAt && grounded && Aiming < 0.1f && !busy && (gun == null || gun.Charge <= 0f) ? 1f : 0f, dt * 5f); tired = Mathf.MoveTowards(tired, speed > RPG.FirstPerson.PowerSuit.RunAt ? 1f : 0f, dt * (speed > RPG.FirstPerson.PowerSuit.RunAt ? 0.15f * RPG.Growth.StatSheet.Player[RPG.Growth.Stat.Tiring] : 0.10f));
            if (stride > 0.3f && (before < Mathf.PI * 0.5f && phase >= Mathf.PI * 0.5f || before < Mathf.PI * 1.5f && phase >= Mathf.PI * 1.5f)) Jolt(new Vector3(0, -0.05f, 0) * (stride * (1f + sprint) * calm), new Vector3(5f, 0, 0) * (stride * (1f + sprint) * calm)); // 발이 닿을 때마다 살짝 눌린다
            // 걷기: 한 걸음에 좌우 한 번, 위아래 두 번(누운 8자)
            float s = Mathf.Sin(phase), c = Mathf.Abs(Mathf.Cos(phase)), big = stride * calm * (1f + 1.6f * sprint); Vector3 bob = new Vector3(s * 0.009f, -c * 0.010f, 0.004f * s * sprint) * big;
            // 시점 관성: 고개를 돌린 만큼 무기가 늦게 따라온다
            Vector3 look = (Quaternion.Inverse(lastView) * Eye.rotation).eulerAngles; lastView = Eye.rotation; var delta = new Vector2(Mathf.DeltaAngle(0f, look.y), Mathf.DeltaAngle(0f, look.x));
            sway = Vector2.ClampMagnitude(Vector2.Lerp(sway - delta * 0.35f, Vector2.zero, 1f - Mathf.Exp(-10f * dt)), 5f);
            // 숨: 들이쉴 때 천천히 올라가고 내쉴 때 조금 빨리 내려간다. 달린 뒤에는 가쁘다
            float pace = clock * Mathf.Lerp(1.5f, 2.3f, tired), chest = Mathf.Sin(pace + 0.35f * Mathf.Sin(pace)); Vector3 breath = new Vector3((Mathf.PerlinNoise(clock * 0.6f, 0f) - 0.5f) * 0.004f, chest * 0.0028f * (1f + 1.4f * tired), -chest * 0.0012f) * (calm * RPG.Growth.StatSheet.Player[RPG.Growth.Stat.Sway] * (gun != null ? 1f + 1.8f * RPG.FirstPerson.BodySuit.Burden(gun.data) : 1f));
            bool heavy = hold.z < 0.33f && gun != null;
            hip = hold + bob + breath + new Vector3(sway.x, -sway.y, 0f) * (0.0012f * calm) + Vector3.up * (air * calm) + (Style == "Bare" ? Vector3.zero : gun == null || Style == "Pistol" ? new Vector3(-0.03f, -0.02f, -0.02f) : new Vector3(-0.015f, heavy ? 0f : 0.012f, 0.02f)) * sprint;
            low = Mathf.MoveTowards(low, gun != null && Style == "Pistol" && !gun.Reloading ? 1f : 0f, dt * 3f); float down = Mathf.SmoothStep(0f, 1f, low) * (1f - Aiming); hip += PistolRest * down; if (bulky && gun != null) hip += BulkyHold * (1f - Aiming); if (arms != null) arms.Shift = PistolArm * down;
            hipTurn = new Vector3(sway.y * calm + (breath.y * 160f) + c * big * 0.6f - air * 120f * calm, sway.x * calm + s * big * 0.8f, -sway.x * 0.6f * calm + twist * 3f - s * big * 1.2f) + (gun == null ? new Vector3(6f, -8f, 0f) : Style == "Pistol" ? new Vector3(10f, -24f, 6f) : heavy ? new Vector3(5f, -34f, 6f) : new Vector3(4f, -40f, 4f)) * sprint;
            if (gun != null) hipTurn += new Vector3(0f, under ? -3f : -1.5f, under ? -13f : Style == "Pistol" ? 0f : -5f) * (1f - sprint); // 총을 살짝 뉘어 든다
        }

        private HandClip Choose(float dt, float equip, bool stowing, out float t)
        {
            t = 0f; if (equip < 1f) { act = null; HandClip c = HandClips.Draw(Style, stowing); t = (stowing ? 1f - equip : equip) * c.length; return c; }
            if (act != null)
            {
                if (stall > 0f) { stall -= dt; t = actAt; return act; } float was = actAt;
                actAt += dt * actRate; if (Stop > 0f) foreach (HandClip.Beat b in act.beats) if (b.name == "Hit" && b.t > was && b.t <= actAt) { actAt = b.t; stall = Stop; break; }
                if (actAt >= act.length) { if (act.loop) actAt -= act.length; else if (act.hold) actAt = act.length; else act = null; }
                if (act != null) { t = actAt; return act; }
            }
            if (gun != null && gun.Reloading) { t = gun.ReloadPhase * gun.ReloadClip.length; return gun.ReloadClip; }
            return null;
        }

        /// <summary>지금 모습을 붙들어 다음 동작으로 부드럽게 넘긴다.</summary>
        private void Freeze() { fade = 1f; oldPos = clipPos; oldTurn = clipTurn; oldRight.Copy(right); oldLeft.Copy(left); }

        private void Beats(HandClip clip, float from, float to)
        {
            if (clip == null) return; if (to < from) from = -1f; // 되돌아온 반복
            foreach (HandClip.Beat b in clip.beats) if (b.t > from && b.t <= to || from == 0f && b.t == 0f) { Jolt(b.push, b.turn); if (b.name == "Index" && model != null) model.Index(); Beat?.Invoke(b.name); }
        }

        private void Shake(float amount, ref Vector3 move, ref Vector3 spin)
        {
            float t = clock * 31f; Vector3 n = new Vector3(Mathf.PerlinNoise(t, 1f), Mathf.PerlinNoise(t, 5f), Mathf.PerlinNoise(t, 9f)) - Vector3.one * 0.5f; move += n * (0.006f * amount); spin += new Vector3(n.y, n.z, n.x) * (2.6f * amount);
        }

        // ---------- 부품과 소품 ----------
        /// <summary>동작이 쓰는 소품을 꺼내거나 치운다.</summary>
        private void Dress(HandClip clip)
        {
            string want = clip?.prop == "Grenade" ? grenadeProp : clip?.prop; if (want == propId && prop != null) { prop.SetActive(true); if (pin != null) pin.t.gameObject.SetActive(true); return; }
            if (prop != null) { if (want == null) { prop.SetActive(false); return; } Discard(prop); } prop = null; propHolds = null; pin = null; propId = want; if (want == null || arms == null) return;
            GameObject asset = arms.PropOf(want); if (asset == null) return; prop = Instantiate(asset, Near, false); propHolds = prop.GetComponent<Handholds>(); if (propHolds != null && propHolds.pin != null) pin = new WeaponModel.Part(propHolds.pin, prop.transform);
        }
        private string grenadeProp = "gren_frag";
        /// <summary>다음에 던질 수류탄의 소품 이름.</summary>
        public void SetGrenade(string id) => grenadeProp = "gren_" + id;
        private static void Discard(GameObject g) { if (Application.isPlaying) Destroy(g); else DestroyImmediate(g); }

        private void MoveParts(HandClip clip, float t)
        {
            foreach (var track in clip.parts)
            {
                if (track.Key == "Prop")
                {
                    if (prop == null) continue; Center(track.Value, t, Vector3.zero, Vector3.zero, at, turn, out Vector3 p, out Quaternion q, out bool on); propPos = at + turn * p; propTurn = turn * q; prop.transform.localPosition = propPos; prop.transform.localRotation = propTurn; if (prop.activeSelf != on) prop.SetActive(on); continue;
                }
                bool isPin = track.Key == "Pin"; WeaponModel.Part part = isPin ? pin : model != null ? model.Find(track.Key) : null; if (part == null) continue;
                Center(track.Value, t, part.center, part.outward, isPin ? propPos : at, isPin ? propTurn : turn, out Vector3 c, out Quaternion r, out bool show); part.move = c - part.center; part.turn = r; part.Apply();
                if (isPin) { if (part.t.gameObject.activeSelf != show) part.t.gameObject.SetActive(show); } else if (track.Key == "Magazine") model.ShowMagazine(show);
            }
        }

        /// <summary>부품 가운데의 자리와 회전(뿌리 기준).</summary>
        private void Center(System.Collections.Generic.List<HandClip.Key> keys, float t, Vector3 center, Vector3 outward, Vector3 baseAt, Quaternion baseTurn, out Vector3 pos, out Quaternion rot, out bool show)
        {
            int i = HandClip.Find(keys, t); HandClip.Key a = keys[i]; show = a.show; One(a, out pos, out rot); if (i == keys.Count - 1 || t <= a.t || a.jump) return;
            HandClip.Key b = keys[i + 1]; One(b, out Vector3 p, out Quaternion q); float u = HandClip.Along(a, b, t); pos = Vector3.LerpUnclamped(pos, p, u); rot = Quaternion.SlerpUnclamped(rot, q, u);
            void One(HandClip.Key k, out Vector3 p1, out Quaternion q1)
            {
                q1 = Quaternion.Euler(k.rot);
                switch (k.at)
                {
                    case "Eye": Quaternion back = Quaternion.Inverse(baseTurn); p1 = back * (k.pos - baseAt); q1 = back * q1; break;
                    case "Out": p1 = center + outward * (k.pos.x * 100f) + new Vector3(0f, k.pos.y, k.pos.z); break;
                    case "Feed": p1 = (holds != null ? holds.feed : Vector3.forward * 0.15f) + k.pos; break;
                    default: p1 = center + k.pos; break;
                }
            }
        }

        // ---------- 손 ----------
        private void Solve(HandClip clip, System.Collections.Generic.List<HandClip.Key> keys, float t, bool isLeft, Hand result, Hand old, float keep)
        {
            if (keys == null || keys.Count == 0) { Rest(isLeft, out result.pos, out result.rot, out Quaternion[] f); Array.Copy(f, result.fingers, result.fingers.Length); }
            else
            {
                int i = HandClip.Find(keys, t); HandClip.Key a = keys[i]; Where(a, isLeft, out Vector3 p, out Quaternion q, out Quaternion[] fa);
                if (i == keys.Count - 1 || t <= a.t || a.jump) { result.pos = p; result.rot = q; Array.Copy(fa, result.fingers, result.fingers.Length); }
                else
                {
                    HandClip.Key b = keys[i + 1]; Where(b, isLeft, out Vector3 p1, out Quaternion q1, out Quaternion[] fb); float u = HandClip.Along(a, b, t), h = b.t - a.t, x = Mathf.Clamp01((t - a.t) / h);
                    // 지나가는 열쇠에서는 앞뒤 자리를 이은 방향으로 휘어 지난다
                    Vector3 m0 = Vector3.zero, m1 = Vector3.zero; if (!a.stop && i > 0) { Where(keys[i - 1], isLeft, out Vector3 before, out _, out _); m0 = (p1 - before) * (h / (b.t - keys[i - 1].t)); } if (!b.stop && i < keys.Count - 2) { Where(keys[i + 2], isLeft, out Vector3 after, out _, out _); m1 = (after - p) * (h / (keys[i + 2].t - a.t)); }
                    float x2 = x * x, x3 = x2 * x; result.pos = p * (2 * x3 - 3 * x2 + 1) + m0 * (x3 - 2 * x2 + x) + p1 * (-2 * x3 + 3 * x2) + m1 * (x3 - x2); result.rot = Quaternion.SlerpUnclamped(q, q1, u); for (int k = 0; k < result.fingers.Length; k++) result.fingers[k] = Quaternion.Slerp(fa[k], fb[k], x2 * (3f - 2f * x));
                }
            }
            if (keep > 0f) { result.pos = Vector3.Lerp(result.pos, old.pos, keep); result.rot = Quaternion.Slerp(result.rot, old.rot, keep); for (int k = 0; k < result.fingers.Length; k++) result.fingers[k] = Quaternion.Slerp(result.fingers[k], old.fingers[k], keep); }
        }

        /// <summary>열쇠 하나가 가리키는 손목 자리(눈 기준).</summary>
        private void Where(HandClip.Key k, bool isLeft, out Vector3 pos, out Quaternion rot, out Quaternion[] fingers)
        {
            if (k.at == "Eye") { Free(isLeft, k.pos, k.rot, out pos, out rot); fingers = arms.Fingers(k.fingers, isLeft); return; }
            Vector3 toward = Vector3.zero; Handholds.Hold h = k.at == "Rest" ? null : holds != null ? holds.Find(k.at, isLeft) : null;
            if (h != null) OnRoot(h, out pos, out rot, out fingers, out toward);
            else if (k.at != "Rest" && propHolds != null && (h = propHolds.Find(k.at, isLeft)) != null)
            {
                Vector3 w = h.wrist; Quaternion q = h.hand; if (h.part == "Pin" && pin != null) { w = pin.Point(w); q = pin.Turn * q; } pos = propPos + propTurn * w; rot = propTurn * q; toward = propTurn * h.toward; fingers = h.fingers;
            }
            else { Rest(isLeft, out pos, out rot, out fingers); toward = turn * Vector3.up; }
            pos += turn * k.pos - toward * k.off; if (k.rot != Vector3.zero) rot = turn * Quaternion.Euler(k.rot) * Quaternion.Inverse(turn) * rot; if (k.fingers != null) fingers = arms.Fingers(k.fingers, isLeft);
        }

        private void OnRoot(Handholds.Hold h, out Vector3 pos, out Quaternion rot, out Quaternion[] fingers, out Vector3 toward)
        {
            Vector3 w = h.wrist; Quaternion q = h.hand; WeaponModel.Part part = model != null ? model.Find(h.part) : null; if (part != null) { w = part.Point(w); q = part.Turn * q; }
            pos = at + turn * w; rot = turn * q; toward = turn * h.toward; fingers = h.fingers;
        }

        /// <summary>오른손 기준으로 적은 회전을 왼손이면 거울상으로 바꾼다.</summary>
        private void Free(bool isLeft, Vector3 p, Vector3 euler, out Vector3 pos, out Quaternion rot)
        {
            Quaternion q = Quaternion.Euler(euler); Vector3 f = q * Vector3.forward, b = q * Vector3.right; if (isLeft) { f.x = -f.x; b.x = -b.x; } pos = p; rot = arms.HandTurn(isLeft, f, b);
        }

        /// <summary>평소 손 자리: 오른손은 손잡이, 왼손은 앞 받침. 한 손 도구면 왼손은 화면 밖, 맨손이면 두 손은 화면 밖에 있다가 달릴 때 올라온다(집기·치기 같은 동작은 제 자세로 올라온다).</summary>
        private void Rest(bool isLeft, out Vector3 pos, out Quaternion rot, out Quaternion[] fingers)
        {
            Handholds.Hold h = holds != null ? holds.Find(isLeft ? "Fore" : "Grip", isLeft) : null; if (h != null) { OnRoot(h, out pos, out rot, out fingers, out _); return; }
            if (Style == "Bare")
            {
                float side = isLeft ? -1f : 1f, swing = Mathf.Sin(phase) * side * stride, run = sprint; Vector3 p = new Vector3(side * 0.175f, Mathf.Lerp(-0.52f, -0.265f, run), 0.27f) + (at - hold) * 0.8f + new Vector3(-0.02f * side * run, (0.02f + 0.075f * swing) * run + 0.012f * swing, (0.10f * swing - 0.02f) * run + 0.02f * swing);
                Free(isLeft, p, Vector3.Lerp(new Vector3(-10f, -14f, 52f), new Vector3(-38f - 22f * swing, -12f, 14f), run) + new Vector3(tilt.x, 0, 0) * 0.5f, out pos, out rot); fingers = arms.Fingers(run > 0.5f ? "Loose" : "Relax", isLeft); return;
            }
            if (isLeft && gun == null) { Free(true, new Vector3(-0.26f, -0.50f, 0.18f), new Vector3(0, 0, 40f), out pos, out rot); fingers = arms.Fingers("Relax", true); return; }
            ArmsRig.Grip g = isLeft ? arms.support : gun != null && gun.data.slot == 1 ? arms.pistol : arms.rifle; Vector3 on = isLeft ? root.InverseTransformPoint(model.handL.position) : Vector3.zero; pos = at + turn * (on + g.wrist); rot = turn * g.hand; fingers = g.fingers;
        }

        /// <summary>쏠 때 검지가 방아쇠를 따라 굽는다.</summary>
        private void PullTrigger()
        {
            if (model == null || model.TriggerPull <= 0f) return; Quaternion[] fist = arms.Fingers("Fist", false); for (int i = 0; i < right.fingers.Length; i++) if (arms.IsIndex(i)) right.fingers[i] = Quaternion.Slerp(right.fingers[i], fist[i], 0.13f * model.TriggerPull);
        }

        private void ShowAll(bool on) { if (Mount.gameObject.activeSelf != on) Mount.gameObject.SetActive(on); if (arms != null && arms.gameObject.activeSelf != on) arms.gameObject.SetActive(on); }

        /// <summary>멈춘 자세. 편집기에서 1인칭 사진을 찍을 때 쓴다.</summary>
        public void PoseStill(Gun g, bool aimed)
        {
            Unpress(); SetGun(g); shown = null; Dress(null); at = aimed ? -sight : hold; turn = Quaternion.identity; Mount.localPosition = at; Mount.localRotation = turn; cam.fieldOfView = aimed ? Zoomed(baseFov, g.data.scope ? 1f : g.data.zoom) : baseFov; if (arms == null) { Press(); return; }
            Solve(null, null, 0f, false, right, right, 0f); Solve(null, null, 0f, true, left, left, 0f); arms.Place(false, right.pos, right.rot, right.fingers); arms.Place(true, left.pos, left.rot, left.fingers); Press();
        }
    }
}
