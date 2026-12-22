using UnityEngine;

namespace RPG.Weapons
{
    /// <summary>임시 화면 표시(IMGUI): 퍼짐만큼 벌어지는 조준선, 잔탄, 수류탄, 조준경, 연막에 잠긴 눈. 글자는 값이 바뀔 때만 새로 만든다.</summary>
    [RequireComponent(typeof(WeaponArsenal))]
    public class WeaponHud : MonoBehaviour
    {
        private WeaponArsenal arsenal;
        private Texture2D scope;
        private GUIStyle big, small;
        private float styledFor;
        private string ammoText = "", nameText = "", tossText = "";
        private int ammoKey = -1, tossKey = -1;
        private WeaponData shown;

        private void Awake() { useGUILayout = false; arsenal = GetComponent<WeaponArsenal>(); scope = MakeScope(512); }
        private void OnDestroy() => Destroy(scope);

        private void LateUpdate()
        {
            Gun g = arsenal.Current; if (g == null) return; int reserve = arsenal.Ammo(g.data.ammo), key = g.Rounds * 100000 + reserve * 2 + (g.Reloading ? 1 : 0);
            if (key != ammoKey || shown != g.data) { ammoKey = key; shown = g.data; ammoText = g.Reloading ? $"장전 중 / {reserve}" : $"{g.Rounds} / {reserve}"; nameText = $"[{g.data.slot}] {g.data.displayName}"; }
            int toss = arsenal.GrenadeIndex * 1000 + arsenal.GrenadeCount; if (toss != tossKey) { tossKey = toss; tossText = arsenal.Grenade == null ? "" : $"[G] {arsenal.Grenade.displayName} x{arsenal.GrenadeCount}   [T] 종류"; }
        }

        private void OnGUI()
        {
            if (Event.current.type != EventType.Repaint) return; Gun g = arsenal.Current; float w = Screen.width, h = Screen.height, cx = w / 2, cy = h / 2; Color old = GUI.color;
            float haze = AreaZones.I != null ? AreaZones.I.Density(arsenal.View.Eye.position) : 0f; if (haze > 0f) Fill(new Rect(0, 0, w, h), new Color(0.62f, 0.63f, 0.63f, haze * 0.9f));
            if (g != null)
            {
                float s = arsenal.View.Scope;
                if (s > 0f)
                {
                    float r = h * 0.98f; GUI.color = new Color(1, 1, 1, s); GUI.DrawTexture(new Rect(cx - r / 2, cy - r / 2, r, r), scope); Color black = new Color(0, 0, 0, s);
                    Fill(new Rect(0, 0, cx - r / 2, h), black); Fill(new Rect(cx + r / 2, 0, w - cx - r / 2, h), black); Fill(new Rect(0, 0, w, cy - r / 2), black); Fill(new Rect(0, cy + r / 2, w, h - cy - r / 2), black);
                }
                else if (arsenal.View.Aiming < 0.6f)
                {
                    float gap = Mathf.Tan(g.Spread(arsenal.View.Aiming) * 0.5f * Mathf.Deg2Rad + g.data.pelletSpread * 0.5f * Mathf.Deg2Rad) / Mathf.Tan(35f * Mathf.Deg2Rad) * cy + 4f; var c = new Color(0.85f, 0.95f, 1f, 0.75f * (1f - arsenal.View.Aiming / 0.6f)); const float L = 9f;
                    Fill(new Rect(cx - gap - L, cy - 1, L, 2), c); Fill(new Rect(cx + gap, cy - 1, L, 2), c); Fill(new Rect(cx - 1, cy - gap - L, 2, L), c); Fill(new Rect(cx - 1, cy + gap, 2, L), c);
                }
                if (styledFor != h) { styledFor = h; big = small = null; } // 창 크기가 바뀌면 글자도 다시
                big ??= new GUIStyle(GUI.skin.label) { alignment = TextAnchor.LowerRight, fontSize = Mathf.RoundToInt(h * 0.045f) }; small ??= new GUIStyle(big) { fontSize = Mathf.RoundToInt(h * 0.022f) };
                Text(new Rect(w - 620, h - 90, 590, 60), ammoText, big); Text(new Rect(w - 620, h - 128, 590, 40), nameText, small); Text(new Rect(w - 620, h - 42, 590, 34), tossText, small);
            }
            GUI.color = old;
        }

        private static void Fill(Rect r, Color c) { GUI.color = c; GUI.DrawTexture(r, Texture2D.whiteTexture); }
        private static void Text(Rect r, string s, GUIStyle style) { GUI.color = new Color(0, 0, 0, 0.7f); GUI.Label(new Rect(r.x + 2, r.y + 2, r.width, r.height), s, style); GUI.color = new Color(0.85f, 0.95f, 1f, 0.95f); GUI.Label(r, s, style); }

        /// <summary>조준경: 둥근 구멍 밖은 검고, 가는 십자선과 거리 눈금이 있다.</summary>
        private static Texture2D MakeScope(int n)
        {
            var t = new Texture2D(n, n, TextureFormat.RGBA32, false) { wrapMode = TextureWrapMode.Clamp, hideFlags = HideFlags.DontSave }; var px = new Color32[n * n]; float c = (n - 1) / 2f;
            for (int y = 0; y < n; y++) for (int x = 0; x < n; x++)
            {
                float dx = Mathf.Abs(x - c), dy = Mathf.Abs(y - c), r = Mathf.Sqrt(dx * dx + dy * dy) / c; float dark = Mathf.SmoothStep(0f, 1f, Mathf.InverseLerp(0.88f, 0.97f, r));
                bool cross = (dx < 0.8f && dy > 5f || dy < 0.8f && dx > 5f) && r < 0.95f, thick = (dx < 2.5f || dy < 2.5f) && r > 0.55f && r < 0.95f, tick = y < c && dx < 9f && dy > 10f && dy % 28f < 1.2f && r < 0.5f, dot = r < 0.006f;
                px[y * n + x] = dot ? new Color32(150, 214, 255, 255) : cross || thick || tick ? new Color32(8, 10, 10, 230) : new Color32(0, 0, 0, (byte)(255 * dark));
            }
            t.SetPixels32(px); t.Apply(false, true); return t;
        }
    }
}
