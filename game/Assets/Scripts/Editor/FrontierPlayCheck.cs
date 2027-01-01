using System;
using System.Collections;
using System.IO;
using System.Linq;
using RPG.Core;
using RPG.Creatures;
using RPG.FirstPerson;
using RPG.Growth;
using RPG.Player;
using RPG.Items;
using RPG.Story;
using RPG.UI;
using RPG.Weapons;
using RPG.World;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.SceneManagement;
using static RPG.EditorTools.CheckKit;
using Object = UnityEngine.Object;

namespace RPG.EditorTools
{
    /// <summary>지역 되찾기: 가 본 땅의 안개가 걷히고, 지도에 찍은 표시와 두고 온 광석이 나침반과 저장에 남고, 둥지와 첨탑을 실제 총으로 부수면 하늘이 열리고, 불러와도 부순 채로 있는가.</summary>
    public static class FrontierPlayCheck
    {
        [MenuItem("RPG/점검/지역 되찾기")] public static void Run() => RunIn("Frontier", "Assets/Scenes/Region01.unity");

        private static bool Open(string id) => CampFog.I.areas.First(a => a.id == id).open;
        private static bool Marked(string name) { bool any = false; Hud.EachMark((at, n, goal) => any |= n == name); return any; }
        private static bool Goal(string step) => Objectives.I.All.Any(a => a.quest.id == "sky" && a.step.id == step);
        private static void To(Vector3 at) { if (Physics.Raycast(at + Vector3.up * 120f, Vector3.down, out RaycastHit g, 400f, 1, QueryTriggerInteraction.Ignore)) at = g.point; Stand(at); }

        /// <summary>구조물을 바라보는 트인 자리.</summary>
        private static bool Before(HiveStructure s, float far, out Vector3 at)
        {
            Vector3 mid = s.transform.position; at = default; Terrain land = Terrain.activeTerrain; for (float d = far; d > far * .5f; d -= 2f) for (int a = 0; a < 360; a += 12)
            {
                Vector3 p = mid + Quaternion.Euler(0f, a, 0f) * Vector3.forward * d; p.y = land.SampleHeight(p) + land.transform.position.y; if (Physics.CheckCapsule(p + Vector3.up * .6f, p + Vector3.up * 1.6f, .4f, ~0, QueryTriggerInteraction.Ignore)) continue; Vector3 look = p + Vector3.up * 1.65f, to = s.GetComponent<Creature>().body.Chest - look;
                if (Physics.Raycast(look, to, out RaycastHit h, to.magnitude, ~0, QueryTriggerInteraction.Ignore) && h.collider.GetComponentInParent<HiveStructure>() == s) { at = p; return true; }
            }
            return false;
        }

        /// <summary>유탄 발사기로 부순다. 걸린 초와 쏜 발수를 준다.</summary>
        private static IEnumerator Break(HiveStructure s, WeaponArsenal arms, string film, Action<float, int> told)
        {
            Creature c = s.GetComponent<Creature>(); Vector3 chest = c.body.Chest; if (!Before(s, 26f, out Vector3 at)) { told(-1f, 0); yield break; } Stand(at); yield return .5f; FeelPlayCheck.Begin(chest); arms.AddAmmo(AmmoType.Grenade40, 200); int gun = Enumerable.Range(0, arms.WeaponCount).First(i => arms.WeaponAt(i).id == "launcher_grenade"); arms.Equip(gun); yield return 1.6f;
            if (film != null) FeelPlayCheck.Roll(film); arms.Scripted = true; float from = Time.time, beat = 0f; int shots = 0, was = arms.Current != null ? arms.Current.Rounds : 0;
            while (c != null && !c.Dead && Time.time < from + 90f)
            {
                float d = Vector3.Distance(chest, FeelPlayCheck.Eye); FeelPlayCheck.Aim(chest + Vector3.up * d * d * .0016f, 10f); Gun g = arms.Current; if (g != null) { if (g.Rounds < was) shots += was - g.Rounds; was = g.Rounds; if (g.Rounds == 0 && !g.Reloading) arms.Reload(); }
                if (Time.time > beat + .7f) beat = Time.time; arms.ScriptFire = Time.time > from + .6f && Time.time < beat + .1f; FeelPlayCheck.Take(); yield return null;
            }
            arms.ScriptFire = false; float took = Time.time - from; bool down = c == null || c.Dead; yield return FeelPlayCheck.Hold(film != null ? 7f : 1f, () => chest); FeelPlayCheck.Cut(); arms.Scripted = false; told(down ? took : -1f, shots);
        }

