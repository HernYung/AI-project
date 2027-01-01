using System.Collections;
using System.IO;
using System.Linq;
using RPG.Core;
using RPG.Growth;
using RPG.Items;
using RPG.Story;
using RPG.Weapons;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.SceneManagement;
using static RPG.EditorTools.CheckKit;
using Object = UnityEngine.Object;

namespace RPG.EditorTools
{
    /// <summary>1부를 마친 몸과 짐이 이력 파일로 남고, 새 이야기(2부 자리)가 그대로 이어받는가. 깨진 파일, 없는 물건, 더 새 판도 본다.</summary>
    public static class CareerPlayCheck
    {
        [MenuItem("RPG/점검/2부로 이어 가기")] public static void Run() => RunIn("Career", "Assets/Scenes/Region01.unity");

        internal static IEnumerator Script()
        {
            string dir = Path.Combine(Path.GetTempPath(), "RPG_CareerCheck"); if (Directory.Exists(dir)) Directory.Delete(dir, true); SaveDisk.Folder = Path.Combine(dir, "Saves"); Career.Folder = Path.Combine(dir, "Career"); Save.OpenScene = path => EditorSceneManager.LoadSceneInPlayMode("Assets/Scenes/Region01.unity", new LoadSceneParameters(LoadSceneMode.Single));
            yield return Until(() => Object.FindFirstObjectByType<Opening>() != null && Inventory.I != null, 20f); Object.FindFirstObjectByType<Opening>()?.Skip(); yield return 1f; Report("처음에는 이력이 없다", Career.List().Count == 0 && Career.Past == null);

            // 1부를 산다: 배우고, 줍고, 겪는다
            PlayerGrowth g = PlayerGrowth.I; Inventory bag = Inventory.I; WeaponArsenal arms = bag.GetComponent<WeaponArsenal>(); g.AddStock(GrowthStock.Energy, 4000); foreach (string id in new[] { "ore_iron", "ore_copper", PsiTank.Specimen }) g.AddStock(id, 60);
            for (int n = 0; n < 6; n++) { SkillDef s = GrowthData.I.skills.FirstOrDefault(x => g.BlockLearn(x) == null); if (s != null) g.Learn(s); } BodyDef b = GrowthData.I.body[0]; g.Raise(b); bag.Store.Add(Of("rifle_gauss"), 1); bag.Store.Add(Of("ore_crystal"), 7); arms.AddAmmo(AmmoType.Rifle, 123); StoryEvents.Raise("hive.nest.fallen", 2); if (MassConverter.Main != null) MassConverter.Main.Refund(50);
            string[] skills = g.State.skills.OrderBy(x => x).ToArray(); int level = g.LevelOf(b), energy = g.Stock(GrowthStock.Energy), crystals = bag.Store.Count(Of("ore_crystal")), rounds = arms.Ammo(AmmoType.Rifle); float health = StatSheet.Player[Stat.MaxHealth], carry = bag.Limit, mine = StatSheet.Player[Stat.MineSpeed];
            CareerFile made = Career.Seal("check"); Report("이력을 적는다", made != null && File.Exists(Path.Combine(Career.Folder, made.id + ".json")), made?.id); if (made == null) yield break; var all = Career.List(); Report("이력이 목록에 보인다", all.Count == 1 && all[0].ending == "check" && all[0].Count("hive.nest.fallen") == 2);

            // 2부를 시작한다
            Career.Begin(all[0], "Region01", true); yield return Until(() => Career.Past != null && PlayerGrowth.I != null && PlayerGrowth.I != g, 90f); yield return .5f; Object.FindFirstObjectByType<Opening>()?.Skip(); yield return .5f; g = PlayerGrowth.I; bag = Inventory.I; arms = bag != null ? bag.GetComponent<WeaponArsenal>() : null; Report("새 이야기가 열린다", g != null && bag != null && StoryEvents.Has(Career.Brought) && Career.Past?.ending == "check"); if (g == null || bag == null) yield break;
            Report("배운 기술이 그대로다", skills.SequenceEqual(g.State.skills.OrderBy(x => x)), $"{skills.Length}개"); Report("몸의 단계가 그대로다", g.LevelOf(GrowthData.I.body[0]) == level, $"{level}"); Report("능력치가 그대로다", Mathf.Abs(StatSheet.Player[Stat.MaxHealth] - health) < .001f && Mathf.Abs(StatSheet.Player[Stat.MineSpeed] - mine) < .001f && Mathf.Abs(bag.Limit - carry) < .01f, $"체력 ×{health:F2}, 짐 {carry:F0}kg");
            Report("짐과 탄이 그대로다", bag.Store.Count(Of("ore_crystal")) == crystals && bag.Store.Count(Of("rifle_gauss")) >= 1 && arms.Ammo(AmmoType.Rifle) == rounds, $"결정 {crystals}, 소총탄 {arms.Ammo(AmmoType.Rifle)}/{rounds}"); Report("거점 에너지까지 가져온다", Mathf.Abs(g.Stock(GrowthStock.Energy) - energy) <= 1, $"{energy} → {g.Stock(GrowthStock.Energy)}"); Report("세상은 새것이다", !StoryEvents.Has("hive.nest.fallen") && (RPG.World.DayCycle.I == null || RPG.World.DayCycle.I.Day == 1));

            // 2부의 저장에도 1부의 일이 남는다
            Report("저장한다", Save.Write("slot1")); yield return .5f; Save.Load("slot1"); yield return Until(() => !Save.Restoring && PlayerGrowth.I != null && PlayerGrowth.I != g, 90f); yield return .5f; Report("불러와도 1부의 일을 안다", Career.Past != null && Career.Past.Count("hive.nest.fallen") == 2 && PlayerGrowth.I.State.skills.Count == skills.Length);

            // 깨진 것과 낯선 것
            string file = Path.Combine(Career.Folder, made.id + ".json"); string text = File.ReadAllText(file); File.WriteAllText(Path.Combine(Career.Folder, "broken.json"), "{ \"format\": 1, \"he"); var far = JsonUtility.FromJson<CareerFile>(text); far.format = Career.Format + 1; File.WriteAllText(Path.Combine(Career.Folder, "newer.json"), JsonUtility.ToJson(far)); Report("깨진 파일과 더 새 판은 건너뛴다", Career.List().Count == 1);
            CareerFile odd = Career.List()[0]; odd.hero = odd.hero.Replace("ore_crystal", "no_such_thing").Replace(skills[0], "no_such_skill"); g = PlayerGrowth.I; Career.Begin(odd, "Region01", false); yield return Until(() => PlayerGrowth.I != null && PlayerGrowth.I != g && StoryEvents.Has(Career.Brought), 90f); yield return .5f; Report("없어진 물건과 기술은 빼고 잇는다", Inventory.I.Store.Count(Of("rifle_gauss")) >= 1 && StatSheet.Player[Stat.MaxHealth] > 0f); Save.OpenScene = null; Directory.Delete(dir, true);
        }
    }
}
