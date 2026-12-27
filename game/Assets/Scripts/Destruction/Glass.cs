using System;
using System.Collections.Generic;
using RPG.Audio;
using RPG.Effects;
using RPG.Machines;
using RPG.World;
using UnityEngine;

namespace RPG.Destruction
{
    /// <summary>
    /// 총에 맞은 유리(IDEA-0064). 접합 유리(배, 차량)는 거미줄 금이 쌓이고 빠지지 않는다. 강화 유리(건물 창)는 한 번 버티고 통째로 알갱이가 되어 쏟아진다.
    /// 맞은 콜라이더가 상자여도 총알이 지나는 길에 유리가 있으면 유리에 맞은 것으로 본다.
    /// </summary>
    public static class Glass
    {
        private class Skin { public MeshRenderer on; public GlassBank.Entry entry; public float[] hurt; public int[] webs; public bool[] gone; public MeshFilter rest; }
        private const int MostWebs = 60, PaneWebs = 12; private const float TemperedHolds = 45f;
        private static readonly Dictionary<Component, List<Skin>> roots = new Dictionary<Component, List<Skin>>(); private static readonly Queue<GameObject> drawn = new Queue<GameObject>();
        /// <summary>금이 갔다(false) 또는 쏟아졌다(true).</summary>
        public static event Action<Vector3, bool> Struck;

        [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.SubsystemRegistration)] private static void ClearStatics() { roots.Clear(); drawn.Clear(); broken.Clear(); noted = ""; Struck = null; nothing = null; }

        /// <summary>유리에 맞았으면 금이나 파편을 만들고 true.</summary>
        public static bool Hit(in RaycastHit hit, Vector3 dir, float damage)
        {
            GlassBank bank = GlassBank.I; if (bank == null || hit.collider == null || hit.collider is TerrainCollider) return false; Component root = Root(hit.collider); if (root == null) return false;
            if (!roots.TryGetValue(root, out List<Skin> skins)) roots[root] = skins = Gather(root, bank); if (skins.Count == 0) return false;
            Vector3 from = hit.point - dir * 0.5f; Skin best = null; int pane = -1; float near = 1.1f; Vector3 normal = default; var world = new Ray(from, dir);
            foreach (Skin s in skins)
            {
                if (s.on == null || !s.on.gameObject.activeInHierarchy) continue; Bounds b = s.on.bounds; b.Expand(0.1f); if (!b.IntersectRay(world, out float enter) || enter > near) continue; Transform t = s.on.transform; Vector3 o = t.InverseTransformPoint(from), d = t.InverseTransformVector(dir);
                for (int p = 0; p < s.entry.panes.Length; p++) { if (s.gone[p]) continue; GlassBank.Pane g = s.entry.panes[p]; for (int k = 0; k < g.tris.Length; k += 3) if (Cross(o, d, g.at[g.tris[k]], g.at[g.tris[k + 1]], g.at[g.tris[k + 2]], out float at) && at < near) { near = at; best = s; pane = p; normal = t.TransformDirection(Vector3.Cross(g.at[g.tris[k + 1]] - g.at[g.tris[k]], g.at[g.tris[k + 2]] - g.at[g.tris[k]])).normalized; } }
            }
            if (best == null) return false; Vector3 spot = from + dir * near; if (Vector3.Dot(normal, dir) > 0f) normal = -normal; best.hurt[pane] += damage;
            if (best.entry.tempered && best.hurt[pane] >= TemperedHolds) { Burst(best, pane, spot, dir); Note(best, pane); Struck?.Invoke(spot, true); return true; }
            if (best.webs[pane] < PaneWebs) { best.webs[pane]++; Web(best, pane, spot, normal, Mathf.Clamp(damage / 45f, 0.5f, 1.8f), bank.crack); }
            Chip(spot, normal, 7); if (Sound.Ready) Sound.Play("impact/glass", spot, 0.8f, UnityEngine.Random.Range(0.92f, 1.1f)); Struck?.Invoke(spot, false); return true;
        }

        private static Component Root(Component c) { Component r = c.GetComponentInParent<VehicleController>(); if (r == null) r = c.GetComponentInParent<Machine>(); if (r == null) r = c.GetComponentInParent<ShipController>(); if (r == null) r = c.GetComponentInParent<LODGroup>(); return r != null ? r : c.transform.parent != null && c.transform.parent.childCount < 60 ? c.transform.parent : c.transform; }