        internal static IEnumerator Script()
        {
            string dir = Path.Combine(Path.GetTempPath(), "RPG_FrontierCheck"); if (Directory.Exists(dir)) Directory.Delete(dir, true); SaveDisk.Folder = dir; Save.OpenScene = path => EditorSceneManager.LoadSceneInPlayMode(path, new LoadSceneParameters(LoadSceneMode.Single));
            yield return Until(() => Object.FindFirstObjectByType<Opening>() != null && Camera.main != null, 20f); Object.FindFirstObjectByType<Opening>()?.Skip(); yield return 2f; PlayerHealth me = PlayerHealth.I; Inventory bag = Inventory.I; WeaponArsenal arms = Man.GetComponent<WeaponArsenal>(); Man.GetComponent<FirstPersonController>().enabled = false; BodySuit.Set(true); DayCycle.I.SetHour(14.5f); Weather.I.Set(WeatherKind.Clear, true);
            me.Invulnerable = true; if (!StoryEvents.Has("opening.done")) StoryEvents.Raise("opening.done"); yield return 1f; int Energy() => PlayerGrowth.I.Stock(GrowthStock.Energy);

            // 가 본 땅
            CampFog.Area farm = CampFog.I.areas.First(a => a.id == "farm"), nestLand = CampFog.I.areas.First(a => a.id == "nest"), spireLand = CampFog.I.areas.First(a => a.id == "spire"); int had = Energy(); Report("먼 땅은 안개에 덮여 있다", !farm.open && !nestLand.open && !spireLand.open); To(farm.center); yield return 1.5f; Report("가 보면 안개가 걷힌다", farm.open); Report("처음 가 보면 에너지를 얻는다", Energy() == had + Frontier.LandWorth, $"{had} → {Energy()}"); yield return 1f; Report("같은 땅은 한 번만 준다", Energy() == had + Frontier.LandWorth);

            // 지도에 찍는다
            MapWindow map = MapWindow.I; Report("지도가 열린다", map.Show()); yield return .3f; map.Touch(new Vector2(600f, 300f)); yield return .3f; Report("지도를 누르면 나침반에도 찍힌다", MapWindow.Mark.HasValue && Marked("내 표시"), $"{MapWindow.Mark}"); map.Touch(new Vector2(604f, 303f)); Report("다시 누르면 지워진다", !MapWindow.Mark.HasValue && !Marked("내 표시")); map.Touch(new Vector2(400f, 420f)); Vector3 mine = MapWindow.Mark ?? Vector3.zero; map.Hide(); yield return .2f;

            // 쓰러지면 광석을 두고 온다
            ItemData crystal = Of("ore_crystal"), iron = Of("ore_iron"); bag.Store.Add(crystal, 7); bag.Store.Add(iron, 3); int guns = bag.Store.stacks.Count(s => s.item.id.Contains("gauss")); Vector3 fell = Man.position; me.Invulnerable = false; me.TakeDamage(new DamageInfo { amount = 9999f, type = DamageType.Blast, point = fell, direction = Vector3.forward }); Report("쓰러진다", me.Dead); yield return Until(() => !me.Dead, 8f); yield return .6f; me.Invulnerable = true;
            Report("깨어나면 광석이 없다", bag.Store.Count(crystal) == 0 && bag.Store.Count(iron) == 0 && Vector3.Distance(Man.position, fell) > 20f, $"결정 {bag.Store.Count(crystal)}, 철 {bag.Store.Count(iron)}, {Vector3.Distance(Man.position, fell):F0}m"); Report("장비는 잃지 않는다", bag.Store.stacks.Count(s => s.item.id.Contains("gauss")) == guns); Report("두고 온 자리가 찍힌다", LostLoad.At.HasValue && Marked("두고 온 광석"));
            Man.GetComponent<FirstPersonController>().enabled = false; Stand(fell); yield return .8f; foreach (Pickup p in Pickup.Loose.Where(p => p != null && p.Stack != null && p.Stack.item.id.StartsWith("ore_") && Vector3.Distance(p.transform.position, fell) < 7f).ToArray()) p.TakeInto(bag); yield return 1f; Report("다시 주우면 모두 돌아오고 표시가 사라진다", bag.Store.Count(crystal) == 7 && bag.Store.Count(iron) == 3 && !LostLoad.At.HasValue && !Marked("두고 온 광석"), $"결정 {bag.Store.Count(crystal)}, 철 {bag.Store.Count(iron)}"); bag.Store.Remove(crystal, 7); bag.Store.Remove(iron, 3);

            // 둥지와 첨탑
            StoryEvents.Raise("comms.repaired"); foreach (string id in new[] { "comms.first", "comms.stay", "comms.tower", "relay.restored", "comms.clear", "firstday.done", "holdout.done" }) if (!StoryEvents.Has(id)) StoryEvents.Raise(id); yield return 1f; Report("첫날과 버티기를 마치면 새 목표가 열린다", Goal("nest") && Marked("목표"), Objectives.I.Current?.step.text);
            HiveStructure[] nests = HiveStructure.Standing.Where(s => s.work == HiveStructure.Work.Nest).ToArray(); HiveStructure spire = HiveStructure.Standing.FirstOrDefault(s => s.work == HiveStructure.Work.Spire); Report("둥지 셋과 첨탑 하나가 서 있다", nests.Length == 3 && spire != null, $"둥지 {nests.Length}"); if (spire == null || nests.Length == 0) yield break;
            if (arms.Allowed != null) bag.Store.Add(Of("launcher_grenade"), 1); HiveStructure[] guard = nests.OrderByDescending(s => Vector3.Distance(s.transform.position, spire.transform.position)).ToArray(); float secs = 0f; int shells = 0; To(nestLand.center + Vector3.right * 40f); yield return 1.5f; Report("둥지가 선 땅은 가 보아도 걷히지 않는다", !nestLand.open); had = Energy();
            yield return Break(guard[0], arms, null, (t, n) => { secs = t; shells = n; }); Report("둥지를 유탄으로 부순다", secs > 4f && secs < 60f, $"{secs:F0}초, {shells}발"); Report("둥지의 몫을 받는다", Energy() - had == Frontier.NestWorth, $"+{Energy() - had}"); int angry = CreatureWorld.All.Count(c => c != null && !c.Dead && c.data.faction == Faction.Hive && !c.data.Rooted && c.Busy && Vector3.Distance(c.transform.position, Man.position) < 140f); Report("무너지면 둘레가 몰려온다", angry >= 2, $"{angry}마리");
            string key = guard[0] != null ? guard[0].Key : ""; yield return Break(guard[1], arms, null, (t, n) => { secs = t; shells = n; }); yield return 1f; Report("둥지 둘이면 첨탑이 목표가 된다", Goal("spire"), $"{secs:F0}초, {shells}발, {Objectives.I.Current?.step.text}"); To(nestLand.center); yield return 1.5f; Report("둥지가 사라진 땅은 걷힌다", nestLand.open);
            To(spire.transform.position + new Vector3(60f, 0f, 20f)); yield return .5f; Report("첨탑 곁에서는 무전이 끊긴다", Comms.I.Quality == 0f); had = Energy(); yield return Break(spire, arms, "spire", (t, n) => { secs = t; shells = n; }); Report("첨탑을 유탄으로 무너뜨린다", secs > 8f && secs < 90f, $"{secs:F0}초, {shells}발"); Report("하늘이 모두 열린다", CampFog.I.areas.All(a => a.open)); Report("첨탑의 몫을 받는다", Energy() - had >= Frontier.SpireWorth, $"+{Energy() - had}"); Report("무전이 돌아온다", Comms.I.Quality > .8f, $"{Comms.I.Quality:F2}"); Report("물러난 것을 안다", Frontier.Ebbing && Goal("call"));
            FeelPlayCheck.Wrap(); Message last = Comms.Next(); Report("다음 교신은 열린 하늘", last != null && last.id == "sky", last?.id); for (int i = 0; i < 6 && last != null && !StoryEvents.Has("comms.sky"); i++) { Comms.I.Receive(last, 1f); yield return .2f; } yield return .5f; Report("교신을 들으면 목표가 끝난다", StoryEvents.Has("sky.done"));

            // 저장하고 불러온다
            bool saved = Save.Write("slot1"); int all = HiveStructure.Standing.Count; yield return 1f; Report("저장한다", saved, Save.WhyNot ?? ""); Report("불러온다", Save.Load("slot1")); yield return .5f; yield return Until(() => !Save.Restoring && PlayerHealth.I != null && Camera.main != null, 60f); yield return 1.5f;
            Report("부순 둥지와 첨탑은 불러와도 없다", HiveStructure.Standing.Count == all && !HiveStructure.Standing.Any(s => s.Key == key || s.work == HiveStructure.Work.Spire), $"{all} → {HiveStructure.Standing.Count}"); Report("걷힌 하늘과 찍은 표시가 남는다", CampFog.I.areas.All(a => a.open) && MapWindow.Mark.HasValue && Vector3.Distance(MapWindow.Mark.Value, mine) < 1f && Marked("내 표시")); Report("얻은 것은 다시 주지 않는다", StoryEvents.Count(Frontier.SpireFallen) == 1 && StoryEvents.Count(Frontier.NestFallen) == 2);
        }
    }
}
