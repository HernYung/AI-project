using System;
using System.Collections;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using RPG.Creatures;
using RPG.Interaction;
using RPG.Machines;
using RPG.Player;
using RPG.Weapons;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.InputSystem;
using UnityEngine.InputSystem.LowLevel;
using UnityEngine.Profiling;
using Object = UnityEngine.Object;

namespace RPG.EditorTools
{
    /// <summary>
    /// MachineCatalog가 만든 물건을 검사한다.
    /// 편집기에서: 축(Blender가 적은 끝점 좌표와 1mm 안으로 맞는가), 동작마다 부품이 있는가, 반복 이음매, 쉬는 자세로 돌아오는가, 재생 중 할당이 없는가.
    /// 플레이로: 열고 닫기와 지나가기, 닫힐 때 사람이 끼지 않는가, 켜기·일하기·끄기, 부서지고 고치기, 포탑이 과녁과 생물을 맞히는가, 로봇이 따라오는가, 도구가 일하는가, 오류 기록 없음.
    /// 명령줄(-quit 없이, MachineCatalog 뒤에): -executeMethod RPG.EditorTools.MachinePlayCheck.Run. 축 시험만: AxesFromCommandLine(폴더 RPG_MOTION_TEST). RPG_ONLY = 이름 일부.
    /// </summary>
    [InitializeOnLoad]
    public static class MachinePlayCheck
    {
        private const string Key = "RPG.MachinePlayCheck", Temp = "Assets/_MotionAxes", ScenePath = "Assets/Scenes/MachineCheck.unity";
        private static readonly string only = Environment.GetEnvironmentVariable("RPG_ONLY") ?? "";
        private static readonly Stack<IEnumerator> stack = new Stack<IEnumerator>();
        private static int passed, failures, errors, lastFrame;
        private static float wait;
        private static string firstError;
        private static bool started;

        static MachinePlayCheck()
        {
            if (!SessionState.GetBool(Key, false)) return; EditorApplication.update += Tick; Application.logMessageReceived += Listen; failures = SessionState.GetInt(Key + ".failed", 0); passed = SessionState.GetInt(Key + ".passed", 0);
        }

        public static void Run()
        {
            try
            {
                passed = failures = 0; Axes(); Still(); SessionState.SetInt(Key + ".failed", failures); SessionState.SetInt(Key + ".passed", passed);
                Room(); SessionState.SetBool(Key, true); EditorApplication.EnterPlaymode();
            }
            catch (Exception e) { Debug.LogException(e); if (Application.isBatchMode) RunMany.Exit(1); }
        }

        public static void AxesFromCommandLine()
        {
            try { passed = failures = 0; Axes(); } catch (Exception e) { Debug.LogException(e); failures++; }
            if (Application.isBatchMode) RunMany.Exit(failures > 0 ? 3 : 0);
        }

        private static void Report(string what, bool ok, string note = "") { if (ok) passed++; else failures++; Debug.Log($"[MachineCheck] {(ok ? "통과" : "실패")}: {what} {note}"); }
        /// <summary>하나씩 읽고 몇 개마다 비운다. 한꺼번에 쥐면 텍스처가 9GB를 넘는다.</summary>
        private static IEnumerable<GameObject> Items()
        {
            string[] want = only.Split(new[] { ',' }, StringSplitOptions.RemoveEmptyEntries); int n = 0;
            foreach (string path in MachineCatalog.Paths().Where(p => want.Length == 0 || want.Any(p.Contains)).ToList()) { var item = AssetDatabase.LoadAssetAtPath<GameObject>(path); if (item == null) continue; yield return item; if (++n % 10 == 0) EditorUtility.UnloadUnusedAssetsImmediate(); }
        }
        /// <summary>바닥과 플레이어만 있는 장면. 기계는 검사하면서 하나씩 꺼낸다.</summary>
        private static void Room()
        {
            var scene = EditorSceneManager.NewScene(NewSceneSetup.EmptyScene, NewSceneMode.Single); EditorUtility.UnloadUnusedAssetsImmediate(); WeaponRangeBuilder.Light(); PrefabUtility.InstantiatePrefab(AssetDatabase.LoadAssetAtPath<GameObject>(WeaponAssembler.WorldPrefab));
            var floor = GameObject.CreatePrimitive(PrimitiveType.Plane); floor.name = "Ground"; floor.transform.localScale = new Vector3(80, 1, 80); MachineCatalog.Player(); EditorSceneManager.SaveScene(scene, ScenePath);
        }

