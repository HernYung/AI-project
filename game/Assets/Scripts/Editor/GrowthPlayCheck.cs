using System;
using System.Collections;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using RPG.Creatures;
using RPG.Growth;
using RPG.Interaction;
using RPG.Player;
using RPG.UI;
using RPG.Weapons;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.InputSystem;
using UnityEngine.InputSystem.LowLevel;
using UnityEngine.Profiling;
using UnityEngine.Rendering.Universal;
using UnityEngine.UIElements;
using Object = UnityEngine.Object;

namespace RPG.EditorTools
{
    /// <summary>
    /// 성장을 작은 시험 방에서 검사한다: 데이터의 앞뒤, 능력치 표, 신체 항목마다 실제로 달라지는 것(피해, 체력, 회복, 달리기, 점프, 밀림, 반동, 퍼짐, 근접, 독, 어둠, 기척), 능력 여섯, 캡슐 출입과 시술, 저장.
    /// RPG_SHOTS 폴더가 있으면 창(growth_시작·신체·사이버웨어·기술), 시술 중, 능력 표시를 찍는다.
    /// 명령줄(-quit 없이, 무기와 생물이 만들어진 뒤): -executeMethod RPG.EditorTools.GrowthPlayCheck.Run
    /// </summary>
    [InitializeOnLoad]
    public static class GrowthPlayCheck
    {
        public const string ScenePath = "Assets/Scenes/GrowthRoom.unity";
        private const string Key = "RPG.GrowthPlayCheck";
        private static readonly Stack<IEnumerator> stack = new Stack<IEnumerator>();
        private static int passed, failures, errors, lastFrame;
        private static float wait;
        private static bool started;
        private static string firstError;

        static GrowthPlayCheck() { if (!SessionState.GetBool(Key, false)) return; EditorApplication.update += Tick; Application.logMessageReceived += Listen; }

        public static void Run()
        {
            try { Build(); SessionState.SetBool(Key, true); EditorApplication.EnterPlaymode(); } catch (Exception e) { Debug.LogException(e); if (Application.isBatchMode) RunMany.Exit(1); }
        }

        [MenuItem("RPG/성장 시험 방 만들기")]
        public static void Build()
        {
            var scene = EditorSceneManager.NewScene(NewSceneSetup.EmptyScene, NewSceneMode.Single); WeaponRangeBuilder.Light(); var world = AssetDatabase.LoadAssetAtPath<GameObject>(WeaponAssembler.WorldPrefab); if (world != null) PrefabUtility.InstantiatePrefab(world);
            var floor = GameObject.CreatePrimitive(PrimitiveType.Plane); floor.name = "Ground"; floor.transform.localScale = new Vector3(30, 1, 30); floor.GetComponent<MeshRenderer>().sharedMaterial = WeaponRangeBuilder.Mat("Ground", new Color32(104, 96, 84, 255), .1f);
            var player = new GameObject("Player"); player.transform.position = new Vector3(0, .05f, 0); var c = player.AddComponent<CharacterController>(); c.height = 1.8f; c.radius = .35f; c.center = new Vector3(0, .9f, 0); c.stepOffset = .35f; c.slopeLimit = 48f;
            var cam = new GameObject("CameraPivot").AddComponent<Camera>(); cam.transform.SetParent(player.transform, false); cam.transform.localPosition = new Vector3(0, 1.65f, 0); cam.nearClipPlane = .03f; cam.fieldOfView = 70f; cam.tag = "MainCamera"; cam.GetUniversalAdditionalCameraData().renderPostProcessing = true; cam.gameObject.AddComponent<AudioListener>();
            var so = new SerializedObject(player.AddComponent<FirstPersonController>()); so.FindProperty("cameraPivot").objectReferenceValue = cam.transform; so.ApplyModifiedPropertiesWithoutUndo(); player.AddComponent<Interactor>();
            player.AddComponent<ViewModel>().Configure(cam, AssetDatabase.LoadAssetAtPath<GameObject>(WeaponAssembler.ArmsPrefab)); player.AddComponent<WeaponArsenal>().Configure(WeaponAssembler.AllWeapons(), WeaponAssembler.AllGrenades()); player.AddComponent<PlayerHealth>(); player.AddComponent<PlayerGrowth>(); player.AddComponent<RPG.FirstPerson.PlayerView>();
            GrowthCapsuleMaker.Make(null, new Vector3(0, 0, 4f), Quaternion.Euler(0, 180, 0)); EditorSceneManager.SaveScene(scene, ScenePath);
        }

