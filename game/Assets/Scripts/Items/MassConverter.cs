using System;
using RPG.Interaction;
using RPG.Weapons;
using RPG.Effects;
using UnityEngine;

namespace RPG.Items
{
    /// <summary>
    /// 질량 변환 제작기(SYS-0006): 광석을 에너지로 풀어 담아 두고, 그 에너지를 물건으로 굳힌다. 만든 물건은 작업판 위에 놓인다. 거꾸로 물건을 풀어 에너지로 되돌리기도 한다.
    /// 만드는 동안 Progress가 프레임마다 0→1(풀 때는 1→0)로 나간다. 눈에 보이는 형체는 Forming이 그린다.
    /// </summary>
    public class MassConverter : MonoBehaviour, IInteractable, RPG.Core.ISaved
    {
        public enum State { Idle, Making, Breaking }

        public string title = "질량 변환 제작기";
        [Tooltip("물건이 생기는 자리(작업판 윗면)")] public Transform plate;
        [Tooltip("빛을 쏘는 끝")] public Transform emitter;
        [Tooltip("일하는 동안 비켜서는 팔")] public Transform arm;
        public float armSwing = -62f;
        [Tooltip("담아 둘 수 있는 거점 에너지")] public float capacity = 400f;
        [Tooltip("처음 들어 있는 에너지")] public float startEnergy;

        public State Now { get; private set; }
        public float Energy { get; private set; }
        public ItemData Item { get; private set; }
        /// <summary>형체가 찬 정도 0~1.</summary>
        public float Filled { get; private set; }
        /// <summary>작업판에 아직 가져가지 않은 물건이 있다.</summary>
        public bool PlateBusy => output != null && (output.transform.position - plate.position).sqrMagnitude < 1f;
        /// <summary>작업판이 비었고 쉬고 있다.</summary>
        public bool Ready => Now == State.Idle && !PlateBusy;

        public event Action<MassConverter> Started, Finished, EnergyChanged;
        /// <summary>형체가 찬 정도와 지금 굳고 있는 높이(월드).</summary>
        public event Action<MassConverter, float, Vector3> Progress;
        /// <summary>창을 띄우는 쪽(ItemScreens)이 듣는다.</summary>
        public static event Action<MassConverter, Inventory> Opened;
        [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.SubsystemRegistration)]
        private static void ClearStatics() { Opened = null; Main = null; }
        /// <summary>거점 에너지를 담는 제작기. 시술 캡슐도 여기서 꺼내 쓴다.</summary>
        public static MassConverter Main { get; private set; }
        private void OnEnable() { if (Main == null) Main = this; }
        private void OnDisable() { if (Main == this) Main = null; }
        /// <summary>거점 에너지를 낸다. 낸 만큼 돌려준다.</summary>
        public float Spend(float want) { float n = Mathf.Min(want, Energy); if (n > 0f) Gain(-n); return n; }
        /// <summary>거점 에너지에 보탠다(광석을 덩이째 풀고 남은 몫).</summary>
        public void Refund(float n) { if (n > 0f) Gain(n); }

        private Forming form;
        private Pickup output;
        /// <summary>작업판에 놓여 이 제작기가 저장하는 물건인가.</summary>
        public bool Holds(Pickup p) => PlateBusy && output == p;
        private Recipe recipe;
        private Quaternion armRest;
        private float seconds, elapsed, swing, nextSpark;
        private string say, sayBusy;

        private void Awake() { Energy = Mathf.Min(capacity, startEnergy); say = title + ": 쓰기"; sayBusy = title + ": 작업 상태 보기"; if (arm != null) armRest = arm.localRotation; if (plate == null) plate = transform; }

        public string Prompt => Now == State.Idle ? say : sayBusy;
        public bool CanInteract => true;
        public void Interact(Interactor interactor) { if (interactor != null && interactor.TryGetComponent(out Inventory bag)) Opened?.Invoke(this, bag); }

        // ---------- 저장 ----------
        [Serializable] private class Saved { public float energy, elapsed; public State now; public string item = ""; public SavedStack made; }
        public string Capture() => JsonUtility.ToJson(new Saved { energy = Energy, elapsed = elapsed, now = Now, item = Item != null ? Item.id : "", made = PlateBusy && output.Stack != null ? SavedStack.Of(output.Stack) : new SavedStack() });
        /// <summary>하던 일은 그만큼 된 데서 이어 가고, 작업판에 남은 물건은 다시 놓는다.</summary>
        public void Restore(string state)
        {
            if (output != null && Holds(output)) Destroy(output.gameObject); output = null; var s = JsonUtility.FromJson<Saved>(state); Energy = Mathf.Clamp(s.energy, 0f, capacity); if (s.made.id.Length > 0) { Stack k = s.made.Back(); if (k != null) Lay(k, plate.position + Vector3.up * 0.2f, Quaternion.identity); }
            ItemData d = s.now != State.Idle ? ItemBook.Find(s.item) : null; recipe = d != null ? RecipeTable.For(d) : null; if (recipe != null) { Set(s.now, d, s.now == State.Making ? recipe.seconds : recipe.seconds * RecipeTable.Rule("breakTime", 0.5f)); elapsed = s.elapsed; } EnergyChanged?.Invoke(this);
        }

        // ---------- 에너지 ----------
        private void Gain(float amount) { Energy = Mathf.Clamp(Energy + amount, 0f, capacity); EnergyChanged?.Invoke(this); }
        /// <summary>광석 n개를 풀어 담는다. 넘치지 않는 만큼만 받는다.</summary>
        public int Feed(ItemStore from, ItemData ore, int n)
        {
            float each = RecipeTable.Fuel(ore); if (each <= 0f) return 0; n = Mathf.Min(n, from.Count(ore), Mathf.FloorToInt((capacity - Energy) / each + 0.001f)); if (n <= 0) return 0; from.Remove(ore, n); Gain(each * n);
            if (WeaponFx.I != null) WeaponFx.I.Glow(plate.position + Vector3.up * 0.2f, 3f, 3f, 0.4f, WeaponFx.Coil); return n;
        }