        private static List<Skin> Gather(Component root, GlassBank bank)
        {
            var list = new List<Skin>(); foreach (MeshFilter f in root.GetComponentsInChildren<MeshFilter>(true)) { GlassBank.Entry e = bank.Find(f.sharedMesh); if (e == null || !f.TryGetComponent(out MeshRenderer r)) continue; int n = e.panes.Length; list.Add(new Skin { on = r, entry = e, hurt = new float[n], webs = new int[n], gone = new bool[n] }); } return list;
        }

        private static bool Cross(Vector3 o, Vector3 d, Vector3 a, Vector3 b, Vector3 c, out float t)
        {
            t = 0f; Vector3 e1 = b - a, e2 = c - a, p = Vector3.Cross(d, e2); float det = Vector3.Dot(e1, p); if (Mathf.Abs(det) < 1e-9f) return false; float inv = 1f / det; Vector3 s = o - a; float u = Vector3.Dot(s, p) * inv; if (u < 0f || u > 1f) return false; Vector3 q = Vector3.Cross(s, e1); float v = Vector3.Dot(d, q) * inv; if (v < 0f || u + v > 1f) return false; t = Vector3.Dot(e2, q) * inv; return t >= 0f;
        }

        /// <summary>맞은 자리에서 뻗는 금과 그 사이를 잇는 고리. 창 밖으로는 뻗지 않는다.</summary>
        private static void Web(Skin s, int pane, Vector3 at, Vector3 n, float k, Material skin)
        {
            if (skin == null) return; Transform t = s.on.transform; GlassBank.Pane g = s.entry.panes[pane]; Vector3 x = Vector3.Cross(n, Mathf.Abs(n.y) > 0.9f ? Vector3.right : Vector3.up).normalized, y = Vector3.Cross(n, x); int rays = UnityEngine.Random.Range(11, 17); const int rings = 5; float size = 0.27f * k * UnityEngine.Random.Range(0.85f, 1.2f);
            var spots = new Vector2[rays, rings + 1]; var last = new int[rays];
            bool Inside(Vector2 p) { Vector3 o = t.InverseTransformPoint(at + x * p.x + y * p.y + n * 0.12f), d = t.InverseTransformVector(-n); for (int i = 0; i < g.tris.Length; i += 3) if (Cross(o, d, g.at[g.tris[i]], g.at[g.tris[i + 1]], g.at[g.tris[i + 2]], out float far) && far < 0.24f) return true; return false; }
            for (int r = 0; r < rays; r++) { float a = (r + UnityEngine.Random.Range(-0.35f, 0.35f)) * Mathf.PI * 2f / rays, reach = size * UnityEngine.Random.Range(0.55f, 1.35f); for (int i = 1; i <= rings; i++) { float u = Mathf.Pow(i / (float)rings, 1.5f) * reach; a += UnityEngine.Random.Range(-0.05f, 0.05f); var p = new Vector2(Mathf.Cos(a), Mathf.Sin(a)) * u; if (!Inside(p)) break; spots[r, i] = p; last[r] = i; } }
            var v = new List<Vector3>(); var c = new List<Color>(); var tri = new List<int>();
            void Line(Vector2 a, Vector2 b, float w, float al, float bl) { Vector2 side = new Vector2(a.y - b.y, b.x - a.x).normalized * w; int m = v.Count; v.Add(a + side); v.Add(a - side); v.Add(b - side * 0.7f); v.Add(b + side * 0.7f); Color ca = new Color(1, 1, 1, al), cb = new Color(1, 1, 1, bl); c.Add(ca); c.Add(ca); c.Add(cb); c.Add(cb); tri.AddRange(new[] { m, m + 1, m + 2, m, m + 2, m + 3 }); }
            for (int r = 0; r < rays; r++)
            {
                for (int i = 1; i <= last[r]; i++) Line(spots[r, i - 1], spots[r, i], 0.0017f * k, 0.95f - i * 0.12f, 0.8f - i * 0.12f); int o = (r + 1) % rays; for (int i = 1; i <= Mathf.Min(last[r], last[o]); i++) if (UnityEngine.Random.value < 0.92f - i * 0.12f) Line(spots[r, i], spots[o, i], 0.0013f * k, 0.8f - i * 0.1f, 0.8f - i * 0.1f);
                if (last[r] > 0 && last[o] > 0) { int m = v.Count; v.Add(Vector3.zero); v.Add(spots[r, 1]); v.Add(spots[o, 1]); c.Add(new Color(1, 1, 1, 0.95f)); c.Add(new Color(1, 1, 1, 0.35f)); c.Add(new Color(1, 1, 1, 0.35f)); tri.AddRange(new[] { m, m + 1, m + 2 }); if (last[r] > 1 && last[o] > 1) { m = v.Count; v.Add(spots[r, 1]); v.Add(spots[r, 2]); v.Add(spots[o, 2]); v.Add(spots[o, 1]); for (int q = 0; q < 4; q++) c.Add(new Color(1, 1, 1, q == 0 || q == 3 ? 0.22f : 0.04f)); tri.AddRange(new[] { m, m + 1, m + 2, m, m + 2, m + 3 }); } }
            }
            var mesh = new Mesh { name = "GlassWeb" }; mesh.SetVertices(v); mesh.SetColors(c); mesh.SetTriangles(tri, 0); mesh.RecalculateBounds(); var go = new GameObject("GlassWeb"); go.transform.SetPositionAndRotation(at + n * 0.004f, Quaternion.LookRotation(Vector3.Cross(x, y), y)); go.transform.SetParent(t, true); go.AddComponent<MeshFilter>().sharedMesh = mesh; var mr = go.AddComponent<MeshRenderer>(); mr.sharedMaterial = skin; mr.shadowCastingMode = UnityEngine.Rendering.ShadowCastingMode.Off; go.AddComponent<OwnMesh>(); drawn.Enqueue(go); while (drawn.Count > MostWebs) { GameObject old = drawn.Dequeue(); if (old != null) UnityEngine.Object.Destroy(old); }
        }