        private static void Listen(string text, string trace, LogType type) { if (type != LogType.Exception && type != LogType.Error && type != LogType.Assert || !EditorApplication.isPlaying) return; errors++; firstError ??= $"{text} {trace}"; }
        private static void Report(string what, bool ok, string note = "") { if (ok) passed++; else failures++; Debug.Log($"[GrowthCheck] {(ok ? "통과" : "실패")}: {what} {note}"); }

        /// <summary>한 프레임에 한 걸음. float를 내면 그만큼(초) 기다리고, IEnumerator를 내면 그것을 먼저 끝낸다.</summary>
        private static void Tick()
        {
            if (!EditorApplication.isPlaying || Time.time < 1f || Time.frameCount == lastFrame) return; lastFrame = Time.frameCount; if (!started) { started = true; stack.Push(Script()); } if (Time.time < wait) return;
            try { while (stack.Count > 0) { IEnumerator top = stack.Peek(); if (!top.MoveNext()) { stack.Pop(); continue; } if (top.Current is IEnumerator inner) { stack.Push(inner); continue; } if (top.Current is float s) wait = Time.time + s; return; } }
            catch (Exception e) { Report("검사 도중 예외", false, e.ToString()); stack.Clear(); }
            Finish();
        }

        private static PlayerGrowth growth;
        private static PlayerHealth health;
        private static CharacterController body;
        private static FirstPersonController look;
        private static WeaponArsenal arsenal;
        private static AbilityUser user;
        private static Transform eye;
        private static Keyboard keys;
        private static GrowthData Data => GrowthData.I;
        private static StatSheet Stats => StatSheet.Player;

