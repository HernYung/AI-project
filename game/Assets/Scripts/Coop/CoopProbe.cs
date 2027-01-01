#if UNITY_EDITOR || DEVELOPMENT_BUILD
using System;
using System.Collections;
using System.IO;
using System.Linq;
using RPG.Core;
using RPG.Creatures;
using RPG.Items;
using RPG.Player;
using RPG.Story;
using RPG.UI;
using RPG.Weapons;
using RPG.World;
using UnityEngine;
using UnityEngine.SceneManagement;
using Stack = RPG.Items.Stack;

namespace RPG.Coop
{
    /// <summary>두 창으로 함께 하기를 시험한다. 개발용 판에서만 돈다. 환경 변수 RPG_COOP=host 또는 join, RPG_COOP_DIR=기록을 남길 폴더.</summary>
    public class CoopProbe : MonoBehaviour
    {
        private static string role, dir; private int bad, good; private StreamWriter log;

        [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.AfterSceneLoad)]
        private static void Begin()
        {
            role = Environment.GetEnvironmentVariable("RPG_COOP"); dir = Environment.GetEnvironmentVariable("RPG_COOP_DIR"); if (string.IsNullOrEmpty(role) || string.IsNullOrEmpty(dir) || FindFirstObjectByType<CoopProbe>() != null) return;
            var go = new GameObject("CoopProbe"); DontDestroyOnLoad(go); go.AddComponent<CoopProbe>();
        }
        private void Start() { log = new StreamWriter($"{dir}/{role}.txt") { AutoFlush = true }; Application.logMessageReceived += Heard; Application.runInBackground = true; AudioListener.volume = 0f; SceneManager.sceneLoaded += (s, m) => { Opening o = FindFirstObjectByType<Opening>(); if (o != null) o.play = false; }; CoopSession.Local = true; StartCoroutine(Go()); }
        private void Heard(string text, string trace, LogType type) { if (type == LogType.Exception || type == LogType.Error || text.StartsWith("[Coop]")) Say($"{type}: {text} {(type == LogType.Exception ? trace.Replace('\n', ' ') : "")}"); }
        private void Say(string s) => log.WriteLine($"{Time.realtimeSinceStartup:F1} {s}");
        private void Check(string what, bool ok, string more = "") { if (ok) good++; else bad++; Say($"{(ok ? "통과" : "실패")}: {what} {more}"); }
        private static void Flag(string name, string text = "") => File.WriteAllText($"{dir}/{name}.flag", text);
        private static string Told(string name) => File.ReadAllText($"{dir}/{name}.flag");
        private IEnumerator Until(string what, Func<bool> ok, float seconds) { float end = Time.realtimeSinceStartup + seconds; while (!ok() && Time.realtimeSinceStartup < end) yield return null; Check(what, ok(), $"({seconds - (end - Time.realtimeSinceStartup):F1}초)"); }
        private IEnumerator Hold(string flag, float seconds = 60f) { float end = Time.realtimeSinceStartup + seconds; while (!File.Exists($"{dir}/{flag}.flag") && Time.realtimeSinceStartup < end) yield return null; if (!File.Exists($"{dir}/{flag}.flag")) Check("상대 기다리기 " + flag, false); yield return new WaitForSecondsRealtime(0.1f); }
        private static PlayerHealth Me => PlayerHealth.I;
        private static string At(Vector3 v) => FormattableString.Invariant($"{v.x:F2},{v.y:F2},{v.z:F2}");
        private static Vector3 Point(string s) { float[] f = s.Split(',').Select(x => float.Parse(x, System.Globalization.CultureInfo.InvariantCulture)).ToArray(); return new Vector3(f[0], f[1], f[2]); }
        private static void Move(Vector3 at, float yaw) { var c = Me.GetComponent<CharacterController>(); c.enabled = false; Me.transform.SetPositionAndRotation(at, Quaternion.Euler(0f, yaw, 0f)); c.enabled = true; Physics.SyncTransforms(); }
        private static void Face(Vector3 at) { Vector3 d = at - Me.transform.position; Me.transform.rotation = Quaternion.Euler(0f, Mathf.Atan2(d.x, d.z) * Mathf.Rad2Deg, 0f); }
        private IEnumerator Shot(string name) { yield return new WaitForEndOfFrame(); ScreenCapture.CaptureScreenshot($"{dir}/{role}_{name}.png"); yield return null; }

