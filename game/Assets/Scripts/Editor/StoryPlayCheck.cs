using System;
using System.Collections;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using RPG.Core;
using RPG.Creatures;
using RPG.Interaction;
using RPG.Items;
using RPG.Machines;
using RPG.Player;
using RPG.Story;
using RPG.Weapons;
using RPG.World;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.SceneManagement;
using Object = UnityEngine.Object;

namespace RPG.EditorTools
{
    /// <summary>
    /// 이야기와 저장을 실제 플레이로 검사한다: 불시착 → 깨어남 → 계기판 → 밖 → 점검 → 모듈 전개 → 첫 저장, 그리고 저장·불러오기, 백업, 옛 파일 올리기, 교신, 갈래 목표, 건너뛰기.
    /// 평평한 땅에 개척함 프리팹을 세운 작은 장면을 스스로 만들고 끝나면 지운다. RPG_SHOTS가 있으면 사진을 찍는다.
    /// 명령줄(-quit 없이): -executeMethod RPG.EditorTools.StoryPlayCheck.Run
    /// </summary>
    [InitializeOnLoad]
    public static class StoryPlayCheck
    {
        private const string Key = "RPG.StoryPlayCheck", ScenePath = "Assets/Scenes/_StoryCheck.unity";
        private static IEnumerator script; private static bool failed; private static int errors; private static string firstError;
        private static readonly List<string> said = new List<string>();
        private static ShipController ship; private static FirstPersonController player; private static Transform eye; private static Opening opening;

        static StoryPlayCheck()
        {
            if (!SessionState.GetBool(Key, false)) return;
            EditorApplication.update += Tick; Application.logMessageReceived += Listen;
        }

        public static void Run()
        {
            Scene scene = EditorSceneManager.NewScene(NewSceneSetup.EmptyScene, NewSceneMode.Single);
            var sun = new GameObject("Sun").AddComponent<Light>(); sun.type = LightType.Directional; sun.transform.rotation = Quaternion.Euler(40f, 30f, 0f); RenderSettings.sun = sun; RenderSettings.fog = true; RenderSettings.fogDensity = 0.001f; RenderSettings.fogMode = FogMode.ExponentialSquared;
            var ground = GameObject.CreatePrimitive(PrimitiveType.Cube); ground.name = "Ground"; ground.transform.position = Vector3.down * 0.5f; ground.transform.localScale = new Vector3(600f, 1f, 600f);
            var go = (GameObject)PrefabUtility.InstantiatePrefab(AssetDatabase.LoadAssetAtPath<GameObject>($"{ShipAssembler.Dir}/Ship.prefab")); ship = go.GetComponent<ShipController>(); ship.hab.landPosition = new Vector3(34f, 0f, 0f); VehicleAssembler.Park(ship); PrefabUtility.RecordPrefabInstancePropertyModifications(ship.hab);
            var p = new GameObject("Player"); p.transform.SetPositionAndRotation(go.transform.TransformPoint(ShipAssembler.Local(0f, 18.68f, ShipAssembler.BridgeFloor + 0.08f)), Quaternion.Euler(0f, 180f, 0f)); p.AddComponent<Interactor>();
            var c = p.AddComponent<CharacterController>(); c.height = 1.8f; c.radius = 0.35f; c.center = new Vector3(0f, 0.9f, 0f); c.stepOffset = 0.35f; var pivot = new GameObject("CameraPivot") { tag = "MainCamera" }; pivot.transform.SetParent(p.transform, false); pivot.transform.localPosition = new Vector3(0f, 1.65f, 0f); var cam = pivot.AddComponent<Camera>(); cam.nearClipPlane = 0.08f; cam.farClipPlane = 2000f; cam.fieldOfView = 70f; pivot.AddComponent<AudioListener>();
            p.AddComponent<FirstPersonController>(); PlayerKit.Add(p, PlayerKit.Arms.Owned); // 맨손으로 시작하는 첫 지역과 같다
            var junk = new GameObject("Breakable"); junk.AddComponent<SaveId>(); // 부서지는 물체
            var mast = GameObject.CreatePrimitive(PrimitiveType.Cube); mast.name = WreckPlacer.NearName; mast.transform.position = new Vector3(150f, 1f, 150f);
            Prop("base/shield_generator", "shield_generator", new Vector3(120f, 0f, 120f)); Prop("tools/tool_injector", "tool_injector", new Vector3(110f, 0.1f, 110f));
            StorySetup.Place(ship, new Vector3(150f, 0f, 150f), new Vector3(0f, 25f, -290f)); SkySetup.Rooms(ship); /* 점프슈트로 깨어나므로 배 안에 공기가 있어야 한다 */ SaveSetup.Bake(scene);
            EditorSceneManager.SaveScene(scene, ScenePath); SessionState.SetBool(Key, true); EditorApplication.EnterPlaymode();
        }

