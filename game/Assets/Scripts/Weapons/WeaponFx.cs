using System.Collections.Generic;
using UnityEngine;
using UnityEngine.Rendering;

namespace RPG.Weapons
{
    /// <summary>
    /// 무기 효과 전부. 종류마다 파티클 시스템 하나를 코드로 만들어 두고 Emit으로만 뿌린다. 줄(궤적, 전기), 불빛, 피해 숫자는 정해진 개수를 돌려쓴다.
    /// 재질은 WeaponAssembler가 만든 URP Particles/Unlit 재질을 물려받는다.
    /// </summary>
    public class WeaponFx : MonoBehaviour
    {
        public static WeaponFx I { get; private set; }

        [Tooltip("더하기 섞기, 둥근 빛")] public Material glow;
        [Tooltip("더하기 섞기, 불꽃 덩어리")] public Material fire;
        [Tooltip("투명 섞기, 연기 덩어리")] public Material puff;
        [Tooltip("더하기 섞기, 길이 방향으로 고른 줄")] public Material beam;

        public static readonly Color32 Coil = new Color32(150, 214, 255, 255), Hot = new Color32(255, 196, 120, 255), Fire = new Color32(255, 140, 50, 255), Red = new Color32(255, 60, 40, 255),
            Gas = new Color32(150, 178, 60, 120), Screen = new Color32(188, 192, 192, 235), Soot = new Color32(48, 45, 42, 130), Dust = new Color32(142, 132, 118, 110);

        private ParticleSystem flashes, sparks, flames, puffs;

        private struct Streak { public LineRenderer line; public float born, life; public Color color; }
        private struct Lamp { public Light light; public float born, life, power; }
        private struct Number { public TextMesh text; public Transform t; public float born; public Color color; }
        private readonly Streak[] streaks = new Streak[96];
        private readonly Lamp[] lamps = new Lamp[8];
        private readonly Number[] numbers = new Number[40];
        private int nextStreak, nextLamp, nextNumber;
        private Transform eye;
        private static readonly string[] digits = new string[1000];

        private void Awake()
        {
            I = this;
            flashes = Make("Flash", glow, 256, ParticleSystemRenderMode.Billboard, Fade(1f, 1f, 0f), AnimationCurve.EaseInOut(0, 1f, 1, 0.6f), 0f, 0f);
            sparks = Make("Sparks", glow, 1500, ParticleSystemRenderMode.Stretch, Fade(1f, 0.9f, 0f), AnimationCurve.Linear(0, 1f, 1, 0.3f), 0.9f, 1.5f);
            var hot = new Gradient(); hot.SetKeys(new[] { new GradientColorKey(new Color(1f, 0.92f, 0.75f), 0f), new GradientColorKey(new Color(1f, 0.55f, 0.2f), 0.35f), new GradientColorKey(new Color(0.6f, 0.12f, 0.03f), 1f) }, new[] { new GradientAlphaKey(0f, 0f), new GradientAlphaKey(0.85f, 0.12f), new GradientAlphaKey(0f, 1f) });
            flames = Make("Flames", fire, 1500, ParticleSystemRenderMode.Billboard, hot, AnimationCurve.EaseInOut(0, 0.45f, 1, 1.35f), -0.12f, 2.2f);
            puffs = Make("Puffs", puff, 2000, ParticleSystemRenderMode.Billboard, Fade(0f, 1f, 0f), AnimationCurve.EaseInOut(0, 0.45f, 1, 1.3f), 0f, 1.6f);

            for (int i = 0; i < streaks.Length; i++)
            {
                var line = new GameObject("Streak").AddComponent<LineRenderer>(); line.transform.SetParent(transform, false); line.sharedMaterial = beam; line.useWorldSpace = true; line.textureMode = LineTextureMode.Stretch; line.alignment = LineAlignment.View;
                line.shadowCastingMode = ShadowCastingMode.Off; line.receiveShadows = false; line.enabled = false; streaks[i].line = line;
            }
            for (int i = 0; i < lamps.Length; i++)
            {
                var l = new GameObject("Lamp").AddComponent<Light>(); l.transform.SetParent(transform, false); l.type = LightType.Point; l.shadows = LightShadows.None; l.enabled = false; lamps[i].light = l;
            }
            Font font = Resources.GetBuiltinResource<Font>("LegacyRuntime.ttf");
            for (int i = 0; i < numbers.Length; i++)
            {
                var text = new GameObject("Number").AddComponent<TextMesh>(); text.transform.SetParent(transform, false); text.font = font; text.GetComponent<MeshRenderer>().sharedMaterial = font.material; text.anchor = TextAnchor.MiddleCenter; text.fontSize = 48; text.characterSize = 0.1f;
                text.gameObject.SetActive(false); numbers[i].text = text; numbers[i].t = text.transform;
            }
        }