        private IEnumerator Go()
        {
            yield return new WaitForSecondsRealtime(1f); yield return role == "host" ? Host() : role == "sky" ? SkyLook() : Join(); Say($"끝: 통과 {good}, 실패 {bad}"); Flag(role + "-end", $"{good} {bad}"); yield return new WaitForSecondsRealtime(2f); log.Close(); Application.Quit();
        }

        private static OpenPart[] Doors() => FindObjectsByType<OpenPart>(FindObjectsInactive.Exclude, FindObjectsSortMode.None).Where(o => o.TryGetComponent(out SaveId _)).OrderBy(o => o.GetComponent<SaveId>().id, StringComparer.Ordinal).ToArray();
        private static CreatureData Kind(string id) => CoopBank.I.creatures.First(c => c.id == id);
        private static CoopMan Other => CoopSession.I != null ? CoopSession.I.Men.Values.FirstOrDefault() : null;

        /// <summary>실행 파일의 하늘이 편집기와 같은지: RPG_COOP=sky. 네 방향, 세 시각.</summary>
        private IEnumerator SkyLook()
        {
            Save.NewGame("Region01"); yield return Until("장면이 열린다", () => Me != null && !Save.Restoring, 90f); yield return new WaitForSecondsRealtime(3f); GameMenu.Resume();
            foreach (string n in new[] { "SkyBase", "Moons", "Noise" }) { var x = Resources.Load<Texture2D>("Sky/" + n); Check(n + " 그림이 있다", x != null, x == null ? "" : $"{x.width}x{x.height} 밉 {x.mipmapCount} {x.format}"); }
            Material m = RenderSettings.skybox; Check("하늘 셰이더가 있다", m != null && m.shader != null && m.shader.isSupported, m == null ? "" : m.shader.name);
            Move(Yard(), 0f); foreach (float h in new[] { -1f, 12f, 22f }) { if (h >= 0f) DayCycle.I.SetHour(h); for (int a = 0; a < 4; a++) { Move(Me.transform.position, a * 90f); yield return new WaitForSecondsRealtime(0.6f); yield return Shot($"{(h < 0f ? "start" : h.ToString("F0"))}_{a}"); } Say($"시각 {DayCycle.I.Hour:F2}, 가림 {Weather.Now.cover:F2}, 천정 {DayCycle.I.Now.zenith}"); }
        }