        private static void Prop(string folder, string name, Vector3 at) { var g = (GameObject)PrefabUtility.InstantiatePrefab(AssetDatabase.LoadAssetAtPath<GameObject>($"{WeaponAssembler.Gear}/{folder}/machines/{name}.prefab")); g.transform.position = at; }

        private static void Listen(string text, string trace, LogType type) { if (type == LogType.Exception || type == LogType.Error || type == LogType.Assert) { errors++; firstError ??= $"{text} {trace}"; } }

        private static void Tick()
        {
            if (!EditorApplication.isPlaying) return; script ??= Script();
            try { if (script.MoveNext()) return; } catch (Exception e) { Debug.LogException(e); Report("검사가 끝까지 돈다", false, e.Message); }
            Finish();
        }

        private static void Find() { ship = Object.FindFirstObjectByType<ShipController>(); player = Object.FindFirstObjectByType<FirstPersonController>(); eye = player.GetComponentInChildren<Camera>().transform; opening = Object.FindFirstObjectByType<Opening>(); }
        private static void Report(string what, bool ok, string note = "") { failed |= !ok; Debug.Log($"[StoryCheck] {(ok ? "통과" : "실패")}: {what} {note}"); }
        private static bool At(string step) => Objectives.I.All.Any(a => a.step.id == step);
        private static Vector3 S(float x, float y, float z) => ship.transform.TransformPoint(ShipAssembler.Local(x, y, z));
        /// <summary>조건이 찰 때까지(최대 seconds초) 기다린다.</summary>
        private static IEnumerable Wait(Func<bool> until, float seconds) { float end = Time.time + seconds; while (!until() && Time.time < end) yield return null; }
        private static IEnumerable Wait(float seconds) => Wait(() => false, seconds);
        private static void Move(Vector3 at) { var c = player.GetComponent<CharacterController>(); c.enabled = false; player.transform.position = at; c.enabled = true; Physics.SyncTransforms(); }
        /// <summary>바닥에 놓였으면 줍고, 상자에 들었으면 꺼낸다.</summary>
        private static void Fetch(string id)
        {
            var bag = player.GetComponent<RPG.Items.Inventory>(); var lying = UnityEngine.Object.FindObjectsByType<RPG.Items.Pickup>(FindObjectsSortMode.None).FirstOrDefault(p => p.Stack != null && p.Stack.item.id == id); if (lying != null) { lying.TakeInto(bag); return; }
            foreach (var box in UnityEngine.Object.FindObjectsByType<RPG.Items.Storage>(FindObjectsSortMode.None)) { var s = box.Store.stacks.FirstOrDefault(x => x.item.id == id); if (s != null) { bag.TakeFrom(box.Store, s, s.count); return; } } Debug.LogWarning("[Story] 어디에도 없다: " + id);
        }
        private static void Look(Vector3 at) => eye.rotation = Quaternion.LookRotation(at - eye.position);

        [Serializable] private struct ToolState { public int left; public Vector3 at; public Quaternion turn; } // HeldTool이 저장하는 모양

        /// <summary>재질이 비었거나 셰이더가 깨져 분홍색으로 보이는 것들의 이름(앞의 여섯).</summary>
        internal static string Pink() => string.Join(", ", UnityEngine.Object.FindObjectsByType<Renderer>(FindObjectsSortMode.None).Where(r => (r is MeshRenderer || r is SkinnedMeshRenderer) && r.enabled && (r.sharedMaterials.Length == 0 || r.sharedMaterials.Any(m => m == null || m.shader == null || !m.shader.isSupported || m.shader.name.Contains("InternalError")))).Select(r => $"{r.name}({string.Join("/", r.sharedMaterials.Select(m => m == null ? "없음" : m.name))})").Distinct().Take(6));