        private static Gradient Fade(float a, float b, float c)
        {
            var g = new Gradient(); g.SetKeys(new[] { new GradientColorKey(Color.white, 0f), new GradientColorKey(Color.white, 1f) }, new[] { new GradientAlphaKey(a, 0f), new GradientAlphaKey(b, 0.2f), new GradientAlphaKey(b * 0.8f, 0.6f), new GradientAlphaKey(c, 1f) }); return g;
        }

        private ParticleSystem Make(string label, Material mat, int max, ParticleSystemRenderMode mode, Gradient color, AnimationCurve size, float gravity, float drag)
        {
            var go = new GameObject(label); go.transform.SetParent(transform, false); var ps = go.AddComponent<ParticleSystem>(); ps.Stop(true, ParticleSystemStopBehavior.StopEmittingAndClear);
            var main = ps.main; main.loop = true; main.playOnAwake = false; main.simulationSpace = ParticleSystemSimulationSpace.World; main.maxParticles = max; main.startSpeed = 0f; main.gravityModifier = gravity; main.cullingMode = ParticleSystemCullingMode.AlwaysSimulate;
            var emission = ps.emission; emission.enabled = false; var shape = ps.shape; shape.enabled = false;
            var c = ps.colorOverLifetime; c.enabled = true; c.color = color; var s = ps.sizeOverLifetime; s.enabled = true; s.size = new ParticleSystem.MinMaxCurve(1f, size);
            if (drag > 0f) { var limit = ps.limitVelocityOverLifetime; limit.enabled = true; limit.limit = 1000f; limit.dampen = 0f; limit.drag = drag; limit.multiplyDragByParticleSize = false; limit.multiplyDragByParticleVelocity = false; }
            var r = go.GetComponent<ParticleSystemRenderer>(); r.sharedMaterial = mat; r.renderMode = mode; r.shadowCastingMode = ShadowCastingMode.Off; r.receiveShadows = false; r.maxParticleSize = 3f;
            if (mode == ParticleSystemRenderMode.Stretch) { r.lengthScale = 1.5f; r.velocityScale = 0.035f; }
            ps.Play(); return ps;
        }

        // ---------- 기본 조각 ----------
        private static void Emit(ParticleSystem ps, Vector3 at, Vector3 velocity, float size, float life, Color32 color) =>
            ps.Emit(new ParticleSystem.EmitParams { position = at, velocity = velocity, startSize = size, startLifetime = life, startColor = color, rotation = Random.Range(0f, 360f) }, 1);

        public void Flash(Vector3 at, float size, float life, Color32 color) => Emit(flashes, at, Vector3.zero, size, life, color);
        public void Flame(Vector3 at, Vector3 velocity, float size, float life) => Emit(flames, at, velocity, size, life, new Color32(255, 255, 255, 255));
        public void Puff(Vector3 at, Vector3 velocity, float size, float life, Color32 color) => Emit(puffs, at, velocity, size, life, color);
        public void Sparks(Vector3 at, Vector3 around, int count, float speed, Color32 color)
        {
            for (int i = 0; i < count; i++) Emit(sparks, at, (around + Random.insideUnitSphere * 0.9f) * (speed * Random.Range(0.3f, 1f)), Random.Range(0.012f, 0.035f), Random.Range(0.12f, 0.45f), color);
        }

        public void Glow(Vector3 at, float range, float power, float life, Color color)
        {
            ref Lamp l = ref lamps[nextLamp]; nextLamp = (nextLamp + 1) % lamps.Length;
            l.light.transform.position = at; l.light.range = range; l.light.color = color; l.light.intensity = power; l.light.enabled = true; l.born = Time.time; l.life = life; l.power = power;
        }

