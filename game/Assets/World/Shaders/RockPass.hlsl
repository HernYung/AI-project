// 가까이서 점토처럼 보이는 바위에 결을 더한다: 갈라진 틈과 알갱이(세 방향에서 비춘 그림), 층마다 다른 색, 윗면의 흙먼지.
// 물건 좌표로 비추므로 옮기거나 기울여도 결이 흐르지 않는다. 반들거리는 곳(결정, 쇠)은 그대로 둔다.
#ifndef RPG_ROCK_PASS
#define RPG_ROCK_PASS
#include "Packages/com.unity.render-pipelines.universal/Shaders/LitForwardPass.hlsl"
TEXTURE2D(_RockDetail); SAMPLER(sampler_RockDetail);
//ROCK-BEGIN
half4 RockTri(TEXTURE2D_PARAM(t, sm), float3 p, half3 w, out half3 bump)
{
    half4 a = SAMPLE_TEXTURE2D(t, sm, p.zy), b = SAMPLE_TEXTURE2D(t, sm, p.xz), c = SAMPLE_TEXTURE2D(t, sm, p.xy);
    half2 ga = a.ba * 2 - 1, gb = b.ba * 2 - 1, gc = c.ba * 2 - 1;      // B는 오른쪽, A는 위쪽으로 높아지는 기울기
    bump = half3(0, -ga.y, -ga.x) * w.x + half3(-gb.x, 0, -gb.y) * w.y + half3(-gc.x, -gc.y, 0) * w.z;
    return a * w.x + b * w.y + c * w.z;
}
void RockLook(TEXTURE2D_PARAM(t, sm), float3 p, half3 n, half up, float dist, inout half3 albedo, inout half smoothness, inout half occlusion, half metallic, out half3 bump)
{
    half k = (1 - smoothstep(.45, .65, smoothness)) * (1 - smoothstep(.2, .5, metallic)); half3 w = pow(abs(n), 4); w /= w.x + w.y + w.z; half3 b1, b2;
    half4 d1 = RockTri(TEXTURE2D_ARGS(t, sm), p / 2.3, w, b1), d2 = RockTri(TEXTURE2D_ARGS(t, sm), p / .62 + .37, w, b2); half near = saturate(1.25 - dist / 26);
    half2 q = float2((p.x + p.z * .7) * .045, p.y * .21 + (d1.r - .5) * .12); half band = SAMPLE_TEXTURE2D_LOD(t, sm, q, 3).r + SAMPLE_TEXTURE2D_LOD(t, sm, q * float2(1, 3.1) + .5, 3).r - 1;      // 층 색
    half tone = 1 + (d1.r - .5) * 2.4 + (d2.r - .5) * 1.5 * near + band * 2.2; half cav = lerp(1, d1.g, .85) * lerp(1, d2.g, .6 * near); half l = dot(albedo, half3(.3, .59, .11));
    half3 c = lerp(albedo, l * half3(1.16, .96, .82), .35) * .80 * clamp(tone, .45, 1.5) * lerp(.34, 1, cav); half dust = smoothstep(.62, .9, up) * saturate(.4 + (d1.r - .5) * 4) * .5; c = lerp(c, half3(.23, .155, .095), dust);
    albedo = lerp(albedo, c, k); smoothness = lerp(smoothness, clamp(smoothness * .7 + (d2.r - .5) * .3, .03, .4), k); occlusion *= lerp(1, lerp(.55, 1, cav), k); bump = (b1 * 1.15 + b2 * .55 * near) * k;
}
//ROCK-END
void RockFragment(Varyings input, out half4 outColor : SV_Target0
#ifdef _WRITE_RENDERING_LAYERS
    , out uint outRenderingLayers : SV_Target1
#endif
)
{
    UNITY_SETUP_INSTANCE_ID(input); UNITY_SETUP_STEREO_EYE_INDEX_POST_VERTEX(input);
    SurfaceData surfaceData; InitializeStandardLitSurfaceData(input.uv, surfaceData);
#ifdef LOD_FADE_CROSSFADE
    LODFadeCrossFade(input.positionCS);
#endif
    InputData inputData; InitializeInputData(input, surfaceData.normalTS, inputData);
    float3x3 o2w = (float3x3)GetObjectToWorldMatrix(); float3 size = float3(length(o2w._m00_m10_m20), length(o2w._m01_m11_m21), length(o2w._m02_m12_m22)); half3 bump;
    float3 at = TransformWorldToObject(input.positionWS) * size; half3 side = normalize(mul(half3(input.normalWS), (half3x3)o2w) / size);
    float3 lean = abs(o2w._m10_m11_m12) / size; bool zup = lean.z > lean.y; if (zup) { at = at.xzy; side = side.xzy; }      // 모형에 따라 z가 위다. 층은 늘 가로로 눕는다
    RockLook(TEXTURE2D_ARGS(_RockDetail, sampler_RockDetail), at, side, inputData.normalWS.y, distance(input.positionWS, _WorldSpaceCameraPos), surfaceData.albedo, surfaceData.smoothness, surfaceData.occlusion, surfaceData.metallic, bump);
    if (zup) bump = bump.xzy;
    half3 g = mul((half3x3)o2w, bump / size); half3 face = inputData.normalWS; g -= face * dot(g, face); inputData.normalWS = normalize(face + g);
    SETUP_DEBUG_TEXTURE_DATA(inputData, UNDO_TRANSFORM_TEX(input.uv, _BaseMap));
#if defined(_DBUFFER)
    ApplyDecalToSurfaceData(input.positionCS, surfaceData, inputData);
#endif
    InitializeBakedGIData(input, inputData);
    half4 color = UniversalFragmentPBR(inputData, surfaceData); color.rgb = MixFog(color.rgb, inputData.fogCoord); color.a = OutputAlpha(color.a, IsSurfaceTypeTransparent(_Surface)); outColor = color;
#ifdef _WRITE_RENDERING_LAYERS
    outRenderingLayers = EncodeMeshRenderingLayer();
#endif
}
#endif