        private static void Stand(Vector3 at, float yaw = 0f) { body.enabled = false; body.transform.SetPositionAndRotation(at + Vector3.up * .05f, Quaternion.Euler(0, yaw, 0)); eye.localRotation = Quaternion.identity; body.enabled = true; Physics.SyncTransforms(); }
        private static void Press(params UnityEngine.InputSystem.Key[] held) => InputSystem.QueueStateEvent(keys, new KeyboardState(held));
        private static float Hurt(float amount, DamageType type = DamageType.Pierce) { health.Treat(); health.Heal(1e5f); float was = health.Health; health.TakeDamage(new DamageInfo { amount = amount, type = type, point = health.Center, direction = Vector3.forward }); float d = was - health.Health; health.Heal(1e5f); return d; }
        private static bool Near(float a, float b, float slack = .02f) => Mathf.Abs(a - b) <= Mathf.Max(.001f, Mathf.Abs(b) * slack);
        private static int Allocations(Action act) { act(); Recorder r = Recorder.Get("GC.Alloc"); r.FilterToCurrentThread(); r.enabled = false; r.enabled = true; act(); r.enabled = false; int n = r.sampleBlockCount; r.CollectFromAllThreads(); return n; }
        /// <summary>창 없이 돌 때는 화면을 찍을 수 없어 카메라로 그린다(UI는 빠진다). of가 있으면 그것 앞의 다른 자리에서 찍는다.</summary>
        private static IEnumerator View(string name, Transform of, Vector3 from, Vector3 to)
        {
            string dir = Environment.GetEnvironmentVariable("RPG_SHOTS"); if (string.IsNullOrEmpty(dir)) yield break; Directory.CreateDirectory(dir); Camera cam = Camera.main; GameObject own = null;
            if (of != null) { own = new GameObject("ViewCam"); cam = own.AddComponent<Camera>(); cam.fieldOfView = 50f; cam.nearClipPlane = .03f; cam.GetUniversalAdditionalCameraData().renderPostProcessing = true; own.transform.position = of.TransformPoint(from); own.transform.LookAt(of.TransformPoint(to)); }
            var rt = new RenderTexture(1280, 720, 24, RenderTextureFormat.ARGB32, RenderTextureReadWrite.sRGB); cam.targetTexture = rt; for (int i = 0; i < 3; i++) yield return null;
            var t = new Texture2D(1280, 720, TextureFormat.RGB24, false); RenderTexture.active = rt; t.ReadPixels(new Rect(0, 0, 1280, 720), 0, 0); RenderTexture.active = null; cam.targetTexture = null; File.WriteAllBytes($"{dir}/growth_{name}.jpg", t.EncodeToJPG(90)); Object.Destroy(t); rt.Release(); Object.Destroy(rt); if (own != null) Object.Destroy(own);
        }
        /// <summary>어두운 방처럼 꾸미고 시술을 처음부터 끝까지 눈으로 찍는다(초당 10장). 도구 끝이 아래팔에 닿는 거리도 잰다.</summary>
        private static IEnumerator Film(GrowthCapsule pod)
        {
            var suns = Object.FindObjectsByType<Light>(FindObjectsSortMode.None).Where(l => l.type == LightType.Directional && l.enabled).ToList(); foreach (Light l in suns) l.enabled = false; float amb = RenderSettings.ambientIntensity, refl = RenderSettings.reflectionIntensity; RenderSettings.ambientIntensity = .12f; RenderSettings.reflectionIntensity = .15f; Color flat = RenderSettings.ambientLight; RenderSettings.ambientLight = flat * .12f;
            var room = new GameObject("FilmRoom").transform; foreach ((Vector3 at, Vector3 size) in new[] { (new Vector3(0, 1.5f, -4.2f), new Vector3(8, 3.2f, .1f)), (new Vector3(0, 3.1f, 0), new Vector3(8, .1f, 9)), (new Vector3(-3, 1.5f, 0), new Vector3(.1f, 3.2f, 9)), (new Vector3(3, 1.5f, 0), new Vector3(.1f, 3.2f, 9)) }) { var w = GameObject.CreatePrimitive(PrimitiveType.Cube); w.transform.SetParent(room); w.transform.position = pod.transform.TransformPoint(new Vector3(at.x, at.y, -at.z)); w.transform.localScale = size; w.GetComponent<MeshRenderer>().sharedMaterial = WeaponRangeBuilder.Mat("Ground", new Color32(104, 96, 84, 255), .1f); }
            var bulb = new GameObject("Bulb").AddComponent<Light>(); bulb.transform.SetParent(room); bulb.transform.position = pod.transform.TransformPoint(new Vector3(.8f, 2.7f, 2.4f)); bulb.type = LightType.Point; bulb.range = 8f; bulb.intensity = 2.2f; bulb.color = new Color(1f, .94f, .84f);
            Time.captureDeltaTime = 1f / 30f; yield return View("film_inside", null, Vector3.zero, Vector3.zero); pod.Operate(() => true, Data.surgerySeconds); float worst = 0f, start = Time.time; int n = 0;
            while (pod.Now == GrowthCapsule.Stage.Surgery && n < 60) { yield return View($"film_{n++:00}", null, Vector3.zero, Vector3.zero); float s = Time.time - start; if (s > 2.2f && s < 3.4f) worst = Mathf.Max(worst, pod.arms.left.miss, pod.arms.right.miss); if (n == 12 || n == 25) yield return View($"side_{n}", pod.transform, new Vector3(.1f, 1.95f, 1.35f), new Vector3(0, 1.55f, .1f)); }
            Time.captureDeltaTime = 0f; Report("시술 팔이 아래팔에 닿는다", pod.arms != null && worst < .03f && n > 20, $"가장 먼 때 {worst * 100f:F1}cm, 사진 {n}장"); Object.Destroy(room.gameObject); foreach (Light l in suns) l.enabled = true; RenderSettings.ambientIntensity = amb; RenderSettings.reflectionIntensity = refl; RenderSettings.ambientLight = flat;
        }
        private static IEnumerator Shot(string name)
        {
            string dir = Environment.GetEnvironmentVariable("RPG_SHOTS"); if (string.IsNullOrEmpty(dir)) yield break; Directory.CreateDirectory(dir); if (Application.isBatchMode) { yield return View(name, null, Vector3.zero, Vector3.zero); yield break; } yield return null; ScreenCapture.CaptureScreenshot($"{dir}/growth_{name}.png"); yield return null; yield return null;
        }

        private static IEnumerator Script()
        {
            growth = PlayerGrowth.I; health = growth.GetComponent<PlayerHealth>(); body = growth.GetComponent<CharacterController>(); look = growth.GetComponent<FirstPersonController>(); arsenal = growth.GetComponent<WeaponArsenal>(); user = growth.GetComponent<AbilityUser>(); eye = growth.GetComponentInChildren<Camera>().transform; arsenal.Scripted = true;
            InputSystem.settings.backgroundBehavior = InputSettings.BackgroundBehavior.IgnoreFocus; InputSystem.settings.editorInputBehaviorInPlayMode = InputSettings.EditorInputBehaviorInPlayMode.AllDeviceInputAlwaysGoesToGameView; keys = InputSystem.AddDevice<Keyboard>("CheckKeys");
            List<string> bad = Data.Problems(); Report("데이터의 앞뒤가 맞다", bad.Count == 0 && Data.roots.Length == 6, bad.Count == 0 ? $"루트 {Data.roots.Length}, 신체 {Data.body.Length}, 사이버웨어 {Data.wares.Length}, 기술 {Data.skills.Length}" : string.Join(" / ", bad));
            Report("루트마다 움직이는 능력이 있다", Data.abilities.Length == 6 && Data.starts.Length == 6, ""); Sheet(); growth.AddStock("ore_energy", 5000); yield return Bodies(); yield return Abilities(); yield return Capsule(); Save();
        }