        private IEnumerator Host()
        {
            Save.NewGame("Region01"); yield return Until("장면이 열린다", () => Me != null && !Save.Restoring, 90f); yield return new WaitForSecondsRealtime(3f); GameMenu.Resume(); Me.Invulnerable = false;
            Vector3 home = Me.transform.position; if (Inventory.I != null) { } string why = CoopSession.Host("방장"); Check("방을 연다", why == null, why ?? ""); Flag("open"); yield return Hold("in", 120f);
            yield return Until("들어온 사람의 몸이 보인다", () => Other != null, 10f); Check("두 사람으로 센다", Party.Size == 2 && PlayerHealth.All.Count == 2, $"{Party.Size} {PlayerHealth.All.Count}"); if (Other == null) yield break;
            CryoPod pod = FindObjectsByType<CryoPod>(FindObjectsInactive.Include, FindObjectsSortMode.None).FirstOrDefault(p => p.crew == "a"); Check("쓰는 몸의 캡슐이 빈다", pod == null || pod.Now == CryoPod.State.Awake, pod == null ? "없다" : pod.Now.ToString()); yield return new WaitForSecondsRealtime(1f);
            Face(Other.transform.position); yield return new WaitForSecondsRealtime(0.5f); yield return Shot("1_stand"); Flag("seen", At(Me.transform.position)); yield return Hold("walked", 30f); Vector3 told = Point(Told("walked")); yield return Until("걸어간 자리가 같다", () => (Other.transform.position - told).magnitude < 0.3f, 3f); Say($"거리 차 {(Other.transform.position - told).magnitude:F2}m");
            // 문과 물건
            OpenPart[] doors = Doors(); Check("여닫는 것이 있다", doors.Length > 3, doors.Length.ToString()); if (doors.Length > 3) doors[0].Set(true); Pickup p = Pickup.Spawn(CoopItem(), 5, Me.transform.position + Me.transform.forward * 1.2f + Vector3.up, Vector3.zero); Flag("door"); yield return Hold("door-ok", 30f);
            if (doors.Length > 3) yield return Until("상대가 연 문이 열린다", () => doors[1].Opened, 5f); yield return Until("상대가 주운 물건이 사라진다", () => p == null || p.Stack == null, 5f);
            // 생물
            Vector3 open = Yard(); Move(open, 0f); yield return new WaitForSecondsRealtime(0.5f); CreatureData kind = Kind("wild_hulkback"); Creature beast = null; foreach (CreatureData d in new[] { kind }) { if (CreatureWorld.Ground(open + Vector3.forward * 9f, 20f, 60f, out RaycastHit g)) beast = CreatureWorld.Spawn(d, g.point, 180f); } Check("생물이 나온다", beast != null); if (beast == null) yield break;
            beast.Immortal = false; float full = beast.Health; Say($"체력 {full} (한 명일 때 {kind.health})"); Check("사람 수만큼 튼튼하다", full > kind.health * 1.1f); Flag("beast", $"{beast.Tag};{At(open)}"); yield return Hold("hit", 40f); yield return Until("상대가 쏜 것이 듣는다", () => beast == null || beast.Dead || beast.Health < full, 5f); yield return new WaitForSecondsRealtime(0.5f); if (beast != null && !beast.Dead) beast.TakeDamage(new DamageInfo { amount = 9999f, type = DamageType.Pierce, point = beast.Center, direction = Vector3.forward, source = Me.gameObject }); Flag("killed"); yield return Hold("killed-ok", 20f);
            // 군체가 상대를 문다
            Creature biter = null; Vector3 there = Other.transform.position; if (CreatureWorld.Ground(there + Vector3.right * 5f, 20f, 60f, out RaycastHit b)) biter = CreatureWorld.Spawn(Kind("hive_runner"), b.point, 0f); if (biter != null) biter.Rally(there); Flag("bite"); yield return new WaitForSecondsRealtime(3f); yield return Shot("2_beast"); yield return Hold("bitten", 40f); if (biter != null && !biter.Dead) biter.TakeDamage(new DamageInfo { amount = 9999f, type = DamageType.Pierce, point = biter.Center, direction = Vector3.forward, source = Me.gameObject });
            // 쓰러진 동료 일으키기: 방장이 대원을, 이어서 대원이 방장을
            // 강화복: 방장이 입으면 대원에게도 보이고, 대원은 입지 않는다
            ArmorDock dock = FindFirstObjectByType<ArmorDock>(); if (dock != null) { dock.Restore("{\"awake\":true,\"away\":true}"); Check("방장이 강화복을 입는다", RPG.FirstPerson.PowerSuit.Worn); Flag("armor"); yield return Hold("armor-ok", 20f); dock.Restore("{\"awake\":true,\"away\":false}"); Check("방장이 강화복을 벗는다", !RPG.FirstPerson.PowerSuit.Worn); }
            foreach (Creature near in CreatureWorld.All.ToArray()) if (!near.Dead && ((near.transform.position - Me.transform.position).sqrMagnitude < 8100f || (near.transform.position - Other.transform.position).sqrMagnitude < 8100f)) { Say($"곁의 생물을 치운다: {near.name}"); Destroy(near.gameObject); } yield return new WaitForSecondsRealtime(0.5f);
            Flag("fall"); yield return Hold("down", 20f); yield return Until("쓰러진 것이 보인다", () => Other.Now.dead, 5f); yield return new WaitForSecondsRealtime(1f); yield return Shot("3_down"); Move(Other.transform.position + Vector3.right * 1.2f, 0f); Face(Other.transform.position);
            yield return new WaitForSecondsRealtime(0.3f); Check("일으킬 수 있다", Other.CanInteract, Other.Prompt); Other.Interact(null); yield return Until("동료가 일어난다", () => !Other.Now.dead, 9f); yield return Hold("up", 15f);
            Me.TakeDamage(new DamageInfo { amount = 9999f, type = DamageType.Pierce, point = Me.Eye, direction = Vector3.forward }); Check("방장이 쓰러진다", Me.Dead); Flag("host-down", At(Me.transform.position)); yield return Until("대원이 방장을 일으킨다", () => !Me.Dead, 20f); Check("일부 체력으로 일어난다", Me.Health > 1f && Me.Health < Me.maxHealth * 0.6f, Me.Health.ToString("F0"));
            // 차
            VehicleController car = Car(); Flag("car"); yield return Hold("driven", 40f); if (car != null) { Vector3 to = Point(Told("driven")); yield return Until("상대가 몬 차가 따라온다", () => (car.transform.position - to).magnitude < 0.8f && !car.Borrowed, 5f); Say($"차 거리 차 {(car.transform.position - to).magnitude:F2}m"); }
            // 빈 자리 승무원은 냉동 상태로 남고, 혼자 할 때처럼 광석으로 깨운다. 방장이 하나, 대원이 하나
            ShipReactor.I.Restore("{\"done\":true}"); Check("빈 자리 승무원은 자고 있다", Sleeping() == 3, $"{Sleeping()}명"); int counted = CryoPod.Crew; Give("ore_crystal", Bed("b").cost); yield return new WaitForSecondsRealtime(0.5f); Check("방장이 깨울 수 있다", Bed("b").CanInteract, Bed("b").Prompt); Bed("b").Interact(null); Flag("wake-b"); yield return Hold("woke-c", 40f);
            yield return Until("대원이 깨운 승무원이 깨어난다", () => Bed("c").Now == CryoPod.State.Awake && Bed("b").Now == CryoPod.State.Awake, 20f); Check("깨어난 사람이 서 있다", Bed("b").awake.activeInHierarchy && Bed("c").awake.activeInHierarchy); Check("깨어난 수를 바로 센다", CryoPod.Crew == counted + 2 && Sleeping() == 1, $"{counted}->{CryoPod.Crew}, 자는 사람 {Sleeping()}"); yield return Look(Bed("b").awake.transform); yield return Shot("4_crew"); Flag("crew-ok"); yield return Hold("crew-seen", 20f);
            // 지역 되찾기와 공명: 대원이 캐다 터뜨린 공명에도 몰려오고, 둥지가 무너지면 둘 다 안다
            OreVein vein = FindObjectsByType<OreVein>(FindObjectsSortMode.None).Where(v => v.item != null && v.item.id == "ore_crystal" && Resonance.Nearby(v.transform.position, null) != null).OrderBy(v => v.name + v.transform.position.x, StringComparer.Ordinal).FirstOrDefault(); HiveStructure nest = HiveStructure.Standing.FirstOrDefault(n => n.work == HiveStructure.Work.Nest);
            Check("공명할 광맥과 둥지가 있다", vein != null && nest != null); if (vein != null && nest != null)
            {
                Me.Invulnerable = true; int calls = StoryEvents.Count(Resonance.Call); StoryEvents.Raise(Resonance.Call); Flag("vein", At(vein.transform.position)); yield return Hold("rang", 30f); yield return Until("대원이 터뜨린 공명이 방장에게 온다", () => StoryEvents.Count(Resonance.Call) >= calls + 3, 8f); yield return Until("대원에게 무리가 몰려온다", () => Resonance.Swarming && Resonance.Swarm.Count > 0, 8f);
                float end = Time.realtimeSinceStartup + 40f; while (Resonance.Swarming && Time.realtimeSinceStartup < end) { foreach (Creature c in Resonance.Swarm.ToArray()) if (c != null && !c.Dead) c.TakeDamage(new DamageInfo { amount = 99999f, type = DamageType.Blast, point = c.transform.position, direction = Vector3.up, source = Me.gameObject }); yield return new WaitForSecondsRealtime(1f); }
                Check("둘째 무리까지 막으면 끝난다", !Resonance.Swarming && StoryEvents.Count(Resonance.Flank) > 0 && StoryEvents.Count(Resonance.Survived) > 0); Flag("quiet"); yield return Hold("quiet-ok", 20f);
                Flag("nest", At(nest.transform.position)); yield return Hold("nest-seen", 30f); var body = nest.GetComponent<Creature>(); for (int i = 0; i < 40 && body != null && !body.Dead; i++) { body.TakeDamage(new DamageInfo { amount = 99999f, type = DamageType.Blast, point = body.transform.position, direction = Vector3.up, source = Me.gameObject }); yield return new WaitForSecondsRealtime(0.25f); }
                Check("둥지가 무너진다", body == null || body.Dead); Flag("nest-down", StoryEvents.Count(RPG.World.Frontier.NestFallen).ToString()); yield return Hold("nest-ok", 30f);
            }
            // 나갔다 다시
            Flag("bye"); yield return Until("나간 사람이 사라진다", () => Other == null && Party.Size == 1, 20f); yield return Until("다시 들어온다", () => Other != null, 90f); yield return Hold("join-end", 60f); Check("저장에 남는다", CoopSession.I.Capture().Length > 60, CoopSession.I.Capture().Length + "자"); CoopSession.Leave(); yield return new WaitForSecondsRealtime(1f); Check("방을 닫으면 혼자가 된다", !Party.On && Party.Size == 1 && PlayerHealth.All.Count == 1);
        }

