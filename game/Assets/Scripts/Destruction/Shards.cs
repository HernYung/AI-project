using System.Collections.Generic;
using UnityEngine;

namespace RPG.Destruction
{
    /// <summary>평면을 보로노이 조각으로 나누고, 조각으로 덩어리 메시를 만드는 계산.</summary>
    public static class Shards
    {
        /// <summary>조각 하나. side[i] = i번째 모서리(corners[i] → corners[i+1]) 건너편 조각, 바깥이면 -1.</summary>
        public class Cell { public Vector2 seed, mid; public List<Vector2> corners; public List<int> side; public float area; }

        /// <summary>볼록한 테두리(반시계) 안을 씨앗마다 하나씩 나눈다.</summary>
        public static Cell[] Split(IList<Vector2> outline, IList<Vector2> seeds)
        {
            var cells = new Cell[seeds.Count]; var points = new List<Vector2>(16); var sides = new List<int>(16); var p2 = new List<Vector2>(16); var s2 = new List<int>(16);
            for (int i = 0; i < cells.Length; i++)
            {
                points.Clear(); sides.Clear(); foreach (Vector2 p in outline) { points.Add(p); sides.Add(-1); }
                for (int j = 0; j < cells.Length && points.Count > 2; j++)
                {
                    if (j == i) continue; Vector2 n = seeds[j] - seeds[i], m = (seeds[j] + seeds[i]) * 0.5f; float c = Vector2.Dot(n, m); bool cut = false; foreach (Vector2 p in points) if (Vector2.Dot(n, p) > c + 1e-6f) { cut = true; break; }
                    if (!cut) continue; p2.Clear(); s2.Clear();
                    for (int k = 0; k < points.Count; k++)
                    {
                        Vector2 a = points[k], b = points[(k + 1) % points.Count]; float da = Vector2.Dot(n, a) - c, db = Vector2.Dot(n, b) - c;
                        if (da <= 0f) { p2.Add(a); s2.Add(sides[k]); if (db > 0f) { p2.Add(Vector2.Lerp(a, b, da / (da - db))); s2.Add(j); } }
                        else if (db <= 0f) { p2.Add(Vector2.Lerp(a, b, da / (da - db))); s2.Add(sides[k]); }
                    }
                    (points, p2) = (p2, points); (sides, s2) = (s2, sides);
                }
                var cell = new Cell { seed = seeds[i], corners = new List<Vector2>(points), side = new List<int>(sides) }; Vector2 sum = Vector2.zero;
                for (int k = 0; k < points.Count; k++) { Vector2 a = points[k], b = points[(k + 1) % points.Count]; float x = a.x * b.y - a.y * b.x; cell.area += x * 0.5f; sum += (a + b) * x; }
                cell.mid = cell.area > 1e-5f ? sum / (6f * cell.area) : seeds[i]; cells[i] = cell;
            }
            return cells;
        }

        /// <summary>겉면(0)과 속살(1) 두 재질짜리 메시를 모은다.</summary>
        public class Builder
        {
            private readonly List<Vector3> at = new List<Vector3>(); private readonly List<Vector2> uv = new List<Vector2>(); private readonly List<int>[] tris = { new List<int>(), new List<int>() };
            public bool Empty => at.Count == 0;
            public void Triangle(Vector3 a, Vector3 b, Vector3 c, Vector2 ua, Vector2 ub, Vector2 uc, int skin) { int n = at.Count; at.Add(a); at.Add(b); at.Add(c); uv.Add(ua); uv.Add(ub); uv.Add(uc); tris[skin].Add(n); tris[skin].Add(n + 1); tris[skin].Add(n + 2); }
            public void Clear() { at.Clear(); uv.Clear(); tris[0].Clear(); tris[1].Clear(); }
            public void Fill(Mesh m)
            {
                m.Clear(); m.indexFormat = at.Count > 65000 ? UnityEngine.Rendering.IndexFormat.UInt32 : UnityEngine.Rendering.IndexFormat.UInt16; m.SetVertices(at); m.SetUVs(0, uv); m.subMeshCount = 2; m.SetTriangles(tris[0], 0); m.SetTriangles(tris[1], 1); m.RecalculateNormals(); m.RecalculateTangents(); m.RecalculateBounds();
            }
        }
    }
}