        private static void Chip(Vector3 at, Vector3 n, int count) { FxCore c = FxCore.I; if (c == null || c.Detail(at) <= 0f) return; float floor = FxCore.Floor(at + n * 0.1f); for (int i = c.Some(count, at); i > 0; i--) c.Toss(Piece.Shard, at, (n + UnityEngine.Random.insideUnitSphere * 0.8f) * UnityEngine.Random.Range(0.8f, 3f), UnityEngine.Random.Range(0.004f, 0.012f), 3f, new Color(0.72f, 0.82f, 0.84f), floor, 0f, 0.95f); }

        /// <summary>강화 유리: 창 전체가 한꺼번에 알갱이로 쏟아진다.</summary>
        private static void Burst(Skin s, int pane, Vector3 at, Vector3 dir)
        {
            GlassBank.Pane g = s.entry.panes[pane]; Transform t = s.on.transform; FxCore c = FxCore.I;
            if (c != null && c.Detail(at) > 0f)
            {
                float floor = FxCore.Floor(at - dir * 0.2f), size = g.area; int n = c.Some(Mathf.Clamp(size * 150f, 40f, 170f), at);
                for (int i = 0; i < n; i++) { int k = UnityEngine.Random.Range(0, g.tris.Length / 3) * 3; float a = UnityEngine.Random.value, b = UnityEngine.Random.value; if (a + b > 1f) { a = 1f - a; b = 1f - b; } Vector3 p0 = g.at[g.tris[k]], p = t.TransformPoint(p0 + (g.at[g.tris[k + 1]] - p0) * a + (g.at[g.tris[k + 2]] - p0) * b); float near = Mathf.Clamp01(1f - Vector3.Distance(p, at) / 0.8f); c.Toss(Piece.Shard, p, dir * (0.3f + near * 2.4f) + UnityEngine.Random.insideUnitSphere * (0.35f + near), UnityEngine.Random.Range(0.006f, 0.016f), UnityEngine.Random.Range(6f, 11f), new Color(0.72f, 0.84f, 0.86f), floor, 0f, 0.96f); }
                Fx.Puff(at, dir * 0.4f, 0.3f, 0.9f, new Color(0.85f, 0.9f, 0.92f, 0.35f));
            }
            Empty(s, pane); if (Sound.Ready) Sound.Play("impact/glass_burst", at, 1.2f);
        }

