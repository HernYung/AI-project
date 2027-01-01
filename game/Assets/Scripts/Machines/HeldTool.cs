using System;
using RPG.Creatures;
using RPG.Interaction;
using RPG.Player;
using RPG.Weapons;
using RPG.Effects;
using UnityEngine;
using UnityEngine.InputSystem;

namespace RPG.Machines
{
    /// <summary>
    /// 주워서 손에 드는 도구. 바라보고 E로 들면 WeaponArsenal이 무기를 넣고 1인칭 손에 붙인다. 왼쪽 클릭 쓰기, Q 내려놓기(무기를 고르면 내려놓고 그 무기를 든다).
    /// Work가 있는 도구는 누르고 있는 동안 돌고, Use만 있으면 한 번씩 쓴다. 뿌리는 앞 +Z, 원점 = 손잡이. 손 모양은 Handholds가 있으면 그것을 쓴다.
    /// </summary>
    public class HeldTool : MonoBehaviour, IInteractable, RPG.Core.ISaved
    {
        public enum Kind { Other, Miner, Melee, Medic, Extinguisher, Lamp, Welder, Scanner, Binocular, Hacker, Extractor }

        public string title = "도구";
        public Kind kind;
        public PartMotion motion;
        [Tooltip("일하는 끝")] public Transform tip;
        public Light lamp;
        public Collider[] solids = Array.Empty<Collider>();
        [Tooltip("MeleeTable에 없는 도구가 닿는 거리(m)")] public float reach = 2.6f; public float power = 20f;
        [Tooltip("쓸 수 있는 횟수. 0이면 끝이 없다")] public int charges;
        [Tooltip("내려놓을 때 바닥에서 원점까지")] public float rest = 0.1f;

        /// <summary>광석에 드릴이 닿은 자리. 캐기 규칙은 아직 없고 여기에 붙는다.</summary>
        public static event Action<Collider, Vector3> Mined;
        /// <summary>소화기가 뿜은 자리와 반경. 불바다(AreaZones)가 여기에 붙으면 꺼진다.</summary>
        public static event Action<Vector3, float> Doused;
        [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.SubsystemRegistration)]
        private static void ClearStatics() { Mined = null; Doused = null; InHand = null; }

        public static HeldTool InHand { get; private set; }
        public bool Held => InHand == this;
        /// <summary>때리는 느낌(MeleeTable). 표에 없으면 reach를 쓴다.</summary>
        private MeleeTable.Row Blow => blow ??= MeleeTable.Find(name) ?? new MeleeTable.Row(name, reach, 0.06f, 0.6f);
        private MeleeTable.Row blow;
        /// <summary>눈에서 맞는 것의 겉면까지 닿는 거리(m).</summary>
        public float Range => kind == Kind.Melee ? Blow.reach : reach;
        public bool Scripted { get; set; }
        public bool ScriptUse { get; set; }
        public int Left { get; private set; }
        public int Uses { get; private set; }
        public bool Lit => lamp != null && lamp.enabled;

        /// <summary>파쇄기와 굴착기는 무거워서 맨몸으로는 일이 더디다. 가벼운 도구는 그대로다.</summary>
        private float Slow => !RPG.FirstPerson.BodySuit.Sealed && (name.Contains("breaker") || name.Contains("drill")) ? 1.7f : 1f;
        private const float WorkEvery = 0.15f, HealAmount = 45f, TouchAfter = 0.2f, CutEvery = 0.84f; // 도는 도구(절단기, 파쇄기): 누른 뒤 날이 닿기까지, 누르고 있을 때 다음 피해까지(손도끼 한 번과 같다. Use 동작이 있으면 그 길이)
        private Transform eye, home;
        private WeaponArsenal arsenal;
        private ViewModel view;
        private CharacterController body;
        private InputAction use, drop;
        private float nextWork, hitAt, letGo, playAt, sparkEnd;
        private string UseClip => kind == Kind.Melee && !motion.Has("Use") ? "Work" : "Use"; // 도는 톱날은 Work만 있다
        private int back;
        private bool working, due, ready;
        private string sayTake;

