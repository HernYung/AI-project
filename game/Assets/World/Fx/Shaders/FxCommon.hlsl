// 효과 셰이더가 함께 쓰는 것: 입자 자료, 네모 펼치기, 빛(연기용·물체용), 부드러운 겹침, 안개.
#ifndef RPG_FX_COMMON
#define RPG_FX_COMMON
#include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Core.hlsl"
#include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Lighting.hlsl"
#include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/DeclareDepthTexture.hlsl"
#include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/DeclareOpaqueTexture.hlsl"

struct FxP { float4 a, b, c, d; }; // a: 자리, 크기  b: 늘일 축(반 길이), 돌림  c: 색  d: 나이 0~1, 열, 종류, 씨앗
StructuredBuffer<FxP> _FxP; int _FxStart;
float4 _FxAmbUp, _FxAmbSide, _FxAmbDown; // FxCore가 넣는 둘레 빛
TEXTURE2D(_FxNoise); SAMPLER(sampler_FxNoise); // R 구름, G 핏줄, B 칸 금, A 알갱이

float FxHash(float n) { return frac(sin(n * 91.3458) * 47453.5453); }
float FxHash2(float2 p) { return frac(sin(dot(p, float2(127.1, 311.7))) * 43758.5453); }
float4 FxNoise(float2 uv) { return SAMPLE_TEXTURE2D_LOD(_FxNoise, sampler_FxNoise, uv, 0); }
float FxLine(float x) { float2 i = floor(x) + float2(0, 1); float f = frac(x); f = f * f * (3 - 2 * f); return lerp(FxHash(i.x), FxHash(i.y), f) * 2 - 1; }

/// 달궈진 것의 색. 0 꺼짐, 1 흰 노랑. 블룸이 받도록 1을 넘긴다.
float3 FxHeat(float t) { t = saturate(t); return float3(t * 6.0, pow(t, 2.0) * 3.1, pow(t, 3.6) * 1.5) * smoothstep(0.02, 0.2, t); }

float3 FxAmbient(float3 n) { float3 s = _FxAmbSide.rgb; return n.y > 0 ? lerp(s, _FxAmbUp.rgb, n.y) : lerp(s, _FxAmbDown.rgb, -n.y); }
float FxEye(float3 ws) { return -TransformWorldToView(ws).z; }
float FxSceneEye(float2 uv) { float d = SampleSceneDepth(uv); if (unity_OrthoParams.w > 0.5) return 1e4; return LinearEyeDepth(d, _ZBufferParams); }
/// 물체와 만나는 곳과 눈 바로 앞을 부드럽게 지운다.
float FxSoft(float2 uv, float eye, float soft, float near) { return saturate((FxSceneEye(uv) - eye) / max(soft, 0.001)) * saturate((eye - _ProjectionParams.y) / max(near, 0.001)); }
float FxFog(float3 ws) { return InitializeInputDataFog(float4(ws, 1), 0); }

struct FxQuad { float3 ws; float2 uv; float3 right, up; };
/// 꼭짓점 번호로 네모를 편다. 축이 있으면 그쪽으로 늘이고, 없으면 카메라를 본다.
FxQuad FxExpand(FxP p, uint vid)
{
    static const float2 corner[6] = { float2(-1, -1), float2(-1, 1), float2(1, 1), float2(-1, -1), float2(1, 1), float2(1, -1) };
    float2 k = corner[vid % 6]; FxQuad q; float half_ = p.a.w * 0.5; float len = dot(p.b.xyz, p.b.xyz);
    if (len > 1e-8)
    {
        float3 at = p.a.xyz + p.b.xyz * k.y, view = GetCameraPositionWS() - at, side = cross(p.b.xyz, view); float s = length(side);
        side = s > 1e-5 ? side / s : UNITY_MATRIX_V[0].xyz; q.ws = at + side * (k.x * half_); q.right = side; q.up = p.b.xyz / sqrt(len);
    }
    else
    {
        float s, c; sincos(p.b.w, s, c); float3 r = UNITY_MATRIX_V[0].xyz, u = UNITY_MATRIX_V[1].xyz; q.right = r * c + u * s; q.up = u * c - r * s; q.ws = p.a.xyz + (q.right * k.x + q.up * k.y) * half_;
    }
    q.uv = k * 0.5 + 0.5; return q;
}