        private static ItemData CoopItem() => Inventory.I.Store.stacks.Select(s => s.item).FirstOrDefault(i => i.WorldPrefab != null && i.use != ItemUse.Load && new Stack(i, 1).Plain) ?? FindObjectsByType<Pickup>(FindObjectsSortMode.None).First(p => p.Stack != null && p.Stack.item.use != ItemUse.Load && p.Stack.Plain).Stack.item;
        private static CryoPod Bed(string who) => FindObjectsByType<CryoPod>(FindObjectsInactive.Include, FindObjectsSortMode.None).First(p => p.crew == who);
        private static int Sleeping() => FindObjectsByType<CryoPod>(FindObjectsInactive.Include, FindObjectsSortMode.None).Count(p => !p.warning && p.Now == CryoPod.State.Asleep);
        private static void Give(string id, int n) => Inventory.I.Store.Add(ItemBook.Find(id), n);
        /// <summary>그 사람 앞에 서서 본다.</summary>
        private static IEnumerator Look(Transform who)
        {
            Vector3 chest = who.position + Vector3.up * 1.3f, best = who.position + who.forward * 1.5f; bool found = false;
            for (float r = 2f; r > 0.9f && !found; r -= 0.3f) for (int i = 0; i < 12 && !found; i++) { Vector3 at = who.position + Quaternion.Euler(0f, (i % 2 == 0 ? 15f : -15f) * i, 0f) * who.forward * r; if (Physics.CheckCapsule(at + Vector3.up * 0.55f, at + Vector3.up * 1.5f, 0.32f, ~0, QueryTriggerInteraction.Ignore) || Physics.Linecast(at + Vector3.up * 1.6f, Vector3.MoveTowards(chest, at + Vector3.up * 1.6f, 0.5f), ~0, QueryTriggerInteraction.Ignore) || !Physics.Raycast(at + Vector3.up * 0.5f, Vector3.down, 0.9f, ~0, QueryTriggerInteraction.Ignore)) continue; best = at; found = true; }
            Move(best + Vector3.up * 0.05f, 0f); Face(who.position); yield return new WaitForSecondsRealtime(1f);
        }
        private static VehicleController Car() => FindObjectsByType<VehicleController>(FindObjectsSortMode.None).Where(v => v.TryGetComponent(out SaveId _) && v.GetComponent<CraftFlight>() == null).OrderBy(v => v.GetComponent<SaveId>().id, StringComparer.Ordinal).FirstOrDefault();
        /// <summary>배에서 조금 떨어진 평평한 땅.</summary>
        private static Vector3 Yard()
        {
            Vector3 c = Me.transform.position; for (float r = 45f; r < 140f; r += 8f) for (float a = 0f; a < 360f; a += 30f) { Vector3 at = c + Quaternion.Euler(0f, a, 0f) * Vector3.forward * r; if (!CreatureWorld.Ground(at, 60f, 120f, out RaycastHit h) || h.normal.y < 0.96f || !(h.collider is TerrainCollider) || CreatureLand.Deep(h.point) || Physics.CheckSphere(h.point + Vector3.up * 5f, 4f, ~0, QueryTriggerInteraction.Ignore)) continue; return h.point + Vector3.up * 0.1f; }
            return c;
        }