        [Serializable] private struct Saved { public int left; public Vector3 at; public Quaternion turn; }
        /// <summary>남은 횟수와 놓인 자리. 들고 있으면 발 앞에 놓은 것으로 적는다(소지품에서 꺼낸 도구는 소지품이 저장한다).</summary>
        public string Capture()
        {
            Transform b = Held && body != null ? body.transform : null; return JsonUtility.ToJson(new Saved { left = Left, at = b != null ? b.position + b.forward * 0.6f + Vector3.up * rest : transform.position, turn = b != null ? Quaternion.LookRotation(b.right) : transform.rotation });
        }
        public void Restore(string state) { var s = JsonUtility.FromJson<Saved>(state); Left = s.left; if (!Held) transform.SetPositionAndRotation(s.at, s.turn); }

        private void Awake() { Left = charges; sayTake = title + ": 들기"; if (lamp != null) lamp.enabled = false; }

        public string Prompt => sayTake;
        public bool CanInteract => !Held;

        public void Interact(Interactor interactor)
        {
            if (Held) return; Camera cam = interactor.GetComponentInChildren<Camera>(); if (cam == null) return; arsenal = interactor.GetComponent<WeaponArsenal>(); back = InHand != null ? InHand.back : arsenal != null ? arsenal.Index : -1; if (InHand != null) InHand.Drop();
            InHand = this; home = transform.parent; eye = cam.transform; body = interactor.GetComponent<CharacterController>(); ready = leaving = false; foreach (Collider c in solids) c.enabled = false;
            if (motion != null) { motion.Play("Idle", PartMotion.Base); motion.Play("Deploy", PartMotion.Hold); }
            use = RPG.Core.GameInput.Make("Fire"); drop = RPG.Core.GameInput.Make("ToolDrop"); use.Enable(); drop.Enable();
            if (arsenal == null) { transform.SetParent(eye, false); transform.SetLocalPositionAndRotation(new Vector3(0.16f, -0.2f, 0.4f), Quaternion.identity); return; }
            view = arsenal.View; view.Beat += OnBeat; arsenal.EquipItem(gameObject); if (!Mounted) Show(false); // 무기를 다 넣으면 손에 붙는다. 그때까지 모습만 감춘다
        }

        /// <summary>발 앞 바닥에 내려놓고 무기를 다시 든다.</summary>
        public void Drop() => PutDown(true);
        private void PutDown(bool rearm)
        {
            if (!Held) return; if (zoomed) { zoomed = false; eye.GetComponent<Camera>().fieldOfView = wide; } Release(); working = due = false; playAt = 0f; if (motion != null) { motion.Stop(PartMotion.Base); motion.Stop(PartMotion.Action); }
            Vector3 ahead = eye.forward; ahead.y = 0f; ahead = ahead.sqrMagnitude > 0.01f ? ahead.normalized : body != null ? body.transform.forward : Vector3.forward; Vector3 from = eye.position, at = from + ahead * 0.8f;
            if (Physics.Raycast(from, ahead, out RaycastHit wall, 1f, CreatureWorld.Solid, QueryTriggerInteraction.Ignore)) at = from + ahead * Mathf.Max(0f, wall.distance - 0.3f);
            if (CreatureWorld.Ground(at, 0f, 6f, out RaycastHit g)) at = g.point + Vector3.up * rest; transform.SetParent(home, true); transform.SetPositionAndRotation(at, Quaternion.LookRotation(Vector3.Cross(Vector3.up, ahead)));
            if (!shown) Show(true); foreach (Collider c in solids) c.enabled = true; if (rearm && arsenal != null) { arsenal.EquipBare(); arsenal.Equip(back); } gameObject.SetActive(true);
            Vector3 size = Shape().size; if (size.y > 0.5f && size.y > 1.3f * Mathf.Max(size.x, size.z)) transform.rotation = Quaternion.AngleAxis(90f, ahead) * transform.rotation; // 긴 도구는 세워 두지 않고 눕힌다
            StartCoroutine(Settle(g.collider != null ? g.point.y : at.y - rest));
        }