        // ---------- 능력치 표 ----------
        private static void Sheet()
        {
            var s = new StatSheet(); s.Set("a", new[] { new StatMod { key = Stat.Recoil, mul = .5f } }); s.Set("b", new[] { new StatMod { key = Stat.Recoil, add = 1f } }); bool ok = Near(s[Stat.Recoil], 1f); s.Set("a", new[] { new StatMod { key = Stat.Recoil, mul = .25f } }); ok &= Near(s[Stat.Recoil], .5f); s.Remove("a"); ok &= Near(s[Stat.Recoil], 2f); s.Remove("b"); ok &= Near(s[Stat.Recoil], 1f);
            Report("능력치: 출처별로 얹고, 갈고, 뺀다", ok); float sum = 0f; int n = Allocations(() => { for (int i = 0; i < 1000; i++) sum += Stats[Stat.DamageTaken]; }); Report("능력치 읽기는 할당이 없다", n == 0, $"{n}번");
        }

        // ---------- 신체 강화 ----------
        private static IEnumerator Run(Action<float> top, Action<float> high)
        {
            Stand(new Vector3(40, 0, -60)); yield return .3f; float most = 0f, peak = 0f, ground = body.transform.position.y; Press(UnityEngine.InputSystem.Key.W, UnityEngine.InputSystem.Key.LeftShift); float until = Time.time + 1.2f; while (Time.time < until) { yield return null; Vector3 v = look.Velocity; v.y = 0f; most = Mathf.Max(most, v.magnitude); }
            Press(); yield return .4f; Press(UnityEngine.InputSystem.Key.Space); until = Time.time + .9f; while (Time.time < until) { yield return null; peak = Mathf.Max(peak, body.transform.position.y - ground); } Press(); yield return .3f; top(most); high(peak);
        }

        private static float Kick() { WeaponData gun = arsenal.Current.data; Quaternion was = eye.localRotation; UnityEngine.Random.InitState(7); arsenal.View.Kick(gun); arsenal.View.Look(.05f); return Quaternion.Angle(was, eye.localRotation); }
        private static IEnumerator Punch(Action<float> result) { RangeTarget t = WeaponRangeBuilder.Target("Punch", body.transform.position + Vector3.forward * 1.1f); t.maxHealth = 1e6f; yield return .2f; eye.LookAt(t.transform.position + Vector3.up * 1.15f); arsenal.Bash(); yield return 1.5f; result(t.Taken); eye.localRotation = Quaternion.identity; Object.Destroy(t.gameObject); yield return .2f; }
        private static IEnumerator Shoved(Action<float> result) { Stand(new Vector3(40, 0, -60)); yield return .2f; Vector3 was = body.transform.position; health.Push(Vector3.right * 8f); yield return 1.2f; result(Vector3.Distance(was, body.transform.position)); }