        private static IEnumerator Script()
        {
            string dir = Path.Combine(Path.GetTempPath(), "RPG_StoryCheck"); if (Directory.Exists(dir)) Directory.Delete(dir, true); SaveDisk.Folder = dir;
            Save.OpenScene = path => EditorSceneManager.LoadSceneInPlayMode(path, new LoadSceneParameters(LoadSceneMode.Single)); Dialogue.Said += s => said.Add(s.text); int written = 0; Save.Written += (slot, ok) => { if (ok) written++; };
            yield return null; yield return null; Find(); Vector3 home = new Vector3(0f, 1.65f, 0f); /* 장면을 지을 때 둔 눈 자리. 이때는 이미 좌석에서 흔들리고 있다 */ float fog = 0.001f;

            // ---------- 오프닝 ----------
            Report("불시착으로 시작한다", opening.Now == Opening.Stage.Crash, opening.Now.ToString());
            Report("연출 동안 저장이 막힌다", Save.WhyNot != null && !Save.Write("slot1")); Report("연출 동안 조작이 멎는다", PlayerFeel.Move == 0f && PlayerFeel.Look == 0f && !player.GetComponent<Interactor>().enabled);
            foreach (var _ in Wait(4.4f)) yield return null; Shot("1_crash_air"); Vector3 a = eye.localPosition; yield return null; yield return null;
            var arms = player.GetComponent<WeaponArsenal>(); Report("연출 동안 손이 보이지 않는다", !arms.enabled && !arms.View.Mount.gameObject.activeSelf && !arms.View.Arms.gameObject.activeSelf);
            Report("눈이 좌석에서 흔들린다", (eye.position - opening.seat.position).magnitude < 0.6f && eye.localPosition != a); Report("창밖에 불시착이 보인다", opening.View != null && opening.View.GetComponent<Renderer>().enabled);
            foreach (var _ in Wait(5.2f)) yield return null; Shot("2_crash_ground"); Report("땅이 다가온다", opening.View != null && opening.View.Flying);
            foreach (var _ in Wait(() => opening.Now == Opening.Stage.Wake, 12f)) yield return null; Report("암전 뒤 깨어난다", opening.Now == Opening.Stage.Wake); Report("창밖이 돌아온다", opening.View == null && Mathf.Approximately(RenderSettings.fogDensity, fog) && eye.GetComponent<Camera>().farClipPlane > 500f && !opening.ship.GetComponentsInChildren<Renderer>().Any(r => r.forceRenderingOff));
            foreach (var _ in Wait(4.8f)) yield return null; Shot("3_wake"); Report("바닥에서 일어난다", eye.localPosition.y < 1.2f, $"눈높이 {eye.localPosition.y:F2}m");
            foreach (var _ in Wait(() => opening.Now == Opening.Stage.Steady, 8f)) yield return null; foreach (var _ in Wait(3f)) yield return null; Report("조작이 천천히 돌아온다", PlayerFeel.Move > 0f && PlayerFeel.Move < 1f && PlayerFeel.Look > 0f, $"걸음 {PlayerFeel.Move:F2} 시선 {PlayerFeel.Look:F2}");
            foreach (var _ in Wait(() => opening.Now == Opening.Stage.Done, 10f)) yield return null; Report("몸이 다 돌아온다", PlayerFeel.Move == 1f && PlayerFeel.Look == 1f && (eye.localPosition - home).magnitude < 0.001f && Save.WhyNot == null, $"{opening.Now}, 걸음 {PlayerFeel.Move:F2} 시선 {PlayerFeel.Look:F2}, 눈 {eye.localPosition:F3}, 저장 {Save.WhyNot ?? "된다"}"); Shot("4_bridge"); bool down = true; for (int i = 0; i < 4; i++) { if (arms.View.Arms.gameObject.activeSelf) down &= eye.InverseTransformPoint(arms.View.Arms.left.hand.position).y < -0.3f && eye.InverseTransformPoint(arms.View.Arms.right.hand.position).y < -0.3f; yield return null; } Report("돌아온 손이 눈앞에 뜨지 않는다", down); string pink = Pink(); Report("깨진 재질이 없다", pink.Length == 0, pink); Report("맨손으로 깨어난다", arms.enabled && arms.Index < 0 && arms.View.Arms.gameObject.activeSelf);
            Time.timeScale = 3f; foreach (var _ in Wait(() => StoryEvents.Has("said.opening.wake"), 25f)) yield return null;
            Report("함선 AI가 정사 대사를 그대로 말한다", said.Contains("선체 손상 경보. 주 추진기 출력 없음. 궤도 복귀 불가.") && said.Contains("장거리 통신 어레이 손상. 개척단 신호 미확인.") && said.Contains("생명 유지 장치 정상. 탑승자 의식 회복 확인."));
            Report("첫 목표는 계기판", At("panels"), Objectives.I.Current?.step.text); Report("점프슈트 차림으로 깨어난다", !RPG.FirstPerson.BodySuit.Worn);

            player.enabled = false; Move(S(0f, 17.6f, ShipAssembler.BridgeFloor + 0.1f)); // 의자 뒤. 이제 자리와 눈을 검사가 정한다
            foreach (float x in new[] { -0.66f, 0.12f, 0.78f }) { float until = Time.time + 1.4f; while (Time.time < until) { Look(S(x, 20.12f, ShipAssembler.BridgeFloor + 0.92f)); yield return null; } }
            foreach (var _ in Wait(0.5f)) yield return null; Report("세 화면을 바라보면 다음 목표로", At("pistol") && StoryEvents.Has("console.drive") && StoryEvents.Has("console.comms") && StoryEvents.Has("console.life"));
            Move(S(-2.2f, ShipAssembler.CargoY, ShipAssembler.LowerFloor + 0.1f)); foreach (var _ in Wait(12f)) yield return null; int nags = said.Count(t => t.StartsWith("챙기지 않은 장비가")); Move(S(0f, 3.6f, ShipAssembler.LowerFloor + 0.1f)); foreach (var _ in Wait(1f)) yield return null; Move(S(-2.2f, ShipAssembler.CargoY, ShipAssembler.LowerFloor + 0.1f)); foreach (var _ in Wait(4f)) yield return null; Report("빠뜨린 장비를 램프 앞에서 한 번만 짚는다", nags == 1 && said.Count(t => t.StartsWith("챙기지 않은 장비가")) == 1, $"{nags}번");
            Report("동력로를 고치기 전에는 옆 에어록이 열리지 않는다", ship.side.needsPower && (ShipReactor.I == null || !ship.side.CanInteract && ship.side.PadPrompt.Contains("전력이 모자라")), ship.side.PadPrompt);
            foreach (var (got, next) in new[] { ("got.pistol_gauss", "rifle"), ("got.rifle_gauss", "suit"), ("got.suit", "miner"), ("got.tool_miner", "outside") }) { if (got == "got.suit") RPG.FirstPerson.BodySuit.Set(true); else Fetch(got.Substring(4)); foreach (var _ in Wait(0.3f)) yield return null; Report($"챙기면 다음 안내로: {next}", At(next), Objectives.I.Current?.step.text); }
            Move(S(0f, 45f, 0.1f)); foreach (var _ in Wait(1f)) yield return null; Report("밖으로 나간 것을 안다", At("look"));
            { float until = Time.time + 2.5f; while (Time.time < until) { Look(new Vector3(0f, 25f, -290f)); yield return null; } } Shot("5_outside"); Report("황무지를 보면 점검 목표로", At("inspect"));
            Move(S(0f, 18.9f, ShipAssembler.BridgeFloor + 0.1f)); foreach (var _ in Wait(1f)) yield return null; ship.rig.StartTest();
            foreach (var _ in Wait(() => ship.hab.State == HabModule.Stage.Flying, 40f)) yield return null; Report("점검 뒤 AI가 알리고 모듈이 분리된다", ship.hab.State == HabModule.Stage.Flying && said.Any(t => t.StartsWith("수리 완료 시점 산출 불가.")));
            foreach (var _ in Wait(() => StoryEvents.Has("opening.done") && written > 0, 45f)) yield return null; Report("착지 뒤 첫 자동 저장", ship.hab.State == HabModule.Stage.Landed && said.Any(t => t.StartsWith("모듈 착지 확인.")) && SaveDisk.List().Any(i => i.auto), $"저장 {written}번");
            foreach (var _ in Wait(0.5f)) yield return null; Report("첫날 목표가 이어진다", At("hab"), Objectives.I.Current?.step.text);

            // ---------- 갈래 목표 ----------
            StoryEvents.Raise("creature.near"); foreach (var _ in Wait(0.3f)) yield return null; bool both = At("fight") && At("avoid") && At("watch"); StoryEvents.Raise("creature.observed"); foreach (var _ in Wait(0.3f)) yield return null;
            Report("한 갈래를 마치면 다른 갈래가 닫힌다", both && !At("fight") && !At("avoid") && !At("watch") && StoryEvents.Has("firstcreature.done"));
            StoryEvents.Raise("hab.entered"); StoryEvents.Raise("ore.mined", 3); foreach (var _ in Wait(0.4f)) yield return null; string count = Objectives.I.All.Where(x => x.step.id == "ore").Select(Objectives.TextOf).FirstOrDefault(); Report("모은 수가 보인다", count != null && count.EndsWith("(3/5)"), count);

            // ---------- 교신 ----------
            Move(S(0f, 45f, 0.1f)); yield return null; float low = Comms.I.Quality; Move(S(0f, 45f, 80f)); yield return null; float high = Comms.I.Quality; Comms.Storm = 1f; float storm = Comms.I.Quality; Comms.Storm = 0f; StoryEvents.Raise("comms.repaired"); float fixedUp = Comms.I.Quality; Move(S(0f, 45f, 0.1f));
            Report("교신은 높은 곳과 수리에서 좋아지고 폭풍에 나빠진다", high > low && storm < high && fixedUp > high, $"땅 {low:F2}, 높은 곳 {high:F2}, 폭풍 {storm:F2}, 수리 {fixedUp:F2}");
            string known = null, line = "들립니까. 여기는 개척단 통신실."; string weak = Garble.Break(line, 0.35f, 7, ref known, out float heard), clear = null; string full = Garble.Break(line, 1f, 7, ref clear, out float all); Report("약한 신호는 깨지고 좋은 신호는 온전하다", weak != line && heard < 0.8f && full == line && all == 1f, weak);
            Message m = Comms.Next(); int tries = 0; while (!StoryEvents.Has("comms." + m.id) && tries < 12) { Comms.I.Receive(m, 0.45f); tries++; } Report("여러 번 들으면 조각이 맞춰진다", StoryEvents.Has("comms." + m.id) && tries > 1, $"{tries}번: {Comms.I.Log().First().text.Replace('\n', '/')}");

            var link = GameObject.Find(WreckPlacer.NearName).GetComponent<StoryPoint>(); float before = Comms.I.Quality; bool ready = link.CanInteract; link.Interact(null); link.Interact(null); Report("개척선 조각에서 신호 증폭기를 떼면 교신이 나아진다", ready && StoryEvents.Count("relay.restored") == 1 && Comms.I.Quality > before && !link.CanInteract, link.Prompt);

            // ---------- 저장과 불러오기 ----------
            Time.timeScale = 1f; foreach (var _ in Wait(() => !Dialogue.I.Busy, 120f)) { Dialogue.Skip(); yield return null; }
            var log = Object.FindObjectsByType<LogPickup>(FindObjectsSortMode.None).First(l => l.logId == "log.mess"); log.Interact(null); Object.Destroy(GameObject.Find("Breakable")); ship.ToggleDoor(); ship.hab.ToggleDoor(); var door = Doors()[3]; door.Set(ShipDoor.Mode.Locked);
            var car = Cars().FirstOrDefault(); if (car != null) car.transform.position = new Vector3(-60f, 1.5f, 20f); var lift = ship.GetComponentInChildren<ShipLift>(); lift.Call(true); Move(new Vector3(20f, 0.05f, -40f)); player.transform.rotation = Quaternion.Euler(0f, 77f, 0f);
            foreach (var _ in Wait(9f)) yield return null; foreach (var _ in Wait(() => ship.DoorPhase >= 1f && !ship.DoorMoving, 30f)) yield return null; /* 공기를 빼고 다 내려온 뒤 */ Vector3 at = player.transform.position; float ramp = ship.DoorPhase, liftY = lift.transform.localPosition.y; int ore = StoryEvents.Count("ore.mined"); string doorId = door.GetComponent<SaveId>().id;
            Machine box = Generator(); HeldTool tool = Object.FindObjectsByType<HeldTool>(FindObjectsSortMode.None).First(); Inventory bag = Inventory.I; ItemData ration = ItemBook.Find("ration"), water = ItemBook.Find("water");
            box.TakeDamage(new DamageInfo { amount = 40f, point = box.transform.position, direction = Vector3.down }); box.Power(true); box.Work(true); float health = box.Health; Machine.State state = box.Now; bool folded = box.Folded; tool.Restore(JsonUtility.ToJson(new ToolState { left = 2, at = new Vector3(100f, 0.1f, 100f), turn = Quaternion.identity }));
            bag.Store.Add(ration, 3); bag.Store.Add(water, 1); Pickup.Spawn(water, 2, new Vector3(30f, 0.3f, -40f), Vector3.zero); foreach (var _ in Wait(1f)) yield return null; Vector3 lay = Pickup.Loose[0].transform.position; CreatureCodex.Load(new[] { "wild_apex:Seen" });
            Report("칸에 저장한다", Save.Write("slot1")); foreach (var _ in Wait(() => File.Exists(SaveDisk.PathOf("slot1")), 5f)) yield return null; var file = new FileInfo(SaveDisk.PathOf("slot1")); Report("파일이 생긴다", file.Exists, file.Exists ? $"{file.Length / 1024}KB" : "");
            ship.ToggleDoor(); door.Set(ShipDoor.Mode.Auto); Move(Vector3.one * 5f); StoryEvents.Raise("ore.mined", 50); Report("불러온다", Save.Load("slot1")); yield return null; foreach (var _ in Wait(() => !Save.Restoring, 20f)) yield return null; foreach (var _ in Wait(0.3f)) yield return null; Find(); player.enabled = false;
            Report("플레이어 자리와 시선", (player.transform.position - at).magnitude < 0.3f && Mathf.Abs(Mathf.DeltaAngle(player.transform.eulerAngles.y, 77f)) < 1f, $"{player.transform.position} / {at}");
            box = Generator(); Report("기계의 상태와 체력", box.Now == state && box.Folded == folded && Mathf.Abs(box.Health - health) < 0.1f, $"{state} → {box.Now}, 체력 {health:F0} → {box.Health:F0}");
            tool = Object.FindObjectsByType<HeldTool>(FindObjectsSortMode.None).First(); Report("도구의 남은 횟수와 자리", tool.Left == 2 && (tool.transform.position - new Vector3(100f, 0.1f, 100f)).magnitude < 0.1f, $"{tool.Left}번, {tool.transform.position}");
            Report("소지품", Inventory.I.Store.Count(ration) == 3 && Inventory.I.Store.Count(water) == 1); Report("떨어진 물건", Pickup.Loose.Count == 1 && Pickup.Loose[0].Stack.item == water && Pickup.Loose[0].Stack.count == 2 && (Pickup.Loose[0].transform.position - lay).magnitude < 0.2f, $"{Pickup.Loose.Count}개"); Report("생물 도감", CreatureCodex.Save().Contains("wild_apex:Seen"));
            Air.Force = Air.Kind.Module; RPG.FirstPerson.SuitHelmet.Set(true); Inventory food = Inventory.I; bool wasted = food.Use(food.Store.Find(ration)); PlayerHealth.I.TakeDamage(new DamageInfo { amount = 30f, point = PlayerHealth.I.Center, direction = Vector3.forward }); float hungry = PlayerHealth.I.Health; bool ate = food.Use(food.Store.Find(ration)); Report("먹으면 낫고 하나 줄어든다. 멀쩡하면 먹지 않는다", !wasted && ate && PlayerHealth.I.Health > hungry && food.Store.Count(ration) == 2, $"{hungry:F0} → {PlayerHealth.I.Health:F0}");
            Report("램프, 모듈, 승강기", Mathf.Approximately(ship.DoorPhase, ramp) && ship.WantOpen && ship.hab.State == HabModule.Stage.Landed && ship.hab.DoorPhase > 0.9f && Mathf.Abs(ship.GetComponentInChildren<ShipLift>().transform.localPosition.y - liftY) < 0.01f, $"램프 {ship.DoorPhase:F2} 모듈 {ship.hab.State} 문 {ship.hab.DoorPhase:F2}");
            Report("잠근 문", Doors().First(d => d.GetComponent<SaveId>().id == doorId).State == ShipDoor.Mode.Locked && Doors().Count(d => d.State == ShipDoor.Mode.Locked) == 1, doorId);
            if (car != null || Cars().Length > 0) Report("옮긴 차", Cars().Any(v => (v.transform.position - new Vector3(-60f, 1.5f, 20f)).magnitude < 2.5f)); else Debug.Log("[StoryCheck] 건너뜀: 차가 없다");
            Report("이야기와 목표", StoryEvents.Count("ore.mined") == ore && At("ore") && StoryEvents.Has("firstcreature.done")); Report("오프닝이 다시 나오지 않는다", opening.Now == Opening.Stage.Idle && PlayerFeel.Move == 1f);
            Report("주운 기록과 부서진 물체는 돌아오지 않는다", GameObject.Find("Breakable") == null && Journal.I.Found.Contains("log.mess") && Object.FindObjectsByType<LogPickup>(FindObjectsSortMode.None).All(l => l.logId != "log.mess"));

            // ---------- 파일 지키기 ----------
            Save.Write("slot1"); foreach (var _ in Wait(1f)) yield return null; string path = SaveDisk.PathOf("slot1"), good = File.ReadAllText(path); File.WriteAllText(path, good.Substring(0, good.Length / 2));
            Report("반만 쓰인 파일이면 백업을 읽는다", SaveDisk.Read("slot1", out string why) != null && File.Exists(path + ".bad"), why); Report("목록에도 남아 있다", SaveDisk.List().Any(i => i.slot == "slot1"));
            File.WriteAllText(path, good); SaveDisk.Upgrades.Add(d => d.Rename(doorId + ":ShipDoor", "new:ShipDoor")); var up = SaveDisk.Read("slot1", out why); Report("옛 파일을 올린다", up != null && up.version == SaveDisk.Version && up.Find("new:ShipDoor") != null, why); SaveDisk.Upgrades.RemoveAt(SaveDisk.Upgrades.Count - 1);
            File.WriteAllText(path, good.Replace($"\"version\":{SaveDisk.Version}", "\"version\":99")); Report("더 새로운 판은 읽지 않고 알린다", SaveDisk.Read("slot1", out why) == null && why != null, why);

            // ---------- 새 게임, 건너뛰기 ----------
            Save.NewGame(ScenePath); yield return null; foreach (var _ in Wait(1f)) yield return null; Find(); Report("새 게임은 오프닝부터", opening.Now == Opening.Stage.Crash && StoryEvents.Count("ore.mined") == 0); opening.Skip(); foreach (var _ in Wait(0.5f)) yield return null;
            Report("건너뛰어도 점프슈트 차림이다", !RPG.FirstPerson.BodySuit.Worn); Report("건너뛰면 바로 움직인다", opening.Now == Opening.Stage.Done && PlayerFeel.Move == 1f && At("panels") && Mathf.Approximately(RenderSettings.fogDensity, fog) && player.GetComponent<Interactor>().enabled);
        }