        /// <summary>접이 창처럼 내려놓는 동안 모양이 바뀌는 도구가 있어, 잠깐 실제 모양으로 바닥에 맞춘다.</summary>
        private System.Collections.IEnumerator Settle(float floor)
        {
            for (float end = Time.time + 1f; Time.time < end && !Held; ) { float low = Shape().min.y; if (Mathf.Abs(low - floor - 0.01f) > 0.002f && Mathf.Abs(low - floor) < 2f) transform.position += Vector3.up * (floor + 0.01f - low); yield return null; }
        }

        private Bounds Shape()
        {
            Bounds all = new Bounds(transform.position, Vector3.zero); bool any = false; foreach (Renderer r in GetComponentsInChildren<Renderer>()) { if (!(r is MeshRenderer || r is SkinnedMeshRenderer) || !r.enabled) continue; if (any) all.Encapsulate(r.bounds); else { all = r.bounds; any = true; } } return all;
        }

        /// <summary>다른 무기를 골랐다: WeaponArsenal이 도구를 내리고 고른 무기를 들 때(이 물체를 끈다)까지 기다렸다가 발 앞에 놓는다. 꺼져도 돌게 WeaponArsenal에 얹는다.</summary>
        private System.Collections.IEnumerator GiveWay()
        {
            while (this != null && Held && arsenal.Index < 0) yield return null; if (this != null && Held) PutDown(false);
        }

        private bool Mounted => transform.parent == view.Mount;
        private void Show(bool on) { foreach (Renderer r in GetComponentsInChildren<Renderer>()) r.enabled = on; shown = on; }

        /// <summary>손에 붙기 전에 무기를 다시 골랐다: 줍지 않은 것으로 하고 놓인 자리에 그대로 둔다.</summary>
        private void Cancel() { Release(); Show(true); foreach (Collider c in solids) c.enabled = true; if (motion != null) { motion.Stop(PartMotion.Base); motion.Stop(PartMotion.Hold); } }

        private void Release() { if (beam != null) beam.Stop(); if (view != null) { view.Stop = 0f; view.Bear = 0f; } InHand = null; use.Dispose(); drop.Dispose(); if (view != null) view.Beat -= OnBeat; }
        private void OnDestroy() { if (!Held) return; Release(); if (arsenal != null) { arsenal.EquipBare(); arsenal.Equip(back); } }

        /// <summary>휘두르는 도구는 손동작이 닿는 순간에 때린다.</summary>
        private void OnBeat(string beat) { if (beat == "Hit" && kind == Kind.Melee) { due = true; hitAt = 0f; } }

