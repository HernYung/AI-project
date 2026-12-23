using System;
using UnityEngine;
using Random = UnityEngine.Random;

namespace RPG.World
{
    public enum WeatherSound { Wind, Rain, Sand, Thunder }

    /// <summary>
    /// 날씨: 맑음, 바람, 모래폭풍, 정글 비, 전기 폭풍. 두 날씨 사이를 천천히 섞고, 바람은 전역값으로 풀·나무·안개·비에 함께 준다.
    /// 비와 모래알은 셰이더가 자리를 계산하는 네모 묶음 하나씩이라 CPU가 하는 일이 거의 없다.
    /// </summary>
    [DefaultExecutionOrder(-40)]
    public class Weather : MonoBehaviour
    {
        private static readonly WeatherMix Calm = new WeatherMix { cloud = Vector3.one, sight = 1f, hearing = 1f };
        public static Weather I { get; private set; }
        /// <summary>지금 섞인 수치. 이 장면에 날씨가 없으면 아무것도 바꾸지 않는 값이다.</summary>
        public static WeatherMix Now { get; private set; } = Calm;
        public static bool Changing { get; private set; }
        /// <summary>생물이 보는 거리, 듣는 거리의 배율.</summary>
        public static float Sight => Now.sight;
        public static float Hearing => Now.hearing;
        /// <summary>바람(m/s, 수평)과 지금까지 분 거리(m, 4800에서 되감는다).</summary>
        public static Vector3 Wind { get; private set; }
        public static Vector2 Shift { get; private set; }
        /// <summary>날씨가 바뀌기 시작할 때.</summary>
        public static event Action<WeatherKind> Changed;
        /// <summary>소리 자리: 종류, 크기 0~1, 난 곳. 바람·비·모래는 크기가 달라질 때마다 온다(실내에서는 작아진다). 천둥은 거리만큼 늦게 온다.</summary>
        public static event Action<WeatherSound, float, Vector3> Sound;
        /// <summary>번개가 친 자리.</summary>
        public static event Action<Vector3> Struck;

        [Tooltip("비워 두면 Resources/Sky/SkyData")] public SkyData data;
        [Tooltip("정글의 가운데와 반지름. 정글 비는 이 안에서만, 모래폭풍은 이 밖에서만 분다")] public Vector3 jungleCenter;
        public float jungleRadius;

        public WeatherKind Kind { get; private set; }
        public bool InJungle { get; private set; }

        private const float WrapShift = 4800f, SoundOfSpeed = 340f;
        private const int Drops = 7000, BoltPoints = 18;
        private static readonly int WindId = Shader.PropertyToID("_RpgWind"), FloraId = Shader.PropertyToID("_FloraWind"), ShiftId = Shader.PropertyToID("_RpgWindShift"), FallId = Shader.PropertyToID("_Fall"), DropShiftId = Shader.PropertyToID("_Shift");
        private WeatherMix from, to;
        private float fade = 1f, fadeSeconds = 1f, left, heading, nextStrike, boltUntil, thunderAt = -1f, thunderSize, nextLook;
        private Vector3 thunderFrom, rainShift, sandShift;
        private readonly float[] heard = new float[3];
        private readonly Vector3[] bolt = new Vector3[BoltPoints];
        private MeshRenderer rain, sand;
        private Material rainMat, sandMat, boltMat;
        private Mesh drops;
        private LineRenderer line;

        [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.SubsystemRegistration)]
        private static void ClearStatics() { I = null; Now = Calm; Changing = false; Wind = Vector3.zero; Shift = Vector2.zero; Changed = null; Sound = null; Struck = null; }

        private void Awake()
        {
            I = this; if (data == null) data = SkyData.Default; heading = Random.value * 360f;
            var shader = Resources.Load<Shader>("Sky/Precip"); drops = Drop(); rainMat = new Material(shader); sandMat = new Material(shader); rain = Layer("Rain", rainMat); sand = Layer("Sand", sandMat);
            rainMat.SetVector("_Box", new Vector4(26f, 18f, 26f)); rainMat.SetVector("_Shape", new Vector4(0.007f, 0.55f, 0.6f)); rainMat.SetColor("_Color", new Color(0.85f, 0.92f, 1f, 0.42f));
            sandMat.SetVector("_Box", new Vector4(24f, 12f, 24f)); sandMat.SetVector("_Shape", new Vector4(0.011f, 0.24f, 0.8f)); sandMat.SetColor("_Color", new Color(0.82f, 0.60f, 0.40f, 0.5f));
            line = new GameObject("Bolt").AddComponent<LineRenderer>(); line.transform.SetParent(transform, false); boltMat = new Material(Resources.Load<Shader>("Sky/Glow")); boltMat.SetFloat("_Board", 0f); boltMat.SetColor("_Color", new Color(26f, 32f, 46f));
            line.sharedMaterial = boltMat; line.useWorldSpace = true; line.positionCount = BoltPoints; line.widthMultiplier = 5f; line.shadowCastingMode = UnityEngine.Rendering.ShadowCastingMode.Off; line.enabled = false;
            Set(WeatherKind.Clear, true);
        }

