using System;
using System.Collections.Generic;
using RPG.Creatures;
using UnityEngine;

namespace RPG.Growth
{
    /// <summary>성장에서 저장할 것 전부. JsonUtility로 그대로 적고 읽는다.</summary>
    [Serializable]
    public class GrowthState
    {
        [Serializable] public class Level { public string id; public int level; }
        public List<Level> body = new List<Level>();
        /// <summary>가진 사이버웨어와, 그 가운데 몸에 단 것.</summary>
        public List<string> wares = new List<string>(), worn = new List<string>();
        public List<string> skills = new List<string>();
        public string start = "";
        /// <summary>물건으로 들고 있지 않은 재료(처음 가진 에너지, 광석을 풀고 남은 몫).</summary>
        public List<CostLine> stock = new List<CostLine>();
        /// <summary>끝까지 받은 시술의 수. 한 번이라도 받았으면 다음부터 건너뛸 수 있다.</summary>
        public int surgeries;
    }

    /// <summary>
    /// 플레이어의 성장: 신체 강화 단계, 단 사이버웨어, 배운 기술. 전체 레벨과 경험치는 없다(SYS-0005). 플레이어 오브젝트에 붙이면 능력과 감각이 함께 붙는다.
    /// Block…은 못 하는 까닭을 말해 준다(null이면 된다). 재료는 State.stock에서 먼저, 모자라면 소지품(GrowthStock)에서 나간다. Count와 Take를 넣으면 그것이 대신한다.
    /// </summary>
    [RequireComponent(typeof(PlayerHealth), typeof(AbilityUser), typeof(GrowthSenses))]
    public class PlayerGrowth : MonoBehaviour
    {
        public static PlayerGrowth I { get; private set; }
        /// <summary>재료를 다른 곳에서 낼 때: 가진 수, 쓰기. 둘을 함께 넣는다.</summary>
        public static Func<string, int> Count;
        public static Func<string, int, bool> Take;

        public GrowthState State { get; private set; } = new GrowthState();
        /// <summary>강화, 장착, 학습, 재료가 바뀐 뒤.</summary>
        public event Action Changed;

        private GrowthData data;
        private PlayerHealth health;
        private float maxHealth, regenRate, regenDelay;
        private bool quiet;

        [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.SubsystemRegistration)]
        private static void ClearStatics() { I = null; Count = null; Take = null; }

        private void Awake()
        {
            I = this; data = GrowthData.I; health = GetComponent<PlayerHealth>(); maxHealth = health.maxHealth; regenRate = health.regenPerSecond; regenDelay = health.regenDelay; StatSheet.Player.Changed += Feed;
            foreach (CostLine c in data.startStock) AddStock(c.id, c.amount); foreach (string w in data.startWares) AddWare(w);
        }

        private void OnDestroy() { StatSheet.Player.Changed -= Feed; if (I != this) return; I = null; StatSheet.Player.Clear(); }

        /// <summary>체력 부품의 수치는 열려 있으니 바뀔 때 넣어 준다. 최대 체력이 늘면 는 만큼 찬다.</summary>
        private void Feed()
        {
            StatSheet s = StatSheet.Player; float was = health.maxHealth; health.maxHealth = maxHealth * s[Stat.MaxHealth]; health.regenPerSecond = regenRate * s[Stat.RegenRate]; health.regenDelay = regenDelay * s[Stat.RegenDelay];
            if (health.maxHealth != was) health.Heal(Mathf.Max(0f, health.maxHealth - was));
        }

        // ---------- 저장 ----------
        /// <summary>적어 둔 성장으로 바꾼다.</summary>
        public void Load(GrowthState state)
        {
            StatSheet sheet = StatSheet.Player; float hp = health.Health; State = state ?? new GrowthState();
            foreach (BodyDef b in data.body) { int n = LevelOf(b); sheet.Set(b.source, n > 0 ? b.levels[n - 1].mods : null); }
            foreach (WareDef w in data.wares) sheet.Set(w.source, Worn(w) ? w.mods : null);
            foreach (SkillDef s in data.skills) sheet.Set(s.source, Learned(s) ? s.mods : null);
            if (!health.Dead) health.SetHealth(Mathf.Min(hp, health.maxHealth)); Tell(); // 최대 체력이 늘며 찬 몫은 되돌린다
        }

        private void Tell() { if (!quiet) Changed?.Invoke(); }

        // ---------- 재료 ----------
        private CostLine Own(string id) { CostLine c = State.stock.Find(x => x.id == id); if (c == null) State.stock.Add(c = new CostLine { id = id }); return c; }
        public int Stock(string id) => Count != null ? Count(id) : Own(id).amount + GrowthStock.InBag(id);
        public void AddStock(string id, int n) { Own(id).amount += n; Tell(); }
        public bool CanPay(CostLine[] cost) { if (cost != null) foreach (CostLine c in cost) if (Stock(c.id) < c.amount) return false; return true; }
        private void Pay(CostLine[] cost) { if (cost != null) foreach (CostLine c in cost) if (Take != null) Take(c.id, c.amount); else { CostLine own = Own(c.id); own.amount -= c.amount; if (own.amount < 0) own.amount += GrowthStock.Pull(c.id, -own.amount); } } // 광석은 덩이째 풀리므로 남는 몫은 재고에 둔다