        // ---------- 축 ----------
        /// <summary>시험용 FBX를 잠깐 들여와 Blender가 적은 월드 좌표와 견준다. 축 규칙: Blender (x, y, z) → 뿌리 (-y, z, x).</summary>
        private static void Axes()
        {
            string from = Environment.GetEnvironmentVariable("RPG_MOTION_TEST"); if (string.IsNullOrEmpty(from) || !Directory.Exists(from)) { Debug.Log("[MachineCheck] 축 시험용 FBX가 없어 건너뜀(RPG_MOTION_TEST)"); return; }
            try
            {
                foreach (string d in Directory.GetDirectories(from)) { string to = $"{Temp}/test/{Path.GetFileName(d)}"; Directory.CreateDirectory(to); foreach (string f in Directory.GetFiles(d)) File.Copy(f, $"{to}/{Path.GetFileName(f)}", true); }
                AssetDatabase.Refresh();
                foreach (string dir in Directory.GetDirectories($"{Temp}/test").Select(d => d.Replace('\\', '/')))
                {
                    string id = Path.GetFileName(dir); var made = MachineCatalog.BuildSet(dir, false); var rows = ((List<object>)((Dictionary<string, object>)MachineCatalog.Json.Read(File.ReadAllText($"{dir}/{id}.truth.json")))["rows"]).Cast<Dictionary<string, object>>().ToList();
                    foreach (GameObject p in made)
                    {
                        var go = Object.Instantiate(p, new Vector3(3f, 1f, -2f), Quaternion.Euler(0, 37, 0)); PartMotion m = go.GetComponent<PartMotion>(); if (m == null) { Object.DestroyImmediate(go); continue; } // 놓은 자리와 방향에 상관없어야 한다
                        var by = new Dictionary<string, Transform>(); foreach (Transform t in go.GetComponentsInChildren<Transform>()) by[t.name] = t; m.Sample(null, 0f); var size = by.ToDictionary(k => k.Key, k => k.Value.lossyScale.x); Vector3 shift = Vector3.zero; bool set = p.name != id, first = true; float worst = 0f, moved = 0f; int n = 0; string where = ""; var rest = new Dictionary<string, Vector3>();
                        foreach (var row in rows)
                        {
                            string part = (string)row["part"], clip = (string)row["clip"]; if (!by.TryGetValue(part, out Transform t)) continue; float at = Convert.ToSingle(row["t"]); m.Sample(clip == "" ? null : clip, at); Vector3 tip = Vec(row["tip"]), w = Vec(row["world"]), truth = new Vector3(-w.y, w.z, w.x);
                            Vector3 got = go.transform.InverseTransformPoint(t.TransformPoint(new Vector3(-tip.x, tip.y, tip.z) / size[part])); if (first && set) shift = truth - got; first = false; truth -= shift; // 세트는 물건 원점으로 옮겨져 있다
                            if (clip == "") rest[part] = truth; else moved = Mathf.Max(moved, (truth - rest[part]).magnitude); float miss = (got - truth).magnitude; n++; if (miss > worst) { worst = miss; where = $"{part} {clip} {at:F2}초"; }
                        }
                        Report($"축 {id}/{p.name}", n > 0 && worst < .001f, $"{n}점, 가장 큰 차이 {worst * 1000f:F3}mm ({where}), 움직인 거리 {moved:F2}m"); Object.DestroyImmediate(go);
                    }
                }
            }
            finally { AssetDatabase.DeleteAsset(Temp); }
        }
        private static Vector3 Vec(object o) { var l = (List<object>)o; return new Vector3(Convert.ToSingle(l[0]), Convert.ToSingle(l[1]), Convert.ToSingle(l[2])); }

        // ---------- 멈춘 채로 ----------
        private static void Still()
        {
            foreach (GameObject p in Items())
            {
                if (!p.TryGetComponent(out PartMotion _)) continue; var go = Object.Instantiate(p); var m = go.GetComponent<PartMotion>(); MotionData d = m.data; string bad = "";
                try
                {
                    if (m.parts.Length != d.parts.Length || m.parts.Any(t => t == null)) bad += " 부품이 비었다"; float size = WeaponAssembler.BoundsOf(go.transform, null).size.magnitude;
                    foreach (MotionClip c in d.clips)
                    {
                        if (c.length <= 0f) bad += $" {c.name}: 길이 0"; float far = 0f;
                        for (int k = 0; k <= 24; k++) { m.Sample(c.name, c.length * k / 24f); foreach (Transform t in m.parts) { Vector3 at = t.position; if (float.IsNaN(at.x + at.y + at.z)) bad += $" {c.name}: 값이 없다"; far = Mathf.Max(far, at.magnitude); } }
                        if (far > size * 3f + 1f) bad += $" {c.name}: 부품이 {far:F1}m 밖으로 간다"; if (!c.loop) continue;
                        m.Sample(c.name, 0f); var a = m.parts.Select(t => (t.position, t.rotation)).ToArray(); m.Sample(c.name, c.length); for (int i = 0; i < a.Length; i++) { float gap = Vector3.Distance(a[i].position, m.parts[i].position), turn = Quaternion.Angle(a[i].rotation, m.parts[i].rotation); if (gap > .001f || turn > .1f) bad += $" {c.name}/{d.parts[i].name}: 이음매 {gap * 1000f:F1}mm {turn:F2}도"; }
                    }
                    m.Sample(null, 0f); for (int i = 0; i < m.parts.Length; i++) if ((m.parts[i].localPosition - d.parts[i].pos).magnitude > 1e-5f || Quaternion.Angle(m.parts[i].localRotation, d.parts[i].rot) > .05f) bad += $" {d.parts[i].name}: 제자리가 아니다";
                    if (d.clips.Length > 0) { int n = Allocations(() => { for (int k = 0; k < 50; k++) m.Sample(d.clips[0].name, k * .01f); }); if (n > 0) bad += $" 재생 중 할당 {n}번"; }
                }
                catch (Exception e) { bad += " " + e.Message; }
                Report($"동작 {p.name}", bad == "", bad == "" ? string.Join("·", d.clips.Select(c => c.name)) : bad); Object.DestroyImmediate(go);
            }
        }

        /// <summary>이 스레드에서 act가 할당한 횟수.</summary>
        private static int Allocations(Action act)
        {
            act(); Recorder r = Recorder.Get("GC.Alloc"); r.FilterToCurrentThread(); r.enabled = false; r.enabled = true; act(); r.enabled = false; int n = r.sampleBlockCount; r.CollectFromAllThreads(); return n;
        }

        // ---------- 플레이 ----------
        private static void Listen(string text, string trace, LogType type)
        {
            if (type != LogType.Exception && type != LogType.Error && type != LogType.Assert || !EditorApplication.isPlaying) return; errors++; firstError ??= $"{text} {trace}";
        }