        // ---------- 쓰기 ----------
        private void LateUpdate()
        {
            if (!Held) return; if (arsenal != null && !Mounted) { if (!arsenal.Switching || arsenal.Index >= 0 && arsenal.Index != back) Cancel(); return; }
            if (!shown) Show(true); if (arsenal == null || !arsenal.Switching) ready = true; else if (ready) { if (!leaving) { leaving = true; working = due = false; playAt = 0f; view.StopAct(); arsenal.StartCoroutine(GiveWay()); } return; } bool live = ready && !Scripted && Cursor.lockState == CursorLockMode.Locked && PlayerState.CanAct;
            bool hold = Scripted ? ScriptUse && ready : live && use.IsPressed(), press = Scripted ? ScriptUse && ready && !working : live && use.WasPressedThisFrame();
            if (kind == Kind.Miner) { if (beam != null && !(working && Biting)) beam.Stop(); view.Bear = working && Biting && !DrillHeat.Jammed ? 1f : 0f; DrillHeat.Step(); if (DrillHeat.Jammed) { hold = false; if (WeaponFx.I != null && Time.time >= nextSteam) { nextSteam = Time.time + 0.12f; Vector3 vent = transform.position + transform.up * 0.12f; Fx.Steam(vent, (transform.up + eye.right * 0.5f).normalized, 0.35f); } } }
            bool steady = motion != null && motion.Has("Work") && kind != Kind.Lamp && kind != Kind.Medic && kind != Kind.Scanner && kind != Kind.Melee;
            if (steady || kind == Kind.Extinguisher || kind == Kind.Miner || kind == Kind.Welder || kind == Kind.Extractor)
            {
                if (hold != working) { working = hold; if (motion != null) { if (hold) { if (!motion.Play("Work", PartMotion.Action)) motion.Play("Use", PartMotion.Action); } else motion.Stop(PartMotion.Action, 0.4f); } if (view != null) { if (hold) view.Act("Work"); else view.StopAct(); } }
                if (working && motion != null && !motion.Playing(PartMotion.Action)) motion.Play("Use", PartMotion.Action); if (working && Time.time >= nextWork) { nextWork = Time.time + WorkEvery * Slow; Uses++; Act(WorkEvery); if (kind == Kind.Miner && Biting && DrillHeat.Work(WorkEvery * Slow, RPG.Items.OreVein.Working != null && RPG.Items.OreVein.Working.OnSeam)) Seize(); }
            }
            else
            {
                working = hold; bool busy = due || view != null && view.Acting != null || motion != null && kind != Kind.Melee && motion.Busy(PartMotion.Action) || kind == Kind.Melee && Time.time < nextWork;
                if (kind == Kind.Melee && motion != null) // 불꽃은 맞은 자리에서 튄다(Strike). 전기 봉은 닿는 순간 끝에서도 한 번 튄다
                {
                    if (playAt > 0f && Time.time >= playAt) { playAt = 0f; motion.Play(UseClip, PartMotion.Action, restart: true); }
                    motion.Cold = Blow.cold; motion.Quiet = motion.Playing(PartMotion.Action) && (name.Contains("baton") ? Time.time > sparkEnd : !name.Contains("chain") || !Near());
                }
                if (kind == Kind.Melee && view != null) view.Stop = view.Acting == null || view.ActLoops || !Near() ? 0f : Blow.stop; // 맞을 것이 있을 때만 멈칫한다
                if (press && !busy && (charges == 0 || Left > 0)) { float length = motion != null ? motion.Length(UseClip) : 0f; bool swing = view != null && view.Act(kind == Kind.Medic ? "Inject" : kind == Kind.Melee ? "Primary" : "Press"); bool loops = swing && kind == Kind.Melee && view.ActLoops; due = true;
                    if (length > 0f)
                    {
                        float touch = kind == Kind.Melee && swing && !loops ? view.BeatAt("Hit") : -1f, spark = touch > 0f ? motion.CueAt(UseClip, FxCue.Spark) : -1f, wait = spark >= 0f ? touch - spark : 0f; sparkEnd = Time.time + touch + 0.08f;
                        if (wait > 0.01f) playAt = Time.time + wait; else motion.Play(UseClip, PartMotion.Action, restart: kind == Kind.Melee); if (kind == Kind.Melee) nextWork = Time.time + length;
                    }
                    hitAt = Time.time + (loops ? TouchAfter : swing && kind == Kind.Melee ? 1.5f : length > 0f ? length * 0.45f : 0.12f); if (loops) { nextWork = hitAt + Mathf.Max(CutEvery, length); letGo = hitAt + 0.35f; } }
                if (due && Time.time >= hitAt) { due = false; Uses++; if (charges > 0) Left--; Act(1f); }
                if (letGo > 0f && !due) // 도는 도구: 누르고 있으면 일정한 간격으로 이어지고, 떼면 손을 놓는다. 이 손동작은 저절로 끝나지 않아 놓아주지 않으면 다시 못 쓴다
                {
                    if (hold && Time.time >= nextWork) { float length = motion != null ? motion.Length(UseClip) : 0f; if (length > 0f) motion.Play(UseClip, PartMotion.Action); nextWork += Mathf.Max(CutEvery, length); letGo = Time.time + 0.35f; Uses++; Act(1f); }
                    else if (!hold && Time.time >= letGo) { letGo = 0f; if (view != null && view.ActLoops) view.StopAct(); if (motion != null) motion.Stop(PartMotion.Action, 0.3f); }
                }
            }
            if (live && drop.WasPressedThisFrame()) Drop();
        }

