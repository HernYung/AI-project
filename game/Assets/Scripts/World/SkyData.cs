using System;
using UnityEngine;

namespace RPG.World
{
    /// <summary>한 시각의 빛과 하늘. 색은 모두 선형값이다. 하늘 물들이기(horizon, zenith)는 하늘 사진에 곱하는 값이라 한낮이 1.338이다(처음 하늘 재질의 노출 1.15는 [Gamma]라 1.15^2.2=1.360, 거기에 물들이기 0.983).</summary>
    [Serializable]
    public struct SkyKey
    {
        [Range(0f, 24f)] public float hour;
        public Vector3 sun; public float sunPower, moonPower;
        public Vector3 sky, equator, ground, fog;
        public Vector3 horizon, zenith; [Tooltip("해가 있는 쪽 지평선에 더하는 빛")] public Vector3 side; [Tooltip("해무리")] public Vector3 glow; [Tooltip("해 반대쪽 하늘에 도는 빛: 해가 낮을 때 지평선 위의 붉은 띠와 구름 앞면")] public Vector3 anti;
        public float stars, moon;

        public SkyKey(float hour, Vector3 sun, float sunPower, float moonPower, Vector3 sky, Vector3 equator, Vector3 ground, Vector3 fog, Vector3 horizon, Vector3 zenith, Vector3 side, Vector3 glow, float stars, float moon, Vector3 anti = default)
        {
            this.hour = hour; this.sun = sun; this.sunPower = sunPower; this.moonPower = moonPower; this.sky = sky; this.equator = equator; this.ground = ground; this.fog = fog;
            this.horizon = horizon; this.zenith = zenith; this.side = side; this.glow = glow; this.stars = stars; this.moon = moon; this.anti = anti;
        }

        public static SkyKey Lerp(in SkyKey a, in SkyKey b, float t) => new SkyKey(0f, Vector3.Lerp(a.sun, b.sun, t), Mathf.Lerp(a.sunPower, b.sunPower, t), Mathf.Lerp(a.moonPower, b.moonPower, t), Vector3.Lerp(a.sky, b.sky, t), Vector3.Lerp(a.equator, b.equator, t), Vector3.Lerp(a.ground, b.ground, t),
            Vector3.Lerp(a.fog, b.fog, t), Vector3.Lerp(a.horizon, b.horizon, t), Vector3.Lerp(a.zenith, b.zenith, t), Vector3.Lerp(a.side, b.side, t), Vector3.Lerp(a.glow, b.glow, t), Mathf.Lerp(a.stars, b.stars, t), Mathf.Lerp(a.moon, b.moon, t), Vector3.Lerp(a.anti, b.anti, t));
    }

    public enum WeatherKind { Clear, Wind, Sandstorm, JungleRain, ElectricStorm }
    /// <summary>날씨가 생기는 곳: 어디나, 정글 밖, 정글 안.</summary>
    public enum WeatherPlace { Any, Open, Jungle }

    [Serializable]
    public class WeatherType
    {
        public WeatherKind kind;
        public string displayName;
        public WeatherPlace place;
        [Tooltip("뽑힐 비중")] public float weight = 1f;
        [Tooltip("이어지는 시간(실제 분, 최소~최대)")] public Vector2 minutes = new Vector2(4f, 8f);
        public WeatherMix mix;
    }

    /// <summary>날씨의 수치. 두 날씨 사이를 섞을 수 있게 숫자만 둔다. 맑음은 하늘과 빛을 하나도 바꾸지 않는다.</summary>
    [Serializable]
    public struct WeatherMix
    {
        [Tooltip("바람(m/s)")] public float wind;
        [Tooltip("돌풍 0~1")] public float gust;
        [Tooltip("해를 가리는 정도 0~1")] public float dim;
        [Tooltip("몰려온 구름 0~1")] public float cover;
        [Tooltip("1m마다 끼는 안개")] public float haze;
        [Tooltip("그 안개의 색(한낮, 선형값). 다른 시각에는 둘레 빛만큼 어두워진다")] public Vector3 hazeColor;
        [Tooltip("구름 색에 곱하는 값")] public Vector3 cloud;
        [Tooltip("비, 날리는 모래 0~1")] public float rain, sand;
        [Tooltip("분마다 치는 번개")] public float strikes;
        [Tooltip("생물이 보는 거리와 듣는 거리의 배율")] public float sight, hearing;

