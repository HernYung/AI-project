using System;
using UnityEngine;

namespace RPG.Items
{
    /// <summary>총 하나에 부착물이 붙는 자리 하나. 자리는 총 뿌리 기준(앞 +Z, 위 +Y).</summary>
    [Serializable]
    public class ModMount
    {
        public ModSlot slot;
        public Vector3 at;
        public Vector3 turn;
        [Tooltip("이 자리에 맞는 부착물")] public ItemData[] fits = Array.Empty<ItemData>();
    }

    [Serializable]
    public class WeaponMounts
    {
        [Tooltip("WeaponData.id")] public string weaponId;
        public ModMount[] mounts = Array.Empty<ModMount>();
        public ModMount Find(ItemData mod) { foreach (ModMount m in mounts) if (Array.IndexOf(m.fits, mod) >= 0) return m; return null; }
    }

    /// <summary>모든 물건과 총마다 붙는 자리. ItemCatalog가 만든다.</summary>
    public class ItemDatabase : ScriptableObject
    {
        public ItemData[] items = Array.Empty<ItemData>();
        public WeaponMounts[] mounts = Array.Empty<WeaponMounts>();
        public WeaponMounts Mounts(string weaponId) { foreach (WeaponMounts m in mounts) if (m.weaponId == weaponId) return m; return null; }
    }
}