        private const float SipReach = 3f;
        /// <summary>눈앞에 쓰러져 있는 생물. 시선에서 몸 크기 안에 든 것 가운데 가장 가까운 것.</summary>
        private Creature Fallen(Vector3 dir, float reach, out Vector3 spot)
        {
            Creature best = null; spot = default; float near = float.MaxValue; var all = CreatureWorld.Corpses;
            for (int i = 0; i < all.Count; i++)
            {
                Creature c = all[i]; if (c == null || !c.Dead) continue; float wide = Mathf.Max(0.45f, c.data.radius * 1.3f); Vector3 mid = c.body.Chest, off = mid - eye.position; float along = Mathf.Clamp(Vector3.Dot(off, dir), 0f, reach); Vector3 p = eye.position + dir * along; float miss = Vector3.Distance(p, mid) - wide; if (miss > 0f || along >= near) continue; near = along; best = c; spot = Vector3.MoveTowards(mid, p, wide * 0.5f);
            }
            return best;
        }

        private const float MineReach = 3.2f; // 광맥은 캘수록 줄어들어 조금 더 멀리까지 닿게 한다
        /// <summary>채광기의 시선: 방금 캐낸 덩이는 가리지 않는다. 덩이가 광맥 앞에 떨어져 채굴이 멈추던 것을 막는다.</summary>
        private bool Seam(out RaycastHit h)
        {
            Vector3 from = eye.position; float left = Mathf.Max(Range, MineReach); h = default;
            for (int i = 0; i < 6 && left > 0.01f; i++) { if (!Area.Ray(from, eye.forward, out h, left, body != null ? body.gameObject : null)) return false; if (h.collider.GetComponentInParent<RPG.Items.Pickup>() == null) return true; float step = h.distance + 0.03f; from += eye.forward * step; left -= step; }
            return false;
        }

