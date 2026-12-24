using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using RPG.Creatures;
using RPG.Player;
using RPG.Weapons;
using Unity.Profiling;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;
using Object = UnityEngine.Object;

namespace RPG.EditorTools
{
    /// <summary>
    /// 생물 시험장을 실제 플레이 상태로 돌려 검사한다. 종마다: 플레이어를 알아채는가(순한 것·영역형은 먼저 경고), 다가오는가, 때려서 체력이 주는가, 총에 맞아 체력이 줄고 죽는가.
    /// 구조물: 알과 둥지가 내보내는가, 첨탑이 교신을 막다가 부서지면 그치는가. 그 밖에 총소리 듣기, 언덕에서 무리 에워싸기, 플레이어가 죽고 다시 깨어나기, 주검 치우기, 도는 동안 오류 기록 없음.
    /// 명령줄(-quit 없이, CreatureArenaBuilder로 장면을 만든 뒤에): -executeMethod RPG.EditorTools.CreaturePlayCheck.Run
    /// 모델 없이 처음부터: RunWithStandIns (없는 모델을 상자 대역으로 만들고 장면을 지은 뒤 검사한다)
    /// </summary>
    [InitializeOnLoad]
    public static class CreaturePlayCheck
    {
        private const string Key = "RPG.CreaturePlayCheck";
        private enum Step { Start, Hear, Surround, Meet, Equip, Shoot, Fall, Clean, Trial, Crowd, Hud }
        private static Step step;
        private static float mark, startGap, minGap, health0, life0, worstFloat, widest, rise;
        private static int item, errors, spawned;
        private static bool failed, engaged, warned, hurt, called, jammed;
        private static WeaponArsenal arsenal;
        private static PlayerHealth player;
        private static CharacterController body;
        private static Creature one, ally;
        private static string firstError;
        private static readonly List<Creature> pack = new List<Creature>(), corpses = new List<Creature>();
        private static readonly List<ProfilerRecorder> recorders = new List<ProfilerRecorder>();
        private static double[][] quiet, quiet60;
        private static byte[] control;
        private static void Allocate() => control = new byte[1000];
        private static string shot;
        /// <summary>환경 변수 RPG_ONLY: 이 종만 본다(쉼표로 나눈다. none이면 혼잡과 화면만).</summary>
        private static readonly string only = Environment.GetEnvironmentVariable("RPG_ONLY") ?? "";

        static CreaturePlayCheck()
        {
            if (!SessionState.GetBool(Key, false)) return; EditorApplication.update += Tick; Application.logMessageReceived += Listen;
        }

        public static void Run()
        {
            EditorSceneManager.OpenScene(CreatureArenaBuilder.ScenePath); SessionState.SetString(Key + ".Posture", string.Join(" / ", CreatureCatalog.All.Where(e => !e.structure).Select(CreatureAssembler.Posture).Where(s => s != ""))); SessionState.SetBool(Key, true); EditorApplication.EnterPlaymode();
        }

        public static void RunWithStandIns()
        {
            try { if (CreatureAssembler.Build(true).Count > 0) { RunMany.Exit(2); return; } Environment.SetEnvironmentVariable("RPG_STANDINS", "1"); SessionState.SetString(Key + ".Region", CreatureTrials.Region()); CreatureArenaBuilder.Build(); Run(); } catch (Exception e) { Debug.LogException(e); if (Application.isBatchMode) RunMany.Exit(1); }
        }

        private static void Listen(string text, string trace, LogType type)
        {
            if (type != LogType.Exception && type != LogType.Error && type != LogType.Assert || !EditorApplication.isPlaying) return; errors++; firstError ??= $"{text} {trace}";
        }

        private static CreatureCatalog.Entry E => CreatureCatalog.All[item];
        private static CreatureData D => CreatureAssembler.Load(E.id);
        /// <summary>처음 세우는 거리: 종의 감각과 성격에 맞춘다.</summary>
        private static float Range(CreatureCatalog.Entry e, CreatureData d) => e.structure ? e.radius + (e.work == HiveStructure.Work.Egg ? 3f : 9f) : d.temper == Temper.Docile || d.temper == Temper.Territorial ? d.territory * .7f + d.length * .5f : d.Rooted ? Mathf.Min(16f, d.territory * .5f + d.radius) : Mathf.Min(d.length * .5f + 18f, d.sight * .6f);

