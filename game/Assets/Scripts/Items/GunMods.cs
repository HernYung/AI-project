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
        private Vector3 sight, muzzle, hand; private Transform ownSight; // 총에 원래 달린 조준경: 조준경 부착물을 달면 숨긴다
        private Renderer[] magazine = Array.Empty<Renderer>();
        private readonly List<GameObject> models = new List<GameObject>();

        public int Shown => models.Count;

        public static void Apply(Gun gun, WeaponData normal, List<ItemData> mods, WeaponMounts mounts)
        {
            GunMods m = gun.GetComponent<GunMods>(); if (m == null) { if (mods == null || mods.Count == 0) return; m = gun.gameObject.AddComponent<GunMods>(); m.gun = gun; foreach (Transform t in gun.GetComponentsInChildren<Transform>(true)) if (t.name == "OwnSight") m.ownSight = t; m.sight = gun.model.sight.localPosition; m.muzzle = gun.model.muzzle.localPosition; if (gun.model.handL != null) m.hand = gun.model.handL.localPosition; if (gun.model.magazine != null) m.magazine = gun.model.magazine.GetComponentsInChildren<Renderer>(true); }
            m.Clear(normal); if (mods == null || mods.Count == 0 || mounts == null) return; m.tuned = Tuned(normal, mods); gun.data = m.tuned; foreach (ItemData mod in mods) { ModMount at = mounts.Find(mod); if (at != null) m.Show(mod, at); }
        }

        private void Clear(WeaponData normal)
        {
            foreach (GameObject g in models) if (g != null) { g.SetActive(false); Destroy(g); } models.Clear(); foreach (Renderer r in magazine) if (r != null) r.enabled = true;
            if (ownSight != null) ownSight.gameObject.SetActive(true); gun.model.sight.localPosition = sight; gun.model.muzzle.localPosition = muzzle; if (gun.model.handL != null) { gun.model.handL.localPosition = hand; Lower(0f); } gun.data = normal; if (tuned != null) Destroy(tuned); tuned = null;
        }

        private void Show(ItemData mod, ModMount at)
        {
            GameObject prefab = mod.WorldPrefab; Transform shape = prefab != null ? prefab.transform.Find("Model") : null; if (shape == null) return; bool swaps = at.slot == ModSlot.Magazine && gun.model.magazine != null;
            GameObject g = Instantiate(shape.gameObject, transform, false); g.name = mod.id; g.transform.localPosition = at.For(mod); if (at.slot == ModSlot.Sight && (at.lift > 0f || at.narrow > 0f && Wide(mod.id))) Shim(g, at.lift); if (mod.id == "mod_launcher" && gun.model.handL != null) { gun.model.handL.localPosition = hand + Vector3.down * .068f; Lower(.068f); } /* 발사관을 밑에서 받친다 */ g.transform.localRotation = Quaternion.Euler(at.turn); models.Add(g);
            foreach (Renderer r in g.GetComponentsInChildren<Renderer>(true)) r.shadowCastingMode = UnityEngine.Rendering.ShadowCastingMode.Off;
            foreach (Transform t in g.GetComponentsInChildren<Transform>(true)) if (at.slot == ModSlot.Sight && t.name.StartsWith("P_Sight", StringComparison.Ordinal)) gun.model.sight.position = t.position; else if (at.slot == ModSlot.Muzzle && t.name.StartsWith("P_Muzzle", StringComparison.Ordinal)) gun.model.muzzle.position = t.position;
            if (at.slot == ModSlot.Sight && ownSight != null) ownSight.gameObject.SetActive(false); if (!swaps) return; g.transform.SetParent(gun.model.magazine, true); if (Has(mod, ModAxis.Magazine)) foreach (Renderer r in magazine) r.enabled = false; // 장전할 때 함께 빠진다
        }

        /// <summary>물림 턱이 넓은 레일에 맞춰진 조준경.</summary>
        private static bool Wide(string id) => id == "mod_scope2" || id == "mod_scope4" || id == "mod_scope8" || id == "mod_thermal";

        /// <summary>좁은 레일용 받침: 레일 양옆과 물림 턱 사이를 메우는 낮은 쇠 블록. 부착물의 어두운 쇠 자리를 그대로 입힌다.</summary>
        private void Shim(GameObject g, float lift)
        {
            var body = g.GetComponentInChildren<MeshRenderer>(); if (body == null) return; const float Out = .0166f, Low = -.0046f, Top = .0006f, B = .0009f; float z0 = -.042f, z1 = .042f; if (shimMesh == null)
            {
                var v = new List<Vector3>(); var n = new List<Vector3>(); var t = new List<int>(); Vector2[] ring = { new Vector2(-Out + B, Top), new Vector2(Out - B, Top), new Vector2(Out, Top - B), new Vector2(Out, Low + B), new Vector2(Out - B, Low), new Vector2(-Out + B, Low), new Vector2(-Out, Low + B), new Vector2(-Out, Top - B) };
                for (int i = 0; i < 8; i++) { Vector2 a = ring[i], b = ring[(i + 1) % 8], d = (b - a).normalized; var s = new Vector3(-d.y, d.x, 0f); int k = v.Count; v.Add(new Vector3(a.x, a.y, z0)); v.Add(new Vector3(b.x, b.y, z0)); v.Add(new Vector3(b.x, b.y, z1)); v.Add(new Vector3(a.x, a.y, z1)); for (int q = 0; q < 4; q++) n.Add(s); t.AddRange(new[] { k, k + 2, k + 1, k, k + 3, k + 2 }); }
                foreach (float z in new[] { z0, z1 }) { int k = v.Count; for (int i = 0; i < 8; i++) { v.Add(new Vector3(ring[i].x, ring[i].y, z)); n.Add(z < 0f ? Vector3.back : Vector3.forward); } for (int i = 1; i < 7; i++) t.AddRange(z < 0f ? new[] { k, k + i, k + i + 1 } : new[] { k, k + i + 1, k + i }); }
                shimMesh = new Mesh { name = "RailShim" }; shimMesh.SetVertices(v); shimMesh.SetNormals(n); shimMesh.SetTriangles(t, 0);
            }
            var o = new GameObject("RailShim"); o.transform.SetParent(g.transform, false); o.transform.rotation = transform.rotation; if (lift > 0f) { float tall = (lift + .0052f) / .0052f; o.transform.localScale = new Vector3(.86f, tall, .70f); o.transform.localPosition = new Vector3(0f, .0006f * (1f - tall), 0f); } o.AddComponent<MeshFilter>().sharedMesh = shimMesh; var r = o.AddComponent<MeshRenderer>(); if (shimMat == null) { shimMat = new Material(body.sharedMaterial.shader) { name = "RailShim" }; shimMat.SetColor("_BaseColor", new Color(.055f, .057f, .058f)); shimMat.SetFloat("_Metallic", .85f); shimMat.SetFloat("_Smoothness", .42f); } r.sharedMaterial = shimMat; if (lift > 0f) { if (riserMat == null) { riserMat = new Material(shimMat) { name = "Riser" }; riserMat.SetColor("_BaseColor", new Color(.17f, .172f, .165f)); riserMat.SetFloat("_Metallic", .6f); riserMat.SetFloat("_Smoothness", .38f); } r.sharedMaterial = riserMat; }
        }
        private static Mesh shimMesh; private static Material shimMat, riserMat;

        /// <summary>앞손이 쥐는 자리를 아래로 내린다(0 = 제자리).</summary>
        private void Lower(float by) { if (by == lowered || !gun.TryGetComponent(out Handholds h)) return; foreach (Handholds.Hold k in h.holds) if (k.left && k.name == "Fore") k.wrist += Vector3.down * (by - lowered); lowered = by; }
        private float lowered;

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