        private void Act(float seconds)
        {
            WeaponFx fx = WeaponFx.I; Vector3 at = tip != null ? tip.position : transform.position, dir = eye.forward; float far = kind == Kind.Extinguisher ? 6f : Range; bool hit = Area.Ray(eye.position, dir, out RaycastHit h, far, body != null ? body.gameObject : null); if (kind == Kind.Miner) hit = Seam(out h); if (kind == Kind.Extractor) hit = Area.Ray(eye.position, dir, out h, SipReach, body != null ? body.gameObject : null);
            switch (kind)
            {
                case Kind.Miner:
                    Biting = hit; if (!hit) break; if (beam == null) beam = DrillBeam.Make(transform); beam.Touch(tip != null ? tip : transform, h.point, DrillHeat.Level); bool ore = Ore(h.collider); if (!ore) RPG.Core.Feel.Hum(0.5f); Fx.Mine(h.point, h.normal, ore);
                    if (ore) Mined?.Invoke(h.collider, h.point); else Hurt(h, dir, power * seconds, DamageType.Pierce); break;
                case Kind.Melee: if (hit) Strike(h, dir); break;
                case Kind.Extractor:
                {
                    var tank = RPG.Items.PsiTank.I; if (tank == null) break; Creature corpse = Fallen(dir, hit ? h.distance + 0.4f : SipReach, out Vector3 spot); // 쓰러진 몸은 충돌체가 꺼져 있어 따로 찾는다
                    if (corpse != null ? tank.Draw(corpse, seconds * RPG.Growth.StatSheet.Player[RPG.Growth.Stat.Siphon], spot, at, out Vector3 a, out Vector3 b) : hit & tank.Work(hit ? h.collider : null, h.point, at, seconds * RPG.Growth.StatSheet.Player[RPG.Growth.Stat.Siphon], out a, out b)) { Fx.Siphon(a, b, seconds); RPG.Core.Feel.Hum(0.4f); RPG.Core.Feel.Rumble(0.08f, 0.22f, 0.2f); } break;
                }
                case Kind.Medic: RPG.Core.Feel.Thump(new Vector3(-9f, 0f, 4f)); RPG.Core.Feel.Rumble(0.5f, 0.1f, 0.1f); if (PlayerHealth.I != null) { PlayerHealth.I.Heal(HealAmount); PlayerHealth.I.Treat(); } if (fx != null) fx.Puff(at, eye.up * 0.3f, 0.06f, 0.4f, WeaponFx.Screen); WeaponSounds.Play(SoundCue.Hiss, at, 0.05f); break;
                case Kind.Extinguisher: RPG.Core.Feel.Hum(0.8f); RPG.Core.Feel.Rumble(0.35f, 0.25f, 0.2f); Douse(at, dir, hit ? h.distance : far); break;
                case Kind.Lamp: if (lamp != null) lamp.enabled = !lamp.enabled; WeaponSounds.Play(SoundCue.Bolt, at, 0.03f); break;
                case Kind.Welder: RPG.Core.Feel.Hum(hit ? 0.45f : 0.15f); RPG.Core.Feel.Rumble(0.05f, hit ? 0.3f : 0.1f, 0.2f);
                    if (!hit) break; Fx.Weld(h.point, h.normal, h.collider.GetComponentInParent<Machine>() == null); // 기계가 아니면 자르는 불똥
                    if (h.collider.GetComponentInParent<RPG.World.VehicleController>() is RPG.World.VehicleController car && car.Patch(h.point, seconds)) break;
                    Machine m = h.collider.GetComponentInParent<Machine>(); if (m != null) m.Repair(power * 3f * seconds); else Hurt(h, dir, power * seconds, DamageType.Fire); break;
                case Kind.Binocular: { Camera cam = eye.GetComponent<Camera>(); zoomed = !zoomed; if (zoomed) wide = cam.fieldOfView; cam.fieldOfView = zoomed ? 14f : wide; break; }
                case Kind.Hacker: // 앞의 기계를 켜고 끄거나 잠긴 문을 연다
                    if (!hit) break; if (fx != null) fx.Flash(h.point, 0.15f, 0.1f, WeaponFx.Coil); Machine box = h.collider.GetComponentInParent<Machine>(); if (box != null) box.Use(); break;
                case Kind.Scanner:
                    if (fx != null) { fx.Flash(at, 0.12f, 0.12f, WeaponFx.Coil); var all = CreatureWorld.All; for (int i = 0; i < all.Count; i++) if (!all[i].Dead && (all[i].transform.position - eye.position).sqrMagnitude < 1600f) { fx.Flash(all[i].body.Chest, 0.8f, 1.2f, WeaponFx.Red); } foreach (RPG.Items.OreVein v in FindObjectsByType<RPG.Items.OreVein>(FindObjectsSortMode.None)) if ((v.transform.position - eye.position).sqrMagnitude < 4900f) fx.Flash(v.transform.position + Vector3.up * 0.8f, 1.1f, 1.4f, WeaponFx.Coil); } // 광맥은 푸르게, 더 멀리까지
                    WeaponSounds.Play(SoundCue.MineArmed, at, 0.02f); break;
            }
        }

        /// <summary>채광기가 무엇에 닿아 있다.</summary>
        public bool Biting { get; private set; }
        private DrillBeam beam;
        private float nextSteam;
        /// <summary>과열로 멈춘다: 덜컥하고 김을 뿜는다.</summary>
        private void Seize() { RPG.Audio.Sound.Play("feel/overheat", transform.position); RPG.Core.Feel.Shake(0.35f, 0.5f); Jolt(new Vector3(0f, -0.5f, -0.5f), new Vector3(40f, 0f, 25f)); RPG.Core.Feel.Rumble(0.8f, 0.2f, 0.25f); }
        /// <summary>손에 든 도구를 툭 친다.</summary>
        public void Jolt(Vector3 push, Vector3 turn) { if (view != null) view.Jolt(push, turn); }

        private bool Near() => Area.Ray(eye.position, eye.forward, out _, Range, body != null ? body.gameObject : null);