        private static void Tick()
        {
            if (!EditorApplication.isPlaying || Time.time < 1.5f) return; float t = Time.time - mark;
            switch (step)
            {
                case Step.Start:
                    arsenal = Object.FindFirstObjectByType<WeaponArsenal>(); player = PlayerHealth.I; string placed = SessionState.GetString(Key + ".Region", "-"); if (placed != "-") Report("첫 지역 배치", placed == "", placed); string posture = SessionState.GetString(Key + ".Posture", "-"); Report("몸이 바로 서 있다(머리가 위, 발이 땅)", posture == "", posture); Report("플레이어 체력이 있다", player != null, ""); if (player == null) { Finish(); return; }
                    body = player.GetComponent<CharacterController>(); player.GetComponent<FirstPersonController>().enabled = false; arsenal.Scripted = true; for (int i = 0; i < arsenal.WeaponCount; i++) if (arsenal.DataAt(i).id == "rifle_gauss") arsenal.Equip(i); Creature.CorpseSeconds = 1f;
                    player.maxHealth = 1e5f; player.regenPerSecond = 0f; player.Heal(1e5f); Stand(new Vector3(-180, .05f, -120));
                    int own = 0; Vector3 from = arsenal.View.Eye.position; for (int a = 0; a <= 90; a += 5) for (int b = 0; b < 360; b += 15) if (Area.Ray(from, Quaternion.Euler(a, b, 0) * Vector3.forward, out RaycastHit self, 3f, arsenal.gameObject) && self.collider == player.Body) own++; /* 총이 쓰는 것과 같은 레이 */ Report("내려다보고 쏴도 제 몸에 맞지 않는다", own == 0, $"{own}줄이 제 몸에 걸림, 눈 높이 {from.y - player.transform.position.y:F2}m"); CreatureData ear = CreatureAssembler.Load("wild_stalker"); if (only != "" || ear == null || ear.prefab == null) { item = -1; Next(); break; }
                    one = CreatureWorld.Spawn(ear, body.transform.position + Vector3.forward * 50f, 0f); Go(Step.Hear); break; // 등을 돌리고 있다

                case Step.Hear:
                    if (t < 1f) return; if (t < 1.1f && one.Now != Creature.State.Investigate) WeaponSounds.Play(SoundCue.Shot, player.transform.position, 1f); bool heard = one.Now == Creature.State.Investigate || one.Engaged; if (!heard && t < 3f) return;
                    Report("총소리를 듣고 살피러 온다", heard, $"상태 {one.Now}"); Object.Destroy(one.gameObject); pack.Clear(); Vector3 hill = CreatureArenaBuilder.Hills; if (CreatureWorld.Ground(hill, 60f, 80f, out RaycastHit g)) hill = g.point; Stand(hill + Vector3.up * .1f);
                    int id = CreatureWorld.NewPack(); for (int i = 0; i < 4; i++) pack.Add(CreatureWorld.Spawn(CreatureAssembler.Load("wild_stalker"), hill + new Vector3(i * 2.5f - 4f, 0f, 24f), 180f, id)); widest = 360f; worstFloat = 0f; Go(Step.Surround); break;

                case Step.Surround: // 언덕에서 무리가 저마다 다른 쪽에서 온다
                    var angles = new List<float>(); foreach (Creature c in pack) { if (c == null || c.Dead) continue; Vector3 v = c.transform.position - player.transform.position; if (c.PlayerGap < 14f) angles.Add(Mathf.Atan2(v.x, v.z) * Mathf.Rad2Deg); if (!c.Mover.Airborne && CreatureWorld.Ground(c.transform.position, 1.5f, 3f, out RaycastHit under)) worstFloat = Mathf.Max(worstFloat, Mathf.Abs(under.point.y - c.transform.position.y)); }
                    if (angles.Count == 4) { angles.Sort(); float gap = angles[0] + 360f - angles[3]; for (int i = 1; i < 4; i++) gap = Mathf.Max(gap, angles[i] - angles[i - 1]); widest = Mathf.Min(widest, gap); }
                    if (widest > 200f && t < 25f) return; Report("무리가 에워싼다", widest <= 200f, $"빈 각 {widest:F0}도, {t:F1}초"); Report("언덕에서 발이 땅에 붙어 있다", worstFloat < .5f, $"가장 뜬 높이 {worstFloat:F2}m"); item = -1; Next(); break;

                case Step.Meet:
                    if (one == null) { if (!E.structure) { Report($"{E.name}: 살아 있다", false, "맞기도 전에 사라졌다"); Next(); return; } } else Watch(); bool seen = Seen(t); if (!seen && t < 30f) return; Judge(t); break;

                case Step.Equip: // 다시 세워야 하면(스스로 터진 것) 세우고 쏜다
                    if (t < .4f || arsenal.Switching) return; string fit = D.frontArmor > .3f ? "sniper_rail" : "rifle_gauss"; if (arsenal.Current.data.id != fit) for (int i = 0; i < arsenal.WeaponCount; i++) if (arsenal.DataAt(i).id == fit) { arsenal.Equip(i); return; } player.Invulnerable = true; arsenal.Refill(); if (one == null || one.Dead) one = CreatureWorld.Spawn(D, player.transform.position + Vector3.forward * Range(E, D), 180f); one.Weaken(250f); life0 = one.Health; Go(Step.Shoot); break;

                case Step.Shoot:
                    bool dead = one == null || one.Dead; if (!dead && t < 45f) { Gun gun = arsenal.Current; if (gun.Rounds == 0 && !gun.Reloading) { arsenal.Refill(); arsenal.Reload(); } AimAt(E.structure ? one.transform.position + Vector3.up * Mathf.Min(1.2f, E.height * .4f) : one.body.Chest); arsenal.ScriptAim = true; arsenal.ScriptFire = !one.Buried && t > .5f; return; }
                    arsenal.ScriptFire = arsenal.ScriptAim = false; Report($"{E.name}: 총에 맞아 죽는다", dead, dead ? $"{t:F1}초" : $"체력 {life0:F0} → {one.Health:F0}, 거리 {one.PlayerGap:F0}m, 상태 {one.Now}, {Probe()}"); if (one != null && dead) corpses.Add(one);
                    if (E.work == HiveStructure.Work.Spire) Report($"{E.name}: 부서지면 교신이 풀린다", jammed && !HiveStructure.Jams(player.transform.position), ""); if (E.work == HiveStructure.Work.Nest) Report($"{E.name}: 부서지면 멈춘다", one == null || !one.GetComponent<HiveStructure>().enabled, ""); Next(); break;

                case Step.Fall: // 플레이어가 죽었다가 시작 자리에서 깨어난다
                    if (t < .1f) return; if (spawned == 0) { spawned = 1; player.Invulnerable = false; player.maxHealth = 100f; player.SetStart(new Vector3(0, .05f, 0), Quaternion.identity); player.TakeDamage(new DamageInfo { amount = 1e6f, point = player.Center, direction = Vector3.forward }); Report("플레이어가 쓰러진다", player.Dead, ""); return; }
                    if (player.Dead && t < 6f) return; Report("시작 자리에서 다시 깨어난다", !player.Dead && player.Health == 100f && new Vector2(player.transform.position.x, player.transform.position.z).magnitude < 1f, $"{t:F1}초, 체력 {player.Health:F0}, 자리 {player.transform.position:F1}"); Go(Step.Clean); break;

                case Step.Clean:
                    if (t < 6f) return; int left = 0; foreach (Creature c in corpses) if (c != null) left++; Report("주검이 사라진다", left == 0, $"{corpses.Count}구 가운데 {left}구 남음"); Stand(new Vector3(0, .05f, -60)); player.maxHealth = 1e5f; player.Heal(1e5f); player.Invulnerable = true; CreatureTrials.Begin(Report, Stand); Go(Step.Trial); break;

                case Step.Trial: if (!CreatureTrials.Tick()) return; Stand(new Vector3(0, .05f, -60)); player.maxHealth = 1e5f; player.Heal(1e5f); player.Invulnerable = true; spawned = 0; Go(Step.Crowd); break;

                case Step.Crowd: // 빈 장면을 먼저 재고 60마리와 견준다
                    if (spawned == 0) { if (t < 1f) return; Record(); spawned = 1; return; }
                    if (spawned == 1) { if (t < 4f) return; quiet = Read(); Application.targetFrameRate = 60; Record(); spawned = -1; return; }
                    if (spawned == -1) { if (t < 9f) return; quiet60 = Read(); Application.targetFrameRate = -1; Fill(60); mark = Time.time - 4f; spawned = 2; return; }
                    if (spawned == 2) { if (t < 10f) return; Record(); spawned = 3; return; }
                    if (spawned == 3) { if (t < 14f) return; Cost("제한 없이", Read(), quiet); Application.targetFrameRate = 60; Record(); spawned = 4; return; }
                    if (spawned == 4) { if (t < 20f) return; Cost("초당 60장", Read(), quiet60); Control(true); // 대조: 일부러 1000B씩 할당해 찾아내는지 본다
                        UnityEditorInternal.ProfilerDriver.profileEditor = false; UnityEngine.Profiling.Profiler.enabled = true; UnityEditorInternal.ProfilerDriver.enabled = true; spawned = 5; return; }
                    if (t < 21f) return; Blame(); Control(false); UnityEditorInternal.ProfilerDriver.enabled = false; UnityEngine.Profiling.Profiler.enabled = false; Application.targetFrameRate = -1; for (int i = CreatureWorld.All.Count - 1; i >= 0; i--) Object.Destroy(CreatureWorld.All[i].gameObject); spawned = 0; Go(Step.Hud); break;

                case Step.Hud: // 1인칭 화면: 오른쪽 뒤에서 한 번, 앞에서 한 번 맞은 때
                    if (spawned == 0) { if (t < 2f) return; Stand(new Vector3(0, .05f, -60)); player.maxHealth = 100f; player.Heal(100f); player.Invulnerable = false; AimAt(arsenal.View.Eye.position + Vector3.forward); pack.Clear(); pack.Add(CreatureWorld.Spawn(CreatureAssembler.Load("wild_stalker"), player.transform.position + new Vector3(0, 0, 3.5f), 180f)); pack.Add(CreatureWorld.Spawn(CreatureAssembler.Load("hive_warrior"), player.transform.position + new Vector3(3, 0, -2), 0f)); foreach (Creature c in pack) c.enabled = false; Look(); spawned = 1; mark = Time.time; return; }
                    if (spawned == 1) { if (t < .5f) return; foreach (Creature c in pack) player.TakeDamage(new DamageInfo { amount = 32f, point = player.Center, direction = Vector3.forward, source = c.gameObject }); spawned = 2; mark = Time.time; return; }
                    if (spawned == 2) { if (t < .15f) return; string dir = Environment.GetEnvironmentVariable("RPG_SHOTS"); if (string.IsNullOrEmpty(dir)) dir = Path.GetFullPath("Temp/CreatureShots"); Directory.CreateDirectory(dir); shot = $"{dir}/hud.png"; File.Delete(shot); ScreenCapture.CaptureScreenshot(shot); spawned = 3; return; }
                    if (t < 3f) return; Debug.Log($"[CreatureCheck] 화면: {(File.Exists(shot) ? shot : "찍히지 않음")}, 화면 크기 {Screen.width}x{Screen.height}, 체력 {player.Health:F0}"); Finish(); break;
            }
        }

