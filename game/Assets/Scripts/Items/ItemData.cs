using System;
using System.Collections.Generic;
using RPG.Weapons;
using UnityEngine;

namespace RPG.Items
{
    /// <summary>소지품 창에서 묶어 보여 주는 갈래.</summary>
    public enum ItemKind { Weapon, Melee, Ammo, Grenade, Tool, Wear, Mod, Supply, Part, Material, Ore, Living, Structure }
    /// <summary>쓰면 일어나는 일. Eat·Drink는 Heal처럼 heal만큼 낫는다(배고픔 규칙은 아직 없다). Breathe·Place는 규칙이 없어 Inventory.Consume이 있을 때만 줄어든다.</summary>
    public enum ItemUse { None, Equip, Hold, Throw, Load, Heal, Wear, Eat, Drink, Breathe, Place }
    /// <summary>입는 자리. 자리마다 하나만 찬다.</summary>
    public enum WearSlot { None, Head, Chest, Shoulder, ArmLeft, ArmRight, Waist, LowBack, Back, Legs, Feet }
    /// <summary>총에 부착물이 붙는 자리.</summary>
    public enum ModSlot { None, Sight, Muzzle, Under, Magazine, Side, Stock }
    /// <summary>부착물이 바꾸는 성질. Zoom만 그 값으로 바꾸고 나머지는 곱한다.</summary>
    public enum ModAxis { Loudness, SpreadHip, SpreadAim, Pellets, Recoil, Range, Speed, Damage, Rpm, Magazine, Reload, AimTime, ChargeTime, Zoom }

    [Serializable] public struct ModEffect { public ModAxis axis; public float value; }
    [Serializable] public struct ItemAmount { public ItemData item; public int count; }

    /// <summary>물건 하나. ItemCatalog가 표에서 만든다. 급이나 희귀도는 없다(ITM-0001). 모델은 무거워서 이름으로 필요할 때만 읽는다.</summary>
    public class ItemData : ScriptableObject
    {
        public string id, displayName;
        [TextArea] public string description;
        public ItemKind kind;
        public ItemUse use;
        [Tooltip("하나의 무게(kg)")] public float weight = 1f;
        [Tooltip("모델에서 잰 크기(m)")] public Vector3 size = Vector3.one * 0.2f;
        [Tooltip("한 칸에 겹치는 수")] public int stack = 1;
        public Texture2D icon;

        [Header("쓰임")]
        [Tooltip("WeaponData.id 또는 GrenadeData.id")] public string weaponId;
        public AmmoType ammo;
        [Tooltip("하나를 채우면 늘어나는 탄 수")] public int rounds;
        public float heal;

        [Header("입기")]
        public WearSlot wear;
        [Tooltip("입으면 더 들 수 있는 무게(kg)")] public float carryBonus;

        [Header("부착물")]
        public ModSlot mod;
        public ModEffect[] effects = Array.Empty<ModEffect>();

        /// <summary>가장 긴 쪽(m). 작은 상자에 들어가는지 볼 때 쓴다.</summary>
        public float Length => Mathf.Max(size.x, size.y, size.z);
        /// <summary>몸에 지닐 수 있는가. 설치물은 만들기 표에만 쓴다.</summary>
        public bool Carried => kind != ItemKind.Structure;
        /// <summary>바닥에 놓이는 모양(Rigidbody, Pickup). 없으면 null.</summary>
        public GameObject WorldPrefab => Resources.Load<GameObject>("Items/World/" + id);
        /// <summary>손에 드는 도구(HeldTool). 없으면 null.</summary>
        public GameObject HeldPrefab => Resources.Load<GameObject>("Items/Held/" + id);
    }

    /// <summary>모든 물건을 id로 찾는다. 에셋은 Resources/Items/ItemDatabase.</summary>
    public static class ItemBook
    {
        private static Dictionary<string, ItemData> byId;
        private static ItemDatabase data;
        public static ItemDatabase Data { get { Load(); return data; } }
        public static ItemData Find(string id) { Load(); return id != null && byId.TryGetValue(id, out ItemData d) ? d : null; }

        private static void Load()
        {
            if (byId != null) return; byId = new Dictionary<string, ItemData>(StringComparer.Ordinal); data = Resources.Load<ItemDatabase>("Items/ItemDatabase");
            if (data == null) { Debug.LogWarning("[Item] 물건 목록이 없다. 메뉴 RPG/물건 목록 만들기를 돌린다"); return; }
            foreach (ItemData d in data.items) if (d != null) byId[d.id] = d;
        }
        [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.SubsystemRegistration)]
        public static void ClearStatics() { byId = null; data = null; }
    }
}