        /// <summary>한 프레임에 한 걸음. float를 내면 그만큼(초) 기다리고, IEnumerator를 내면 그것을 먼저 끝낸다.</summary>
        private static void Tick()
        {
            if (!EditorApplication.isPlaying || Time.time < 1f || Time.frameCount == lastFrame) return; lastFrame = Time.frameCount; if (!started) { started = true; stack.Push(Script()); } if (Time.time < wait) return;
            try
            {
                while (stack.Count > 0) { IEnumerator top = stack.Peek(); if (!top.MoveNext()) { stack.Pop(); continue; } if (top.Current is IEnumerator inner) { stack.Push(inner); continue; } if (top.Current is float s) wait = Time.time + s; return; }
            }
            catch (Exception e) { Report("검사 도중 예외", false, e.ToString()); stack.Clear(); }
            Finish();
        }

        private static readonly Vector3 Spot = new Vector3(-200f, 0f, -200f);
        private static PlayerHealth player; private static float natural;
        private static CharacterController body;
        private static WeaponArsenal arsenal;
        private static Transform eye;

        private static void Stand(Vector3 at, float yaw = 0f) { body.enabled = false; body.transform.SetPositionAndRotation(at + Vector3.up * .05f, Quaternion.Euler(0, yaw, 0)); eye.localRotation = Quaternion.identity; body.enabled = true; Physics.SyncTransforms(); }

        private static IEnumerator Script()
        {
            player = PlayerHealth.I; body = player.GetComponent<CharacterController>(); arsenal = player.GetComponent<WeaponArsenal>(); eye = player.GetComponentInChildren<Camera>().transform; player.GetComponent<FirstPersonController>().enabled = false; arsenal.Scripted = true; natural = player.maxHealth; player.maxHealth = 1e5f; player.regenPerSecond = 0f; player.Heal(1e5f);
            foreach (Machine m in Object.FindObjectsByType<Machine>(FindObjectsSortMode.None)) Object.Destroy(m.gameObject); foreach (Robot r in Object.FindObjectsByType<Robot>(FindObjectsSortMode.None)) Object.Destroy(r.gameObject); foreach (HeldTool t in Object.FindObjectsByType<HeldTool>(FindObjectsSortMode.None)) Object.Destroy(t.gameObject);
            PartMotion.AlwaysRun = true; keys = InputSystem.AddDevice<Keyboard>("CheckKeys"); wasFocus = InputSystem.settings.backgroundBehavior; wasEditor = InputSystem.settings.editorInputBehaviorInPlayMode; InputSystem.settings.backgroundBehavior = InputSettings.BackgroundBehavior.IgnoreFocus; InputSystem.settings.editorInputBehaviorInPlayMode = InputSettings.EditorInputBehaviorInPlayMode.AllDeviceInputAlwaysGoesToGameView; yield return .3f;
            var loose = Unlinked(out int linked); Report("모든 기계 프리팹의 부품이 실제로 이어져 있다", loose.Count == 0 && linked > 0, $"{linked}개 확인. {string.Join(" / ", loose.Take(8))}");
            foreach (GameObject p in Items())
            {
                if (p.GetComponent<PartMotion>() == null && p.GetComponent<HeldTool>() == null) continue; if (p.TryGetComponent(out Machine used) && (!used.runs || p.GetComponent<PartMotion>().Has("Open"))) yield return Hands(p);
                Stand(Spot + new Vector3(0, 0, -30)); var go = Object.Instantiate(p, Spot, Quaternion.identity); go.name = p.name; Bounds b = WeaponAssembler.BoundsOf(go.transform, null); if (b.min.y < -.02f && b.size.magnitude < 2f) go.transform.position += Vector3.up * -b.min.y; yield return .15f;
                if (go.TryGetComponent(out HeldTool tool)) yield return Tool(tool); if (go.TryGetComponent(out Robot robot)) yield return Follow(robot);
                if (robot != null && robot.gun != null) yield return Snipe(robot); if (go.TryGetComponent(out Machine machine)) yield return Work(machine, b); if (go.TryGetComponent(out GunTurret turret)) { turret.enabled = true; yield return Shoot(turret); } if (go != null) Object.Destroy(go); yield return .1f;
            }
            if (only.Length == 0 || only.Contains("melee")) yield return Reaches();
        }

        /// <summary>표의 거리 바로 안에서는 맞고 바로 밖에서는 안 맞는다. 눈에서 겉면까지 잰다.</summary>
        private static IEnumerator Edge(HeldTool t, RangeTarget target)
        {
            Vector3 home = target.transform.position; foreach (float off in new[] { -.08f, .12f })
            {
                float want = t.Range + off, d = 0f; for (int i = 0; i < 8; i++) { eye.LookAt(target.transform.position + Vector3.up * 1.1f); Physics.SyncTransforms(); if (!Area.Ray(eye.position, eye.forward, out RaycastHit h, 6f, body.gameObject)) break; d = h.distance; target.transform.position += Vector3.forward * (want - d); }
                yield return 1.2f; float was = target.Taken; int uses = t.Uses; float until = Time.time + 4f; while (t.Uses == uses && Time.time < until) { t.ScriptUse = true; yield return .1f; t.ScriptUse = false; yield return .1f; } yield return .3f; bool hurt = target.Taken > was;
                Report($"{t.name}: {t.Range:F1}m {(off < 0f ? "안에서 맞는다" : "밖에서 안 맞는다")}", t.Uses > uses && Mathf.Abs(d - want) < .04f && hurt == off < 0f, $"겉면까지 {d:F2}m");
            }
            target.transform.position = home; eye.LookAt(home + Vector3.up * 1.1f); yield return 1.2f;
        }