        /// <summary>근접 무기가 닿았다. 겨눈 것(h)이 맞되, 자국은 화면에서 날이 지나는 자리에 남긴다.</summary>
        private void Strike(RaycastHit h, Vector3 dir)
        {
            bool blade = name.Contains("knife") || name.Contains("baton") || name.Contains("chain"); IDamageable who = h.collider.GetComponentInParent<IDamageable>();
            if (tip != null && !name.Contains("shield"))
            {
                Vector3 a = eye.InverseTransformPoint(transform.position), b = eye.InverseTransformPoint(tip.position), best = b; float least = float.MaxValue;
                for (int i = blade ? 0 : 10; i <= 10; i++) { Vector3 p = Vector3.Lerp(a, b, 0.3f + 0.07f * i); if (p.z < 0.05f) continue; float off = new Vector2(p.x, p.y).magnitude / p.z; if (off < least) { least = off; best = p; } }
                if (Area.Ray(eye.position, eye.TransformDirection(best), out RaycastHit s, Range + 0.3f, body != null ? body.gameObject : null) && (s.collider == h.collider || who != null && s.collider.GetComponentInParent<IDamageable>() == who)) h = s;
            }
            SurfaceKind skin = Surfaces.Of(h.collider); RPG.Audio.Impacts.Hit(h, power); WeaponSounds.Play(SoundCue.Strike, h.point, 0.15f); Vector3 along = eye.TransformDirection(new Vector3(-0.8f, -0.6f, 0f));
            if (h.collider.GetComponentInParent<Creature>() == null) { if (Blow.burst <= 0f) Fx.Scratch(h.point, h.normal, along, skin, h.collider); else Fx.Blow(h.point, h.normal, along, skin, Blow.burst, h.collider, Blow.light, Blow.cold); } // 생물의 피와 껍질 조각은 Creature.TakeDamage가 낸다
            Hurt(h, dir, power, DamageType.Pierce); float weight = Mathf.Clamp(power / 60f, 0.35f, 1f); RPG.Core.Feel.Thump(new Vector3(10f, -14f, 8f) * weight); RPG.Core.Feel.Shake(0.3f * weight, 0.55f); RPG.Core.Feel.Rumble(0.7f * weight, 0.3f, 0.1f); // 휘두른 쪽으로 눈이 딸려 간다
        }

        private void Hurt(in RaycastHit h, Vector3 dir, float amount, DamageType type) => h.collider.GetComponentInParent<IDamageable>()?.TakeDamage(new DamageInfo { amount = amount, type = type, point = h.point, direction = dir, source = body != null ? body.gameObject : gameObject });

        /// <summary>광석 모형(Ore_로 시작하는 프리팹)인가.</summary>
        private bool Ore(Collider c)
        {
            if (c == lastHit) return lastOre; lastHit = c; lastOre = false;
            for (Transform t = c.transform; t != null && !lastOre; t = t.parent) lastOre = t.name.StartsWith("Ore_", StringComparison.Ordinal); return lastOre;
        }
        private float wide;
        private bool zoomed, leaving, shown = true;
        private Collider lastHit;
        private bool lastOre;

        /// <summary>앞의 불붙은 것을 끈다.</summary>
        private void Douse(Vector3 at, Vector3 dir, float far)
        {
            if (WeaponFx.I != null) for (int i = 0; i < 3; i++) WeaponFx.I.Puff(at, (dir + UnityEngine.Random.insideUnitSphere * 0.12f) * UnityEngine.Random.Range(6f, 10f), 0.45f, 0.8f, WeaponFx.Screen);
            Vector3 end = eye.position + dir * (far * 0.8f); Doused?.Invoke(end, 1.6f); var near = Area.Gather(end, 1.8f); for (int i = 0; i < near.Count; i++) if (near[i].body.TryGetComponent(out StatusEffects s) && s.Has(StatusKind.Burning)) s.Clear();
            if (body != null && body.TryGetComponent(out StatusEffects mine) && dir.y < -0.6f && mine.Has(StatusKind.Burning)) mine.Clear(); // 발밑에 뿌리면 제 몸의 불
        }
    }
}
