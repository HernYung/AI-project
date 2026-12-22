// 자국: 상자 안에 든 화면 화소에 그림을 붙인다(깊이로 자리를 찾는다). URP 데칼 기능이 필요 없고 한 번에 다 그린다.
Shader "RPG/Fx/Decal"
{
    Properties { _DecalA("색, 알파", 2D) = "black" {} _DecalB("노멀 xy, 매끈함, 잔불", 2D) = "gray" {} }
    SubShader
    {
        Tags { "RenderPipeline" = "UniversalPipeline" "Queue" = "Transparent-120" "RenderType" = "Transparent" "IgnoreProjector" = "True" }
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
            #define _SURFACE_TYPE_TRANSPARENT 1
            #include_with_pragmas "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Fog.hlsl"
            #include "FxCommon.hlsl"
            struct D { float4 a, b, c, d, e; }; // a: 자리, 반 너비  b: 면 방향, 반 깊이  c: 가로 축, 반 높이  d: 칸, 진하기, 열, 번짐 0~1  e: 색, 젖음
            StructuredBuffer<D> _FxD; TEXTURE2D(_DecalA); SAMPLER(sampler_DecalA); TEXTURE2D(_DecalB);
            struct V { float4 cs : SV_POSITION; nointerpolation uint id : TEXCOORD0; };

            V Vert(float3 pos : POSITION, uint id : SV_InstanceID)
            {
                D d = _FxD[id]; float3 y = cross(d.b.xyz, d.c.xyz); V o; o.cs = TransformWorldToHClip(d.a.xyz + d.c.xyz * (pos.x * 2 * d.a.w) + y * (pos.y * 2 * d.c.w) + d.b.xyz * (pos.z * 2 * d.b.w)); o.id = id; return o;
            }

            half4 Frag(V i) : SV_Target
            {
                D d = _FxD[i.id]; float2 screen = GetNormalizedScreenSpaceUV(i.cs); float3 ws = FxSceneWorld(screen), at = ws - d.a.xyz, tx = d.c.xyz, n = d.b.xyz, ty = cross(n, tx); float3 g = normalize(cross(ddy(ws), ddx(ws))); // 갈라지는 가지보다 먼저 센다
                float3 v = GetWorldSpaceNormalizeViewDir(ws); if (dot(g, v) < 0) g = -g; float3 q = float3(dot(at, tx) / d.a.w, dot(at, ty) / d.c.w, dot(at, n) / d.b.w); clip(1 - max(abs(q.x), max(abs(q.y), abs(q.z)))); float face = smoothstep(0.25, 0.6, dot(g, n)); clip(face - 0.01);
                float eye = dot(ws - GetCameraPositionWS(), -UNITY_MATRIX_V[2].xyz), texel = 256 * eye * 2 / (UNITY_MATRIX_P._m11 * _ScreenParams.y) / (2 * d.a.w) * (UNITY_MATRIX_P._m11 < 0 ? -1 : 1), lod = clamp(log2(max(texel, 1)), 0, 5), edge = 0.5 * exp2(lod) / 256;
                float grow = lerp(0.35, 1, d.d.w); float2 uv = q.xy / grow; clip(1 - max(abs(uv.x), abs(uv.y))); uv = clamp(uv * 0.5 + 0.5, edge, 1 - edge); float2 cell = float2(fmod(d.d.x, 4), 3 - floor(d.d.x / 4)); uv = (cell + uv) / 4;
                float4 a = SAMPLE_TEXTURE2D_LOD(_DecalA, sampler_DecalA, uv, lod), b = SAMPLE_TEXTURE2D_LOD(_DecalB, sampler_DecalA, uv, lod); float alpha = saturate(a.a * d.d.y) * face * smoothstep(1, 0.7, abs(q.z)); clip(alpha - 0.004);
                float2 xy = (b.rg * 2 - 1) * saturate(a.a * 1.5); float3 nn = normalize(tx * xy.x + ty * xy.y + lerp(g, n, 0.35) * sqrt(saturate(1 - dot(xy, xy)))); float wet = d.e.w;
                float3 rgb = FxLit(a.rgb * d.e.rgb, nn, v, ws, lerp(b.b * 0.6, b.b, wet), 0, screen, nn, wet * 0.8 * b.b) * alpha; float ember = b.a * d.d.z; if (d.d.z > 0) rgb += FxHeat(ember * (0.75 + 0.35 * FxNoise(uv * 3 + _Time.y * 0.05).r)) * alpha; else rgb += d.e.rgb * b.a * -d.d.z * alpha; // 식어 가는 잔불, 또는 제 색으로 빛남
                return half4(MixFogColor(rgb, unity_FogColor.rgb * alpha, (float)FxFog(ws)), alpha);
            }
            ENDHLSL
        }
    }
}