        public static WeatherMix Lerp(in WeatherMix a, in WeatherMix b, float t) => new WeatherMix
        {
            wind = Mathf.Lerp(a.wind, b.wind, t), gust = Mathf.Lerp(a.gust, b.gust, t), dim = Mathf.Lerp(a.dim, b.dim, t), cover = Mathf.Lerp(a.cover, b.cover, t), haze = Mathf.Lerp(a.haze, b.haze, t), hazeColor = Vector3.Lerp(a.hazeColor, b.hazeColor, t),
            cloud = Vector3.Lerp(a.cloud, b.cloud, t), rain = Mathf.Lerp(a.rain, b.rain, t), sand = Mathf.Lerp(a.sand, b.sand, t), strikes = Mathf.Lerp(a.strikes, b.strikes, t), sight = Mathf.Lerp(a.sight, b.sight, t), hearing = Mathf.Lerp(a.hearing, b.hearing, t)
        };
    }

    /// <summary>낮밤과 날씨의 모든 수치. Resources/Sky/SkyData에 에셋이 있으면 그것을, 없으면 아래 기본값을 쓴다.</summary>
    [CreateAssetMenu(menuName = "RPG/하늘 데이터")]
    public class SkyData : ScriptableObject
    {
        [Header("시간")]
        [Tooltip("하루 한 바퀴(실제 분). 임시 값: LVL-0004에서 아직 정하지 않았다")] public float dayMinutes = 48f;
        [Tooltip("시작 시각(늦은 오후: 램프를 나와 처음 보는 풍경)")] [Range(0f, 24f)] public float startHour = 16.9f;
        [Tooltip("새 게임에서 처음 밖에 나와 이만큼(초) 지날 때까지 시각이 멈춰 있다. 배 안에 오래 있어도 첫 풍경이 같다")] public float firstLook = 150f;
        [Tooltip("첫날 시작 시각부터 노을(17.8시)까지 시각이 흐르는 배율. 0.12면 한 시간이 약 17분이라 첫 목표들을 밝을 때 할 수 있다")] public float firstDaySlow = 0.12f;
        [Tooltip("해가 이 각(도)보다 내려가면 밤으로 친다(야행성 생물)")] public float nightSunAngle = -4f;
        [Tooltip("바깥 밝기가 이보다 어두우면 등이 켜지고, 1.25배 넘게 밝아지면 꺼진다. 한낮이 약 1.5")] public float lampLight = 0.38f;

        [Header("해와 달의 길(12시의 자리. 방위는 +x에서 +z쪽, 도)")]
        public Vector2 sunNoon = new Vector2(20.1f, 37.9f);
        public Vector2 bigMoonNoon = new Vector2(174f, 27f), smallMoonNoon = new Vector2(144f, 41f);
        [Tooltip("하늘이 도는 축")] public Vector2 pole = new Vector2(200.1f, 52.1f);
        [Tooltip("보이는 반지름(도)")] public float bigMoonRadius = 7.5f, smallMoonRadius = 1.9f;
        public Vector3 moonLight = new Vector3(0.44f, 0.63f, 1f);
        [Tooltip("하늘에 붙박인 거대한 천체의 자리(방위, 고도)와 보이는 반지름(도), 밝기. 밝기가 0이면 없다. 아래쪽은 지평선의 먼지에 녹는다")] public Vector2 giant = new Vector2(-93f, 19f); public float giantRadius = 14f, giantGain = 1.1f;
        [Tooltip("높은 하늘의 찢긴 구름 0~1")] [Range(0f, 1f)] public float torn = 0.56f;
        [Tooltip("행성 고리 0~1. 세계관에서 정하지 않아 꺼 두었다")] [Range(0f, 1f)] public float ring;

        [Header("바닥 안개")]
        [Tooltip("움푹한 땅과 골짜기에 깔리는 안개: 1m마다 끼는 정도(늦은 오후 값)와 1/e로 옅어지는 높이(m)")] public float lowFog = 0.007f, lowFogHeight = 5f;
        [Tooltip("안 걷힌 땅의 안개가 위로 옅어지는 높이(m). 낮을수록 산등성이가 안개 위로 겹겹이 선다")] public float valleyHeight = 30f;
        [Tooltip("엔진의 원경 안개(제곱 지수)")] public float farFog = 0.00035f;

        [Header("실내")]
        [Tooltip("해가 낮을 때 그늘에 더하는 하늘빛의 몫. 해가 드는 쪽은 거의 바뀌지 않는다")] [Range(0f, 1f)] public float lowSunShade = 0.35f;
        [Tooltip("밤에도 실내 둘레 빛은 한낮의 이만큼 아래로 내려가지 않는다")] [Range(0f, 1f)] public float indoorAmbient = 0.37f;

