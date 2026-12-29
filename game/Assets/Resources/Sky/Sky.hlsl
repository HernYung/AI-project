// 하늘색 한 곳. 화면의 하늘(Sky.shader)과 비침용 작은 큐브(SkyCube.shader)가 같이 쓴다. 값은 DayCycle이 전역으로 넣는다.
// 한낮(tint 1.338, glow 1)에는 처음 쓰던 하늘 사진과 같다: 사진에서 빼낸 해무리와 달(tools/world/sky_day.py)을 여기서 같은 식으로 더한다.
#ifndef RPG_SKY_INCLUDED
#define RPG_SKY_INCLUDED
#include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Core.hlsl"

TEXTURE2D(_SkyBaseTex);
TEXTURE2D(_SkyMoonTex);
TEXTURE2D(_RpgNoise);
float4 _SkySun;        // 해 방향, w = 해 원반 세기
float4 _SkySunColor;
float4 _SkyMoon1;      // 달 방향, w = sin(반지름)
float4 _SkyMoon2;
float4 _SkyHorizon;    // 지평선 물들이기, w = 사진이 돈 정도(0~1)
float4 _SkyZenith;     // 꼭대기 물들이기, w = 별
float4 _SkySide;       // 해가 있는 쪽 지평선에 더하는 빛, w = 달 밝기
float4 _SkyGlow;       // 해무리, w = 고리
float4 _SkyAnti;       // 해 반대쪽 하늘에 도는 빛. 한낮과 밤에는 0
float4 _SkyCover;      // 날씨 구름: 덮는 정도, 짙기, 흐른 거리 xy
float4 _SkyCoverColor; // 구름 색, w = 번갯불
float4 _SkyRing;       // 고리 면의 법선
float4 _SkyGiant;      // 붙박인 거대한 천체: 방향, w = sin(반지름). 0이면 없다
float4 _SkyTorn;       // 찢긴 구름의 양, 천체 밝기
float4x4 _SkySpin;     // 별이 도는 각

float3 SkyHash(float3 p) { p = frac(p * float3(.1031, .1030, .0973)); p += dot(p, p.yxz + 33.33); return frac((p.xxy + p.yxx) * p.zyx); }

/// 별: 정육면체 면을 칸으로 나눠 칸마다 하나 있거나 없다.
float3 Stars(float3 d)
{
    float3 a = abs(d); float m = max(a.x, max(a.y, a.z)); float face = m == a.x ? (d.x > 0 ? 0 : 1) : m == a.y ? (d.y > 0 ? 2 : 3) : (d.z > 0 ? 4 : 5);
    float2 q = (m == a.x ? d.yz : m == a.y ? d.xz : d.xy) / m, p = q * 46; float2 cell = floor(p);
    float3 h = SkyHash(float3(cell + 100, face * 17 + 3)), k = SkyHash(float3(cell + 311, face * 29 + 7)); float2 off = (frac(p) - (.15 + .7 * h.xy)) * m; // m으로 나눈 만큼 되돌려 모서리에서 커지지 않게
    float size = lerp(.030, .062, k.x * k.x), lum = h.z * h.z * h.z * h.z * 2.6 + .10; float twinkle = .82 + .18 * sin(_Time.y * (2 + 3 * k.y) + k.z * 40);
    float tilt = dot(d, float3(.36, .48, .8)) * 3.2, band = exp(-tilt * tilt), dust; float3 w3 = a * a * a * a; w3 /= w3.x + w3.y + w3.z; // 면마다 따로 읽으면 하늘에 네모난 이음매가 선다: 세 방향을 섞는다
    dust = SAMPLE_TEXTURE2D_LOD(_RpgNoise, sampler_LinearRepeat, d.yz * .23, 0).r * w3.x + SAMPLE_TEXTURE2D_LOD(_RpgNoise, sampler_LinearRepeat, d.xz * .23 + .37, 0).r * w3.y + SAMPLE_TEXTURE2D_LOD(_RpgNoise, sampler_LinearRepeat, d.xy * .23 + .71, 0).r * w3.z;
    float3 col = lerp(float3(1, .78, .60), float3(.72, .84, 1), k.y);
    return col * (lum * twinkle * smoothstep(size, size * .25, length(off)) * step(h.x * .5 + k.z * .5, .45 + .35 * band)) + float3(.040, .046, .062) * (band * dust * dust); // 별이 몰린 띠
}

