using RPG.Core;
using RPG.World;
using UnityEngine;

namespace RPG.Audio
{
    /// <summary>배경음을 섞는다: 황무지와 정글의 낮밤, 배 안과 거주 모듈 안, 비와 모래폭풍. 값은 DayCycle, Weather, Indoor에서 읽고, 없으면 해의 높이와 바깥으로 본다. 천둥도 여기서 낸다.</summary>
    public class AmbienceMixer : MonoBehaviour
    {
        private const int DayBed = 0, NightBed = 1, JungleDay = 2, JungleNight = 3, ShipBed = 4, HabBed = 5, RainBed = 6, SandBed = 7;
        private static readonly string[] keys = { "ambience/wasteland_day", "ambience/wasteland_night", "ambience/jungle_day", "ambience/jungle_night", "ambience/ship", "ambience/hab", "ambience/rain", "ambience/sand" };
        private readonly AudioSource[] beds = new AudioSource[keys.Length];
        private readonly AudioLowPassFilter[] muffle = new AudioLowPassFilter[keys.Length];
        private readonly SoundBank.Entry[] entries = new SoundBank.Entry[keys.Length];
        private readonly float[] now = new float[keys.Length], want = new float[keys.Length];
        private HabModule hab;
        private ShipController ship;
        private float next, nextFind, inside;

        /// <summary>배경 하나가 지금 섞인 정도 0~1(검사용).</summary>
        public float Level(string key) { int k = System.Array.IndexOf(keys, key); return k < 0 ? 0f : now[k]; }

        private void OnEnable() => Weather.Sound += Heard;
        private void OnDisable() => Weather.Sound -= Heard;

        private void Start()
        {
            for (int k = 0; k < keys.Length; k++)
            {
                var go = new GameObject(keys[k]); go.transform.SetParent(transform, false); AudioSource s = beds[k] = go.AddComponent<AudioSource>(); s.playOnAwake = false; s.loop = true; s.spatialBlend = 0f; s.reverbZoneMix = 0f; s.priority = 0;
                muffle[k] = go.AddComponent<AudioLowPassFilter>(); muffle[k].cutoffFrequency = 22000f; entries[k] = Sound.Bank.Find(keys[k]); if (entries[k] != null) s.clip = entries[k].Pick();
            }
        }

        private void Heard(WeatherSound s, float size, Vector3 at) { if (s == WeatherSound.Thunder) Sound.Flat("weather/thunder", Mathf.Clamp(size, 0.12f, 1f)); } // 늦게 오는 것과 크기는 Weather가 이미 셈했다

        private void Update()
        {
            if (!Sound.Ready || AudioListener.pause) return; float dt = Time.deltaTime; if (Time.time >= next) { next = Time.time + 0.2f; Choose(); }
            inside = Mathf.MoveTowards(inside, want[ShipBed] + want[HabBed] > 0.5f ? 1f : 0f, dt * 1.5f); Sound.Inside = inside; float volume = GameSettings.Volume(SoundGroup.Effects);
            for (int k = 0; k < keys.Length; k++)
            {
                AudioSource s = beds[k]; if (s.clip == null) continue; bool room = k == ShipBed || k == HabBed; now[k] = Mathf.MoveTowards(now[k], want[k], dt * (room ? 1.2f : 0.3f)); // 바깥 배경은 3초쯤 걸려 바뀐다
                float g = now[k] * (room ? 1f : Mathf.Lerp(1f, 0.22f, inside)); if (g <= 0.002f) { if (s.isPlaying) s.Pause(); continue; }
                s.volume = entries[k].volume * g * volume; if (!room) muffle[k].cutoffFrequency = Mathf.Lerp(22000f, 700f, Mathf.Sqrt(inside)); if (!s.isPlaying) s.Play(); // 벽 너머의 바람은 낮은 소리만 들린다
            }
        }

        private void Choose()
        {
            Vector3 ear = Sound.Ear; if (Time.time >= nextFind) { nextFind = Time.time + 10f; if (hab == null) hab = FindFirstObjectByType<HabModule>(); if (ship == null) ship = FindFirstObjectByType<ShipController>(); }
            bool night = DayCycle.I != null ? DayCycle.I.Night : RenderSettings.sun != null && RenderSettings.sun.transform.forward.y > -0.05f, room = Indoor.Inside(ear), inHab = room && hab != null && (ship == null || (hab.transform.position - ear).sqrMagnitude < (ship.transform.position - ear).sqrMagnitude);
            Weather w = Weather.I; float green = 0f, wind = 0.6f, rain = 0f, storm = 0f;
            if (w != null)
            {
                rain = Mathf.Clamp01(Weather.Now.rain); storm = Mathf.Clamp01(Weather.Now.sand); wind = Mathf.Clamp01(Weather.Wind.magnitude / 12f);
                if (w.jungleRadius > 0f) { Vector3 d = ear - w.jungleCenter; d.y = 0f; green = 1f - Mathf.Clamp01((d.magnitude - w.jungleRadius) / 60f + 0.5f); }
            }
            float bare = Mathf.Sqrt(1f - green) * Mathf.Lerp(0.55f, 1f, wind) * (1f - storm), leaf = Mathf.Sqrt(green); // 힘이 고르게 이어지도록 제곱근으로 섞는다
            want[DayBed] = night ? 0f : bare; want[NightBed] = night ? bare : 0f; want[JungleDay] = night ? 0f : leaf; want[JungleNight] = night ? leaf : 0f; want[ShipBed] = room && !inHab ? 1f : 0f; want[HabBed] = inHab ? 1f : 0f; want[RainBed] = rain; want[SandBed] = storm;
        }
    }
}