        /// <summary>만나는 동안 일어난 일을 모은다.</summary>
        private static void Watch()
        {
            Creature.State s = one.Now; engaged |= one.Engaged || s == Creature.State.Retreat; warned |= s == Creature.State.Warn; hurt |= player.Health < health0; minGap = Mathf.Min(minGap, one.PlayerGap); if (startGap <= 0f && one.PlayerGap < 1e5f) startGap = one.PlayerGap;
            if (rise <= 0f && D.stealth == Stealth.Burrow && !one.Buried && one.body.Visible) rise = Mathf.Max(.001f, one.Mover.Gap(player.transform.position) + D.radius + .35f); called |= ally != null && ally.Engaged; jammed |= HiveStructure.Jams(player.transform.position); if (one.TryGetComponent(out HiveStructure h)) spawned = Mathf.Max(spawned, h.Alive);
        }

        private static bool Harmless(CreatureData d) { foreach (CreatureAttack a in d.attacks) if (a.damage > 0f) return false; return true; }
        private static bool Closed => minGap < startGap * .6f || minGap < 2f;
        private static bool Flees => D.fleeBelow >= 1f;
        private static bool Stands(CreatureData d) => d.Rooted || d.attackers <= 0 || Harmless(d) || Array.TrueForAll(d.attacks, a => a.Ranged); // 다가오지 않고 쏜다

