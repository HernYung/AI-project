using System.Collections.Generic;
using UnityEngine;

namespace RPG.Weapons
{
    /// <summary>총 뒤 표시창의 잔탄 숫자. 7칸 막대 숫자를 메시로 그린다(글꼴을 쓰지 않는다). 앞뒤: 읽는 사람이 +Z를 본다.</summary>
    [RequireComponent(typeof(MeshFilter), typeof(MeshRenderer))]
    public class SegmentDisplay : MonoBehaviour
    {
        [Tooltip("숫자 높이(m)")] public float height = 0.0066f;
        private const int Max = 3;
        private static readonly byte[] Shape = { 0x3F, 0x06, 0x5B, 0x4F, 0x66, 0x6D, 0x7D, 0x07, 0x7F, 0x6F };
        private Mesh mesh;
        private int shown = -1;
        private readonly List<int> triangles = new List<int>(Max * 7 * 6);

        public void Show(int value, int places)
        {
            value = Mathf.Clamp(value, 0, 999); places = Mathf.Clamp(places, 1, Max); int key = value + places * 1000; if (key == shown && mesh != null) return; shown = key;
            if (mesh == null) Build(places);
            triangles.Clear();
            for (int d = places - 1; d >= 0; d--, value /= 10)
                for (int s = 0; s < 7; s++) if ((Shape[value % 10] >> s & 1) != 0) { int v = (d * 7 + s) * 4; triangles.Add(v); triangles.Add(v + 1); triangles.Add(v + 2); triangles.Add(v); triangles.Add(v + 2); triangles.Add(v + 3); }
            mesh.SetTriangles(triangles, 0, false);
        }

        private void Build(int places)
        {
            float h = height, w = h * 0.5f, t = h * 0.13f, gap = h * 0.28f, left = -(places * w + (places - 1) * gap) / 2f; var v = new Vector3[Max * 28]; var n = new Vector3[v.Length];
            for (int d = 0; d < Max; d++)
            {
                float x = left + d * (w + gap); int k = d * 28; float g = t * 0.25f;
                void Bar(float x0, float y0, float x1, float y1) { v[k++] = new Vector3(x + x0, y0 - h / 2, 0); v[k++] = new Vector3(x + x0, y1 - h / 2, 0); v[k++] = new Vector3(x + x1, y1 - h / 2, 0); v[k++] = new Vector3(x + x1, y0 - h / 2, 0); }
                Bar(t, h - t, w - t, h); Bar(w - t, h / 2 + g, w, h - g); Bar(w - t, g, w, h / 2 - g); Bar(t, 0, w - t, t); Bar(0, g, t, h / 2 - g); Bar(0, h / 2 + g, t, h - g); Bar(t, h / 2 - t / 2, w - t, h / 2 + t / 2);
            }
            for (int i = 0; i < n.Length; i++) n[i] = Vector3.back;
            mesh = new Mesh { name = "Ammo", hideFlags = HideFlags.DontSave }; mesh.vertices = v; mesh.normals = n; mesh.bounds = new Bounds(Vector3.zero, Vector3.one * h * 4f); GetComponent<MeshFilter>().sharedMesh = mesh;
        }

        private void OnDestroy() { if (mesh != null) { if (Application.isPlaying) Destroy(mesh); else DestroyImmediate(mesh); } }
    }
}
