// 홀로그램: 가로 줄, 테두리 빛, 가끔 어긋남. 어느 물체에나 재질로 씌운다.
Shader "RPG/Fx/Holo"
{
    Properties { _BaseMap("색", 2D) = "white" {} [HDR] _Color("색", Color) = (0.25,1.3,1.8,1) _Show("보이는 정도", Range(0,1)) = 1 _Lines("1m의 줄 수", Float) = 160 }
    SubShader
    {
        Tags { "RenderPipeline" = "UniversalPipeline" "Queue" = "Transparent" "RenderType" = "Transparent" "IgnoreProjector" = "True" }
        HLSLINCLUDE
        #pragma target 4.5
        #include_with_pragmas "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Fog.hlsl"
        #include "FxCommon.hlsl"
        TEXTURE2D(_BaseMap); SAMPLER(sampler_BaseMap); CBUFFER_START(UnityPerMaterial) float4 _BaseMap_ST; float4 _Color; float _Show, _Lines; CBUFFER_END
        struct A { float4 pos : POSITION; float3 n : NORMAL; float2 uv : TEXCOORD0; UNITY_VERTEX_INPUT_INSTANCE_ID }; struct V { float4 cs : SV_POSITION; float2 uv : TEXCOORD0; float3 ws : TEXCOORD1; float3 n : TEXCOORD2; };
        V Vert(A i)
        {
            UNITY_SETUP_INSTANCE_ID(i); V o; o.ws = TransformObjectToWorld(i.pos.xyz); float t = floor(_Time.y * 14), slip = step(0.93, FxHash(t)) * step(0.6, FxHash(floor(o.ws.y * 9) + t)); o.ws += UNITY_MATRIX_V[0].xyz * slip * (FxHash(t + 3) - 0.5) * 0.12; o.cs = TransformWorldToHClip(o.ws); o.uv = TRANSFORM_TEX(i.uv, _BaseMap); o.n = TransformObjectToWorldNormal(i.n); return o;
        }
        ENDHLSL
        Pass { Tags { "LightMode" = "SRPDefaultUnlit" } ZWrite On ColorMask 0 Cull Back
            HLSLPROGRAM
            #pragma vertex Vert
            #pragma fragment Frag
            #pragma multi_compile_instancing
            half4 Frag(V i) : SV_Target { clip(_Show - FxHash2(floor(i.cs.xy / 3)) - 0.001); return 0; }
            ENDHLSL
        }
        Pass { Tags { "LightMode" = "UniversalForward" } Blend One One ZWrite Off ZTest LEqual Cull Back
            HLSLPROGRAM
            #pragma vertex Vert
            #pragma fragment Frag
            #pragma multi_compile_instancing
            half4 Frag(V i) : SV_Target
            {
                float3 v = GetWorldSpaceNormalizeViewDir(i.ws); float edge = pow(1 - saturate(dot(normalize(i.n), v)), 2), y = i.ws.y * _Lines, wide = saturate(1 - fwidth(y) * 0.8), scan = lerp(0.6, 0.35 + 0.65 * smoothstep(0.25, 0.6, abs(frac(y - _Time.y * 2) - 0.5) * 2), wide), roll = smoothstep(0.96, 1, sin(i.ws.y * 3 - _Time.y * 2.4) * 0.5 + 0.5), flick = 0.9 + 0.1 * FxHash(floor(_Time.y * 30));
                clip(_Show - FxHash2(floor(i.cs.xy / 3)) - 0.001); float lum = dot(SAMPLE_TEXTURE2D(_BaseMap, sampler_BaseMap, i.uv).rgb, 0.333); float3 c = _Color.rgb * ((0.10 + lum * 0.55) * scan + edge * 0.9 + roll * 0.35) * flick * smoothstep(0, 0.3, _Show); return half4(MixFogColor(c, float3(0, 0, 0), (float)FxFog(i.ws)), 0);
            }
            ENDHLSL
        }
    }
}