        /// <summary>볼 것을 다 보았나.</summary>
        private static bool Seen(float t)
        {
            CreatureData d = D; if (E.structure) return E.work == HiveStructure.Work.None || E.work == HiveStructure.Work.Spire ? t > 1f : spawned > 0; if (Flees) return engaged && one.PlayerGap > startGap + 5f; if (d.attacks.Length > 0 && Harmless(d)) return engaged && called; return engaged && hurt && (Stands(d) || Closed);
        }

        private static void Judge(float t)
        {
            CreatureData d = D;
            if (E.structure) { if (E.brood.Length > 0) Report($"{E.name}: 새끼를 내보낸다", spawned > 0, $"{t:F1}초"); if (E.work == HiveStructure.Work.Spire) Report($"{E.name}: 교신을 막는다", jammed, ""); }
            else
            {
                Report($"{E.name}: 플레이어를 알아챈다", engaged, $"상태 {(one != null ? one.Now.ToString() : "없음")}, {t:F1}초"); if (!Flees && (d.temper == Temper.Docile || d.temper == Temper.Territorial)) Report($"{E.name}: 먼저 경고한다", warned, "");
                if (Flees) Report($"{E.name}: 달아난다", one != null && one.PlayerGap > startGap + 5f, $"{startGap:F1} → {(one != null ? one.PlayerGap : 0f):F1}m"); else if (Harmless(d)) Report($"{E.name}: 동료를 부른다", called, ""); else { if (!Stands(d)) Report($"{E.name}: 다가온다", Closed, $"{startGap:F1} → {minGap:F1}m"); Report($"{E.name}: 때린다", hurt, $"피해 {health0 - player.Health:F0}, {t:F1}초"); }
            }
            if (d.stealth == Stealth.Burrow) Report($"{E.name}: 바로 밑이 아니라 옆에서 솟는다", rise > 1.4f && rise < 2.6f, $"{rise:F2}m");
            if (ally != null) Object.Destroy(ally.gameObject); if (one != null && one.Dead) corpses.Add(one); // 알과 포자풍선은 스스로 터졌다
            if (E.work == HiveStructure.Work.Egg) { Next(); return; } Go(Step.Equip);
        }