        private static IEnumerator Bodies()
        {
            float run0 = 0, jump0 = 0, run1 = 0, jump1 = 0, hit0 = 0, hit1 = 0, push0 = 0, push1 = 0, kick0 = 0, kick1 = 0, spread0 = 0, spread1 = 0; bool armed = arsenal.WeaponCount > 0; yield return Run(v => run0 = v, v => jump0 = v); yield return Shoved(v => push0 = v);
            if (armed) { yield return Punch(v => hit0 = v); yield return 1f; kick0 = Kick(); yield return 2f; spread0 = arsenal.Current.Spread(0f); }
            int stock = growth.Stock("ore_energy"), cost = 0; float max = health.maxHealth, rate = health.regenPerSecond, delay = health.regenDelay; Report("강화 전 피해는 그대로", Near(Hurt(20f), 20f));
            foreach (BodyDef b in Data.body) foreach (BodyStep l in b.levels) { cost += l.cost[0].amount; if (!growth.Raise(b)) Report($"{b.name} 올리기", false, growth.BlockRaise(b)); }
            Report("항목마다 끝 단계까지 오르고 재료가 준다", growth.Stock("ore_energy") == stock - cost, $"{stock} → {growth.Stock("ore_energy")}"); Report("끝 단계 위는 막힌다", growth.BlockRaise(Data.body[0]) != null && !growth.Raise(Data.body[0]));
            Report("피부: 덜 다친다", Near(Hurt(20f), 20f * Stats[Stat.DamageTaken]) && Stats[Stat.DamageTaken] < 1f, $"20 → {Hurt(20f):F1}"); Report("폐: 독을 견딘다", Near(Hurt(20f, DamageType.Poison), 20f * Stats[Stat.DamageTaken] * Stats[Stat.PoisonTaken]), $"20 → {Hurt(20f, DamageType.Poison):F1}");
            Report("뼈: 최대 체력", Near(health.maxHealth, max * Stats[Stat.MaxHealth]) && health.maxHealth > max, $"{max:F0} → {health.maxHealth:F0}"); Report("심장: 회복", health.regenPerSecond > rate && health.regenDelay < delay, $"초당 {rate:F1} → {health.regenPerSecond:F1}, {delay:F1}초 → {health.regenDelay:F1}초 뒤");
            yield return Run(v => run1 = v, v => jump1 = v); yield return Shoved(v => push1 = v); Report("근육: 달리기", Near(run1 / run0, Stats[Stat.SprintSpeed], .03f), $"{run0:F2} → {run1:F2}m/s"); Report("근육: 점프", Near(jump1 / jump0, Stats[Stat.JumpHeight], .08f), $"{jump0:F2} → {jump1:F2}m"); Report("뼈: 덜 밀린다", push1 < push0 * (Stats[Stat.PushTaken] + .1f), $"{push0:F2} → {push1:F2}m");
            if (armed)
            {
                yield return Punch(v => hit1 = v); yield return 1f; kick1 = Kick(); yield return 2f; spread1 = arsenal.Current.Spread(0f);
                Report("근육: 근접 피해", hit0 > 0f && Near(hit1 / hit0, Stats[Stat.MeleeDamage]), $"{hit0:F0} → {hit1:F0}"); Report("신경: 반동", Near(kick1 / kick0, Stats[Stat.Recoil], .06f), $"{kick0:F2} → {kick1:F2}도"); Report("신경: 퍼짐", Near(spread1 / spread0, Stats[Stat.Sway]), $"{spread0:F2} → {spread1:F2}도");
            }
            else Debug.Log("[GrowthCheck] 무기가 없어 반동, 퍼짐, 근접은 건너뜀");
            var senses = growth.GetComponent<GrowthSenses>(); Report("감각: 어둠을 밝히는 볼륨", growth.transform.Find("DarkSight") != null); CreatureData prey = CreatureAssembler.Load("hive_runner"); if (prey == null || prey.prefab == null) yield break;
            Stand(new Vector3(-40, 0, -60)); Creature c = CreatureWorld.Spawn(prey, body.transform.position + new Vector3(10, 0, -10), 0f); bool heard = false; float until = Time.time + 8f; health.Invulnerable = true; while (Time.time < until && !heard) { yield return null; heard = senses.Heard > 0; if (c != null && !c.Engaged) c.Hear(body.transform.position, 1f); }
            Report("감각: 등 뒤의 기척이 들린다", heard, ""); yield return Shot("sense"); if (c != null) Object.Destroy(c.gameObject); health.Invulnerable = false; yield return .2f;
        }

        // ---------- 능력 ----------
        private static AbilityDef Learn(string skill) { SkillDef s = Data.Skill(skill); string block = growth.BlockLearn(s); if (block != null) Report($"{s.name} 배우기", false, block); growth.Learn(s); return Data.Ability(s.ability); }

