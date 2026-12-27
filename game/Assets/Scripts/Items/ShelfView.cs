using System;
using System.Collections.Generic;
using UnityEngine;

namespace RPG.Items
{
    /// <summary>창고에 든 것을 칸에 실제 모델로 늘어놓는다. 꺼내면 사라지고 넣으면 나타난다. 칸에 안 들어가는 큰 것은 창에만 보인다.</summary>
    [RequireComponent(typeof(Storage))]
    public class ShelfView : MonoBehaviour
    {
        [Serializable] public struct Slot { public Vector3 at, size; }
        [Tooltip("칸 (holder 기준 바닥 가운데, 크기 m)")] public Slot[] slots = Array.Empty<Slot>();
        public Transform holder;
        [Tooltip("열렸을 때만 켜는 충돌체. 안쪽을 바라볼 수 있게 한다")] public Collider mouth;

        private Storage box; private readonly List<GameObject> shown = new List<GameObject>(); private bool on, dirty = true, heard;
        /// <summary>지금 보이는 물건 수.</summary>
        public int Shown => shown.Count;
        private static readonly Quaternion[] Turns = { Quaternion.identity, Quaternion.Euler(0, 90, 0), Quaternion.Euler(90, 0, 0), Quaternion.Euler(0, 0, 90), Quaternion.Euler(90, 90, 0), Quaternion.Euler(0, 90, 90) };

        public void Show(bool open)
        {
            on = open; if (mouth != null) mouth.enabled = open; if (box == null) box = GetComponent<Storage>(); if (open && !heard) { heard = true; box.Store.Changed += Mark; }
            if (open && dirty) Lay(); foreach (GameObject g in shown) if (g != null) g.SetActive(open);
        }
        private void Mark() { dirty = true; if (on) Lay(); }
        private void OnDestroy() { if (heard) box.Store.Changed -= Mark; }

        private void Lay()
        {
            dirty = false; foreach (GameObject g in shown) if (g != null) Destroy(g); shown.Clear(); var full = new bool[slots.Length];
            var order = new List<Stack>(box.Store.stacks); order.Sort((a, b) => Bulk(b).CompareTo(Bulk(a))); // 큰 것부터 놓는다
            foreach (Stack s in order) { GameObject prefab = s.item != null ? s.item.WorldPrefab : null; if (prefab == null) continue; for (int n = Mathf.Min(s.count, slots.Length); n > 0; n--) if (!Place(prefab, full)) break; }
        }

        private static float Bulk(Stack s) => s.item != null ? s.item.size.x * s.item.size.y * s.item.size.z : 0f;

        private bool Place(GameObject prefab, bool[] full)
        {
            Bounds b = Size(prefab); // 칸 하나에 들어가면 하나, 아니면 옆 칸까지 둘을 쓴다
            for (int wide = 1; wide <= 2; wide++)
                for (int i = 0; i + wide <= slots.Length; i++)
                {
                    if (full[i] || wide == 2 && (full[i + 1] || Mathf.Abs(slots[i].at.y - slots[i + 1].at.y) > 0.001f || Mathf.Abs(slots[i].at.z - slots[i + 1].at.z) > 0.001f)) continue;
                    Slot a = slots[i]; if (wide == 2) { a.size.x += Mathf.Abs(slots[i + 1].at.x - a.at.x); a.at = (a.at + slots[i + 1].at) * 0.5f; }
                    foreach (Quaternion turn in Turns)
                    {
                        Vector3 e = turn * b.size; e = new Vector3(Mathf.Abs(e.x), Mathf.Abs(e.y), Mathf.Abs(e.z)); if (e.x > a.size.x * 1.04f || e.y > a.size.y || e.z > a.size.z * 1.04f) continue;
                        for (int k = 0; k < wide; k++) full[i + k] = true; var root = new GameObject("Shown " + prefab.name).transform; root.SetParent(holder, false); int r = (i * 7 + prefab.name.Length) % 5 - 2;
                        Quaternion q = Quaternion.Euler(0, r * 2f, 0) * turn; root.localRotation = q; root.localPosition = a.at + Vector3.up * (e.y * 0.5f + 0.002f) - q * b.center; Copy(prefab, root); shown.Add(root.gameObject); return true;
                    }
                }
            return false;
        }

        /// <summary>물건 프리팹에서 가장 자세한 그림만 가져온다. 집기나 물리는 없다.</summary>
        private static IEnumerable<MeshRenderer> Skins(GameObject prefab)
        {
            var lod = prefab.GetComponentInChildren<LODGroup>(true); if (lod != null) { foreach (Renderer r in lod.GetLODs()[0].renderers) if (r is MeshRenderer m) yield return m; }
            else foreach (MeshRenderer m in prefab.GetComponentsInChildren<MeshRenderer>(true)) if (m.enabled) yield return m;
        }
        private static Bounds Size(GameObject prefab)
        {
            Matrix4x4 inv = prefab.transform.worldToLocalMatrix; Bounds b = default; bool any = false;
            foreach (MeshRenderer m in Skins(prefab))
            {
                if (!m.TryGetComponent(out MeshFilter f) || f.sharedMesh == null) continue; Matrix4x4 k = inv * m.transform.localToWorldMatrix; Bounds o = f.sharedMesh.bounds;
                for (int i = 0; i < 8; i++) { Vector3 p = k.MultiplyPoint3x4(o.center + Vector3.Scale(o.extents, new Vector3((i & 1) * 2 - 1, (i >> 1 & 1) * 2 - 1, (i >> 2 & 1) * 2 - 1))); if (any) b.Encapsulate(p); else { b = new Bounds(p, Vector3.zero); any = true; } }
            }
            return b;
        }
        private static void Copy(GameObject prefab, Transform root)
        {
            Matrix4x4 inv = prefab.transform.worldToLocalMatrix;
            foreach (MeshRenderer m in Skins(prefab))
            {
                if (!m.TryGetComponent(out MeshFilter f) || f.sharedMesh == null) continue; Matrix4x4 k = inv * m.transform.localToWorldMatrix; var g = new GameObject(m.name); g.transform.SetParent(root, false); g.transform.localPosition = k.GetPosition(); g.transform.localRotation = k.rotation; g.transform.localScale = k.lossyScale;
                g.AddComponent<MeshFilter>().sharedMesh = f.sharedMesh; var r = g.AddComponent<MeshRenderer>(); r.sharedMaterials = m.sharedMaterials; r.shadowCastingMode = UnityEngine.Rendering.ShadowCastingMode.Off;
            }
        }
    }
}