        /// <summary>다음 종을 앞에 세운다. 앞 시험의 구역이 닿지 않게 자리를 옮긴다.</summary>
        private static void Next()
        {
            arsenal.ScriptFire = arsenal.ScriptAim = false; for (int i = CreatureWorld.All.Count - 1; i >= 0; i--) Object.Destroy(CreatureWorld.All[i].gameObject); one = ally = null; do item++; while (item < CreatureCatalog.All.Length && (D == null || D.prefab == null || only != "" && Array.IndexOf(only.Split(','), E.id) < 0)); spawned = 0;
            if (item >= CreatureCatalog.All.Length) { Stand(new Vector3(20, .05f, -60)); Go(Step.Fall); return; }
            player.Invulnerable = false; if (player.TryGetComponent(out StatusEffects s)) s.Clear(); Stand(new Vector3(-150f + item * 13f, .05f, -120f)); player.SetStart(player.transform.position, Quaternion.identity); player.Treat(); player.Heal(1e5f); health0 = player.Health; startGap = 0f; minGap = float.PositiveInfinity; rise = 0f; engaged = warned = hurt = called = jammed = false;
            Vector3 at = player.transform.position + Vector3.forward * Range(E, D); one = CreatureWorld.Spawn(D, at, 180f); if (D.attacks.Length > 0 && Harmless(D)) { CreatureData friend = CreatureAssembler.Load("hive_runner"); if (friend != null) ally = CreatureWorld.Spawn(friend, at + Vector3.forward * 45f, 0f); } Go(Step.Meet);
        }