        [Header("시각마다의 색(시각 순서)")]
        public SkyKey[] keys =
        {
            new SkyKey(4.3f, new Vector3(1, .5f, .25f), 0, .2f, new Vector3(.034f, .051f, .092f), new Vector3(.026f, .039f, .068f), new Vector3(.014f, .019f, .031f), new Vector3(.03f, .04f, .062f), new Vector3(.06f, .085f, .145f), new Vector3(.03f, .048f, .1f), new Vector3(0, 0, 0), new Vector3(0, 0, 0), 1, 1.6f), // 깊은 밤 끝
            new SkyKey(5.4f, new Vector3(1, .45f, .2f), 0, 0, new Vector3(.085f, .092f, .125f), new Vector3(.08f, .075f, .086f), new Vector3(.036f, .036f, .044f), new Vector3(.085f, .08f, .095f), new Vector3(.2f, .19f, .24f), new Vector3(.075f, .095f, .17f), new Vector3(.55f, .26f, .13f), new Vector3(.1f, .05f, .02f), .35f, 1.5f, new Vector3(0.05f, 0.032f, 0.06f)), // 먼동
            new SkyKey(6.1f, new Vector3(1, .5f, .24f), .12f, 0, new Vector3(.17f, .165f, .19f), new Vector3(.19f, .155f, .145f), new Vector3(.075f, .066f, .066f), new Vector3(.22f, .165f, .135f), new Vector3(.42f, .33f, .31f), new Vector3(.22f, .24f, .34f), new Vector3(.95f, .42f, .16f), new Vector3(.45f, .24f, .1f), .04f, 1.4f, new Vector3(0.11f, 0.065f, 0.085f)), // 해돋이
            new SkyKey(7.4f, new Vector3(1, .72f, .48f), .95f, 0, new Vector3(.33f, .315f, .32f), new Vector3(.34f, .295f, .26f), new Vector3(.19f, .16f, .14f), new Vector3(.4f, .31f, .23f), new Vector3(.86f, .77f, .7f), new Vector3(.66f, .67f, .75f), new Vector3(.45f, .24f, .08f), new Vector3(.85f, .66f, .45f), 0, 1.3f, new Vector3(0.05f, 0.03f, 0.03f)), // 아침
            new SkyKey(9.5f, new Vector3(1, 0.86f, 0.66f), 2.5f, 0, new Vector3(.25f, .30f, .38f), new Vector3(.22f, .24f, .27f), new Vector3(.17f, .145f, .12f), new Vector3(0.46f, 0.40f, 0.325f), new Vector3(1.12f, 1.0f, .86f), new Vector3(.62f, .74f, .84f), new Vector3(0, 0, 0), new Vector3(1, 1, 1), 0, 1.24f), // 한낮 시작(처음 고른 화면 값)
            new SkyKey(14.5f, new Vector3(1, 0.86f, 0.66f), 2.5f, 0, new Vector3(.25f, .30f, .38f), new Vector3(.22f, .24f, .27f), new Vector3(.17f, .145f, .12f), new Vector3(0.46f, 0.40f, 0.325f), new Vector3(1.12f, 1.0f, .86f), new Vector3(.62f, .74f, .84f), new Vector3(0, 0, 0), new Vector3(1, 1, 1), 0, 1.24f), // 한낮 끝
            new SkyKey(16.9f, new Vector3(1f, 0.6f, 0.29f), 4.4f, 0, new Vector3(0.14f, 0.235f, 0.42f), new Vector3(0.095f, 0.155f, 0.275f), new Vector3(0.045f, 0.056f, 0.074f), new Vector3(0.09f, 0.118f, 0.138f), new Vector3(0.205f, 0.225f, 0.225f), new Vector3(0.072f, 0.09f, 0.098f), new Vector3(1.3f, 0.52f, 0.13f), new Vector3(0.2f, 0.1f, 0.04f), 0, 1.3f, new Vector3(0.44f, 0.27f, 0.27f)), // 늦은 오후: 첫 풍경. 해는 금색, 그늘은 푸른 회색
            new SkyKey(17.8f, new Vector3(1, .42f, .16f), .7f, 0, new Vector3(.095f, .10f, .13f), new Vector3(.11f, .09f, .09f), new Vector3(.042f, .035f, .034f), new Vector3(.085f, .085f, .105f), new Vector3(.26f, .19f, .17f), new Vector3(.06f, .08f, .11f), new Vector3(1.05f, .34f, .08f), new Vector3(.4f, .17f, .05f), .03f, 1.4f, new Vector3(0.56f, 0.29f, 0.36f)), // 노을
            new SkyKey(18.6f, new Vector3(1, .38f, .14f), 0, 0, new Vector3(.092f, .09f, .122f), new Vector3(.092f, .076f, .082f), new Vector3(.04f, .037f, .042f), new Vector3(.1f, .078f, .082f), new Vector3(.22f, .18f, .21f), new Vector3(.085f, .095f, .17f), new Vector3(.65f, .22f, .07f), new Vector3(.12f, .04f, .01f), .35f, 1.5f, new Vector3(0.21f, 0.115f, 0.22f)), // 땅거미
            new SkyKey(20, new Vector3(1, .5f, .25f), 0, .2f, new Vector3(.034f, .051f, .092f), new Vector3(.026f, .039f, .068f), new Vector3(.014f, .019f, .031f), new Vector3(.03f, .04f, .062f), new Vector3(.06f, .085f, .145f), new Vector3(.03f, .048f, .1f), new Vector3(0, 0, 0), new Vector3(0, 0, 0), 1, 1.6f), // 밤
        };