        private static Machine Generator() => Object.FindObjectsByType<Machine>(FindObjectsSortMode.None).First(m => m.name.StartsWith("shield_generator")); // 배 안의 개인 상자도 Machine이다
        private static ShipDoor[] Doors() => ship.GetComponentsInChildren<ShipDoor>(true);
        private static VehicleController[] Cars() => Object.FindObjectsByType<VehicleController>(FindObjectsSortMode.InstanceID);

        private static void Shot(string name)
        {
            string dir = Environment.GetEnvironmentVariable("RPG_SHOTS"); if (string.IsNullOrEmpty(dir)) return; Directory.CreateDirectory(dir); Camera cam = eye.GetComponent<Camera>();
            var rt = new RenderTexture(1280, 720, 24, RenderTextureFormat.ARGB32, RenderTextureReadWrite.sRGB); cam.targetTexture = rt; cam.Render(); cam.targetTexture = null; var old = RenderTexture.active; RenderTexture.active = rt; var t = new Texture2D(1280, 720, TextureFormat.RGB24, false); t.ReadPixels(new Rect(0, 0, 1280, 720), 0, 0); RenderTexture.active = old;
            File.WriteAllBytes($"{dir}/story_{name}.jpg", t.EncodeToJPG(90)); Object.Destroy(t); Object.Destroy(rt);
        }

        private static void Finish()
        {
            Report("도는 동안 오류 기록 없음", errors == 0, errors == 0 ? "" : $"{errors}건, 처음: {firstError}"); Debug.Log($"[StoryCheck] 끝: {(failed ? "실패한 항목이 있다" : "모두 통과")}");
            EditorApplication.update -= Tick; Application.logMessageReceived -= Listen; SessionState.SetBool(Key, false); Time.timeScale = 1f; AssetDatabase.DeleteAsset(ScenePath);
            if (Application.isBatchMode) RunMany.Exit(failed ? 3 : 0); else EditorApplication.ExitPlaymode();
        }
    }
}