        /// <summary>모든 생물이 때리려고 멈추는 자리에서 가장 짧은 근접 무기가 겉면에 닿는가. 콜라이더까지 실제로 잰다.</summary>
        private static IEnumerator Reaches()
        {
            float blade = MeleeTable.Shortest; Vector3 feet = Spot + new Vector3(0, 0, -60); Stand(feet); yield return .2f; int seen = 0;
            foreach (RPG.Creatures.CreatureData data in CreatureAssembler.AllCreatures())
            {
                RPG.Creatures.Creature c = RPG.Creatures.CreatureWorld.Spawn(data, feet + Vector3.forward * 40f, 180f); if (c == null) continue; yield return .3f; c.enabled = false; c.body.Solid(true); /* 땅속에 숨은 종도 나온 모습으로 잰다 */ seen++; float near = float.PositiveInfinity, line = data.length * .5f > data.radius ? data.length * .5f : data.radius;
                foreach (RPG.Creatures.CreatureAttack a in data.attacks) if (!a.Ranged && a.kind != RPG.Creatures.AttackKind.Charge && a.kind != RPG.Creatures.AttackKind.Leap && a.minRange <= 0f) near = Mathf.Min(near, a.range); bool comes = !float.IsPositiveInfinity(near); if (!comes) foreach (RPG.Creatures.CreatureAttack a in data.attacks) if (a.kind == RPG.Creatures.AttackKind.Charge || a.kind == RPG.Creatures.AttackKind.Leap) { comes = true; near = .7f / .6f; }
                float Far(float gap)
                {
                    float up = data.flies ? 1.2f : data.centered ? data.height * .5f : 0f; c.transform.SetPositionAndRotation(feet + new Vector3(0f, up, gap + line + .35f), Quaternion.Euler(0f, 180f, 0f)); Physics.SyncTransforms(); float best = float.PositiveInfinity;
                    foreach (Collider s in c.GetComponentsInChildren<Collider>()) { if (s.isTrigger || !s.enabled) continue; Vector3 at = s is MeshCollider m && !m.convex ? s.bounds.ClosestPoint(eye.position) : s.ClosestPoint(eye.position); if (Area.Ray(eye.position, at + (s.bounds.center - at) * .02f - eye.position, out RaycastHit h, 12f, body.gameObject) && h.collider.GetComponentInParent<RPG.Creatures.Creature>() == c) best = Mathf.Min(best, h.distance); } return best;
                }
                float stop = comes ? Far(near * .6f) : float.PositiveInfinity, touch = Far(0f); for (float g = -.1f; data.Rooted && touch > blade && g > -4f; g -= .1f) touch = Far(g); /* 붙박이는 사람이 겉면까지 걸어간다 */ string how = comes ? $"멈추는 틈 {near * .6f:F2}m에서 {stop:F2}m" : "다가오지 않는 종";
                if (data.flies && !comes) Debug.Log($"[MachineCheck] 닿는 거리 {data.id}: 높이 {data.altitude:F1}m에 떠서 다가오지 않는다. 근접 무기 대상이 아니다"); else Report($"닿는 거리 {data.id}", touch <= blade, $"{how}, 몸을 붙이면 {touch:F2}m (칼 {blade:F1}m){(comes && stop > blade ? " 한 발 다가서야 닿는다" : "")}");
                Object.Destroy(c.gameObject); yield return .1f;
            }
            Report("닿는 거리를 잰 생물", seen > 0, $"{seen}종"); Stand(Spot + new Vector3(0, 0, -30));
        }


        // ---------- 손으로 쓰기 ----------
        private static Keyboard keys;
        private static InputSettings.BackgroundBehavior wasFocus;
        private static InputSettings.EditorInputBehaviorInPlayMode wasEditor;
        /// <summary>가짜 키보드로 E를 눌렀다 뗀다. Interactor가 스스로 받아야 한다.</summary>
        private static IEnumerator PressE() { yield return null; InputSystem.QueueStateEvent(keys, new KeyboardState(UnityEngine.InputSystem.Key.E)); yield return null; yield return null; InputSystem.QueueStateEvent(keys, new KeyboardState()); yield return null; }

        /// <summary>물건이 눈앞 손 닿는 곳에 오는 자리를 찾아 서서 바라본다.</summary>
        private static bool Face(Component thing)
        {
            foreach (Collider c in thing.GetComponentsInChildren<Collider>()) foreach (Vector3 aim in new[] { c.bounds.center, new Vector3(c.bounds.center.x, Mathf.Clamp(1.2f, c.bounds.min.y, c.bounds.max.y), c.bounds.center.z) }) for (float far = .7f; far < 6f; far += .4f) for (int a = 0; a < 360; a += 20)
            {
                Vector3 at = aim + Quaternion.Euler(0, a, 0) * Vector3.forward * far, look; at.y = Spot.y; look = at + Vector3.up * (eye.localPosition.y + .05f); if (!Physics.Raycast(look, aim - look, out RaycastHit hit, 2.4f, ~0, QueryTriggerInteraction.Ignore) || hit.collider.GetComponentInParent<IInteractable>() as Component != thing) continue;
                if (Physics.CheckCapsule(at + Vector3.up * .45f, at + Vector3.up * 1.4f, .36f, ~0, QueryTriggerInteraction.Ignore)) continue; Stand(at); eye.rotation = Quaternion.LookRotation(aim - look); return true;
            }
            return false;
        }

        /// <summary>Interactor로 바라보고 E: 문·상자·승강기는 열리고 다시 눌러 닫힌다. 나머지는 상태가 바뀐다.</summary>
        private static IEnumerator Hands(GameObject p)
        {
            var m = Object.Instantiate(p, Spot, Quaternion.identity).GetComponent<Machine>(); m.name = p.name; yield return .15f; Machine.State was = m.Now; Interactor hands = player.GetComponent<Interactor>(); if (!m.CanInteract) { Debug.Log($"[MachineCheck] {p.name}: 쓸 것이 없다"); Object.Destroy(m.gameObject); yield return .1f; yield break; }
            if (!Face(m)) { Report($"{p.name}: E", false, "바라볼 자리가 없다"); Object.Destroy(m.gameObject); yield return .1f; yield break; } yield return .1f; string say = hands.Current?.Prompt; yield return PressE();
            bool opened = m.Opened, ok = opened || m.Folded || m.Now != was || m.motion.Playing(PartMotion.Action); string back = ""; float until = Time.time + 15f; yield return .2f; while (m.Moving && Time.time < until) yield return null;
            if (opened && m.Now == Machine.State.Off && m.Prompt != null && (m.Prompt.EndsWith("닫기") || m.Prompt.EndsWith("되돌리기"))) { if (Face(m)) { yield return .1f; yield return PressE(); ok &= !m.Opened; back = ", 다시 눌러 닫힘 " + !m.Opened; } else back = ", 열린 뒤 바라볼 자리가 없다"; }
            Report($"{p.name}: E", ok, $"[{say}]{(opened ? " 열림" : "")}{back}"); Object.Destroy(m.gameObject); Stand(Spot + new Vector3(0, 0, -30)); yield return .1f;
        }