        private LineRenderer Line(int points, float width, float life, Color color)
        {
            ref Streak s = ref streaks[nextStreak]; nextStreak = (nextStreak + 1) % streaks.Length;
            s.born = Time.time; s.life = life; s.color = color; s.line.positionCount = points; s.line.widthMultiplier = width; s.line.startColor = s.line.endColor = color; s.line.enabled = true; return s.line;
        }

        // ---------- 무기 ----------
        /// <summary>총구 섬광과 코일 빛 튐.</summary>
        public void Muzzle(Transform muzzle, WeaponData data)
        {
            Vector3 at = muzzle.position, f = muzzle.forward; float k = Mathf.Lerp(0.35f, 1f, data.loudness);
            if (data.shot == ShotKind.Flame) { Glow(at + f, 6f, 5f, 0.12f, Fire); return; }
            bool powder = data.shot == ShotKind.Launch; Color32 c = powder ? Hot : Coil;
            Flash(at + f * 0.03f, 0.22f * k, 0.05f, c); Flash(at + f * 0.10f, 0.12f * k, 0.04f, c); Sparks(at, f, Mathf.RoundToInt(6 * k), 9f, c); Glow(at + f * 0.1f, 5f * k, 4f * k, 0.06f, c);
            Puff(at + f * 0.05f, f * 1.2f, powder ? 0.35f : 0.12f, powder ? 0.9f : 0.35f, Dust);
        }

        /// <summary>로켓 발사기 뒤로 뿜는 바람.</summary>
        public void Backblast(Vector3 at, Vector3 back)
        {
            for (int i = 0; i < 10; i++) { Flame(at, (back + Random.insideUnitSphere * 0.25f) * Random.Range(4f, 11f), 0.35f, 0.18f); Puff(at, (back + Random.insideUnitSphere * 0.3f) * Random.Range(2f, 7f), 0.6f, 1.2f, Dust); }
        }

        public void Tracer(Vector3 from, Vector3 to, WeaponData data)
        {
            if ((to - from).sqrMagnitude < 0.04f) return; bool rail = data.mode == FireMode.Charge;
            var line = Line(2, rail ? 0.07f : 0.018f, rail ? 0.45f : 0.07f, data.loudness < 0.4f ? new Color(0.35f, 0.5f, 0.6f, 0.35f) : (Color)Coil); line.SetPosition(0, from); line.SetPosition(1, to);
        }

        public void Impact(Vector3 at, Vector3 normal, float damage)
        {
            float k = Mathf.Clamp(damage / 40f, 0.5f, 2f); at += normal * 0.02f; Flash(at, 0.16f * k, 0.05f, Hot); Sparks(at, normal, Mathf.RoundToInt(5 * k), 6f, Hot); Puff(at, normal * 0.7f, 0.22f * k, 0.6f, Dust);
        }

        /// <summary>충전 중 총구에 모이는 빛.</summary>
        public void Charging(Vector3 at, float amount) { Flash(at, 0.04f + 0.14f * amount, 0.03f, Coil); if (Random.value < amount * 0.6f) Sparks(at, Vector3.zero, 1, 2.5f, Coil); }

        /// <summary>화염 방사기 한 번 뿜기.</summary>
        public void FlameJet(Vector3 at, Vector3 dir, float range)
        {
            for (int i = 0; i < 4; i++) { Vector3 v = (dir + Random.insideUnitSphere * 0.09f) * (range * Random.Range(1.6f, 2.3f)); Flame(at + dir * Random.Range(0f, 0.5f), v, Random.Range(0.35f, 0.9f), Random.Range(0.5f, 0.85f)); }
            if (Random.value < 0.2f) Puff(at + dir * range * 0.7f, Vector3.up * 1.4f, 1f, 1.4f, Soot);
        }