        /// <summary>그 창을 비우고 남은 창만 다시 그린다.</summary>
        private static void Empty(Skin s, int pane)
        {
            s.gone[pane] = true; Transform t = s.on.transform; foreach (Transform w in t) if (w.name == "GlassWeb") UnityEngine.Object.Destroy(w.gameObject);
            Material[] mats = s.on.sharedMaterials; Material glass = s.rest == null ? mats[s.entry.slot] : s.rest.GetComponent<MeshRenderer>().sharedMaterial; if (s.rest == null)
            {
                mats[s.entry.slot] = Nothing(); s.on.sharedMaterials = mats; LODGroup lod = s.on.GetComponentInParent<LODGroup>(); if (lod != null && roots.TryGetValue(Root(s.on), out List<Skin> mates)) foreach (Skin o in mates) if (o != s && o.on != null && o.on.transform.IsChildOf(lod.transform) && o.rest == null && o.entry.panes.Length == s.entry.panes.Length) { Material[] m = o.on.sharedMaterials; m[o.entry.slot] = Nothing(); o.on.sharedMaterials = m; }
                var go = new GameObject("GlassRest"); go.transform.SetParent(t, false); s.rest = go.AddComponent<MeshFilter>(); var r = go.AddComponent<MeshRenderer>(); r.sharedMaterial = glass; r.shadowCastingMode = UnityEngine.Rendering.ShadowCastingMode.Off; go.AddComponent<OwnMesh>(); s.rest.sharedMesh = new Mesh { name = "GlassRest" };
            }
            var at2 = new List<Vector3>(); var tri = new List<int>(); for (int p = 0; p < s.gone.Length; p++) { if (s.gone[p]) continue; int m = at2.Count; at2.AddRange(s.entry.panes[p].at); foreach (int k in s.entry.panes[p].tris) tri.Add(k + m); } Mesh left = s.rest.sharedMesh; left.Clear(); left.SetVertices(at2); left.SetTriangles(tri, 0); left.RecalculateNormals(); left.RecalculateBounds();
        }

        private static Material nothing; private static Material Nothing() { if (nothing == null) { nothing = new Material(GlassBank.I.crack) { name = "NoGlass" }; nothing.SetColor("_BaseColor", Color.clear); nothing.SetColor("_Color", Color.clear); } return nothing; }

        // ---------- 쏟아진 창 기억하기(저장, 함께 하기) ----------
        private static readonly HashSet<string> broken = new HashSet<string>(); private static string noted = "";
        /// <summary>쏟아진 창들. 한 줄에 하나: 창 번호와 물체 자리.</summary>
        public static string Broken => noted;
        private static void Note(Skin s, int pane) { if (broken.Add($"{pane} {RPG.Core.SaveId.PathOf(s.on.transform)}")) noted = string.Join("\n", broken); }
        internal static void Forget() { roots.Clear(); broken.Clear(); noted = ""; }

        /// <summary>적힌 창 가운데 아직 멀쩡한 것을 소리 없이 비운다.</summary>
        internal static void Recall(string text)
        {
            GlassBank bank = GlassBank.I; if (bank == null || string.IsNullOrEmpty(text)) return; var want = new Dictionary<string, List<int>>(); foreach (string line in text.Split('\n')) { int cut = line.IndexOf(' '); if (cut <= 0 || broken.Contains(line) || !int.TryParse(line.Substring(0, cut), out int pane)) continue; string path = line.Substring(cut + 1); if (!want.TryGetValue(path, out List<int> list)) want[path] = list = new List<int>(); list.Add(pane); }
            if (want.Count == 0) return; var names = new HashSet<string>(); foreach (string p in want.Keys) { string n = p.Substring(p.LastIndexOf('/') + 1); int same = n.LastIndexOf('#'); names.Add(n); if (same > 0) names.Add(n.Substring(0, same)); }
            foreach (MeshFilter f in UnityEngine.Object.FindObjectsByType<MeshFilter>(FindObjectsInactive.Include, FindObjectsSortMode.None))
            {
                if (!names.Contains(f.name) || bank.Find(f.sharedMesh) == null || !f.TryGetComponent(out MeshRenderer on) || !want.TryGetValue(RPG.Core.SaveId.PathOf(f.transform), out List<int> panes)) continue;
                Component root = Root(f); if (!roots.TryGetValue(root, out List<Skin> skins)) roots[root] = skins = Gather(root, bank); Skin s = skins.Find(k => k.on == on); if (s == null) continue; foreach (int pane in panes) if (pane >= 0 && pane < s.gone.Length && !s.gone[pane]) { Empty(s, pane); Note(s, pane); }
            }
        }

        /// <summary>그 물체에 남은 창 수(점검용).</summary>
        public static int Left(Component root) { if (!roots.TryGetValue(root, out List<Skin> s)) return -1; int n = 0; foreach (Skin k in s) foreach (bool g in k.gone) if (!g) n++; return n; }
    }

    /// <summary>실행 중에 만든 메시를 물체와 함께 없앤다.</summary>
    public class OwnMesh : MonoBehaviour { private void OnDestroy() { if (TryGetComponent(out MeshFilter f) && f.sharedMesh != null) Destroy(f.sharedMesh); } }
}