        /// <summary>눈앞에 무엇이 있나(못 맞힐 때).</summary>
        private static string Probe()
        {
            if (one == null) return ""; Transform eye = arsenal.View.Eye; var hits = Physics.RaycastAll(eye.position, eye.forward, 30f, ~0, QueryTriggerInteraction.Ignore).OrderBy(h => h.distance).Take(4).Select(h => $"{h.collider.name}@{h.distance:F2}");
            return $"눈 {eye.position:F2} 앞 {eye.forward:F2}, 몸 {one.transform.position:F2} 가슴 {one.body.Chest:F2}, 눈이 속에 {one.body.parts.Count(c => c.enabled && (c.ClosestPoint(eye.position) - eye.position).sqrMagnitude < 1e-6f)}, 겨눈 줄 [{string.Join(" ", hits)}], 탄 {arsenal.Current.Rounds} 쏜 수 {arsenal.Current.ShotsFired} 장전 {arsenal.Current.Reloading} 바꾸기 {arsenal.Switching}";
        }

        // ---------- 프레임 시간 ----------
        private static readonly (ProfilerCategory in_, string name, string label, double unit)[] Meters = { (ProfilerCategory.Scripts, "Creature.Think", "생각 ms", 1e-6), (ProfilerCategory.Scripts, "Creature.Act", "이동·공격 ms", 1e-6), (ProfilerCategory.Scripts, "Creature.Paths", "길찾기 ms", 1e-6), (ProfilerCategory.Internal, "Main Thread", "프레임 전체 ms", 1e-6), (ProfilerCategory.Memory, "GC Allocated In Frame", "할당 B", 1) };
        private static void Record() { recorders.Clear(); foreach (var m in Meters) recorders.Add(ProfilerRecorder.StartNew(m.in_, m.name, 4000)); }
        private static double[][] Read()
        {
            var all = new double[Meters.Length][]; for (int i = 0; i < all.Length; i++) { ProfilerRecorder r = recorders[i]; all[i] = r.ToArray().Select(s => s.Value * Meters[i].unit).OrderBy(v => v).ToArray(); r.Dispose(); } return all;
        }

        /// <summary>둘레에 여러 종을 늘어놓는다. 모두 60m 안이라 매 프레임 움직인다.</summary>
        private static void Fill(int n)
        {
            string[] kinds = { "wild_stalker", "wild_scuttler", "hive_runner", "hive_warrior", "wild_scuttler", "wild_brachiator", "hive_spitter", "wild_stalker", "wild_skyray", "wild_crystalback", "hive_runner", "wild_hulkback" };
            for (int i = 0; i < n; i++) CreatureWorld.Spawn(CreatureAssembler.Load(kinds[i % kinds.Length]), player.transform.position + Quaternion.Euler(0, i * 137.5f, 0) * Vector3.forward * (14f + i * .5f), i * 137.5f + 180f, 900 + i % kinds.Length).Immortal = true;
        }

        private static void Cost(string how, double[][] busy, double[][] quiet)
        {
            int live = 0, fight = 0; foreach (Creature c in CreatureWorld.All) { live++; if (c.Engaged) fight++; }
            for (int i = 0; i < Meters.Length; i++) { string S(double[] v) => v.Length == 0 ? "기록 없음" : $"평균 {v.Average():F3} 가운데 {v[v.Length / 2]:F3} 95% {v[(int)(v.Length * .95f)]:F3} 최대 {v[v.Length - 1]:F3} ({v.Length}프레임)"; Debug.Log($"[CreatureCheck] 비용({how}) {Meters[i].label}: {live}마리({fight} 싸움) {S(busy[i])} | 빈 장면 {S(quiet[i])}"); }
            double sum = 0; for (int i = 0; i < 3; i++) if (busy[i].Length > 0) sum += busy[i].Average(); double idle = CreaturePlayCheck.quiet[3][CreaturePlayCheck.quiet[3].Length / 2]; if (live > 0) { if (sum >= .65 && idle > .3) Debug.Log($"[CreatureCheck] 판정 못 함: 비용({how}) {sum:F3}ms, 빈 장면이 {idle:F2}ms라 기계가 바쁘다(한가하면 0.20)"); else Report($"비용({how}): 60마리 0.65ms 아래", sum < .65 && live >= 55, $"{sum:F3}ms, {live}마리, 빈 장면 {idle:F2}ms"); } // 처음 잰 값 0.23~0.34ms의 두 배
        }

