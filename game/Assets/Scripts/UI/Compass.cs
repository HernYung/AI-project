using System.Collections.Generic;
using UnityEngine;
using UnityEngine.UIElements;

namespace RPG.UI
{
    /// <summary>화면 위의 나침반 띠. +Z가 북쪽이다. 명소와 목표를 방향에 맞춰 놓고, 바라보는 쪽에 있으면 이름과 거리를 보여 준다. Hud가 프레임마다 Turn을 부른다.</summary>
    public class Compass
    {
        private const float PerDegree = 4.2f, Half = 78f, Near = 7f;
        private static readonly string[] Names = { "북", "북동", "동", "남동", "남", "남서", "서", "북서" };

        private class Pin { public string id, name; public Transform follow; public Vector3 at; public bool goal; public VisualElement icon; public int meters = -1; }

        private readonly VisualElement band, pins;
        private readonly VisualElement[] ticks = new VisualElement[8];
        private readonly Label caption;
        private readonly List<Pin> list = new List<Pin>();
        private float shownYaw = float.NaN, nextText;
        private Pin named;
        private readonly VisorScale scale;

        public readonly VisualElement root;
        public int Count => list.Count;
        public string Caption => caption.text;

        public Compass(VisualElement parent)
        {
            root = Ui.Box(parent, "compass"); band = Ui.Box(root, "compass-band"); scale = new VisorScale(root, Half, PerDegree); pins = Ui.Box(root, "compass-pins"); Ui.Box(root, "compass-mid"); caption = Ui.Text(root, "", "compass-caption");
            for (int i = 0; i < ticks.Length; i++) ticks[i] = Ui.Text(band, Names[i], i % 2 == 0 ? "compass-name main" : "compass-name");
        }

        public void Set(string id, Transform follow, Vector3 at, string name, bool goal)
        {
            Pin p = list.Find(x => x.id == id); if (p == null) { p = new Pin { id = id, icon = Ui.Box(pins, "pin") }; list.Add(p); }
            p.follow = follow; p.at = at; p.name = name; p.goal = goal; p.meters = -1; p.icon.EnableInClassList("goal", goal); if (goal) p.icon.BringToFront(); shownYaw = float.NaN;
        }
        /// <summary>찍힌 것을 하나씩 준다(지도 창).</summary>
        public void Each(System.Action<Vector3, string, bool> show) { foreach (Pin p in list) if (ReferenceEquals(p.follow, null) || p.follow != null) show(ReferenceEquals(p.follow, null) ? p.at : p.follow.position, p.name, p.goal); }
        public void Remove(string id) { int i = list.FindIndex(x => x.id == id); if (i >= 0) RemoveAt(i); }
        private void RemoveAt(int i) { if (named == list[i]) { named = null; Name(""); } list[i].icon.RemoveFromHierarchy(); list.RemoveAt(i); }
        private void Name(string t) { caption.text = t; caption.EnableInClassList("on", t.Length > 0); } // 글이 있을 때만 뒤에 어둠을 깐다
        public void Clear() { for (int i = list.Count - 1; i >= 0; i--) RemoveAt(i); }

        public void Turn(Vector3 eye, float yaw)
        {
            if (float.IsNaN(shownYaw) || Mathf.Abs(Mathf.DeltaAngle(shownYaw, yaw)) > 0.05f) { shownYaw = yaw; for (int i = 0; i < ticks.Length; i++) Place(ticks[i], Mathf.DeltaAngle(yaw, i * 45f), false); scale.Turn(yaw); }
            Pin best = null; float bestOff = Near;
            for (int i = list.Count - 1; i >= 0; i--)
            {
                Pin p = list[i]; if (!ReferenceEquals(p.follow, null)) { if (p.follow == null) { RemoveAt(i); continue; } p.at = p.follow.position; } // 따라가던 것이 사라졌다
                Vector3 to = p.at - eye; float off = Mathf.DeltaAngle(yaw, Mathf.Atan2(to.x, to.z) * Mathf.Rad2Deg); Place(p.icon, off, p.goal); if (Mathf.Abs(off) < bestOff - (p.goal ? 0f : 2f)) { bestOff = Mathf.Abs(off); best = p; }
            }
            if (best == null) { if (named != null) { named = null; Name(""); } return; }
            float now = Time.unscaledTime; if (best == named && now < nextText) return; nextText = now + 0.25f;
            float d = Vector3.Distance(best.at, eye); int m = d < 100f ? Mathf.RoundToInt(d) : Mathf.RoundToInt(d / 10f) * 10; if (best == named && m == best.meters) return;
            named = best; best.meters = m; Name(m >= 1000 ? $"{best.name}  {m / 1000f:F1}km" : $"{best.name}  {m}m");
        }

        /// <summary>띠 위의 자리. 밖으로 나가면 숨기고, 목표는 끝에 붙여 둔다.</summary>
        private static void Place(VisualElement e, float off, bool keep)
        {
            float a = Mathf.Abs(off); if (a > Half && !keep) { e.style.opacity = 0f; return; }
            e.style.translate = new Translate(Mathf.Clamp(off, -Half, Half) * PerDegree, VisorScale.Bow(Mathf.Clamp(off, -Half, Half) * PerDegree)); e.style.opacity = keep ? a > Half ? 0.6f : 1f : Mathf.Clamp01((Half - a) / 18f);
        }
    }
}