        private IEnumerator Enter() { string why = CoopSession.Join("127.0.0.1", "대원 하나"); Check("들어가기를 청한다", why == null, why ?? ""); yield return Until("방장의 세상이 열린다", () => CoopSession.I != null && CoopSession.I.Now == CoopSession.Stage.Playing, 120f); if (CoopSession.I == null) yield break; Me.Invulnerable = false; yield return Until("방장이 보인다", () => Other != null, 10f); }

        private IEnumerator Join()
        {
            CoopSession.Key = Guid.NewGuid().ToString("N"); yield return Hold("open", 150f); yield return Enter(); if (CoopSession.I == null || Other == null) yield break; Check("들어온 사람은 저장할 수 없다", Save.WhyNot != null); Check("제 몸 번호를 받는다", CoopSession.I.Number == 1, CoopSession.I.Number.ToString()); Flag("in"); yield return Hold("seen"); Vector3 host = Point(Told("seen")); Check("방장 자리가 같다", (Other.transform.position - host).magnitude < 0.4f, $"{(Other.transform.position - host).magnitude:F2}m");
            Face(host); yield return new WaitForSecondsRealtime(0.4f); yield return Shot("1_stand"); var body = Me.GetComponent<CharacterController>(); Vector3 back = -Me.transform.forward; for (float t = 0f; t < 1.2f; t += Time.deltaTime) { body.Move(back * (1.2f * Time.deltaTime)); yield return null; } Flag("walked", At(Me.transform.position)); yield return Hold("door");
            OpenPart[] doors = Doors(); if (doors.Length > 3) { yield return Until("방장이 연 문이 열린다", () => doors[0].Opened, 5f); doors[1].Interact(Me.GetComponent<RPG.Interaction.Interactor>()); } Pickup p = null; yield return Until("방장이 떨어뜨린 물건이 보인다", () => (p = Pickup.Loose.FirstOrDefault(x => x.Tag.StartsWith("0-") && x.Stack != null && x.Stack.count == 5)) != null, 5f); string item = ""; int had = 0; if (p != null) { item = p.Stack.item.id; had = Count(item); p.TakeInto(Inventory.I); Check("주워서 내 소지품이 된다", Count(item) >= had + 5 || p == null, $"{item} {had}->{Count(item)}"); } int mine = Count(item); Flag("door-ok"); yield return Hold("beast", 40f);
            string[] b = Told("beast").Split(';'); int tag = int.Parse(b[0]); Vector3 yard = Point(b[1]); Move(yard + Vector3.right * 2f, 0f); Creature c = null; yield return Until("방장의 생물이 보인다", () => (c = CreatureWorld.All.FirstOrDefault(x => x.Tag == tag)) != null, 8f); if (c == null) yield break; yield return new WaitForSecondsRealtime(1f); Face(c.transform.position); yield return new WaitForSecondsRealtime(0.3f); yield return Shot("2_beast"); Vector3 from = Me.Eye; c.TakeDamage(new DamageInfo { amount = 12f, type = DamageType.Pierce, point = c.body.Chest, direction = (c.body.Chest - from).normalized, source = Me.gameObject }); Flag("hit"); yield return Hold("killed", 20f); yield return Until("죽은 것도 같다", () => c == null || c.Dead, 5f); yield return Shot("3_dead"); Flag("killed-ok"); yield return Hold("bite"); float health = Me.Health; yield return Until("생물에게 물려 다친다", () => Me.Health < health, 25f); Say($"체력 {health}->{Me.Health}, 보이는 생물 {CreatureWorld.All.Count}"); Me.Invulnerable = true; Flag("bitten");
            ArmorDock dock = FindFirstObjectByType<ArmorDock>(); if (dock != null) { yield return Hold("armor", 60f); yield return Until("방장이 입은 강화복이 보인다", () => Other.GetComponentsInChildren<SkinnedMeshRenderer>().Any(r => r.sharedMesh != null && r.sharedMesh.name.StartsWith("Suit_Body")), 5f); yield return Until("정비대가 비어 보인다", () => dock.Away && !dock.suit.activeSelf, 5f); Check("나는 입지 않았고 만질 수 없다", !RPG.FirstPerson.PowerSuit.Worn && !dock.CanInteract, dock.Prompt); Flag("armor-ok"); yield return Until("벗으면 되돌아온다", () => !dock.Away && Other.GetComponentsInChildren<SkinnedMeshRenderer>().All(r => r.sharedMesh == null || !r.sharedMesh.name.StartsWith("Suit_Body")), 6f); }
            yield return Hold("fall", 60f); Me.Invulnerable = false; if (!Me.Dead) Me.TakeDamage(new DamageInfo { amount = 9999f, type = DamageType.Pierce, point = Me.Eye, direction = Vector3.forward }); Check("내가 쓰러진다", Me.Dead); Vector3 lay = Me.transform.position; Flag("down"); yield return Until("방장이 나를 일으킨다", () => !Me.Dead, 25f); Check("그 자리에서 일어난다", (Me.transform.position - lay).magnitude < 1f && Me.Health < Me.maxHealth * 0.6f, $"{(Me.transform.position - lay).magnitude:F1}m {Me.Health:F0}"); Flag("up");
            yield return Hold("host-down", 20f); yield return Until("쓰러진 방장이 보인다", () => Other.Now.dead, 5f); Vector3 fallen = Point(Told("host-down")); Move(fallen + Vector3.right * 1.2f, 0f); yield return new WaitForSecondsRealtime(0.5f); Other.Interact(null); yield return Until("방장이 일어난다", () => !Other.Now.dead, 9f);
            yield return Hold("car", 30f); VehicleController car = Car(); if (car != null) { car.Board(Me.GetComponent<FirstPersonController>(), Me.GetComponent<RPG.Interaction.Interactor>()); Check("차에 탄다", car.Driven, car.name); Vector3 s = car.transform.position; car.Command = new Vector3(0f, 1f, 0f); yield return new WaitForSecondsRealtime(3f); car.Command = Vector3.zero; yield return new WaitForSecondsRealtime(1.5f); Say($"차가 {(car.transform.position - s).magnitude:F1}m 움직였다"); car.Leave(true); yield return new WaitForSecondsRealtime(0.3f); Flag("driven", At(car.transform.position)); } else Flag("driven", "0,0,0");
            yield return Hold("wake-b", 30f); yield return Until("방장이 깨운 승무원이 여기서도 깨어나는 중이다", () => Bed("b").Now == CryoPod.State.Waking, 5f); yield return Until("동력이 여기에도 들어온다", () => ShipReactor.I.Repaired, 5f); int counted = CryoPod.Crew, aside = item.Length > 0 ? RPG.Growth.GrowthStock.Pull(item, mine) : 0; /* 앞에서 주운 무거운 것을 잠시 치워 광석이 들어갈 자리를 만든다 */ Give("ore_crystal", Bed("c").cost); yield return new WaitForSecondsRealtime(0.5f); int ore = Count("ore_crystal"); Check("대원도 깨울 수 있다", Bed("c").CanInteract, Bed("c").Prompt); Me.GetComponent<RPG.Interaction.Interactor>().Press(Bed("c")); Check("깨운 사람의 광석이 든다", Count("ore_crystal") == ore - Bed("c").cost); if (aside > 0) Give(item, aside); Flag("woke-c");
            yield return Until("둘 다 깨어난다", () => Bed("b").Now == CryoPod.State.Awake && Bed("c").Now == CryoPod.State.Awake, 25f); Check("깨어난 수가 방장과 같다", CryoPod.Crew == counted + 2 && Sleeping() == 1, $"{counted}->{CryoPod.Crew}, 자는 사람 {Sleeping()}"); yield return Hold("crew-ok", 30f); yield return Look(Bed("c").awake.transform); yield return Shot("5_crew"); Flag("crew-seen");
            yield return Hold("vein", 30f); if (File.Exists($"{dir}/vein.flag"))
            {
                Me.Invulnerable = true; Move(Point(Told("vein")) + new Vector3(3f, 2f, 0f), 0f); yield return new WaitForSecondsRealtime(1f); int flank = StoryEvents.Count(Resonance.Flank), calm = StoryEvents.Count(Resonance.Survived); StoryEvents.Raise(Resonance.Call); yield return new WaitForSecondsRealtime(0.5f); StoryEvents.Raise(Resonance.Call); Flag("rang");
                yield return Hold("quiet", 60f); yield return Until("둘째 무리와 끝난 것을 대원도 안다", () => StoryEvents.Count(Resonance.Flank) > flank && StoryEvents.Count(Resonance.Survived) > calm, 6f); Flag("quiet-ok");
                yield return Hold("nest", 20f); Vector3 den = Point(Told("nest")); Move(den + new Vector3(22f, 3f, 0f), 0f); yield return new WaitForSecondsRealtime(2f); bool Stands() => HiveStructure.Standing.Any(n => n != null && (n.transform.position - den).magnitude < 3f) || CreatureWorld.All.Any(c => !c.Dead && c.data.Rooted && (c.transform.position - den).magnitude < 3f); Check("서 있는 둥지가 대원에게도 보인다", Stands()); int stock = RPG.Growth.PlayerGrowth.I.Stock(RPG.Growth.GrowthStock.Energy); Face(den); Flag("nest-seen");
                yield return Hold("nest-down", 30f); yield return Until("대원에게도 둥지가 무너진다", () => !Stands(), 8f); yield return Until("무너진 수가 같다", () => StoryEvents.Count(RPG.World.Frontier.NestFallen) == int.Parse(Told("nest-down")), 5f); Check("대원도 에너지를 받는다", RPG.Growth.PlayerGrowth.I.Stock(RPG.Growth.GrowthStock.Energy) >= stock + RPG.World.Frontier.NestWorth, $"{stock}->{RPG.Growth.PlayerGrowth.I.Stock(RPG.Growth.GrowthStock.Energy)}"); yield return Shot("6_nest"); Flag("nest-ok");
            }
            yield return Hold("bye", 60f);
            CoopSession.Leave(); yield return new WaitForSecondsRealtime(4f); Check("나가면 첫 화면으로 간다", SceneManager.GetActiveScene().name == GameMenu.TitleScene && !Party.On, SceneManager.GetActiveScene().name); yield return Enter(); if (CoopSession.I == null) yield break; yield return new WaitForSecondsRealtime(1f); Check("다시 들어와도 깨어 있다", Bed("b").Now == CryoPod.State.Awake && Bed("c").Now == CryoPod.State.Awake && Sleeping() == 1, $"자는 사람 {Sleeping()}"); Check("내 소지품이 그대로다", item.Length == 0 || Count(item) == mine, $"{item} {mine}->{Count(item)}"); yield return Shot("4_again");
        }
        private static int Count(string id) => Inventory.I.Store.stacks.Where(s => s.item.id == id).Sum(s => s.count);
    }
}
#endif
