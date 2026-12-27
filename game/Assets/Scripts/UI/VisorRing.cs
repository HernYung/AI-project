using UnityEngine;
using UnityEngine.UIElements;

namespace RPG.UI
{
    /// <summary>유리에 맺힌 둥근 눈금. 이어진 선(체력)이거나 낱낱의 금(탄약)이다.</summary>
    public sealed class VisorRing : VisualElement
    {
        private readonly float from, to, thick; private readonly bool flip;
        private int marks, lit = -1; private float fill = -1f; private bool warn;

        /// <summary>각은 도, 오른쪽이 0이고 아래로 돈다. flip이면 to 쪽부터 찬다.</summary>
        public VisorRing(VisualElement parent, string css, float from, float to, float thick, bool flip = false)
        {
            this.from = from; this.to = to; this.thick = thick; this.flip = flip; AddToClassList(css); pickingMode = PickingMode.Ignore; generateVisualContent += Draw; parent.Add(this);
        }

        public void Line(float t, bool alarm) { t = Mathf.Round(Mathf.Clamp01(t) * 200f) / 200f; if (t == fill && alarm == warn && marks == 0) return; marks = 0; fill = t; warn = alarm; MarkDirtyRepaint(); }
        /// <summary>금 count개 가운데 on개가 밝다. 많으면 예순 개로 줄여 보인다.</summary>
        public void Marks(int on, int count, bool alarm)
        {
            int n = Mathf.Clamp(count, 1, 60), l = count > 60 ? Mathf.CeilToInt(on * 60f / count) : Mathf.Clamp(on, 0, n); if (n == marks && l == lit && alarm == warn) return; marks = n; lit = l; warn = alarm; MarkDirtyRepaint();
        }

        private void Draw(MeshGenerationContext c)
        {
            Painter2D p = c.painter2D; Rect box = contentRect; Vector2 mid = box.center; float r = Mathf.Min(box.width, box.height) * 0.5f - thick; Color on = warn ? new Color(1f, 0.66f, 0.32f) : new Color(0.93f, 0.965f, 0.985f), off = new Color(on.r, on.g, on.b, 0.22f), shade = new Color(0f, 0f, 0f, 0.35f); p.lineCap = LineCap.Round;
            if (marks == 0)
            {
                void Arc(float a, float b, float w, Color k) { if (b - a < 0.5f) return; p.lineWidth = w; p.strokeColor = k; p.BeginPath(); p.Arc(mid, r, a, b); p.Stroke(); }
                float cut = Mathf.Lerp(from, to, Mathf.Max(0f, fill)); Arc(from, to, thick * 0.4f, off); Arc(from, cut, thick + 2f, shade); Arc(from, cut, thick, on); return;
            }
            p.lineCap = LineCap.Butt; float step = (to - from) / marks; p.lineWidth = Mathf.Clamp(r * step * Mathf.Deg2Rad * 0.5f, 1.4f, 4f);
            for (int pass = 0; pass < 2; pass++)
            {
                p.strokeColor = pass == 0 ? off : on; p.BeginPath();
                for (int i = 0; i < marks; i++) { if ((flip ? marks - 1 - i : i) < lit != (pass == 1)) continue; float a = (from + (i + 0.5f) * step) * Mathf.Deg2Rad; var d = new Vector2(Mathf.Cos(a), Mathf.Sin(a)); p.MoveTo(mid + d * (r - thick)); p.LineTo(mid + d * (r + thick)); } p.Stroke();
            }
        }
    }
}