        /// <summary>마지막 100프레임에서 할당한 곳을 원시 표본으로 모은다.</summary>
        private static void Blame()
        {
            var sum = new Dictionary<string, (long bytes, int count)>(); int last = UnityEditorInternal.ProfilerDriver.lastFrameIndex, n = 0, ours = 0; var stack = new List<(string name, int left)>();
            for (int f = Mathf.Max(UnityEditorInternal.ProfilerDriver.firstFrameIndex, last - 100); f >= 0 && f < last; f++)
            {
                using var v = UnityEditorInternal.ProfilerDriver.GetRawFrameDataView(f, 0); if (!v.valid) continue; n++; int alloc = v.GetMarkerId("GC.Alloc"); stack.Clear();
                for (int i = 0; i < v.sampleCount; i++)
                {
                    while (stack.Count > 0 && stack[^1].left == 0) stack.RemoveAt(stack.Count - 1); if (stack.Count > 0) stack[^1] = (stack[^1].name, stack[^1].left - 1); string name = v.GetSampleName(i); if (name.Contains("Creature.Update")) ours++;
                    if (alloc >= 0 && v.GetSampleMarkerId(i) == alloc && v.GetSampleMetadataCount(i) > 0) { string path = string.Join(" > ", stack.Skip(Mathf.Max(0, stack.Count - 4)).Select(p => p.name)); sum.TryGetValue(path, out var old); sum[path] = (old.bytes + v.GetSampleMetadataAsLong(i, 0), old.count + 1); }
                    stack.Add((name, v.GetSampleChildrenCount(i)));
                }
            }
            Debug.Log($"[CreatureCheck] 할당한 곳({n}프레임, Creature.Update {ours}번 봄): {sum.Count}곳"); foreach (var p in sum.OrderByDescending(p => p.Value.bytes).Take(12)) Debug.Log($"[CreatureCheck] 할당 {p.Value.bytes}B {p.Value.count}회: {p.Key}");
        }

        /// <summary>대조용 할당을 게임 루프에 넣고 뺀다.</summary>
        private static void Control(bool on)
        {
            var loop = UnityEngine.LowLevel.PlayerLoop.GetCurrentPlayerLoop(); var list = loop.subSystemList.Where(s => s.type != typeof(CreatureCatalog)).ToList(); if (on) list.Add(new UnityEngine.LowLevel.PlayerLoopSystem { type = typeof(CreatureCatalog), updateDelegate = Allocate }); loop.subSystemList = list.ToArray(); UnityEngine.LowLevel.PlayerLoop.SetPlayerLoop(loop);
        }

        /// <summary>게임 화면을 연다(배치에서는 없다).</summary>
        private static void Look()
        {
            try { EditorWindow w = EditorWindow.GetWindow(typeof(EditorWindow).Assembly.GetType("UnityEditor.GameView")); w.position = new Rect(0, 0, 1280, 740); w.Show(); w.Repaint(); ShaderUtil.allowAsyncCompilation = false; } catch (Exception e) { Debug.Log($"[CreatureCheck] 게임 화면을 열지 못함: {e.Message}"); }
        }

        private static void Stand(Vector3 at) { body.enabled = false; body.transform.SetPositionAndRotation(at, Quaternion.identity); body.enabled = true; Physics.SyncTransforms(); }

        private static void AimAt(Vector3 at)
        {
            Transform eye = arsenal.View.Eye; Vector3 d = at - eye.position; if (d.sqrMagnitude < .01f) return; float flat = new Vector2(d.x, d.z).magnitude; body.transform.rotation = Quaternion.LookRotation(new Vector3(d.x, 0, d.z)); eye.localRotation = Quaternion.Euler(-Mathf.Atan2(d.y, flat) * Mathf.Rad2Deg, 0, 0);
        }

        private static void Go(Step next) { step = next; mark = Time.time; }
        private static void Report(string what, bool ok, string note) { failed |= !ok; Debug.Log($"[CreatureCheck] {(ok ? "통과" : "실패")}: {what} {note}"); }

        private static void Finish()
        {
            Report("도는 동안 오류 기록 없음", errors == 0, errors == 0 ? "" : $"{errors}건, 처음: {firstError}"); Debug.Log($"[CreatureCheck] 끝: {(failed ? "실패한 항목이 있다" : "모두 통과")}");
            EditorApplication.update -= Tick; Application.logMessageReceived -= Listen; SessionState.SetBool(Key, false); if (Application.isBatchMode) RunMany.Exit(failed ? 3 : 0); else EditorApplication.ExitPlaymode();
        }
    }
}