        /// <summary>꺾이는 전기 줄기.</summary>
        public void Arc(Vector3 from, Vector3 to)
        {
            const int n = 14; float length = Vector3.Distance(from, to);
            for (int k = 0; k < 3; k++)
            {
                var line = Line(n, k == 0 ? 0.06f : 0.025f, 0.18f + 0.05f * k, Coil);
                for (int i = 0; i < n; i++) { float t = i / (n - 1f); line.SetPosition(i, Vector3.Lerp(from, to, t) + Random.insideUnitSphere * (length * 0.05f * Mathf.Sin(t * Mathf.PI))); }
            }
            Flash(to, 0.5f, 0.1f, Coil); Sparks(to, Vector3.up, 14, 6f, Coil); Glow(to, 6f, 5f, 0.15f, Coil);
        }

        public void Explosion(Vector3 at, float radius, Payload payload)
        {
            if (payload == Payload.Smoke || payload == Payload.Gas) { Color32 c = payload == Payload.Gas ? Gas : Screen; for (int i = 0; i < 14; i++) Puff(at, Random.onUnitSphere * 3f + Vector3.up, 1.2f, 1.6f, c); return; }
            if (payload == Payload.Shock)
            {
                Flash(at, radius * 0.9f, 0.12f, Coil); Sparks(at, Vector3.up * 0.4f, 60, radius * 2.2f, Coil); Glow(at, radius * 3f, 14f, 0.25f, Coil);
                for (int i = 0; i < 7; i++) { Vector3 d = Random.onUnitSphere; d.y = Mathf.Abs(d.y) * 0.5f; Arc(at, at + d * (radius * 0.8f)); }
                return;
            }
            float r = Mathf.Min(radius, 8f); bool frag = payload == Payload.Frag;
            Flash(at, r * 0.9f, 0.09f, Hot); Glow(at + Vector3.up * 0.5f, r * 3.5f, 22f, 0.35f, Fire);
            for (int i = 0; i < (frag ? 14 : 34); i++) Flame(at, (Random.onUnitSphere + Vector3.up * 0.3f) * (r * Random.Range(0.4f, 1.6f)), r * Random.Range(0.18f, 0.42f), Random.Range(0.3f, 0.75f));
            for (int i = 0; i < 16; i++) Puff(at, (Random.onUnitSphere + Vector3.up * 0.7f) * (r * Random.Range(0.2f, 0.8f)), r * Random.Range(0.25f, 0.5f), Random.Range(1.2f, 2.6f), i % 3 == 0 ? Dust : Soot);
            Sparks(at, Vector3.up * 0.4f, frag ? 90 : 45, r * 3.5f, Hot);
            if (!frag) return; // 파편: 사방으로 뻗는 가는 줄
            for (int i = 0; i < 18; i++) { Vector3 d = Random.onUnitSphere; d.y = Mathf.Abs(d.y) * 0.6f; var line = Line(2, 0.02f, 0.12f, Hot); line.SetPosition(0, at + d * 0.5f); line.SetPosition(1, at + d * r); }
        }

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
            for (int i = 0; i < streaks.Length; i++)
            {
                ref Streak s = ref streaks[i]; if (!s.line.enabled) continue; float t = (now - s.born) / s.life; if (t >= 1f) { s.line.enabled = false; continue; }
                Color c = s.color; c.a *= 1f - t; s.line.startColor = s.line.endColor = c;
            }
            for (int i = 0; i < lamps.Length; i++)
            {
                ref Lamp l = ref lamps[i]; if (!l.light.enabled) continue; float t = (now - l.born) / l.life; if (t >= 1f) l.light.enabled = false; else l.light.intensity = l.power * (1f - t) * (1f - t);
            }
            if (eye == null) { Camera cam = Camera.main; if (cam == null) return; eye = cam.transform; }
            for (int i = 0; i < numbers.Length; i++)
            {
                ref Number n = ref numbers[i]; if (!n.text.gameObject.activeSelf) continue; float t = now - n.born; if (t > 1f) { n.text.gameObject.SetActive(false); continue; }
                n.t.position += Vector3.up * (Time.deltaTime * 0.7f); n.t.rotation = eye.rotation; n.t.localScale = Vector3.one * (Mathf.Clamp(Vector3.Distance(eye.position, n.t.position), 2f, 200f) * 0.055f); n.color.a = Mathf.Clamp01((1f - t) * 2f); n.text.color = n.color;
            }
        }
    }
}
