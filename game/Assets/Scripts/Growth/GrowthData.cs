using System;
using System.Collections.Generic;
using UnityEngine;

namespace RPG.Growth
{
    /// <summary>price가 있으면 값은 가격표(prices)의 그 줄에서 온다.</summary>
    [Serializable] public class CostLine { public string id; public int amount; public string price; }
    /// <summary>가격표 한 줄. 강화, 사이버웨어, 기술의 값은 모두 여기서 고친다.</summary>
    [Serializable] public class PriceDef { public string id, note; public int amount; }
    /// <summary>비용으로 쓰는 재료 하나의 이름.</summary>
    [Serializable] public class MaterialDef { public string id, name; }
    /// <summary>성장 루트. 이름표일 뿐이고 무엇도 막지 않는다. open = 아직 열린 질문.</summary>
    [Serializable] public class RootDef { public string id, name, desc, note; public string[] open; public bool provisional; }
    /// <summary>신체 강화 한 단계. mods는 그 단계의 전체 효과(앞 단계에 더하지 않는다).</summary>
    [Serializable] public class BodyStep { public CostLine[] cost; public string[] needs; public StatMod[] mods; }
    [Serializable] public class BodyDef { public string id, name, desc; public bool provisional; public BodyStep[] levels; [NonSerialized] public string source; }
    [Serializable] public class SlotDef { public string id, name; public bool provisional; }
    /// <summary>사이버웨어. 우주선에서 만든 것을(PlayerGrowth.AddWare) 거주 모듈에서 단다. cost는 다는 시술의 비용.</summary>
    [Serializable] public class WareDef { public string id, name, desc, slot, ability; public bool provisional; public CostLine[] cost; public StatMod[] mods; [NonSerialized] public string source; }
    /// <summary>배우는 기술. needs가 다 있으면 배운다(기술 id, 단 사이버웨어 id, "신체 항목:단계"). ability가 있으면 그 능력을 얻는다. power·cooldown은 그 능력에 얹는 배율(0이면 1).</summary>
    [Serializable] public class SkillDef { public string id, name, desc, root, ability; public bool provisional; public string[] needs; public CostLine[] cost; public StatMod[] mods; public float power, cooldown; [NonSerialized] public string source; }
    /// <summary>처음 한 번 고르는 것. 거저 받는 기술이나 사이버웨어.</summary>
    [Serializable] public class StartDef { public string id, name, desc, skill, ware; public bool provisional; }

    public enum AbilityKind { Push, Turret, Seize, Slam, Dash, Buff }

    /// <summary>쓰는 능력. power: 밀치기·강타·포탑은 피해, 가속은 속도(m/s), 버티기는 곧바로 낫는 체력. seconds: 포탑·버티기·가속은 이어지는 시간, 빼앗기는 겨누고 있어야 하는 시간.</summary>
    [Serializable]
    public class AbilityDef
    {
        public string id, name, kind;
        public bool provisional;
        public float cooldown, power, range, angle, seconds;
        [Tooltip("밀려나는 거리(m)")] public float push;
        [Tooltip("생물에게 들리는 크기. 1 = 보통 총소리")] public float noise;
        public StatMod[] mods;
        [NonSerialized] public AbilityKind Kind;
        [NonSerialized] public string source;
        [NonSerialized] public int index;
    }

    /// <summary>성장의 모든 수치와 이름. Resources/Growth/growth.json 한 파일이다. 이름, 수치, 시작 선택지는 임시(provisional)다.</summary>
    [Serializable]
    public class GrowthData
    {
        public const string Path = "Growth/growth";
        public string note;
        [Tooltip("배울 수 있는 루트 수. 0 = 제한 없음(섞어 배운다). Q-0007이 정해지면 바꾼다")] public int maxRoots;
        public float surgerySeconds = 4f, learnSeconds = 2.5f;
        public PriceDef[] prices;
        public MaterialDef[] materials;
        public CostLine[] startStock;
        [Tooltip("처음부터 가진 사이버웨어(우주선 제작이 이어지기 전 시험용)")] public string[] startWares;
        public RootDef[] roots;
        public BodyDef[] body;
        public SlotDef[] slots;
        public WareDef[] wares;
        public SkillDef[] skills;
        public AbilityDef[] abilities;
        public StartDef[] starts;

        private static GrowthData shared;
        public static GrowthData I => shared ??= Load();

        [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.SubsystemRegistration)]
        private static void ClearStatics() => shared = null;

        private static GrowthData Load()
        {
            var text = Resources.Load<TextAsset>(Path); if (text == null) { Debug.LogError($"[Growth] Resources/{Path}.json이 없다"); return new GrowthData().Prepare(); }
            return JsonUtility.FromJson<GrowthData>(text.text).Prepare();
        }