        private static bool Close(PartMotion m, string clip) // 그 동작의 부품이 모두 쉬는 자세인가(지금 늘 도는 부품은 뺀다)
        {
            MotionData d = m.data; bool Runs(int part) { foreach (MotionClip c in d.clips) if (c.loop && c.name != clip && m.Playing(PartMotion.Base, c.name) && c.tracks.Any(x => x.part == part)) return true; return false; }
            foreach (MotionTrack t in d.clips[d.Find(clip)].tracks) if (!Runs(t.part) && ((m.parts[t.part].localPosition - d.parts[t.part].pos).magnitude / d.parts[t.part].unit > .001f || Quaternion.Angle(m.parts[t.part].localRotation, d.parts[t.part].rot) > .1f)) return false; return true;
        }

        private static IEnumerator Work(Machine m, Bounds b)
        {
            string n = m.name; PartMotion motion = m.motion; var gun = m.GetComponent<GunTurret>(); if (gun != null) gun.enabled = false; // 스스로 들어가고 나오는 포탑과 겹치지 않게
            bool sends = motion.Has("Start") && motion.Has("Stop") && m.name.Contains("airlock"); if (sends) yield return Pass(m, b);
            if (motion.Has("Open") && !sends)
            {
                float length = motion.Length("Open"); bool way = new[] { "door", "gate", "hatch", "airlock" }.Any(n.ToLowerInvariant().Contains) && b.size.y > 1.7f; float before = 0f, after = 0f;
                if (way) { yield return Cross(b, v => before = v); } if (!m.runs && (motion.Has("Start") || motion.Has("Work"))) m.Open(true); else m.Interact(null); yield return length + .4f; Report($"{n}: 열기", m.Opened && !m.Moving, $"{length:F1}초");
                if (way) { yield return Cross(b, v => after = v); Report($"{n}: 닫히면 막고 열리면 지나간다", before < 1f && after > 1f, $"닫힘 {before:F1}, 열림 {after:F1}"); }
                if (b.size.magnitude > 1.2f) yield return Squeeze(m, b, length); m.Open(false); yield return length + .5f; Report($"{n}: 닫기", !m.Opened && Close(motion, "Open"));
            }
            if (!motion.Has("Open") && !motion.Has("Idle") && motion.Has("Start")) yield return Ride(m, b);
            if (motion.Has("Deploy")) { float length = motion.Length("Deploy"); m.Fold(true); yield return length + .4f; bool folded = m.Folded && !m.Moving; m.Fold(false); yield return length + .5f; Report($"{n}: 접고 펴기", folded && !m.Folded && Close(motion, "Deploy")); }
            if (!m.runs && motion.Has("Idle") && (motion.Has("Work") || motion.Has("Start")))
            {
                m.Power(true); yield return motion.Length("Start") + .5f; bool on = m.Now == Machine.State.On; m.Work(true); yield return Mathf.Min(3f, motion.Length("Work") + .3f); bool work = !motion.Has("Work") || m.Now == Machine.State.Working && motion.Playing(PartMotion.Base, "Work"); if (m.TryGetComponent(out MachineFx fx)) { if (fx.shield > 0f) Report($"{n}: 일하면 보호막이 선다", fx.Shielded); if (fx.hologram != null) Report($"{n}: 홀로그램 재질", fx.hologram.GetComponentsInChildren<Renderer>().All(r => r.sharedMaterial.shader == RPG.Effects.FxBank.I.holo)); }
                m.Power(false); yield return motion.Length("Stop") + 1f; bool off = m.Now == Machine.State.Off && (!motion.Has("Work") || motion.Has("Stop") || Close(motion, "Work")); Report($"{n}: 켜기·일하기·끄기", on && work && off, $"{on} {work} {off}");
            }
            if (motion.Has("Use")) { motion.Play("Use", PartMotion.Action); yield return motion.Length("Use") + .4f; Report($"{n}: 쓰기", !motion.Playing(PartMotion.Action) && Close(motion, "Use")); }
            if (m.maxHealth <= 0f) yield break;
            m.TakeDamage(new DamageInfo { amount = 1e5f, type = DamageType.Blast, point = m.transform.position, direction = Vector3.forward }); yield return motion.Length("Break") + .4f; bool broken = m.Now == Machine.State.Broken; m.Repair(1e5f); yield return motion.Length("Break") + 1f; Report($"{n}: 부서지고 고치기", broken && m.Now != Machine.State.Broken);
        }

