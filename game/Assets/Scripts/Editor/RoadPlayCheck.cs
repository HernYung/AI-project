using System;
using System.Collections;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using RPG.Core;
using RPG.Creatures;
using RPG.FirstPerson;
using RPG.Growth;
using RPG.Interaction;
using RPG.Items;
using RPG.Player;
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
    /// <summary>개척지까지: 전쟁 시계가 날에 따라 오르고 늦춰지며, 진군대를 막으면 하루를 벌고, 길을 따라가 문을 넘으면 그날의 개척지가 나오고, 결말 네 가지를 끝까지 보고 이력이 남는가.</summary>
    public static class RoadPlayCheck
    {
        [MenuItem("RPG/점검/개척지까지")] public static void Run() => RunIn("Road", "Assets/Scenes/Region01.unity");
        internal static void To(Vector3 at) { if (Physics.Raycast(at + Vector3.up * 150f, Vector3.down, out RaycastHit g, 400f, 1, QueryTriggerInteraction.Ignore)) at = g.point; Stand(at); }
        private static bool Quest(string q, string s) => Objectives.I.All.Any(a => a.quest.id == q && a.step.id == s);

        internal static IEnumerator Ready(string folder)
        {
            string dir = Path.Combine(Path.GetTempPath(), folder); if (Directory.Exists(dir)) Directory.Delete(dir, true); SaveDisk.Folder = Path.Combine(dir, "Saves"); Career.Folder = Path.Combine(dir, "Career"); Save.OpenScene = path => EditorSceneManager.LoadSceneInPlayMode(path, new LoadSceneParameters(LoadSceneMode.Single));
            yield return Until(() => Object.FindFirstObjectByType<Opening>() != null && Camera.main != null, 20f); yield return Begin(); yield return Resources.UnloadUnusedAssets(); GC.Collect(); // 불러오는 동안 쌓인 것을 비운다: 편집기 메모리 한도
        }
        private static IEnumerator Begin()
        {
            Object.FindFirstObjectByType<Opening>()?.Skip(); yield return 2f; Man.GetComponent<FirstPersonController>().enabled = false; BodySuit.Set(true); DayCycle.I.SetHour(14.5f); DayCycle.I.speed = 0f; PlayerHealth.I.Invulnerable = true;
            foreach (string id in new[] { "opening.done", "comms.repaired", "comms.first", "comms.stay", "comms.tower", "relay.restored", "comms.clear", "firstday.done", "holdout.done" }) if (!StoryEvents.Has(id)) StoryEvents.Raise(id); yield return 1f;
        }
        private static void Days(float n) => DayCycle.I.Skip(n * 24f);

        internal static IEnumerator Script()
        {
            yield return Ready("RPG_RoadCheck"); PlayerHealth me = PlayerHealth.I; Report("첫날을 마치면 개척지까지의 길이 열린다", Quest("road", "route")); Report("처음은 평온하다", WarClock.Stage == 0, WarClock.Line);

            // 전쟁 시계
            Days(2f + Mathf.Max(0f, 2f - WarClock.Pressure - 2f) + .05f); yield return 3f; Report("고비 하루 전에 알린다", StoryEvents.Count(WarClock.Soon) == 1 && WarClock.Stage == 0, $"압력 {WarClock.Pressure:F2}"); Days(1.1f); yield return 5f; Report("사흘이 지나면 교전이 시작된다", WarClock.Stage == 1, $"압력 {WarClock.Pressure:F2}"); float was = WarClock.Pressure;

            // 진군대
            Marches.Send(); yield return 1f; Vector3? at = Marches.Now; Report("진군대가 나온다", at.HasValue); if (!at.HasValue) yield break; To(at.Value + new Vector3(-70f, 0f, -30f)); yield return Until(() => Marches.Pack.Count > 0, 6f); yield return 1f; int n = Marches.Pack.Count; Report("다가가면 몸이 보인다", n >= 6, $"{n}마리"); Report("무엇인지 안다", StoryEvents.Has(Marches.SeenIt) && Quest("column", "one"));
            Creature lead = Marches.Pack.FirstOrDefault(); Vector3 a = Middle(); yield return 8f; Vector3 b = Middle(); Report("무리가 움직인다", Vector3.Distance(a, b) > 3f, $"{Vector3.Distance(a, b):F1}m"); foreach (Creature c in Marches.Pack.ToArray()) c.TakeDamage(new DamageInfo { amount = 99999f, type = DamageType.Blast, point = c.transform.position, direction = Vector3.forward, source = Man.gameObject });
            int energy = PlayerGrowth.I.Stock(GrowthStock.Energy); yield return 2f; Report("막으면 하루를 번다", StoryEvents.Count(Marches.Broken) == 1 && WarClock.Pressure < was - 0.9f, $"압력 {was:F2} → {WarClock.Pressure:F2}"); Report("막은 몫을 받는다", PlayerGrowth.I.Stock(GrowthStock.Energy) == energy + Marches.Worth, $"+{PlayerGrowth.I.Stock(GrowthStock.Energy) - energy}"); Report("시작된 전쟁은 되돌아가지 않는다", WarClock.Stage == 1);

            // 지도의 할 일
            Report("지도가 열린다", MapWindow.I.Show()); FeelPlayCheck.Begin(Man.position + Vector3.forward * 20f); FeelPlayCheck.Roll("map"); for (int k = 0; k < 20; k++) { FeelPlayCheck.Take(); yield return null; } FeelPlayCheck.Cut(); MapWindow.I.Hide();

            // 쉬기
            Bunk[] beds = Object.FindObjectsByType<Bunk>(FindObjectsSortMode.None); Report("침대에 누울 수 있다", beds.Length >= 4, $"{beds.Length}개"); if (beds.Length > 0)
            {
                Bunk bed = beds.FirstOrDefault(x => x.GetComponentInParent<HabModule>() == null) ?? beds[0]; foreach (Creature c in CreatureWorld.All.ToArray()) if (c != null && c.Engaged) Object.Destroy(c.gameObject); yield return 1f; int day = DayCycle.I.Day; float press = WarClock.Pressure, hours = Bunk.Hours; bool can = bed.CanInteract; bed.Interact(Man.GetComponent<Interactor>()); yield return null; bool asks = GameMenu.Open; Report("누우면 묻는다", can && asks, Bunk.Why); GameMenu.Resume(); yield return .3f;
                bed.StartCoroutine((IEnumerator)typeof(Bunk).GetMethod("Rest", System.Reflection.BindingFlags.NonPublic | System.Reflection.BindingFlags.Instance).Invoke(bed, null)); yield return 6f; Report("자고 나면 아침이고 전쟁도 그만큼 나아간다", Mathf.Abs(DayCycle.I.Hour - 6.5f) < .1f && DayCycle.I.Day == day + 1 && Mathf.Abs(WarClock.Pressure - press - hours / 24f) < .02f && !UiFocus.Busy && Save.WhyNot == null, $"{day}일 → {DayCycle.I.Day}일 {DayCycle.I.Hour:F1}시, 압력 {press:F2} → {WarClock.Pressure:F2}");
            }

            // 길
            Road.Find(Road.Gate, out Vector3 g); To(g + Vector3.forward * 30f); yield return 1.5f; Report("관문에 닿는다", StoryEvents.Has(Road.Gate) && Quest("road", "gate")); To(g + Vector3.right * 130f); yield return 1.5f; Report("관문을 넘는다", StoryEvents.Has(Road.Passed) && Quest("road", "lights"));
            yield return Fall("관문 너머에서 쓰러지면 관문 앞에서 깨어난다", g + Vector3.right * 130f, g, 260f); Colony town = Colony.I; Report("개척지가 서 있다", town != null); if (town == null) yield break; Report("저장한다", Save.Write("slot1")); yield return 1f;

            string[] names = { "prewar", "war", "siege", "fallen" }; for (int s = 1; s < 4; s++) yield return End(s, names[s]); yield return End(0, names[0]); FeelPlayCheck.Wrap();
            Report("이력이 넷 남는다", Career.List().Count == 4 && names.All(x => Career.List().Any(c => c.ending == x)), string.Join(", ", Career.List().Select(c => c.ending)));
        }
        private static IEnumerator Fall(string what, Vector3 where, Vector3 about, float within)
        {
            PlayerHealth me = PlayerHealth.I; To(where); yield return .5f; me.Invulnerable = false; me.TakeDamage(new DamageInfo { amount = 99999f, type = DamageType.Blast, point = me.transform.position, direction = Vector3.down }); yield return .2f; bool fell = me.Dead; yield return Until(() => !me.Dead, 20f); me.Invulnerable = true; Vector3 at = me.transform.position; yield return 1f; float far = Vector2.Distance(new Vector2(at.x, at.z), new Vector2(about.x, about.z)); Report(what, fell && !me.Dead && far < within && Mathf.Abs(me.transform.position.y - at.y) < 1.5f, $"{far:F0}m");
        }
        private static Vector3 Middle() { Vector3 s = Vector3.zero; int n = 0; foreach (Creature c in Marches.Pack) if (c != null) { s += c.transform.position; n++; } return n > 0 ? s / n : s; }

        /// <summary>그 단계의 개척지에 들어가 끝까지 본다.</summary>
        private static IEnumerator End(int s, string name)
        {
            PlayerHealth old = PlayerHealth.I; if (!Save.Load("slot1")) { Report("불러온다", false); yield break; } yield return 1f; yield return Until(() => !Save.Restoring && PlayerHealth.I != null && PlayerHealth.I != old && Colony.I != null && Camera.main != null, 90f); yield return 1.5f; Man.GetComponent<FirstPersonController>().enabled = false; PlayerHealth.I.Invulnerable = true; DayCycle.I.SetHour(s == 3 ? 19.2f : 15f); DayCycle.I.speed = 0f; Weather.I.Set(WeatherKind.Clear, true);
            if (s == 0) typeof(StoryEvents).GetField("counts", System.Reflection.BindingFlags.NonPublic | System.Reflection.BindingFlags.Static)?.GetValue(null).GetType().GetMethod("Remove", new[] { typeof(string) })?.Invoke(typeof(StoryEvents).GetField("counts", System.Reflection.BindingFlags.NonPublic | System.Reflection.BindingFlags.Static).GetValue(null), new object[] { WarClock.Turn }); else if (s > WarClock.Stage) StoryEvents.Raise(WarClock.Turn, s - WarClock.Stage);
            Road.Find(Road.Edge, out Vector3 door); To(door); yield return 2f; Report($"{name}: 문 앞에서 묻는다", GameMenu.Open); GameMenu.Resume(); yield return .5f; Road.Leave(); yield return 2f; Colony town = Colony.I; Report($"{name}: 그날의 모습만 켜진다", Enumerable.Range(0, 4).All(k => town.stages[k].activeSelf == (k == s)) && Road.Ending == name);
            Vector3 yard = town.yard.position; To(town.gate.position + new Vector3(-24f, 0f, -7f)); FeelPlayCheck.Begin(yard + Vector3.up * 5f); yield return 1f; FeelPlayCheck.Roll("end_" + name); yield return FeelPlayCheck.Hold(2.5f, () => yard + Vector3.up * 5f); To(town.gate.position + new Vector3(14f, 0f, 3f)); yield return FeelPlayCheck.Hold(3f, () => yard + Vector3.up * 3f); To(yard + new Vector3(-3f, 0f, -2f)); yield return FeelPlayCheck.Hold(3f, () => yard + new Vector3(1f, 1.5f, 7f));
            for (int k = 0; k < 4; k++) { float turn = 90f * k; yield return FeelPlayCheck.Hold(1.6f, () => FeelPlayCheck.Eye + Quaternion.Euler(0f, turn, 0f) * new Vector3(1f, 0.12f, 1f) * 20f); } FeelPlayCheck.Cut();
            if (s == 1 || s == 2) { int due = s == 1 ? 1 : 2; Report($"{name}: 막기 전에는 이야기할 수 없다", Colony.Wait.Length > 0); int waves = 0; for (float end = Time.time + 120f; Time.time < end && !StoryEvents.Has(Colony.Held);) { waves = Mathf.Max(waves, town.Wave); foreach (Creature c in town.Foes.ToArray()) if (c != null && !c.Dead && Vector3.Distance(c.transform.position, Man.position) < 16f) c.TakeDamage(new DamageInfo { amount = 99999f, type = DamageType.Blast, point = c.transform.position, direction = Vector3.forward, source = Man.gameObject }); yield return .3f; } Report($"{name}: 무리가 찾아오고 막으면 끝난다", StoryEvents.Has(Colony.Held) && waves == due, $"{waves}무리"); }
            ColonyMeet who = Object.FindObjectsByType<ColonyMeet>(FindObjectsSortMode.None).FirstOrDefault(); Report($"{name}: 만날 곳이 있다", who != null && who.CanInteract, who != null ? who.Prompt : ""); if (who == null) yield break; To(who.transform.position + new Vector3(0f, 0f, -2.2f)); FeelPlayCheck.Begin(who.transform.position + Vector3.up * 1.4f); FeelPlayCheck.Roll("meet_" + name); yield return FeelPlayCheck.Hold(1.5f, () => who.transform.position + Vector3.up * 1.4f); FeelPlayCheck.Cut();
            who.Interact(Man.GetComponent<Interactor>()); yield return .5f; Report($"{name}: 결말이 시작된다", EndingScreen.Playing); var seen = new List<string>(); float from = Time.realtimeSinceStartup; while (EndingScreen.Shown != "끝" && Time.realtimeSinceStartup < from + 150f) { string now = EndingScreen.Shown; if (now.Length > 0 && (seen.Count == 0 || seen[seen.Count - 1] != now)) seen.Add(now); yield return null; }
            Report($"{name}: 글을 끝까지 본다", EndingScreen.Shown == "끝" && seen.Count >= 5, $"{seen.Count}줄, {Time.realtimeSinceStartup - from:F0}초: {string.Join(" / ", seen)}"); EndingScreen.Leave = true; float wait = Time.realtimeSinceStartup + 4f; while (Time.realtimeSinceStartup < wait) yield return null; Report($"{name}: 이 땅에 머문다", !EndingScreen.Playing && Time.timeScale == 1f && !UiFocus.Busy);
        }
    }

    /// <summary>우두머리 넷을 실제 총으로 잡는다: 닫히면 튕기고, 정해진 때에만 열리고, 둘레를 부르고, 너무 빨리도 늦게도 죽지 않으며, 몫을 주고 다시 나오지 않는가. RPG_ONLY=gate처럼 하나만 볼 수 있다.</summary>
    public static class BossPlayCheck
    {
        [MenuItem("RPG/점검/우두머리")] public static void Run() => RunIn("Boss", "Assets/Scenes/Region01.unity");
        internal static IEnumerator Script()
        {
            yield return RoadPlayCheck.Ready("RPG_BossCheck"); WeaponArsenal arms = Man.GetComponent<WeaponArsenal>(); Inventory bag = Inventory.I; if (arms.Allowed != null) bag.Store.Add(Of("rifle_gauss"), 1); string only = Environment.GetEnvironmentVariable("RPG_ONLY") ?? "";
            foreach (var l in Bosses.Lairs)
            {
                if (only.Length > 0 && !only.Contains(l.id)) continue; if (!Bosses.Find(l.id, out Vector3 lair)) { Report($"{l.id}: 자리", false); continue; } RoadPlayCheck.To(lair + new Vector3(-50f, 0f, -20f)); yield return Until(() => Boss.All.Any(x => x != null && x.id == l.id), 8f); Boss b = Boss.All.FirstOrDefault(x => x != null && x.id == l.id); Report($"{l.id}: 다가가면 나타난다", b != null, $"{lair}"); if (b == null) continue;
                foreach (Creature c in CreatureWorld.All.ToArray()) if (c != null && c != b.Body && !c.data.Rooted && Vector3.Distance(c.transform.position, lair) < 120f) Object.Destroy(c.gameObject); yield return .5f; Vector3 spot = b.transform.position; for (int k = 0; k < 40; k++) { Vector3 p = b.transform.position + Quaternion.Euler(0f, 200f + k * 27f, 0f) * Vector3.forward * (24f - k % 3 * 4f); if (CreatureWorld.Ground(p, 60f, 120f, out RaycastHit h) && h.normal.y > .8f && !Physics.Linecast(h.point + Vector3.up * 1.6f, b.transform.position + Vector3.up * 2.5f, CreatureWorld.Solid, QueryTriggerInteraction.Ignore)) { spot = h.point; break; } }
                Stand(spot); FeelPlayCheck.Begin(b.transform.position + Vector3.up * 3f); arms.AddAmmo(AmmoType.Rifle, 3000); arms.Equip(Enumerable.Range(0, arms.WeaponCount).First(i => arms.WeaponAt(i).id == "rifle_gauss")); yield return 1.2f; b.Body.Rally(Man.position); int energy = PlayerGrowth.I.Stock(GrowthStock.Energy), opens = 0, most = 0; bool open = false; float shut = 0f, bare = 0f, last = b.Left, from = Time.time, shutFor = 0f, bareFor = 0f; arms.Scripted = true; FeelPlayCheck.Roll("boss_" + l.id); Creature aim = null; float pick = 0f;
                while (b != null && !b.Body.Dead && Time.time < from + 300f)
                {
                    float dt = Time.deltaTime; if (b.Open != open) { open = b.Open; if (open) opens++; } float drop = last - b.Left; last = b.Left; if (open) { bare += drop; bareFor += dt; } else { shut += drop; shutFor += dt; } int near = CreatureWorld.All.Count(c => c != null && c != b.Body && !c.Dead && c.Engaged && Vector3.Distance(c.transform.position, Man.position) < 60f); most = Mathf.Max(most, near);
                    if (Time.time > pick || aim == null || aim.Dead) { pick = Time.time + 1f; aim = b.Open ? b.Body : CreatureWorld.All.Where(c => c != null && c != b.Body && !c.Dead && !c.Buried && c.body.Visible && c.Engaged && Vector3.Distance(c.transform.position, Man.position) < 55f).OrderBy(c => (c.transform.position - Man.position).sqrMagnitude).FirstOrDefault() ?? b.Body; } if (b.Open) aim = b.Body;
                    FeelPlayCheck.Aim(aim.body.Chest, 11f); Gun g = arms.Current; if (g != null && g.Rounds == 0 && !g.Reloading) arms.Reload(); arms.ScriptFire = !aim.Buried && aim.body.Visible && Time.time > from + .8f; if (Time.time < from + 75f) FeelPlayCheck.Take(); else FeelPlayCheck.Cut(); yield return null;
                }
                arms.ScriptFire = false; bool down = b == null || b.Body.Dead; float took = Time.time - from; yield return 2f; FeelPlayCheck.Cut(); arms.Scripted = false; Report($"{l.id}: 소총으로 쓰러뜨린다", down && took > 35f && took < 260f, $"{took:F0}초, 남은 {last:P0}"); Report($"{l.id}: 몸이 여러 번 열린다", opens >= 3, $"{opens}번, 열린 {bareFor:F0}초에 {bare:P0}, 닫힌 {shutFor:F0}초에 {shut:P0}"); Report($"{l.id}: 열렸을 때가 급소다", bare / Mathf.Max(1f, bareFor) > 2.5f * shut / Mathf.Max(1f, shutFor)); Report($"{l.id}: 둘레를 부른다", most >= 1, $"많을 때 {most}마리"); Report($"{l.id}: 몫을 받고 다시 나오지 않는다", StoryEvents.Has($"boss.{l.id}.killed") && PlayerGrowth.I.Stock(GrowthStock.Energy) - energy >= 250, $"+{PlayerGrowth.I.Stock(GrowthStock.Energy) - energy}");
            }
            FeelPlayCheck.Wrap(); if (only.Length == 0) Report("넷을 다 잡으면 사냥이 끝난다", StoryEvents.Has("hunt.done"));
        }
    }
}
