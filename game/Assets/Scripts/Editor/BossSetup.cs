using System;
using System.IO;
using System.Linq;
using RPG.Coop;
using RPG.Creatures;
using UnityEditor;
using UnityEngine;

namespace RPG.EditorTools
{
    /// <summary>있는 큰 생물을 키워 우두머리를 만든다: 자료와 프리팹은 World/Creatures/boss_*. 명령줄: BossSetup.Build</summary>
    public static class BossSetup
    {
        private static readonly (string id, string from, string name, float size, float health, float damage, Boss.Way way, string brood, int calls, int worth, Action<CreatureData, Boss> more)[] Table =
        {
            ("brood", "wild_burrower", "깊은굴 어미", 2.6f, 5200f, 1.6f, Boss.Way.Emerge, "wild_burrower", 1, 250, (d, b) => { d.territory = 70f; d.smell = 30f; b.open = 5.5f; }),
            ("apex", "wild_apex", "밀림의 주인", 1.25f, 7600f, 1.15f, Boss.Way.Charge, "wild_stalker", 3, 300, (d, b) => { d.runSpeed *= 1.1f; b.open = 5f; }),
            ("gate", "hive_siege", "문턱", 1.55f, 9000f, 1.2f, Boss.Way.Charge, "hive_runner", 4, 350, (d, b) => { b.open = 5.5f; b.daze = 3.5f; }),
            ("choir", "hive_overseer", "합창체", 1.8f, 7000f, 1.3f, Boss.Way.Choir, "hive_watcher", 3, 400, (d, b) => { b.open = 11f; b.daze = 3f; b.shut = 0.15f; }),
        };

        [MenuItem("RPG/우두머리 만들기")]
        public static void Build()
        {
            foreach (var t in Table)
            {
                CreatureData from = CreatureAssembler.Load(t.from) ?? throw new InvalidOperationException(t.from); string key = "boss_" + t.id, dir = $"{CreatureAssembler.Root}/{key}", file = $"{CreatureAssembler.DataDir}/C_{key}.asset"; Directory.CreateDirectory(dir); AssetDatabase.Refresh();
                var d = AssetDatabase.LoadAssetAtPath<CreatureData>(file); bool made = d == null; if (made) d = ScriptableObject.CreateInstance<CreatureData>(); EditorUtility.CopySerialized(from, d); d.name = "C_" + key; d.id = key; d.voice = t.from; d.displayName = t.name; d.health = t.health; d.radius *= t.size; d.height *= t.size; d.length *= t.size; d.deathLie *= t.size; d.leash = 130f; d.memory = 20f; d.fleeBelow = 0f; d.hours = default; d.temper = d.stealth == Stealth.Burrow ? d.temper : Temper.Hunter; d.pack = Vector2Int.one; d.prey = Array.Empty<string>(); d.fears = Array.Empty<string>(); d.sight = Mathf.Max(d.sight, 80f);
                foreach (CreatureAttack a in d.attacks) { a.damage *= t.damage; if (a.radius > 0f) a.radius *= Mathf.Sqrt(t.size); if (a.kind == AttackKind.Melee) a.range *= Mathf.Sqrt(t.size); }
                var root = (GameObject)UnityEngine.Object.Instantiate(from.prefab); try
                {
                    root.name = key; root.transform.localScale = Vector3.one * t.size; var c = root.GetComponent<Creature>(); c.body.headRadius *= t.size; Boss b = root.AddComponent<Boss>(); b.id = t.id; b.way = t.way; b.brood = CreatureAssembler.Load(t.brood); b.calls = t.calls; b.worth = t.worth; t.more(d, b); if (made) AssetDatabase.CreateAsset(d, file); c.data = d; d.prefab = PrefabUtility.SaveAsPrefabAsset(root, $"{dir}/{key}.prefab");
                }
                finally { UnityEngine.Object.DestroyImmediate(root); }
                EditorUtility.SetDirty(d); Debug.Log($"[Boss] {t.name}: 키 {d.height:F1}m, 반경 {d.radius:F1}m, 체력 {d.health}");
            }
            CoopBank bank = AssetDatabase.LoadAssetAtPath<CoopBank>("Assets/Resources/Coop/CoopBank.asset"); bank.creatures = With(bank.creatures.Where(c => c != null && !c.id.StartsWith("boss_")).ToArray()); EditorUtility.SetDirty(bank); AssetDatabase.SaveAssets(); Debug.Log($"[Boss] 끝: 명단 {bank.creatures.Length}");
        }

        /// <summary>함께 하기 명단 뒤에 우두머리를 붙인다.</summary>
        public static CreatureData[] With(CreatureData[] all) => all.Concat(Table.Select(t => CreatureAssembler.Load("boss_" + t.id)).Where(d => d != null && d.prefab != null)).ToArray();
    }
}
