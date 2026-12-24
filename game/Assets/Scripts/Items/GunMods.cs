using System;
using System.Collections.Generic;
using RPG.Weapons;
using UnityEngine;

namespace RPG.Items
{
    /// <summary>
    /// 든 총에 부착물을 입힌다: 모형을 자리에 붙이고, 조준점과 총구를 부착물 것으로 옮기고, 수치는 원본을 건드리지 않게 베껴서 바꾼다.
    /// 총 물체에 저절로 붙는다. Inventory가 총을 바꿔 들거나 부착물을 바꿀 때 부른다.
    /// </summary>
    public class GunMods : MonoBehaviour
    {
        private Gun gun;
        private WeaponData tuned;
        private Vector3 sight, muzzle; private Transform ownSight; // 총에 원래 달린 조준경: 조준경 부착물을 달면 숨긴다
        private Renderer[] magazine = Array.Empty<Renderer>();
        private readonly List<GameObject> models = new List<GameObject>();

        public int Shown => models.Count;

        public static void Apply(Gun gun, WeaponData normal, List<ItemData> mods, WeaponMounts mounts)
        {
            GunMods m = gun.GetComponent<GunMods>(); if (m == null) { if (mods == null || mods.Count == 0) return; m = gun.gameObject.AddComponent<GunMods>(); m.gun = gun; foreach (Transform t in gun.GetComponentsInChildren<Transform>(true)) if (t.name == "OwnSight") m.ownSight = t; m.sight = gun.model.sight.localPosition; m.muzzle = gun.model.muzzle.localPosition; if (gun.model.magazine != null) m.magazine = gun.model.magazine.GetComponentsInChildren<Renderer>(true); }
            m.Clear(normal); if (mods == null || mods.Count == 0 || mounts == null) return; m.tuned = Tuned(normal, mods); gun.data = m.tuned; foreach (ItemData mod in mods) { ModMount at = mounts.Find(mod); if (at != null) m.Show(mod, at); }
        }

        private void Clear(WeaponData normal)
        {
            foreach (GameObject g in models) if (g != null) { g.SetActive(false); Destroy(g); } models.Clear(); foreach (Renderer r in magazine) if (r != null) r.enabled = true;
            if (ownSight != null) ownSight.gameObject.SetActive(true); gun.model.sight.localPosition = sight; gun.model.muzzle.localPosition = muzzle; gun.data = normal; if (tuned != null) Destroy(tuned); tuned = null;
        }

        private void Show(ItemData mod, ModMount at)
        {
            GameObject prefab = mod.WorldPrefab; Transform shape = prefab != null ? prefab.transform.Find("Model") : null; if (shape == null) return; bool swaps = at.slot == ModSlot.Magazine && gun.model.magazine != null;
            GameObject g = Instantiate(shape.gameObject, transform, false); g.name = mod.id; g.transform.localPosition = at.at; g.transform.localRotation = Quaternion.Euler(at.turn); models.Add(g);
            foreach (Renderer r in g.GetComponentsInChildren<Renderer>(true)) r.shadowCastingMode = UnityEngine.Rendering.ShadowCastingMode.Off;
            foreach (Transform t in g.GetComponentsInChildren<Transform>(true)) if (at.slot == ModSlot.Sight && t.name.StartsWith("P_Sight", StringComparison.Ordinal)) gun.model.sight.position = t.position; else if (at.slot == ModSlot.Muzzle && t.name.StartsWith("P_Muzzle", StringComparison.Ordinal)) gun.model.muzzle.position = t.position;
            if (at.slot == ModSlot.Sight && ownSight != null) ownSight.gameObject.SetActive(false); if (!swaps) return; g.transform.SetParent(gun.model.magazine, true); if (Has(mod, ModAxis.Magazine)) foreach (Renderer r in magazine) r.enabled = false; // 장전할 때 함께 빠진다
        }

        private static bool Has(ItemData mod, ModAxis axis) { foreach (ModEffect e in mod.effects) if (e.axis == axis) return true; return false; }

        /// <summary>부착물을 다 반영한 수치의 사본. 받은 쪽이 지운다.</summary>
        public static WeaponData Tuned(WeaponData normal, List<ItemData> mods)
        {
            WeaponData d = Instantiate(normal); d.name = normal.name;
            foreach (ItemData mod in mods) foreach (ModEffect e in mod.effects)
            {
                float v = e.value;
                switch (e.axis)
                {
                    case ModAxis.Loudness: d.loudness *= v; break;
                    case ModAxis.SpreadHip: d.spreadHip *= v; break;
                    case ModAxis.SpreadAim: d.spreadAim *= v; break;
                    case ModAxis.Pellets: d.pelletSpread *= v; break;
                    case ModAxis.Recoil: d.recoilUp *= v; d.recoilSide *= v; d.kickBack *= v; break;
                    case ModAxis.Range: d.range *= v; break;
                    case ModAxis.Speed: d.speed *= v; break;
                    case ModAxis.Damage: d.damage *= v; break;
                    case ModAxis.Rpm: d.rpm *= v; break;
                    case ModAxis.Magazine: d.magazine = Mathf.Max(1, Mathf.RoundToInt(d.magazine * v)); break;
                    case ModAxis.Reload: d.reloadTime *= v; break;
                    case ModAxis.AimTime: d.aimTime *= v; break;
                    case ModAxis.ChargeTime: d.chargeTime *= v; break;
                    case ModAxis.Zoom: d.zoom = v; d.scope = v >= 4f; break;
                }
            }
            return d;
        }

        private void OnDestroy() { if (tuned != null) Destroy(tuned); }
    }
}