float3 AddMoon(float3 c, float3 d, float4 moon, float3 tint, float gain, float channel)
{
    float3 m = moon.xyz; if (dot(d, m) < 1 - moon.w * moon.w) return c;
    float3 x = normalize(cross(float3(0, 1, 0), m)), y = cross(m, x); float2 p = float2(dot(d, x), dot(d, y)) / moon.w; float q = dot(p, p); if (q >= 1) return c;
    float3 n = p.x * x + p.y * y - sqrt(1 - q) * m; float2 tex = SAMPLE_TEXTURE2D_LOD(_SkyMoonTex, sampler_LinearClamp, p * .5 + .5, 0).rg;
    float edge = saturate((1 - sqrt(q)) * moon.w / .0021); float lit = pow(saturate(dot(n, _SkySun.xyz) * 1.1 + .12), .8) * pow(clamp(lerp(tex.r, tex.g, channel) * 1.5, .25, 1.4), 2.2) * edge * clamp(d.y / .5, .35, 1);
    return pow(abs(pow(abs(c), 2.2) + lit * gain * tint), 1 / 2.2);
}

/// 붙박인 천체의 밝기: 하늘이 밝은 한낮에는 흐릿한 낮달처럼 녹고, 밤에는 별보다 조금 밝다. 가장 뚜렷한 때는 해가 낮을 때다
float GiantLight() { float s = dot(_SkyZenith.rgb + _SkyHorizon.rgb, .1667), n = saturate(s / .14); return .95 * exp(-1.5 * (s - .14)) * n * n; }

