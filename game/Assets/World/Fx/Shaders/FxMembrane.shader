// 둥지 점막: 땅과 벽을 덮는 젖은 막. 상자 안 화소에 붙는다. 핏줄이 뛰고 생체광이 흐르며, _Grow로 퍼진다.
Shader "RPG/Fx/Membrane"
{
    Properties { _Flesh("살 색", Color) = (0.13,0.022,0.035,1) _Bone("힘줄 색", Color) = (0.42,0.30,0.24,1) [HDR] _Glow("생체광", Color) = (0.15,1.5,1.35,1) _Grow("퍼진 정도", Range(0,1)) = 1 _Scale("무늬 크기(m)", Float) = 3 _Seed("씨앗", Float) = 0 }
    SubShader
    {
        Tags { "RenderPipeline" = "UniversalPipeline" "Queue" = "Transparent-130" "RenderType" = "Transparent" "IgnoreProjector" = "True" }
        Pass
        {
            Tags { "LightMode" = "UniversalForward" }
            Blend One OneMinusSrcAlpha ZWrite Off ZTest GEqual Cull Front
            HLSLPROGRAM
            #pragma target 4.5
            #pragma vertex Vert
            #pragma fragment Frag
            #pragma multi_compile _ _MAIN_LIGHT_SHADOWS _MAIN_LIGHT_SHADOWS_CASCADE
            #pragma multi_compile _ _ADDITIONAL_LIGHTS
            #pragma multi_compile_fragment _ _SHADOWS_SOFT _SHADOWS_SOFT_LOW _SHADOWS_SOFT_MEDIUM _SHADOWS_SOFT_HIGH
            #pragma multi_compile _ _CLUSTER_LIGHT_LOOP
            #pragma multi_compile _ _LIGHT_COOKIES
            #define _SURFACE_TYPE_TRANSPARENT 1
            #include_with_pragmas "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Fog.hlsl"
            #include "FxCommon.hlsl"
            CBUFFER_START(UnityPerMaterial) float4 _Flesh, _Bone, _Glow; float _Grow, _Scale, _Seed; CBUFFER_END
            float4 Vert(float4 pos : POSITION) : SV_POSITION { return TransformObjectToHClip(pos.xyz); }
            float Tall(float2 p, out float vein, out float cell) { float4 a = FxNoise(p), b = FxNoise(p * 2.3 + 0.37); vein = max(a.g, b.g * 0.6); cell = b.b; return a.r * 0.5 + vein * 0.55 + (1 - cell) * 0.12 + b.r * 0.15 + vein * 0.06 * sin(_Time.y * 1.7 + a.r * 14); }
            half4 Frag(float4 cs : SV_POSITION) : SV_Target
            {
                float2 screen = GetNormalizedScreenSpaceUV(cs); float3 ws = FxSceneWorld(screen), os = TransformWorldToObject(ws), g = normalize(cross(ddy(ws), ddx(ws))), v = GetWorldSpaceNormalizeViewDir(ws); if (dot(g, v) < 0) g = -g; clip(0.5 - max(abs(os.x), max(abs(os.y), abs(os.z))));
                float2 q = (abs(g.y) > 0.6 ? ws.xz : abs(g.x) > abs(g.z) ? ws.zy : ws.xy) / max(_Scale, 0.1) + _Seed; float vein, cell, x1, x2; float h = Tall(q, vein, cell), e = 0.006, hx = Tall(q + float2(e, 0), x1, x2), hy = Tall(q + float2(0, e), x1, x2);
                float r = length(os.xz) * 2 + (FxNoise(ws.xz * 0.11 + _Seed).r - 0.5) * 0.55 + (FxNoise(ws.xz * 0.37).r - 0.5) * 0.22 - vein * 0.10, front = _Grow * 1.0 - r, a = smoothstep(0, 0.05, front) * smoothstep(0.5, 0.36, abs(os.y)); clip(a - 0.004);
                float3 tx = normalize(cross(g, abs(g.y) > 0.9 ? float3(0, 0, 1) : float3(0, 1, 0))), ty = cross(g, tx), n = normalize(g - (tx * (hx - h) + ty * (hy - h)) / e * 0.045); float thick = smoothstep(0, 0.3, front);
                float3 alb = lerp(_Flesh.rgb * (0.6 + 0.8 * h), _Bone.rgb, vein * 0.4 * thick); float wet = 0.55 + 0.4 * thick; float3 c = FxLit(alb, n, v, ws, wet, 0, screen, normalize(lerp(g, n, 0.5)), 0.85);
                float pulse = pow(0.5 + 0.5 * sin(_Time.y * 1.7 - r * 9 + h * 5), 5); c += _Glow.rgb * (smoothstep(0.7, 1, vein) * (0.05 + pulse * 0.55) * thick + smoothstep(0.10, 0.02, front) * 0.15 * step(_Grow, 0.98)); c *= a; return half4(MixFogColor(c, unity_FogColor.rgb * a, (float)FxFog(ws)), a);
            }
            ENDHLSL
        }
    }
}