        /// <summary>"신체 항목:단계"를 나눈다.</summary>
        private BodyDef Split(string id, out int level) { int cut = id.IndexOf(':'); level = 0; return cut > 0 && int.TryParse(id.Substring(cut + 1), out level) ? data.Body(id.Substring(0, cut)) : null; }
        /// <summary>이 id를 갖추었는가: 배운 기술, 단 사이버웨어, "신체 항목:단계".</summary>
        public bool Has(string id) { BodyDef b = Split(id, out int n); return b != null ? LevelOf(b) >= n : State.skills.Contains(id) || State.worn.Contains(id); }
        public string NameOf(string id) { BodyDef b = Split(id, out int n); return b != null ? $"{b.name} Lv{n}" : data.Skill(id)?.name ?? data.Ware(id)?.name ?? id; }

        private string Lacks(string[] needs, CostLine[] cost)
        {
            if (needs != null) foreach (string id in needs) if (!Has(id)) return "먼저 필요한 것: " + NameOf(id); return CanPay(cost) ? null : "재료가 모자란다";
        }

        // ---------- 신체 강화 ----------
        public int LevelOf(BodyDef b) { GrowthState.Level l = State.body.Find(x => x.id == b.id); return l != null ? Mathf.Clamp(l.level, 0, b.levels.Length) : 0; }
        public string BlockRaise(BodyDef b) { int n = LevelOf(b); return n >= b.levels.Length ? "더 올릴 단계가 없다" : Lacks(b.levels[n].needs, b.levels[n].cost); }

        public bool Raise(BodyDef b)
        {
            if (BlockRaise(b) != null) return false; int n = LevelOf(b); Pay(b.levels[n].cost); GrowthState.Level l = State.body.Find(x => x.id == b.id); if (l == null) State.body.Add(l = new GrowthState.Level { id = b.id });
            l.level = n + 1; StatSheet.Player.Set(b.source, b.levels[n].mods); Tell(); Gained(); return true;
        }

        // ---------- 사이버웨어 ----------
        public bool Owned(WareDef w) => State.wares.Contains(w.id);
        public bool Worn(WareDef w) => State.worn.Contains(w.id);
        public WareDef InSlot(string slot) { foreach (string id in State.worn) { WareDef w = data.Ware(id); if (w != null && w.slot == slot) return w; } return null; }
        /// <summary>우주선에서 만들었거나 얻었다. 달려면 거주 모듈로 간다.</summary>
        public void AddWare(string id) { if (data.Ware(id) == null || State.wares.Contains(id)) return; State.wares.Add(id); Tell(); }
        public string BlockEquip(WareDef w) => !Owned(w) ? "우주선에서 먼저 만들어야 한다" : Worn(w) ? "이미 달았다" : Lacks(null, w.cost);
        /// <summary>단다. 그 칸에 있던 것은 떼어 보관한다.</summary>
        public bool Equip(WareDef w) { if (BlockEquip(w) != null) return false; Pay(w.cost); Wear(w); Gained(); return true; }
        private void Wear(WareDef w) { WareDef old = InSlot(w.slot); if (old != null) { State.worn.Remove(old.id); StatSheet.Player.Remove(old.source); } State.worn.Add(w.id); StatSheet.Player.Set(w.source, w.mods); Tell(); }
        public bool Unequip(WareDef w) { if (!State.worn.Remove(w.id)) return false; StatSheet.Player.Remove(w.source); Tell(); return true; }

        // ---------- 기술 ----------
        public bool Learned(SkillDef s) => State.skills.Contains(s.id);
        /// <summary>plus까지 배웠을 때 손댄 루트의 수.</summary>
        private int RootsWith(string plus) { int n = 0; foreach (RootDef r in data.roots) if (r.id == plus || State.skills.Exists(id => data.Skill(id)?.root == r.id)) n++; return n; }
        public string BlockLearn(SkillDef s) => Learned(s) ? "이미 배웠다" : data.maxRoots > 0 && RootsWith(s.root) > data.maxRoots ? "더 많은 갈래는 배울 수 없다" : Lacks(s.needs, s.cost);
        public bool Learn(SkillDef s) { if (BlockLearn(s) != null) return false; Pay(s.cost); Know(s); Gained(); return true; }
        private static void Gained() => RPG.Story.StoryEvents.Raise("growth.gained");
        /// <summary>그 갈래에서 배운 기술의 수.</summary>
        public int Depth(RootDef r) { int n = 0; foreach (SkillDef s in data.skills) if (s.root == r.id && Learned(s)) n++; return n; }
        private void Know(SkillDef s) { State.skills.Add(s.id); StatSheet.Player.Set(s.source, s.mods); Tell(); }

        // ---------- 시작 선택 ----------
        public string BlockStart(StartDef s) => string.IsNullOrEmpty(State.start) ? null : State.start == s.id ? "이것으로 시작했다" : "이미 골랐다";
        public bool Begin(StartDef s)
        {
            if (BlockStart(s) != null) return false; State.start = s.id; quiet = true; SkillDef k = data.Skill(s.skill); if (k != null && !Learned(k)) Know(k); WareDef w = data.Ware(s.ware); if (w != null) { AddWare(w.id); if (!Worn(w)) Wear(w); } quiet = false; Tell(); return true;
        }
    }
}
