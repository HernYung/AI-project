using UnityEngine;
using UnityEngine.UIElements;

namespace RPG.UI
{
    /// <summary>나침반의 휜 눈금. 3도마다 짧은 금, 45도마다 긴 금.</summary>
    public sealed class VisorScale : VisualElement
    {
        private readonly float half, perDegree; private float yaw = float.NaN;
        public VisorScale(VisualElement parent, float half, float perDegree) { this.half = half; this.perDegree = perDegree; AddToClassList("full"); pickingMode = PickingMode.Ignore; generateVisualContent += Draw; parent.Add(this); }
        public void Turn(float to) { yaw = to; MarkDirtyRepaint(); }
        /// <summary>유리가 휜 만큼 가장자리가 내려온다.</summary>
        public static float Bow(float x) => x * x / 7000f;

        private void Draw(MeshGenerationContext c)
        {
            if (float.IsNaN(yaw)) return; Painter2D p = c.painter2D; float mid = contentRect.width * 0.5f; p.lineCap = LineCap.Butt;
            for (int k = Mathf.CeilToInt((yaw - half) / 3f); k * 3f <= yaw + half; k++)
            {
                float off = k * 3f - yaw, x = off * perDegree, y = 30f + Bow(x), fade = Mathf.Clamp01((half - Mathf.Abs(off)) / 18f); bool main = k % 15 == 0; float tall = main ? 15f : k % 5 == 0 ? 11f : 6f;
                p.lineWidth = main ? 2f : 1.4f; p.strokeColor = new Color(0.93f, 0.965f, 0.985f, fade * (main ? 0.95f : 0.6f)); p.BeginPath(); p.MoveTo(new Vector2(mid + x, y)); p.LineTo(new Vector2(mid + x, y + tall)); p.Stroke();
            }
        }
    }
}
