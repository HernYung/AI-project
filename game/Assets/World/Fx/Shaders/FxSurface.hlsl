// FxSurface의 모든 패스가 함께 쓰는 재질 값과 지우기. 이름은 URP Lit과 같아서 원래 재질을 그대로 옮겨 받는다.
#ifndef RPG_FX_SURFACE
#define RPG_FX_SURFACE
#include "FxCommon.hlsl"
TEXTURE2D(_BaseMap); SAMPLER(sampler_BaseMap); TEXTURE2D(_BumpMap); TEXTURE2D(_MetallicGlossMap); TEXTURE2D(_OcclusionMap); TEXTURE2D(_EmissionMap);
CBUFFER_START(UnityPerMaterial)
float4 _BaseMap_ST; float4 _BaseColor; float4 _EmissionColor; float4 _EdgeColor; float4 _BioColor; float4 _TransColor; float4 _CrystalColor;
float _Cutoff, _Smoothness, _Metallic, _BumpScale, _OcclusionStrength, _HasMask, _AlphaClip, _UvScale;
float _Build, _BuildLow, _BuildHigh, _BuildX, _BuildZ, _Dissolve, _DissolveKind, _Bio, _BioFlow, _Trans, _Wet, _Char, _Rot, _Crystal, _Flash;
CBUFFER_END

/// 남길지(양수) 버릴지(음수). band = 경계에서 빛날 정도, grain = 아직 안 채워진 쪽에 뜬 알갱이인가
float FxKeep(float3 ws, float2 uv, float alpha, out float band)
{
    band = 0; float keep = lerp(1, alpha - _Cutoff, _AlphaClip);
    if (_Build < 0.9999)
    {
        float tall = max(_BuildHigh - _BuildLow, 0.01), layer = clamp(tall / 26, 0.012, 0.12), h = (ws.y - _BuildLow) / layer, n = FxNoise(ws.xz * 0.6).r, front = _Build * (tall / layer + 4), row = floor(h), turn = frac(atan2(ws.z - _BuildZ, ws.x - _BuildX) * 0.15915 + row * 0.381);
        float done = front - row - turn - n * 0.35; // 층마다 한 바퀴 돌며 채워진다
        float2 cell = floor(ws.xz / 0.018) + floor(ws.y / 0.018) * float2(17, 59); float speck = FxHash2(cell); // 앞서 모여드는 빛 알갱이
        keep = min(keep, done > 0 ? 1 : (speck < 0.32 * pow(saturate(1 + done / 3.2), 2) ? 1 : -1)); band = done > 0 ? exp(-done * 1.3) : 1;
        float seam = abs(frac(h) - 0.5) * 2; band += done > 0 ? smoothstep(0.86, 1, seam) * exp(-done * 0.45) * 0.8 : 0;
    }
    if (_Dissolve > 0.0001)
    {
        float2 p = uv * 2.2 * _UvScale; float n = FxNoise(p).r * 0.62 + FxNoise(p * 2.7 + 0.3).g * 0.2 + FxNoise(p * 5.3).a * 0.18, d = n * 0.98 + 0.01 - _Dissolve * 1.02; keep = min(keep, d); band = max(band, smoothstep(lerp(0.05, 0.14, _DissolveKind), 0, d));
    }
    return keep;
}
#endif