        private void OnDestroy()
        {
            if (I == this) { I = null; Now = Calm; Wind = Vector3.zero; Changing = false; Shader.SetGlobalVector(WindId, Vector4.zero); Shader.SetGlobalVector(FloraId, Vector4.zero); }
            Destroy(rainMat); Destroy(sandMat); Destroy(boltMat); Destroy(drops);
        }

        /// <summary>날씨를 바꾼다. instant면 바로, 아니면 data.weatherFade 동안 넘어간다.</summary>
        public void Set(WeatherKind kind, bool instant = false)
        {
            WeatherType t = data.Find(kind); from = Now; to = t.mix; fade = instant ? 1f : 0f; fadeSeconds = Mathf.Max(0.1f, data.weatherFade); left = Random.Range(t.minutes.x, t.minutes.y) * 60f; nextStrike = Time.time + 2f; bool same = kind == Kind; Kind = kind;
            if (instant) Now = to; Changing = !instant; if (!same) Changed?.Invoke(kind); if (instant && DayCycle.I != null) DayCycle.I.Refresh();
        }

        private bool Fits(WeatherPlace p) => p == WeatherPlace.Any || p == WeatherPlace.Jungle == InJungle;

        /// <summary>곳에 맞는 날씨 하나를 비중대로 뽑는다. 거친 날씨 뒤에는 늘 맑음이 온다.</summary>
        private WeatherKind Pick()
        {
            if (Kind != WeatherKind.Clear && Kind != WeatherKind.Wind) return WeatherKind.Clear; float sum = 0f; foreach (WeatherType w in data.weathers) if (Fits(w.place)) sum += w.weight;
            float r = Random.value * sum; foreach (WeatherType w in data.weathers) if (Fits(w.place) && (r -= w.weight) <= 0f) return w.kind; return WeatherKind.Clear;
        }

        private void Update()
        {
            float dt = Time.deltaTime; Camera cam = Camera.main; Vector3 eye = cam != null ? cam.transform.position : transform.position;
            if (Time.time >= nextLook) { nextLook = Time.time + 1f; Vector3 d = eye - jungleCenter; d.y = 0f; InJungle = jungleRadius > 0f && d.sqrMagnitude < jungleRadius * jungleRadius; if (data.autoWeather && !Changing && !Fits(data.Find(Kind).place)) Set(WeatherKind.Clear); }
            if (data.autoWeather && (left -= dt) <= 0f) Set(Pick());
            if (fade < 1f) { fade = Mathf.Min(1f, fade + dt / fadeSeconds); Now = WeatherMix.Lerp(from, to, Mathf.SmoothStep(0f, 1f, fade)); Changing = fade < 1f; }
            Blow(dt); Fall(dt); Strike(eye); Listen(eye);
        }

        /// <summary>바람: 방향은 천천히 돌고, 돌풍은 세기를 흔든다.</summary>
        private void Blow(float dt)
        {
            float t = Time.time; heading += (Mathf.PerlinNoise(t * 0.02f, 3f) - 0.5f) * 8f * dt; float gust = Mathf.PerlinNoise(t * 0.23f, 7f), speed = Now.wind * (1f + Now.gust * (gust - 0.45f)), a = heading * Mathf.Deg2Rad;
            Vector2 dir = new Vector2(Mathf.Cos(a), Mathf.Sin(a)); Wind = new Vector3(dir.x, 0f, dir.y) * speed; Shift += dir * (speed * dt); Shift = new Vector2(Mathf.Repeat(Shift.x, WrapShift), Mathf.Repeat(Shift.y, WrapShift));
            Shader.SetGlobalVector(WindId, new Vector4(dir.x, dir.y, speed, Now.gust)); Shader.SetGlobalVector(ShiftId, Shift);
            Shader.SetGlobalVector(FloraId, new Vector4(dir.x, dir.y, 0.15f + speed * 0.05f, Now.gust)); // RPG/Flora 식물: 맑은 날 0.26, 모래폭풍 1.1쯤
        }

        private void Fall(float dt)
        {
            Move(rain, rainMat, Now.rain, Wind * 0.6f + Vector3.down * 13f, new Vector3(26f, 18f, 26f), ref rainShift, dt);
            Move(sand, sandMat, Now.sand, Wind * 0.8f + Vector3.up * (Mathf.Sin(Time.time * 0.9f) * 0.8f - 0.3f), new Vector3(24f, 12f, 24f), ref sandShift, dt);
        }

