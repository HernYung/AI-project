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
        [Tooltip("조준 자리: 레일의 반폭(m). 0이면 넓은 레일이라 받침이 필요 없다")] public float narrow;
        [Tooltip("조준 자리: 조준경 밑에 괴는 받침의 높이(m)")] public float lift;
        [Tooltip("부착물마다 자리에서 더 옮길 거리(fits와 같은 순서)")] public Vector3[] shifts = Array.Empty<Vector3>();
        public Vector3 For(ItemData mod) { int i = Array.IndexOf(fits, mod); return i >= 0 && i < shifts.Length ? at + shifts[i] : at; }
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
