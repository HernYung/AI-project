using RPG.Creatures;
using RPG.Effects;
using UnityEngine;

namespace RPG.Weapons
{
    /// <summary>무기 쪽에서 부르는 효과 창구. 그리는 일은 RPG.Effects(Fx, FxCore)가 하고, 여기서는 무기 자료를 효과에 맞는 값으로 옮긴다. 피해 숫자만 직접 돌려쓴다.</summary>
    public class WeaponFx : MonoBehaviour
    {
        public static WeaponFx I { get; private set; }

        [Tooltip("이제 쓰지 않는다(프리팹 연결을 깨지 않으려고 남긴다)")] public Material glow, fire, puff, beam;

        public static readonly Color32 Coil = new Color32(150, 214, 255, 255), Hot = new Color32(255, 196, 120, 255), Fire = new Color32(255, 140, 50, 255), Red = new Color32(255, 60, 40, 255),
            Gas = new Color32(150, 178, 60, 120), Screen = new Color32(188, 192, 192, 235), Soot = new Color32(48, 45, 42, 130), Dust = new Color32(142, 132, 118, 110);

        private struct Number { public TextMesh text; public Transform t; public float born; public Color color; }
        private readonly Number[] numbers = new Number[40];
        private int nextNumber;
        private Transform eye;
        private static readonly string[] digits = new string[1000];

        private void Awake()
        {
            I = this; Font font = Resources.GetBuiltinResource<Font>("LegacyRuntime.ttf");
            for (int i = 0; i < numbers.Length; i++)
            {
                var text = new GameObject("Number").AddComponent<TextMesh>(); text.transform.SetParent(transform, false); text.font = font; text.GetComponent<MeshRenderer>().sharedMaterial = font.material; text.anchor = TextAnchor.MiddleCenter; text.fontSize = 48; text.characterSize = 0.1f;
                text.gameObject.SetActive(false); numbers[i].text = text; numbers[i].t = text.transform;
            }
        }

        /// <summary>화면 색을 빛 세기로. 빛나는 것은 조금 밝혀 번지게 한다.</summary>
        private static Color Lit(Color32 c) { Color k = ((Color)c).linear * 1.8f; k.a = c.a / 255f; return k; }

        // ---------- 기본 조각 ----------
        public void Flash(Vector3 at, float size, float life, Color32 color) => Fx.Flash(at, size, life, Lit(color));
        public void Flame(Vector3 at, Vector3 velocity, float size, float life) => Fx.Flame(at, velocity, size, life);
        public void Puff(Vector3 at, Vector3 velocity, float size, float life, Color32 color) => Fx.Puff(at, velocity, size, life, ((Color)color).linear);
        public void Sparks(Vector3 at, Vector3 around, int count, float speed, Color32 color) => Fx.Sparks(at, around, count, speed, Lit(color));
        public void Glow(Vector3 at, float range, float power, float life, Color color) => Fx.Shine(at, range, power, life, color);

        // ---------- 무기 ----------
        /// <summary>총구 섬광과 코일 빛 튐.</summary>
        public void Muzzle(Transform muzzle, WeaponData data)
        {
            Vector3 at = muzzle.position, f = muzzle.forward; if (data.shot == ShotKind.Flame) { Glow(at + f, 6f, 5f, 0.12f, Fire); return; } Fx.Muzzle(at, f, Mathf.Lerp(0.35f, 1f, data.loudness), data.shot == ShotKind.Launch);
        }

        /// <summary>로켓 발사기 뒤로 뿜는 바람.</summary>
        public void Backblast(Vector3 at, Vector3 back) => Fx.Backblast(at, back);
        public void Tracer(Vector3 from, Vector3 to, WeaponData data) => Fx.Tracer(from, to, data.mode == FireMode.Charge, data.loudness < 0.4f, data.shot == ShotKind.Launch);

        /// <summary>탄착. 맞은 면을 짧게 되짚어 재질을 알아낸다. 살아 있는 몸의 피와 껍질은 Creature가 낸다(갑옷·피 색을 안다).</summary>
        public void Impact(Vector3 at, Vector3 normal, float damage)
        {
            Collider on = Physics.Raycast(at + normal * 0.1f, -normal, out RaycastHit h, 0.25f, ~0, QueryTriggerInteraction.Ignore) ? h.collider : null; if (on != null && on.GetComponentInParent<Creature>() != null) return; Fx.Impact(at, normal, Surfaces.Of(on), Mathf.Clamp(damage / 40f, 0.6f, 2f), on);
        }

        /// <summary>충전 중 총구에 모이는 빛.</summary>
        public void Charging(Vector3 at, float amount) => Fx.Charging(at, amount);
        /// <summary>화염 방사기 한 번 뿜기.</summary>
        public void FlameJet(Vector3 at, Vector3 dir, float range) => Fx.FlameJet(at, dir, range);
        /// <summary>꺾이는 전기 줄기.</summary>
        public void Arc(Vector3 from, Vector3 to) => Fx.Arc(from, to);
        public void Explosion(Vector3 at, float radius, Payload payload) => Fx.Explosion(at, radius, payload);

        /// <summary>피해 숫자. 떠오르며 사라진다.</summary>
        public void ShowNumber(Vector3 at, float amount, DamageType type)
        {
            int v = Mathf.Clamp(Mathf.RoundToInt(amount), 0, digits.Length - 1); ref Number n = ref numbers[nextNumber]; nextNumber = (nextNumber + 1) % numbers.Length;
            n.color = type == DamageType.Fire ? (Color)Fire : type == DamageType.Poison ? new Color(0.7f, 0.95f, 0.3f) : type == DamageType.Shock ? (Color)Coil : type == DamageType.Blast ? new Color(1f, 0.8f, 0.3f) : Color.white;
            n.text.text = digits[v] ??= v.ToString(); n.text.color = n.color; n.born = Time.time; n.t.position = at + Random.insideUnitSphere * 0.2f + Vector3.up * 0.2f; n.text.gameObject.SetActive(true);
        }

        private void LateUpdate()
        {
            float now = Time.time;
            if (eye == null) { Camera cam = Camera.main; if (cam == null) return; eye = cam.transform; }
            for (int i = 0; i < numbers.Length; i++)
            {
                ref Number n = ref numbers[i]; if (!n.text.gameObject.activeSelf) continue; float t = now - n.born; if (t > 1f) { n.text.gameObject.SetActive(false); continue; }
                n.t.position += Vector3.up * (Time.deltaTime * 0.7f); n.t.rotation = eye.rotation; n.t.localScale = Vector3.one * (Mathf.Clamp(Vector3.Distance(eye.position, n.t.position), 2f, 200f) * 0.055f); n.color.a = Mathf.Clamp01((1f - t) * 2f); n.text.color = n.color;
            }
        }
    }
}
