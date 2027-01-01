using UnityEngine;

namespace RPG.Machines
{
    /// <summary>채광기 끝에서 바위까지 닿는 가는 절삭 빛줄기. 차가운 청백색에서, 달아오를수록 주황으로 바뀌어 눈금을 보지 않아도 열이 보인다.</summary>
    public class DrillBeam : MonoBehaviour
    {
        private const int Points = 7; private static readonly int Tint = Shader.PropertyToID("_Color"); private static Material paint;
        private LineRenderer core, glow; private Light lamp; private Transform from; private Vector3 to; private float heat, show; private bool on; private MaterialPropertyBlock block;

        [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.SubsystemRegistration)]
        private static void ClearStatics() => paint = null;

        internal static DrillBeam Make(Transform owner)
        {
            if (paint == null) { paint = new Material(Resources.Load<Shader>("Sky/Glow")) { name = "DrillBeam" }; paint.SetFloat("_Board", 0f); }
            var go = new GameObject("DrillBeam"); go.transform.SetParent(owner, false); var b = go.AddComponent<DrillBeam>(); b.block = new MaterialPropertyBlock(); b.core = Line(go.transform, 0.03f); b.glow = Line(go.transform, 0.13f);
            b.lamp = new GameObject("Lamp").AddComponent<Light>(); b.lamp.transform.SetParent(go.transform, false); b.lamp.type = LightType.Point; b.lamp.range = 2.2f; b.lamp.shadows = LightShadows.None; b.Hide(); return b;
        }

        private static LineRenderer Line(Transform at, float wide)
        {
            var l = new GameObject("Line").AddComponent<LineRenderer>(); l.transform.SetParent(at, false); l.useWorldSpace = true; l.positionCount = Points; l.sharedMaterial = paint; l.shadowCastingMode = UnityEngine.Rendering.ShadowCastingMode.Off; l.widthCurve = new AnimationCurve(new Keyframe(0f, wide * 0.45f), new Keyframe(0.7f, wide * 0.7f), new Keyframe(1f, wide)); l.startColor = l.endColor = Color.white; return l;
        }

        internal void Touch(Transform tip, Vector3 at, float level) { from = tip; to = on ? Vector3.Lerp(to, at, 0.7f) : at; heat = level; on = true; core.enabled = glow.enabled = lamp.enabled = true; }
        internal void Stop() => on = false;
        private void Hide() { show = 0f; core.enabled = glow.enabled = lamp.enabled = false; }
        private void OnDisable() { on = false; if (core != null) Hide(); }

        private void LateUpdate()
        {
            if (!core.enabled) return; show = Mathf.MoveTowards(show, on ? 1f : 0f, Time.deltaTime * (on ? 12f : 7f)); if (show <= 0f || from == null) { Hide(); return; }
            Vector3 a = from.position, way = to - a, side = Vector3.Cross(way, Vector3.up).normalized, up = Vector3.Cross(side, way).normalized; float t = Time.time * 27f;
            for (int i = 0; i < Points; i++)
            {
                float k = i / (Points - 1f), loose = Mathf.Sin(k * Mathf.PI) * (0.012f + 0.02f * heat); Vector3 p = a + way * k + side * ((Mathf.PerlinNoise(t, i * 3.1f) - 0.5f) * 2f * loose) + up * ((Mathf.PerlinNoise(i * 5.7f, t) - 0.5f) * 2f * loose); core.SetPosition(i, p); glow.SetPosition(i, p);
            }
            Color c = Color.Lerp(new Color(0.55f, 0.85f, 1f), new Color(1f, 0.38f, 0.08f), Mathf.InverseLerp(0.35f, 0.95f, heat)); float beat = show * (0.85f + 0.3f * Mathf.PerlinNoise(t, 40f));
            Paint(core, c * (7f * beat)); Paint(glow, c * (1.5f * beat)); lamp.transform.position = to - way.normalized * 0.12f; lamp.color = c; lamp.intensity = 2.2f * beat;
        }

        private void Paint(LineRenderer l, Color c) { block.SetColor(Tint, c); l.SetPropertyBlock(block); }
    }
}