        /// <summary>두 겹 문: 바깥문으로 들어가 가운데서 기다렸다가 안쪽 문으로 나간다.</summary>
        private static IEnumerator Pass(Machine m, Bounds b)
        {
            float half = b.extents.z + .8f, z = b.center.z; Stand(new Vector3(b.center.x, 0, z + half), 180f); yield return null; IEnumerator Walk(float to, float seconds) { float until = Time.time + seconds; while (Time.time < until) { float d = to - body.transform.position.z; body.Move((new Vector3(0, 0, Mathf.Clamp(d * 8f, -4f, 4f)) + Vector3.down * 2f) * Time.deltaTime); yield return null; } }
            yield return Walk(z, 1.5f); float shut = body.transform.position.z - z; m.Open(true); yield return 1.4f; yield return Walk(z, 1.6f); float inside = body.transform.position.z - z; yield return Walk(z - half, 2f); float held = body.transform.position.z - z; yield return Walk(z, .8f); float left = m.motion.Length("Start") - 5.8f; yield return Mathf.Max(.1f, left + .3f); yield return Walk(z - half, 2.2f); float end = body.transform.position.z - z;
            Report($"{m.name}: 두 겹 문 지나가기", shut > 1.5f && Mathf.Abs(inside) < .6f && held > -half + 1f && end < -half + .4f, $"닫힘 {shut:F1}, 안 {inside:F1}, 안쪽 문 {held:F1}, 나옴 {end:F1}"); Stand(Spot + new Vector3(0, 0, -30)); m.Open(false); yield return m.motion.Length("Start") + .5f; Report($"{m.name}: 되돌리기", Close(m.motion, "Start"));
        }

        /// <summary>승강기에 타고 올라갔다 내려온다.</summary>
        private static IEnumerator Ride(Machine m, Bounds b)
        {
            float length = m.motion.Length("Start"); Bounds deck = default; bool any = false; foreach (Collider c in m.motion.solids) if (c.name.ToLowerInvariant().Contains("deck")) { deck = c.bounds; any = true; } if (!any) { Debug.Log($"[MachineCheck] {m.name}: 발판을 못 찾아 타기는 건너뜀"); yield break; }
            Vector3 at = deck.center; if (Physics.Raycast(new Vector3(at.x, deck.max.y + .5f, at.z), Vector3.down, out RaycastHit hit, 3f)) at = hit.point; Stand(at); float start = body.transform.position.y, high = start; m.Open(true); for (float until = Time.time + length + .5f; Time.time < until;) { body.Move(Vector3.down * 2f * Time.deltaTime); high = Mathf.Max(high, body.transform.position.y); yield return null; }
            float top = body.transform.position.y; m.Open(false); for (float until = Time.time + length + .8f; Time.time < until;) { body.Move(Vector3.down * 2f * Time.deltaTime); yield return null; } float end = body.transform.position.y; Report($"{m.name}: 타고 오르내리기", top - start > 1f && Mathf.Abs(end - start) < .15f, $"+{top - start:F2}m, 돌아와 {end - start:F2}m"); Stand(Spot + new Vector3(0, 0, -30)); yield return .1f;
        }

        /// <summary>문의 앞뒤(얇은 쪽)로 걸어 지나가 본다. 지나간 거리(문 두께 밖으로 나간 만큼).</summary>
        private static IEnumerator Cross(Bounds b, Action<float> result)
        {
            Vector3 dir = b.size.x < b.size.z ? Vector3.right : Vector3.forward; float half = Vector3.Dot(b.extents, dir) + .8f; Vector3 mid = new Vector3(b.center.x, 0, b.center.z); Stand(mid - dir * half, dir.x > 0 ? 90 : 0); yield return null; float until = Time.time + half * 2f / 3f + 1f;
            while (Time.time < until) { body.Move((dir * 3f + Vector3.down * 2f) * Time.deltaTime); yield return null; } result(Vector3.Dot(body.transform.position - mid, dir)); Stand(Spot + new Vector3(0, 0, -30)); yield return null;
        }

        /// <summary>열린 채로 움직이는 부품이 닫힐 자리에 서 있어 본다. 끝난 뒤 몸이 부품 속에 있으면 안 된다.</summary>
        private static IEnumerator Squeeze(Machine m, Bounds b, float length)
        {
            Vector3 at = new Vector3(b.center.x, Spot.y, b.center.z); if (Physics.CheckCapsule(at + Vector3.up * .45f, at + Vector3.up * 1.4f, .3f, ~0, QueryTriggerInteraction.Ignore)) yield break; // 설 수 없는 자리
            Stand(at); yield return null; m.Open(false); float worst = 0f, until = Time.time + length + 2f; var probe = new GameObject("Probe").AddComponent<CapsuleCollider>(); probe.isTrigger = true; probe.radius = body.radius; probe.height = body.height; probe.transform.position = Vector3.down * 500f;
            while (Time.time < until)
            {
                body.Move(Vector3.down * Time.deltaTime); yield return null; worst = 0f; Vector3 mid = body.transform.TransformPoint(body.center); foreach (Collider c in m.motion.solids) if (Physics.ComputePenetration(probe, mid, Quaternion.identity, c, c.transform.position, c.transform.rotation, out _, out float deep)) worst = Mathf.Max(worst, deep);
            }
            Object.Destroy(probe.gameObject); Vector3 end = body.transform.position; Report($"{m.name}: 사람이 끼지 않는다", worst < .06f && end.y > -.3f, $"겹침 {worst * 100f:F1}cm, 밀린 거리 {(end - at).magnitude:F2}m, {(m.Opened ? "다시 열림" : "닫힘")}"); Stand(Spot + new Vector3(0, 0, -30)); yield return .1f; if (!m.Opened) { m.Open(true); yield return length + .3f; }
        }