        private static IEnumerator Abilities()
        {
            AbilityDef push = Learn("psi_push"), turret = Learn("mech_turret"), seize = Learn("hack_seize"), slam = Learn("force_slam"), hide = Learn("gene_hide"); SkillDef tune = Data.Skill("cyber_burst_tune"); Report("먼저 필요한 것이 없으면 못 배운다", growth.BlockLearn(tune) != null, growth.BlockLearn(tune)); WareDef legs = Data.Ware("ware_leg_burst"); Report("사이버웨어 달기", growth.Equip(legs) && growth.Worn(legs)); AbilityDef dash = Data.Ability(legs.ability); Report("루트를 섞어 여섯 능력을 다 얻는다", user.Known.Count == 6, $"{user.Known.Count}"); yield return Shot("ability");
            CreatureData prey = CreatureAssembler.Load("hive_runner"); bool alive = prey != null && prey.prefab != null; health.Invulnerable = true;

            Stand(new Vector3(0, 0, -40)); Creature c = null; if (alive) { c = CreatureWorld.Spawn(prey, new Vector3(0, 0, -36), 180f); c.enabled = true; } var crate = GameObject.CreatePrimitive(PrimitiveType.Cube); crate.transform.position = new Vector3(1.2f, .5f, -36.5f); crate.AddComponent<Rigidbody>().mass = 20f; yield return .15f;
            float far = c != null ? Vector3.Distance(c.transform.position, body.transform.position) : 0f, life = c != null ? c.Health : 0f, box = crate.transform.position.z; Report("밀치기: 쓴다", user.Use(push)); Report("밀치기: 바로는 다시 못 쓴다", !user.Use(push)); yield return .55f;
            if (c != null) { Report("밀치기: 생물이 날아간다", c.Dead || Vector3.Distance(c.transform.position, body.transform.position) > far + 1.5f, $"{far:F1} → {Vector3.Distance(c.transform.position, body.transform.position):F1}m, 체력 {life:F0} → {c.Health:F0}"); Object.Destroy(c.gameObject); } yield return .5f; Report("밀치기: 상자가 밀린다", crate.transform.position.z > box + .5f, $"{crate.transform.position.z - box:F1}m"); Object.Destroy(crate);

            Stand(new Vector3(30, 0, -40)); RangeTarget t = WeaponRangeBuilder.Target("SlamTarget", new Vector3(30, 0, -38)); t.maxHealth = 1e6f; if (alive) c = CreatureWorld.Spawn(prey, new Vector3(31.5f, 0, -41.5f), 0f); yield return .15f; life = c != null ? c.Health : 0f; health.Invulnerable = false; health.Heal(1e5f); float mine = health.Health; user.Use(slam); bool safe = health.Health >= mine; health.Invulnerable = true; yield return null;
            Report("강타: 둘레가 다치고 나는 다치지 않는다", t.Taken > 0f && safe, $"과녁 {t.Taken:F0}"); if (c != null) { Report("강타: 생물이 다친다", c.Dead || c.Health < life, $"{life:F0} → {c.Health:F0}"); Object.Destroy(c.gameObject); } Object.Destroy(t.gameObject);

            Stand(new Vector3(60, 0, -40)); yield return .2f; Vector3 from = body.transform.position; user.Use(dash); yield return .5f; float went = Vector3.Distance(from, body.transform.position); Report("가속: 한순간에 나아간다", went > 2.5f && went < 7f, $"{went:F1}m"); growth.Unequip(legs); Report("다리를 떼면 능력도 없다", !user.Known.Contains(dash) && !user.Use(dash));
            health.Invulnerable = false; float plain = Hurt(20f); user.Use(hide); float hard = Hurt(20f); Report("보호 피부: 덜 다친다", Near(hard, plain * .45f, .05f), $"{plain:F1} → {hard:F1}"); yield return hide.seconds + .3f; Report("보호 피부: 끝나면 돌아온다", Near(Hurt(20f), plain), "");

            if (Ballistics.I == null) { Report("포탑과 빼앗기", false, "WeaponWorld 프리팹이 없어 총알이 없다"); yield break; }
            Stand(new Vector3(90, 0, -40)); yield return .2f; Report("포탑: 세운다", user.Use(turret) && user.Turret != null); yield return Shot("turret"); if (user.Turret == null) yield break; t = WeaponRangeBuilder.Target("TurretTarget", new Vector3(96, 0, -28)); t.maxHealth = 1e6f; yield return .1f; var gun = user.Turret.GetComponent<RPG.Machines.GunTurret>(); gun.Forced = t.transform; float until = Time.time + 6f; while (t.Taken <= 0f && Time.time < until) yield return null; Report("포탑: 겨누고 맞힌다", t.Taken > 0f, $"피해 {t.Taken:F0}, 어긋남 {gun.Error:F1}도"); gun.Forced = null; Object.Destroy(t.gameObject);
            if (alive) { c = CreatureWorld.Spawn(prey, new Vector3(100, 0, -30), 0f); yield return null; life = c.Health; until = Time.time + 8f; health.Invulnerable = true; while (c != null && !c.Dead && c.Health >= life && Time.time < until) yield return null; Report("포탑: 군체를 스스로 쏜다", c == null || c.Dead || c.Health < life); if (c != null) Object.Destroy(c.gameObject); health.Invulnerable = false; } Object.Destroy(user.Turret);

            Stand(new Vector3(120, 0, -40)); GameObject enemy = PlacedTurret.Make(new Vector3(120, 0, -28), Quaternion.Euler(0, 180, 0), 6f, 35f); var side = enemy.AddComponent<MachineSide>(); health.Treat(); health.Heal(1e5f); mine = health.Health; until = Time.time + 6f; while (health.Health >= mine && Time.time < until) yield return null; Report("적대 포탑이 나를 쏜다", health.Health < mine, $"{mine:F0} → {health.Health:F0}"); health.Invulnerable = true;
            eye.LookAt(enemy.transform.position + Vector3.up * .7f); Report("빼앗기: 잇기 시작한다", user.Use(seize)); yield return seize.seconds * .5f; Report("빼앗기: 아직 적이다", side.side == MachineSide.Side.Hostile && user.Casting > 0f, $"{user.Casting:F2}"); yield return Shot("seize"); yield return seize.seconds * .7f; Report("빼앗기: 내 편이 된다", side.side == MachineSide.Side.Player); yield return .5f; health.Invulnerable = false; health.Treat(); health.Heal(1e5f); mine = health.Health; yield return 2f; Report("빼앗은 포탑은 나를 쏘지 않는다", health.Health >= mine - .01f); Object.Destroy(enemy); eye.localRotation = Quaternion.identity;
            if (alive) { c = CreatureWorld.Spawn(prey, new Vector3(120, 0, -30), 180f); yield return seize.cooldown; if (c != null) { Vector3 d = c.body.Chest - eye.position; eye.rotation = Quaternion.LookRotation(d); Physics.SyncTransforms(); Report("빼앗기: 생체형에는 통하지 않는다", !user.Use(seize)); Object.Destroy(c.gameObject); } eye.localRotation = Quaternion.identity; }
        }