        // ---------- 만들기 ----------
        /// <summary>만들 수 없는 까닭. 만들 수 있으면 null.</summary>
        public string Why(Recipe r, ItemStore from)
        {
            if (Now != State.Idle) return "작업 중이다"; if (PlateBusy) return "작업판에 물건이 남아 있다"; if (r.energy > capacity) return "이 제작기의 용량을 넘는다"; if (Energy < r.energy) return "에너지가 모자라다";
            foreach (ItemAmount m in r.materials) if (from.Count(m.item) < m.count) return "모자란 재료: " + m.item.displayName; return null;
        }

        public bool Make(Recipe r, ItemStore from)
        {
            if (Why(r, from) != null) return false; foreach (ItemAmount m in r.materials) from.Remove(m.item, m.count); Gain(-r.energy); recipe = r; Begin(State.Making, r.item, r.seconds); return true;
        }

        /// <summary>풀면 돌아오는 에너지. 제작 표에 없는 물건은 0.</summary>
        public static float Worth(ItemData item) { Recipe r = RecipeTable.For(item); return r == null ? 0f : r.energy / r.count * RecipeTable.Rule("recover", 0.6f); }

        /// <summary>물건 하나를 풀어 에너지로 되돌린다. 총에 끼운 부착물과 제작에 든 재료는 bag으로 돌아온다.</summary>
        public bool Break(ItemStore bag, Stack s)
        {
            float worth = Worth(s.item); if (!Ready || worth <= 0f || Energy + worth > capacity + 0.01f) return false; Stack one = bag.Split(s, 1); if (one == null) return false;
            foreach (ItemData mod in one.mods) bag.Put(new Stack(mod, 1), true); recipe = RecipeTable.For(one.item); if (recipe.count == 1) foreach (ItemAmount m in recipe.materials) { int back = Mathf.FloorToInt(m.count * RecipeTable.Rule("recover", 0.6f)); if (back > 0) bag.Put(new Stack(m.item, back), true); }
            Begin(State.Breaking, one.item, recipe.seconds * RecipeTable.Rule("breakTime", 0.5f)); return true;
        }

        /// <summary>만들던 것을 그만둔다. 아직 굳지 않은 몫은 다, 굳은 몫은 풀 때만큼 돌아온다.</summary>
        public void Cancel(ItemStore bag)
        {
            if (Now != State.Making) return; Gain(recipe.energy * (1f - Filled + Filled * RecipeTable.Rule("recover", 0.6f))); foreach (ItemAmount m in recipe.materials) bag.Put(new Stack(m.item, m.count), true); End();
        }

        private void Begin(State next, ItemData item, float time) { Set(next, item, time); WeaponSounds.Play(SoundCue.Charge, plate.position, 0.2f); Started?.Invoke(this); }
        private void Set(State next, ItemData item, float time)
        {
            Now = next; Item = item; seconds = Mathf.Max(0.1f, time); elapsed = 0f; Filled = next == State.Making ? 0f : 1f; form = Forming.Create(item, plate); if (form != null) form.Fill(Filled);
        }
        /// <summary>작업판에 물건을 놓는다.</summary>
        private void Lay(Stack s, Vector3 at, Quaternion turn) { output = Pickup.Spawn(s, at, turn, Vector3.zero); if (output != null) output.GetComponent<Rigidbody>().isKinematic = true; }
        private void End() { if (form != null) Destroy(form.gameObject); form = null; Now = State.Idle; Finished?.Invoke(this); Item = null; Filled = 0f; }

        private void Update()
        {
            float want = Now == State.Idle ? 0f : 1f; if (arm != null && swing != want) { swing = Mathf.MoveTowards(swing, want, Time.deltaTime * 1.4f); arm.localRotation = armRest; arm.rotation = Quaternion.AngleAxis(armSwing * Mathf.SmoothStep(0f, 1f, swing), transform.up) * arm.rotation; }
            if (Now == State.Idle) return; elapsed += Time.deltaTime; float t = Mathf.Clamp01(elapsed / seconds); Filled = Now == State.Making ? t : 1f - t; Vector3 edge = plate.position + Vector3.up * 0.1f; if (form != null) { form.Fill(Filled); edge = form.Edge; }
            Progress?.Invoke(this, Filled, edge); if (form != null) Fx.Matter(new Bounds(form.Center, new Vector3(0.3f, 0.3f, 0.3f)), edge.y, Time.deltaTime); // 빛 알갱이가 모여든다
            if (Time.time >= nextSpark && WeaponFx.I != null) { nextSpark = Time.time + 0.09f; WeaponFx.I.Flash(edge + new Vector3(UnityEngine.Random.Range(-0.12f, 0.12f), 0f, UnityEngine.Random.Range(-0.12f, 0.12f)), 0.1f, 0.12f, WeaponFx.Coil); WeaponFx.I.Glow(edge, 2.5f, 1.6f, 0.14f, WeaponFx.Coil); if (emitter != null) WeaponFx.I.Flash(emitter.position, 0.12f, 0.1f, WeaponFx.Coil); }
            if (t < 1f) return;
            if (Now == State.Breaking) Gain(Worth(Item)); else { Lay(new Stack(Item, recipe.count), form != null ? form.Center : plate.position + Vector3.up * 0.2f, form != null ? form.transform.rotation : Quaternion.identity); WeaponSounds.Play(SoundCue.MagIn, plate.position, 0.2f); }
            End();
        }
    }
}