float3 SkyColor(float3 d, bool full)
{
    float up = max(d.y, 0), u = .5 - atan2(d.z, d.x) * INV_TWO_PI + _SkyHorizon.w, v = .5 + asin(clamp(d.y, -1, 1)) * INV_PI;
    float3 c = SAMPLE_TEXTURE2D_LOD(_SkyBaseTex, sampler_LinearRepeat, float2(u, clamp(v, .002, .998)), 0).rgb; float lum = dot(c, 1. / 3);
    float side = saturate(dot(d.xz, _SkySun.xz) * .5 + .5); float3 tint = lerp(_SkyHorizon.rgb, _SkyZenith.rgb, smoothstep(0, .6, d.y)) + _SkySide.rgb * (pow(side, 9) * exp(-up * 5)); // 금색은 해 둘레에만: 넓게 번지면 하늘 전체가 갈색이 된다
    float away = saturate(.5 - .5 * dot(d.xz, _SkySun.xz) / max(1e-3, length(d.xz) * length(_SkySun.xz))); away *= away; float belt = (up - .17) / .13; tint += away * (_SkyAnti.rgb * (exp(-belt * belt) + .30 * exp(-up * 1.6)) + dot(_SkyAnti.rgb, .333) * smoothstep(.10, .55, up) * float3(.24, .40, .74)); // 높은 곳은 푸르게. 땅그림자 위에 뜨는 붉은 띠. 그 아래는 푸르게 남는다
    float cosine = dot(d, _SkySun.xyz), a = FastACos(clamp(cosine, -1, 1)) * (180 * INV_PI); // 해와 이루는 각(도)
    c *= tint * (1 + _SkyGlow.rgb * (3 * exp(-a / 27) + 4.2 * exp(-a / 4.5) + 32 * exp(-a / 1.2)));
    float torn = 0;
    UNITY_BRANCH if (_SkyTorn.x > .002) // 높은 하늘을 가로지르는 찢긴 구름. 해 쪽은 속이 타고, 반대쪽은 푸른 회색이다
    {
        float2 p = d.xz / (up + .16), q = float2(p.x * .906 + p.y * .423, p.y * .906 - p.x * .423) + _SkyCover.zw * 4; float n = SAMPLE_TEXTURE2D_LOD(_RpgNoise, sampler_LinearRepeat, q * float2(.05, .13), 0).r * .55 + SAMPLE_TEXTURE2D_LOD(_RpgNoise, sampler_LinearRepeat, q * float2(.16, .46) + float2(.3, .1), 0).g * .30 + SAMPLE_TEXTURE2D_LOD(_RpgNoise, sampler_LinearRepeat, q * float2(.6, 1.5), 0).a * .15;
        torn = smoothstep(1 - _SkyTorn.x, 1.22 - _SkyTorn.x, n) * saturate((up - .03) * 9) * .85; float s6 = pow(side, 18); c = lerp(c, _SkyZenith.rgb * (.95 - .45 * side) + _SkyHorizon.rgb * .14 + _SkySide.rgb * (s6 * .55) + _SkyAnti.rgb * (away * exp(-up * 1.3) * (.35 + 1.1 * smoothstep(.45, .85, n))), torn);
    }
    c = lerp(c, _SkyHorizon.rgb * float3(.62, .50, .38), saturate(_SkySide.r) * .6 * exp(-up * 13)); // 해가 낮을 때 산 가까운 하늘은 먼지색으로 녹는다. 한낮과 밤에는 0
    if (full)
    {
        UNITY_BRANCH if (_SkyZenith.w > .002) c += Stars(mul((float3x3)_SkySpin, d)) * (_SkyZenith.w * saturate(1 - (lum - (.62 - .37 * up)) * 6) * saturate(up * 4)); // 구름 뒤와 지평선 가까이는 흐리다
        UNITY_BRANCH if (_SkyGlow.w > .001) // 행성 고리: 기울어진 면을 얇은 띠로
        {
            float r = abs(dot(d, _SkyRing.xyz) - .22) * 9; float band = saturate(1 - r) * (.55 + .45 * sin(r * 34)) * saturate(up * 3); c += float3(.30, .26, .22) * _SkyHorizon.rgb * (band * _SkyGlow.w);
        }
        UNITY_BRANCH if (_SkyGiant.w > 0 && dot(d, _SkyGiant.xyz) > 1 - _SkyGiant.w * _SkyGiant.w)
        {
            float3 m = _SkyGiant.xyz, x = normalize(cross(float3(0, 1, 0), m)), y = cross(m, x); float2 p = float2(dot(d, x), dot(d, y)) / _SkyGiant.w; float q = dot(p, p);
            if (q < 1)
            {
                float3 n = p.x * x + p.y * y - sqrt(1 - q) * m; float w = SAMPLE_TEXTURE2D_LOD(_RpgNoise, sampler_LinearRepeat, p * float2(.10, .35) + .2, 0).r - .5, band = 1 + .12 * sin(p.y * 17 + w * 5) + .05 * sin(p.y * 41 + w * 9);
                float lit = pow(saturate(dot(n, _SkySun.xyz) + .30), 1.2) * band * saturate((1 - sqrt(q)) * 30), melt = saturate((d.y - .10) * 2) * (1 - torn * .9); c = c * (1 - .12 * melt * (1 - saturate(lit))) + float3(1, .80, .60) * (GiantLight() * lit * melt * _SkyTorn.y);
            }
        }
        c += _SkySunColor.rgb * (_SkySun.w * smoothstep(.62, .48, a) * saturate(d.y * 60 + .5));
        c = AddMoon(c, d, _SkyMoon2, float3(.75, .88, 1), .42 * _SkySide.w, 1); c = AddMoon(c, d, _SkyMoon1, float3(1, .80, .62), .34 * _SkySide.w, 0);
    }
    UNITY_BRANCH if (_SkyCover.x > .002) // 날씨가 몰고 온 구름
    {
        float2 p = d.xz / (up + .14); float n = SAMPLE_TEXTURE2D_LOD(_RpgNoise, sampler_LinearRepeat, p * .085 + _SkyCover.zw, 0).r * .7 + SAMPLE_TEXTURE2D_LOD(_RpgNoise, sampler_LinearRepeat, p * .27 + _SkyCover.zw * 2.1, 0).g * .3;
        float w = smoothstep(1 - _SkyCover.x, 1.3 - _SkyCover.x * .9, n + saturate(.18 - up) * 2); float body = SAMPLE_TEXTURE2D_LOD(_RpgNoise, sampler_LinearRepeat, p * .05 - _SkyCover.zw * .6, 0).b;
        c = lerp(c, _SkyCoverColor.rgb * (.72 + .5 * body + .2 * n) + _SkyCoverColor.w * float3(.75, .85, 1) * (.3 + body), w * _SkyCover.y);
    }
    return c;
}
#endif