        [Header("날씨")]
        [Tooltip("날씨가 저절로 바뀐다")] public bool autoWeather = true;
        [Tooltip("다른 날씨로 넘어가는 시간(초)")] public float weatherFade = 14f;
        public WeatherType[] weathers =
        {
            new WeatherType { kind = WeatherKind.Clear, displayName = "맑음", weight = 5f, minutes = new Vector2(6f, 12f), mix = new WeatherMix { wind = 2.2f, gust = 0.35f, hazeColor = new Vector3(0.46f, 0.38f, 0.28f), cloud = Vector3.one, sight = 1f, hearing = 1f } },
            new WeatherType { kind = WeatherKind.Wind, displayName = "바람", weight = 3f, minutes = new Vector2(4f, 8f), mix = new WeatherMix { wind = 9f, gust = 0.8f, dim = 0.04f, haze = 0.0006f, hazeColor = new Vector3(0.48f, 0.37f, 0.25f), cloud = Vector3.one, sand = 0.12f, sight = 0.95f, hearing = 0.8f } },
            new WeatherType { kind = WeatherKind.Sandstorm, displayName = "모래폭풍", place = WeatherPlace.Open, weight = 1.2f, minutes = new Vector2(2.5f, 5f), mix = new WeatherMix { wind = 19f, gust = 1f, dim = 0.62f, cover = 0.8f, haze = 0.019f, hazeColor = new Vector3(0.40f, 0.25f, 0.135f), cloud = new Vector3(0.80f, 0.56f, 0.36f), sand = 1f, sight = 0.35f, hearing = 0.45f } },
            new WeatherType { kind = WeatherKind.JungleRain, displayName = "정글 비", place = WeatherPlace.Jungle, weight = 5f, minutes = new Vector2(3f, 7f), mix = new WeatherMix { wind = 4f, gust = 0.5f, dim = 0.55f, cover = 0.85f, haze = 0.0042f, hazeColor = new Vector3(0.25f, 0.29f, 0.30f), cloud = new Vector3(0.62f, 0.68f, 0.72f), rain = 0.8f, sight = 0.7f, hearing = 0.55f } },
            new WeatherType { kind = WeatherKind.ElectricStorm, displayName = "전기 폭풍", weight = 0.8f, minutes = new Vector2(2.5f, 5f), mix = new WeatherMix { wind = 13f, gust = 1f, dim = 0.78f, cover = 1f, haze = 0.0030f, hazeColor = new Vector3(0.19f, 0.17f, 0.23f), cloud = new Vector3(0.36f, 0.33f, 0.46f), rain = 0.12f, sand = 0.3f, strikes = 9f, sight = 0.65f, hearing = 0.5f } },
        };

        private static SkyData loaded;
        public static SkyData Default { get { if (loaded == null) loaded = Resources.Load<SkyData>("Sky/SkyData"); if (loaded == null) loaded = CreateInstance<SkyData>(); return loaded; } }
        [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.SubsystemRegistration)]
        private static void ClearStatics() => loaded = null;

        /// <summary>그 시각의 값. 자정을 넘어 이어진다.</summary>
        public SkyKey At(float hour)
        {
            hour = Mathf.Repeat(hour, 24f); int n = keys.Length, i = n - 1; for (int k = 0; k < n; k++) if (keys[k].hour <= hour) i = k; else break; if (hour < keys[0].hour) i = n - 1;
            int j = (i + 1) % n; float gap = Mathf.Repeat(keys[j].hour - keys[i].hour, 24f); return SkyKey.Lerp(keys[i], keys[j], gap <= 0f ? 0f : Mathf.Repeat(hour - keys[i].hour, 24f) / gap);
        }

        public WeatherType Find(WeatherKind kind) { foreach (WeatherType w in weathers) if (w.kind == kind) return w; return weathers[0]; }
        /// <summary>방위와 고도(도)를 방향으로.</summary>
        public static Vector3 Direction(Vector2 q) { float a = q.x * Mathf.Deg2Rad, e = q.y * Mathf.Deg2Rad; return new Vector3(Mathf.Cos(a) * Mathf.Cos(e), Mathf.Sin(e), Mathf.Sin(a) * Mathf.Cos(e)); }
    }
}