        // ---------- 캡슐 ----------
        private static Button Find(GrowthCapsule capsule, string css, string text = null)
        {
            foreach (UIDocument d in capsule.GetComponentsInChildren<UIDocument>()) foreach (Button b in d.rootVisualElement.Query<Button>(className: css).ToList()) if (text == null || b.text.StartsWith(text)) return b; return null;
        }
        private static void Click(Button b) { using NavigationSubmitEvent e = NavigationSubmitEvent.GetPooled(); e.target = b; b.SendEvent(e); }

        private static IEnumerator Capsule()
        {
            var capsule = Object.FindFirstObjectByType<GrowthCapsule>(); Stand(new Vector3(0, 0, 1.6f)); yield return .3f; eye.LookAt(capsule.transform.position + Vector3.up * 1.3f); yield return null; yield return null; Report("캡슐이 시선에 잡힌다", growth.GetComponent<Interactor>().Current as Object == capsule); yield return Shot("capsule"); Transform pod = capsule.transform; yield return View("capsule_open", pod, new Vector3(1.6f, 1.7f, 2.9f), new Vector3(0, 1.3f, 0)); yield return View("capsule_back", pod, new Vector3(1.9f, 1.9f, -3f), new Vector3(0, 1.3f, 0)); yield return View("capsule_far", pod, new Vector3(1.5f, 1.7f, 9f), new Vector3(0, 1.3f, 0));
            int beats = 0, ends = 0; Action<GrowthCapsule.Cue, Vector3, float> count = (cue, at, k) => { if (cue == GrowthCapsule.Cue.HeartBeat) beats++; else if (cue == GrowthCapsule.Cue.SurgeryEnd) ends++; }; GrowthCapsule.Cued += count; Vector3 was = body.transform.position;
            capsule.Interact(growth.GetComponent<Interactor>()); yield return 1.5f; Report("들어가면 창이 열린다", capsule.Now == GrowthCapsule.Stage.Inside && capsule.Window.Visible && UiFocus.Busy && !look.enabled); foreach ((GrowthWindow.Tab tab, string name) in new[] { (GrowthWindow.Tab.Start, "start"), (GrowthWindow.Tab.Body, "body"), (GrowthWindow.Tab.Ware, "ware"), (GrowthWindow.Tab.Skill, "skill") }) { capsule.Window.Open(tab); yield return Shot("window_" + name); }
            capsule.Window.Open(GrowthWindow.Tab.Ware, "ware_arm_damper"); yield return null; Button go = Find(capsule, "do"); Report("장착 단추가 있다", go != null && go.enabledSelf); if (go != null) Click(go); yield return .1f; Report("시술이 시작된다", capsule.Now == GrowthCapsule.Stage.Surgery && !capsule.Window.Visible); yield return View("arms_1", pod, new Vector3(.1f, 1.75f, 1.6f), new Vector3(0, 1.6f, 0)); yield return Data.surgerySeconds * .3f; yield return Shot("surgery"); yield return Data.surgerySeconds * .2f; yield return View("arms_2", pod, new Vector3(.1f, 1.75f, 1.6f), new Vector3(0, 1.6f, 0)); for (float end = Time.time + 10f; capsule.Now == GrowthCapsule.Stage.Surgery && Time.time < end;) yield return null; yield return .4f;
            Report("시술 뒤 달려 있다", growth.Worn(Data.Ware("ware_arm_damper")) && capsule.Window.Visible); Report("심장 소리와 끝 신호", beats >= 3 && ends == 1, $"심장 {beats}번"); GrowthCapsule.Cued -= count;
            // 두 번째부터는 길게 눌러 건너뛴다. 효과는 그대로 붙는다
            bool done = false; capsule.Operate(() => done = true, Data.surgerySeconds); yield return .1f; float from = Time.time; Press(UnityEngine.InputSystem.Key.Space); yield return .5f; yield return Shot("surgery_skip"); for (float end = Time.time + 4f; capsule.Now == GrowthCapsule.Stage.Surgery && Time.time < end;) yield return null; Press(); yield return .5f; Report("길게 눌러 건너뛴다", done && capsule.Now == GrowthCapsule.Stage.Inside && capsule.Window.Visible && Time.time - from < 3.5f, $"{Time.time - from:F1}초");
            if (capsule.arms != null && !string.IsNullOrEmpty(Environment.GetEnvironmentVariable("RPG_SHOTS"))) yield return Film(capsule);
            Click(Find(capsule, "button", "나가기")); yield return 1.5f; Report("나오면 제자리와 조작이 돌아온다", capsule.Now == GrowthCapsule.Stage.Empty && look.enabled && body.enabled && !UiFocus.Busy && Vector3.Distance(was, body.transform.position) < .2f, $"{Vector3.Distance(was, body.transform.position):F2}m"); if (arsenal.WeaponCount > 0) Report("총을 다시 든다", arsenal.Current != null);
            // 강화복을 입었으면 안내가 나오고, 들어가면서 벗는다
            var suit = new TrySuit { On = true }; GrowthCapsule.Suit = suit; yield return .2f; bool told = capsule.Prompt.Contains("강화복을 벗어야"); yield return Shot("capsule_suit"); capsule.Interact(growth.GetComponent<Interactor>()); yield return 1.5f; Report("강화복을 벗고 들어간다", told && !suit.On && capsule.Now == GrowthCapsule.Stage.Inside);
            capsule.Leave(); yield return 1.5f; suit.On = suit.stuck = true; capsule.Interact(growth.GetComponent<Interactor>()); yield return 1.5f; Report("벗지 못하면 들어가지 않는다", capsule.Now == GrowthCapsule.Stage.Empty && look.enabled && Vector3.Distance(was, body.transform.position) < .2f); GrowthCapsule.Suit = null;
        }
        private class TrySuit : GrowthCapsule.IPowerSuit { public bool stuck; public bool On { get; set; } public bool TakeOff() { if (stuck) return false; On = false; return true; } }

        private static void Save()
        {
            string text = JsonUtility.ToJson(growth.State); float skin = Stats[Stat.DamageTaken], recoil = Stats[Stat.Recoil]; growth.Load(new GrowthState()); bool empty = Stats[Stat.DamageTaken] == 1f && user.Known.Count == 0; growth.Load(JsonUtility.FromJson<GrowthState>(text)); Report("저장했다 읽으면 그대로다", empty && Near(Stats[Stat.DamageTaken], skin) && Near(Stats[Stat.Recoil], recoil) && user.Known.Count == 5, $"능력 {user.Known.Count}");
        }

        private static void Finish()
        {
            if (keys != null) InputSystem.RemoveDevice(keys); Report("도는 동안 오류 기록 없음", errors == 0, errors == 0 ? "" : $"{errors}건, 처음: {firstError}"); Debug.Log($"[GrowthCheck] 끝: 통과 {passed}, 실패 {failures}"); EditorApplication.update -= Tick; Application.logMessageReceived -= Listen; SessionState.SetBool(Key, false);
            if (Application.isBatchMode) RunMany.Exit(failures > 0 ? 3 : 0); else EditorApplication.ExitPlaymode();
        }
    }
}
