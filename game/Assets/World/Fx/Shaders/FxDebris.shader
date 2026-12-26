// 튀는 조각: 바위, 쇳조각, 갑각, 살점. 빛을 받고, 뜨거우면 달아오른다.
Shader "RPG/Fx/Debris"
{
    SubShader
    {
        Tags { "RenderPipeline" = "UniversalPipeline" "Queue" = "Geometry" "RenderType" = "Opaque" }
        Pass
        {
            Tags { "LightMode" = "UniversalForward" }
            Cull Off
            HLSLPROGRAM
            #pragma target 4.5
            #pragma vertex Vert
            #pragma fragment Frag
            #pragma multi_compile _ _MAIN_LIGHT_SHADOWS _MAIN_LIGHT_SHADOWS_CASCADE
            #pragma multi_compile _ _ADDITIONAL_LIGHTS
            #pragma multi_compile _ _CLUSTER_LIGHT_LOOP
            #pragma multi_compile _ _LIGHT_COOKIES
            #define _SURFACE_TYPE_TRANSPARENT 1
            #include_with_pragmas "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Fog.hlsl"
            #include "FxCommon.hlsl"
            struct C { float4 a, q, c, d; }; // a: 자리, 크기  q: 돌림  c: 색, 열  d: 매끈함, 쇠, 씨앗, 0
            StructuredBuffer<C> _FxC;
            struct V { float4 cs : SV_POSITION; float3 n : TEXCOORD0; float3 ws : TEXCOORD1; float3 os : TEXCOORD2; nointerpolation uint id : TEXCOORD3; };
            float3 Turn(float4 q, float3 v) { return v + 2 * cross(q.xyz, cross(q.xyz, v) + q.w * v); }
            V Vert(float3 pos : POSITION, float3 normal : NORMAL, uint id : SV_InstanceID) { C c = _FxC[id + _FxStart]; V o; o.ws = c.a.xyz + Turn(c.q, pos * c.a.w); o.cs = TransformWorldToHClip(o.ws); o.n = Turn(c.q, normal); o.os = pos; o.id = id + _FxStart; return o; }
            half4 Frag(V i, bool front : SV_IsFrontFace) : SV_Target
            {
                C c = _FxC[i.id]; float3 n = normalize(i.n) * (front ? 1 : -1), v = GetWorldSpaceNormalizeViewDir(i.ws); float grain = FxNoise(i.os.xy * 0.7 + i.os.z * 0.5 + c.d.z).a;
                float3 rgb = FxLit(c.c.rgb * (0.7 + 0.6 * grain), n, v, i.ws, c.d.x, c.d.y, GetNormalizedScreenSpaceUV(i.cs), n, c.d.x > 0.7 && c.d.y < 0.5 ? 0.7 : 0) + FxHeat(c.c.w * (0.7 + 0.5 * grain)); return half4(MixFog(rgb, (float)FxFog(i.ws)), 1);
            }
            ENDHLSL
        }
    }
}