/// 센 손전등이 코앞의 먼지를 하얗게 태우지 않게 한 등의 밝기를 자른다.
float3 FxCap(float3 c) { return c * min(1, 8 / max(max(c.r, c.g), max(c.b, 1e-4))); }

/// 여러 점빛을 한 색과 한 방향으로 모은다(연기는 입자마다 한 번만 센다).
void FxLamps(float3 ws, float2 screen, out float3 color, out float3 dir)
{
    color = 0; dir = 0;
#if defined(_ADDITIONAL_LIGHTS)
    InputData inputData = (InputData)0; inputData.positionWS = ws; inputData.normalizedScreenSpaceUV = saturate(screen); uint n = GetAdditionalLightsCount();
    LIGHT_LOOP_BEGIN(n)
        Light l = GetAdditionalLight(lightIndex, ws, half4(1, 1, 1, 1)); float3 c = FxCap(l.color * min(l.distanceAttenuation, 4.0)); color += c; dir += l.direction * dot(c, float3(0.3, 0.6, 0.1));
    LIGHT_LOOP_END
#endif
    dir = dot(dir, dir) > 1e-8 ? normalize(dir) : float3(0, 1, 0);
}

/// 데칼, 파편, 점막에 쓰는 가벼운 빛: 햇빛과 그림자, 점빛, 둘레 빛, 반짝임.
float3 FxLit(float3 albedo, float3 n, float3 v, float3 ws, float smooth, float metal, float2 screen, float3 clearN, float clear)
{
    float3 f0 = lerp(0.04, albedo, metal), diff = albedo * (1 - metal), sum = diff * FxAmbient(n), r = reflect(-v, n); float nv = saturate(dot(n, v)), rough = 1 - smooth, power = exp2(1 + 10 * smooth), norm = (power + 8) * 0.04;
    float3 sky = GlossyEnvironmentReflection((half3)r, (half)rough, 1); sum += sky * (f0 + (max(smooth, f0) - f0) * pow(1 - nv, 5)); float3 rc = reflect(-v, clearN);
    if (clear > 0) sum = sum * (1 - clear * 0.1) + GlossyEnvironmentReflection((half3)rc, 0.12h, 1) * clear * (0.04 + 0.96 * pow(1 - saturate(dot(clearN, v)), 5));
    Light m = GetMainLight(TransformWorldToShadowCoord(ws));
    #define FX_ONE(L, C) { float3 h = normalize(L + v); float nl = saturate(dot(n, L)); sum += (C) * (nl * (diff + f0 * norm * pow(saturate(dot(n, h)), power)) + clear * saturate(dot(clearN, L)) * 2.5 * pow(saturate(dot(clearN, h)), 420)); }
    FX_ONE(m.direction, m.color * m.shadowAttenuation)
#if defined(_ADDITIONAL_LIGHTS)
    InputData inputData = (InputData)0; inputData.positionWS = ws; inputData.normalizedScreenSpaceUV = screen; uint count = GetAdditionalLightsCount();
    LIGHT_LOOP_BEGIN(count)
        Light l = GetAdditionalLight(lightIndex, ws, half4(1, 1, 1, 1)); FX_ONE(l.direction, FxCap(l.color * l.distanceAttenuation))
    LIGHT_LOOP_END
#endif
    return sum;
}
/// 깊이 그림에서 그 화소의 세계 자리와 면 방향을 얻는다.
float3 FxSceneWorld(float2 uv) { return ComputeWorldSpacePosition(uv, SampleSceneDepth(uv), UNITY_MATRIX_I_VP); }
#endif