        private static IEnumerator Shoot(GunTurret t)
        {
            float far = Mathf.Min(t.gun.range * .6f, 25f), wait = 9f + t.motion.Length("Reload") + t.motion.Length("Fire"); if (t.machine != null && t.machine.Now == Machine.State.Off) t.machine.Power(true); yield return t.motion.Length("Start") + .2f;
            foreach (float yaw in new[] { 20f, 150f, -100f })
            {
                if (Mathf.Abs(yaw) > t.yawLimit) continue; RangeTarget target = WeaponRangeBuilder.Target("CheckTarget", Spot + Quaternion.Euler(0, yaw, 0) * Vector3.forward * far); target.maxHealth = 1e6f; yield return .1f; t.Forced = target.transform; int shots = t.ShotsFired; float began = Time.time; while (target.Taken <= 0f && Time.time < began + wait) yield return null;
                Report($"{t.name}: 과녁 {yaw:F0}도", target.Taken > 0f, $"{far:F0}m, {Time.time - began:F1}초, {t.ShotsFired - shots}발, 피해 {target.Taken:F0}, 어긋남 {t.Error:F1}도"); t.Forced = null; Object.Destroy(target.gameObject); yield return .4f;
            }
            CreatureData prey = CreatureAssembler.AllCreatures().FirstOrDefault(c => c.faction == Faction.Hive && !c.flies && !c.Rooted && c.stealth == Stealth.None && c.prefab != null); if (prey == null) { Debug.Log("[MachineCheck] 군체 생물이 없어 생물 쏘기는 건너뜀"); yield break; }
            Creature one = CreatureWorld.Spawn(prey, Spot + new Vector3(far * .6f, 0, far * .6f), 0f); yield return null; float life = one.Health, start = Time.time; while (one != null && one.Health >= life && Time.time < start + 25f) yield return null; Report($"{t.name}: 생물 쏘기", one == null || one.Health < life, $"{prey.displayName}, {Time.time - start:F1}초"); if (one != null) Object.Destroy(one.gameObject); yield return .2f;
        }

        private static IEnumerator Snipe(Robot r)
        {
            RangeTarget target = WeaponRangeBuilder.Target("CheckTarget", r.transform.position - Vector3.up * r.transform.position.y - r.transform.forward * 12f); target.maxHealth = 1e6f; yield return .1f; r.Forced = target.transform; float began = Time.time; while (target.Taken <= 0f && Time.time < began + 8f) yield return null; Report($"{r.name}: 과녁", target.Taken > 0f, $"{Time.time - began:F1}초, 피해 {target.Taken:F0}"); r.Forced = null; Object.Destroy(target.gameObject);
        }

        private static IEnumerator Follow(Robot r)
        {
            Stand(Spot + new Vector3(9, 0, 9), 30f); float start = Vector3.Distance(r.transform.position, body.transform.position), until = Time.time + 9f, low = 9f, high = -9f; string clip = r.flies ? "Fly" : "Walk"; bool played = false;
            while (Time.time < until) { yield return null; if (r.Speed > .4f) played |= r.motion.Playing(PartMotion.Base, clip); float y = r.transform.position.y; if (Time.time > until - 6f) low = Mathf.Min(low, y); high = Mathf.Max(high, y); }
            Vector3 d = r.transform.position - body.transform.position; d.y = 0; Report($"{r.name}: 따라온다", d.magnitude < r.gap + 2f && played, $"{start:F1}m → {d.magnitude:F1}m, 높이 {low:F2}~{high:F2}m, {clip} {(played ? "재생" : "안 함")}"); if (r.flies) Report($"{r.name}: 떠 있다", low > .3f && Mathf.Abs(r.transform.position.y - r.altitude) < .6f, $"{r.transform.position.y:F2}m"); else Report($"{r.name}: 땅에 붙어 있다", low > -.05f && high < .1f);
        }

        /// <summary>프로젝트의 모든 프리팹에서 부품이 이어지지 않은 PartMotion을 찾는다. 모델을 다시 뽑아 노드가 바뀌면 파일에는 번호가 남아 있어도 불러오면 비어 있다.</summary>
        private static List<string> Unlinked(out int count)
        {
            var bad = new List<string>(); count = 0;
            foreach (string id in UnityEditor.AssetDatabase.FindAssets("t:prefab")) { string path = UnityEditor.AssetDatabase.GUIDToAssetPath(id); var root = UnityEditor.AssetDatabase.LoadAssetAtPath<GameObject>(path); if (root == null) continue; foreach (PartMotion m in root.GetComponentsInChildren<PartMotion>(true)) { count++; string lost = m.Unlinked(); if (lost != null) bad.Add($"{path}: {lost}"); } }
            return bad;
        }