        private static void Move(MeshRenderer r, Material m, float amount, Vector3 v, Vector3 box, ref Vector3 shift, float dt)
        {
            bool on = amount > 0.01f; if (r.enabled != on) r.enabled = on; if (!on) return; shift += v * dt; shift = new Vector3(Mathf.Repeat(shift.x, box.x), Mathf.Repeat(shift.y, box.y), Mathf.Repeat(shift.z, box.z));
            m.SetVector(FallId, new Vector4(v.x, v.y, v.z, amount)); m.SetVector(DropShiftId, shift);
        }

        private void Strike(Vector3 eye)
        {
            float t = Time.time; if (line.enabled) { if (t > boltUntil) line.enabled = false; else line.widthMultiplier = 5f * Random.Range(0.3f, 1f); }
            if (thunderAt > 0f && t >= thunderAt) { thunderAt = -1f; Sound?.Invoke(WeatherSound.Thunder, thunderSize * (1f - 0.55f * Indoor.Amount), thunderFrom); }
            if (Now.strikes < 0.5f || t < nextStrike) return; nextStrike = t + Random.Range(0.5f, 1.5f) * 60f / Now.strikes; Vector2 r = Random.insideUnitCircle.normalized * Random.Range(180f, 900f); StrikeAt(eye + new Vector3(r.x, 0f, r.y));
        }

        /// <summary>그 자리에 번개를 친다. 피해는 정하지 않았다: 쓰려면 Struck를 듣는다.</summary>
        public void StrikeAt(Vector3 at)
        {
            if (Physics.Raycast(at + Vector3.up * 500f, Vector3.down, out RaycastHit hit, 1200f, Physics.DefaultRaycastLayers, QueryTriggerInteraction.Ignore)) at = hit.point; Vector3 top = at + new Vector3(Random.Range(-80f, 80f), 420f, Random.Range(-80f, 80f));
            for (int i = 0; i < BoltPoints; i++) { float k = i / (BoltPoints - 1f), wild = Mathf.Sin(k * Mathf.PI) * 26f; bolt[i] = Vector3.Lerp(top, at, k) + new Vector3(Random.Range(-wild, wild), 0f, Random.Range(-wild, wild)); }
            line.SetPositions(bolt); line.enabled = true; boltUntil = Time.time + 0.22f; Camera cam = Camera.main; float d = cam != null ? Vector3.Distance(cam.transform.position, at) : 0f;
            if (DayCycle.I != null) DayCycle.I.Flash(Mathf.Lerp(1.1f, 0.35f, d / 900f)); thunderAt = Time.time + d / SoundOfSpeed; thunderSize = Mathf.Clamp01(1.1f - d / 1100f); thunderFrom = at; Struck?.Invoke(at);
        }

        private void Listen(Vector3 eye)
        {
            float quiet = 1f - 0.7f * Indoor.Amount; Tell(WeatherSound.Wind, Mathf.Clamp01(Wind.magnitude / 22f) * quiet, eye); Tell(WeatherSound.Rain, Now.rain * quiet, eye); Tell(WeatherSound.Sand, Now.sand * quiet, eye);
        }

        private void Tell(WeatherSound s, float size, Vector3 at) { if (Mathf.Abs(size - heard[(int)s]) < 0.04f && !(size <= 0f && heard[(int)s] > 0f)) return; heard[(int)s] = size; Sound?.Invoke(s, size, at); }

        private MeshRenderer Layer(string name, Material m)
        {
            var go = new GameObject(name); go.transform.SetParent(transform, false); go.AddComponent<MeshFilter>().sharedMesh = drops; var r = go.AddComponent<MeshRenderer>(); r.sharedMaterial = m; r.shadowCastingMode = UnityEngine.Rendering.ShadowCastingMode.Off; r.receiveShadows = false; r.enabled = false; return r;
        }

        /// <summary>네모 묶음: 자리의 씨앗과, 양이 얼마일 때부터 보일지만 담는다.</summary>
        private static Mesh Drop()
        {
            var v = new Vector3[Drops * 4]; var uv = new Vector3[Drops * 4]; var tri = new int[Drops * 6]; var r = new System.Random(4); float R() => (float)r.NextDouble();
            for (int i = 0; i < Drops; i++)
            {
                var seed = new Vector3(R(), R(), R()); float need = (i + 0.5f) / Drops; int a = i * 4, b = i * 6; for (int k = 0; k < 4; k++) { v[a + k] = seed; uv[a + k] = new Vector3(k & 1, k >> 1, need); }
                tri[b] = a; tri[b + 1] = a + 2; tri[b + 2] = a + 1; tri[b + 3] = a + 1; tri[b + 4] = a + 2; tri[b + 5] = a + 3;
            }
            var m = new Mesh { name = "Drops", vertices = v }; m.SetUVs(0, uv); m.triangles = tri; m.bounds = new Bounds(Vector3.zero, Vector3.one * 20000f); m.UploadMeshData(true); return m;
        }
    }
}