        private GrowthData Prepare()
        {
            prices ??= Array.Empty<PriceDef>(); materials ??= Array.Empty<MaterialDef>(); startStock ??= Array.Empty<CostLine>(); startWares ??= Array.Empty<string>(); roots ??= Array.Empty<RootDef>(); body ??= Array.Empty<BodyDef>(); slots ??= Array.Empty<SlotDef>();
            wares ??= Array.Empty<WareDef>(); skills ??= Array.Empty<SkillDef>(); abilities ??= Array.Empty<AbilityDef>(); starts ??= Array.Empty<StartDef>();
            foreach (BodyDef b in body) { b.source = "body:" + b.id; foreach (BodyStep l in b.levels) { Priced(l.cost, b.id); Keys(l.mods, b.id); } }
            foreach (WareDef w in wares) { w.source = "ware:" + w.id; Priced(w.cost, w.id); Keys(w.mods, w.id); }
            foreach (SkillDef s in skills) { s.source = "skill:" + s.id; Priced(s.cost, s.id); Keys(s.mods, s.id); }
            for (int i = 0; i < abilities.Length; i++)
            {
                AbilityDef a = abilities[i]; a.index = i; a.source = "ability:" + a.id; Keys(a.mods, a.id); if (!Enum.TryParse(a.kind, out a.Kind)) Debug.LogError($"[Growth] {a.id}: 모르는 능력 갈래 {a.kind}");
            }
            return this;
        }

        private void Priced(CostLine[] cost, string from) { if (cost != null) foreach (CostLine l in cost) { if (string.IsNullOrEmpty(l.price)) continue; PriceDef p = Array.Find(prices, x => x.id == l.price); if (p == null) Debug.LogError($"[Growth] {from}: 가격표에 없는 값 {l.price}"); else l.amount = p.amount; } }
        private static void Keys(StatMod[] mods, string from) { if (mods != null) foreach (StatMod m in mods) if (!Enum.TryParse(m.stat, out m.key)) Debug.LogError($"[Growth] {from}: 모르는 능력치 {m.stat}"); }

        public BodyDef Body(string id) => Array.Find(body, x => x.id == id);
        public WareDef Ware(string id) => Array.Find(wares, x => x.id == id);
        public SkillDef Skill(string id) => Array.Find(skills, x => x.id == id);
        public AbilityDef Ability(string id) => string.IsNullOrEmpty(id) ? null : Array.Find(abilities, x => x.id == id);
        public string MaterialName(string id) { MaterialDef m = Array.Find(materials, x => x.id == id); return m != null ? m.name : id; }

        /// <summary>서로 가리키는 id가 다 있는가. 잘못된 줄을 돌려준다(검사용).</summary>
        public List<string> Problems()
        {
            var bad = new List<string>(); void Need(bool ok, string what) { if (!ok) bad.Add(what); }
            foreach (PriceDef p in prices) Need(p.amount > 0, $"가격표 {p.id}: 값이 없다");
            void Costs(CostLine[] c, string at) { if (c != null) foreach (CostLine l in c) Need(Array.Exists(materials, m => m.id == l.id) && l.amount >= 0 && (string.IsNullOrEmpty(l.price) || Array.Exists(prices, p => p.id == l.price)), $"{at}: 재료 {l.id} {l.price}"); }
            void Needs(string[] n, string at) { if (n != null) foreach (string id in n) Need(Skill(id) != null || Ware(id) != null || Array.Exists(body, b => id.StartsWith(b.id + ":")), $"{at}: 필요한 것 {id}"); }
            Costs(startStock, "처음 재료"); foreach (string w in startWares) Need(Ware(w) != null, $"처음 사이버웨어 {w}");
            foreach (BodyDef b in body) foreach (BodyStep l in b.levels) { Costs(l.cost, b.id); Needs(l.needs, b.id); Need(l.mods != null && l.mods.Length > 0, $"{b.id}: 달라지는 것이 없다"); }
            foreach (WareDef w in wares) { Costs(w.cost, w.id); Need(Array.Exists(slots, s => s.id == w.slot), $"{w.id}: 칸 {w.slot}"); Need(string.IsNullOrEmpty(w.ability) || Ability(w.ability) != null, $"{w.id}: 능력 {w.ability}"); }
            foreach (SkillDef s in skills) { Costs(s.cost, s.id); Needs(s.needs, s.id); Need(Array.Exists(roots, r => r.id == s.root), $"{s.id}: 루트 {s.root}"); Need(string.IsNullOrEmpty(s.ability) || Ability(s.ability) != null, $"{s.id}: 능력 {s.ability}"); }
            foreach (StartDef s in starts) Need(Skill(s.skill) != null || Ware(s.ware) != null, $"시작 {s.id}: 받는 것이 없다");
            return bad;
        }
    }
}