        private static IEnumerator Tool(HeldTool t)
        {
            Vector3 lay = t.transform.position; bool faced = Face(t); t.Scripted = true; yield return .1f;
            for (int k = 0; k < 2; k++) { t.Interact(player.GetComponent<Interactor>()); yield return .08f; arsenal.Equip(k); yield return 1.5f; bool left = !t.Held && t.gameObject.activeInHierarchy && t.GetComponentInChildren<Renderer>().enabled && arsenal.Index == k; Report($"{t.name}: 줍다가 {(k == 0 ? "같은" : "다른")} 무기 고르기", left && (t.transform.position - lay).magnitude < .01f); }
            yield return PressE(); Report($"{t.name}: E로 줍기", faced && t.Held); Stand(Spot + new Vector3(0, 0, -20)); yield return 1.5f; Report($"{t.name}: 들기", t.Held && t.gameObject.activeInHierarchy && t.transform.IsChildOf(eye) && arsenal.Current == null); RangeTarget target = null; GameObject ore = null; bool mined = false; Action<Collider, Vector3> heard = (c, at) => mined = true; HeldTool.Mined += heard; string note = ""; bool ok = true; Vector3 ahead = body.transform.position + Vector3.forward * 1.6f;
            if (t.kind == HeldTool.Kind.Miner) { ore = Object.Instantiate(GearCatalog.Piece("field/ores", "Ore_IronVein"), ahead, Quaternion.identity); yield return .1f; eye.LookAt(WeaponAssembler.BoundsOf(ore.transform, null).center); }
            else if (t.kind == HeldTool.Kind.Medic) { player.maxHealth = natural; player.Heal(natural); yield return .1f; player.TakeDamage(new DamageInfo { amount = natural * .6f, type = DamageType.Pierce, direction = Vector3.forward }); /* 부상이 생기고 나을 때 최대 체력이 원래 값으로 다시 쓰이므로 여기서는 부풀리지 않는다 */ } else if (t.kind != HeldTool.Kind.Lamp && t.kind != HeldTool.Kind.Scanner) { target = WeaponRangeBuilder.Target("CheckTarget", ahead); target.maxHealth = 1e6f; yield return .1f; eye.LookAt(target.transform.position + Vector3.up * 1.1f); if (t.kind == HeldTool.Kind.Extinguisher) StatusEffects.Apply(target, StatusKind.Burning, 30f, 1f, null); }
            float health = player.Health; yield return .1f; t.ScriptUse = true; yield return .15f; yield return (t.motion != null ? Mathf.Min(3f, t.motion.Length("Use")) : 0f) + .5f; t.ScriptUse = false; yield return .3f;
            if (t.kind == HeldTool.Kind.Melee) // 도는 도구는 누르고 있으면 일정한 간격으로 이어진다
            {
                yield return 3.2f; t.ScriptUse = true; float down = Time.time; int seen = t.Uses; var beats = new List<float>(); yield return null; yield return null;
                if (arsenal.View.ActLoops) { while (Time.time < down + 7f) { if (t.Uses != seen) { seen = t.Uses; beats.Add(Time.time - down); } yield return null; } var gaps = beats.Skip(1).Zip(beats, (b, a) => b - a).ToList(); Report($"{t.name}: 누른 뒤 닿기까지", beats.Count > 0 && beats[0] > .12f && beats[0] < .3f, beats.Count > 0 ? $"{beats[0]:F2}초" : "안 닿음"); Report($"{t.name}: 누르고 있으면 이어진다", gaps.Count >= 2 - (beats.Count > 1 && gaps[0] > 2f ? 1 : 0) && gaps.Max() - gaps.Min() < .1f, string.Join(", ", gaps.Select(x => x.ToString("F2")))); }
                t.ScriptUse = false; yield return 1f; Report($"{t.name}: 떼면 손을 놓는다", arsenal.View.Acting == null, arsenal.View.Acting ?? "");
            }
            if (t.kind == HeldTool.Kind.Melee && MeleeTable.Find(t.name) != null) yield return Edge(t, target);
            if (t.kind == HeldTool.Kind.Melee) { float first = target.Taken, until = Time.time + 6f; int uses = t.Uses; while (t.Uses == uses && Time.time < until) { t.ScriptUse = true; yield return .1f; t.ScriptUse = false; yield return .1f; } Report($"{t.name}: 한 번 쓰고 또 쓰기", t.Uses > uses && target.Taken > first, $"{first:F0} → {target.Taken:F0}, {until - Time.time:F1}초 남음"); }
            switch (t.kind)
            {
                case HeldTool.Kind.Miner: ok = mined; note = "광석에 닿음"; break;
                case HeldTool.Kind.Medic: ok = player.Health > health + 40f && t.Left == t.charges - 1; note = $"체력 {health:F0} → {player.Health:F0} (최대 {player.maxHealth:F0}, 원래 {natural:F0})"; player.maxHealth = 1e5f; player.Heal(1e5f); break;
                case HeldTool.Kind.Lamp: ok = t.Lit; note = "켜짐"; break;
                case HeldTool.Kind.Extinguisher: ok = target.Status != null && !target.Status.Has(StatusKind.Burning); note = "불 꺼짐"; break;
                case HeldTool.Kind.Melee: case HeldTool.Kind.Welder: ok = target.Taken > 0f; note = $"피해 {target.Taken:F0}"; break;
                default: ok = t.Uses > 0; break;
            }
            Report($"{t.name}: 쓰기({t.kind})", ok, note); HeldTool.Mined -= heard; if (target != null) Object.Destroy(target.gameObject); if (ore != null) Object.Destroy(ore); yield return .1f; eye.localRotation = Quaternion.identity; t.Drop(); yield return 1.5f;
            for (int k = 0; k < 2; k++) { t.Interact(player.GetComponent<Interactor>()); yield return 1.5f; arsenal.Equip(k); yield return 1.5f; Report($"{t.name}: 들고 무기 {k + 1} 고르기", !t.Held && t.gameObject.activeInHierarchy && !t.transform.IsChildOf(eye) && arsenal.Index == k); }
            Bounds b = WeaponAssembler.BoundsOf(t.transform, null); Report($"{t.name}: 내려놓기", !t.Held && arsenal.Current != null && b.min.y > -.02f && b.min.y < .1f, $"바닥에서 {b.min.y * 100f:F1}cm" + (b.min.y < .1f ? "" : $", 자리 {t.transform.position}, 방향 {t.transform.eulerAngles}, 몸 {body.transform.position}, 아래 {string.Join("·", Physics.RaycastAll(t.transform.position + Vector3.up * 3f, Vector3.down, 6f).Select(h => $"{h.collider.name} {h.point.y:F2}"))}"));
        }

        private static void Finish()
        {
            if (keys != null) { InputSystem.RemoveDevice(keys); InputSystem.settings.backgroundBehavior = wasFocus; InputSystem.settings.editorInputBehaviorInPlayMode = wasEditor; }
            Report("도는 동안 오류 기록 없음", errors == 0, errors == 0 ? "" : $"{errors}건, 처음: {firstError}"); Debug.Log($"[MachineCheck] 끝: 통과 {passed}, 실패 {failures}"); AssetDatabase.DeleteAsset(ScenePath); EditorApplication.update -= Tick; Application.logMessageReceived -= Listen; SessionState.SetBool(Key, false);
            if (Application.isBatchMode) RunMany.Exit(failures > 0 ? 3 : 0); else EditorApplication.ExitPlaymode();
        }
    }
}
