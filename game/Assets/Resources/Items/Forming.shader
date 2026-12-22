// 빛에서 굳어 가는 물건: _Level(월드 높이) 아래는 실제 모습, 경계는 청백색 띠, 위는 점점이 비치는 윤곽.
Shader "RPG/Forming"
{
    Properties
    {
        _BaseMap ("Base", 2D) = "white" {}
        _BaseColor ("Color", Color) = (1,1,1,1)
        [HDR] _EmissionColor ("Emission", Color) = (0,0,0,1)
        [HDR] _Glow ("Glow", Color) = (1.2, 2.6, 4.0, 1)
        _Level ("Level", Float) = 0
        _Band ("Band", Float) = 0.02
    }
    SubShader
    {
        Tags { "RenderType" = "TransparentCutout" "Queue" = "AlphaTest" "RenderPipeline" = "UniversalPipeline" }
        Pass
        {
            Name "Forward"
            Tags { "LightMode" = "UniversalForward" }
            Cull Off
            HLSLPROGRAM
            #pragma vertex Vert
            #pragma fragment Frag
            #include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Core.hlsl"
            #include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Lighting.hlsl"
            #include "Packages/com.unity.render-pipelines.core/ShaderLibrary/Random.hlsl"

            TEXTURE2D(_BaseMap); SAMPLER(sampler_BaseMap);
            CBUFFER_START(UnityPerMaterial)
                float4 _BaseMap_ST;
                half4 _BaseColor, _EmissionColor, _Glow;
                float _Level, _Band;
            CBUFFER_END

            struct Attributes { float4 positionOS : POSITION; float3 normalOS : NORMAL; float2 uv : TEXCOORD0; };
            struct Varyings { float4 positionCS : SV_POSITION; float3 positionWS : TEXCOORD0; float3 normalWS : TEXCOORD1; float2 uv : TEXCOORD2; };

            Varyings Vert(Attributes v)
            {
                Varyings o; o.positionWS = TransformObjectToWorld(v.positionOS.xyz); o.positionCS = TransformWorldToHClip(o.positionWS);
                o.normalWS = TransformObjectToWorldNormal(v.normalOS); o.uv = TRANSFORM_TEX(v.uv, _BaseMap); return o;
            }

            half4 Frag(Varyings i) : SV_Target
            {
                float over = i.positionWS.y - _Level; float3 view = normalize(GetWorldSpaceViewDir(i.positionWS)); float3 n = normalize(i.normalWS);
                half rim = pow(1.0 - saturate(abs(dot(n, view))), 2.0); half band = exp(-abs(over) / max(_Band, 0.001));
                if (over > 0.0)
                {
                    float scan = 0.5 + 0.5 * sin(i.positionWS.y * 420.0 - _Time.y * 9.0); half show = saturate(rim * 0.7 + band + scan * 0.10);
                    clip(show - InterleavedGradientNoise(i.positionCS.xy, 0) - 0.02); return half4(_Glow.rgb * (0.35 + band), 1);
                }
                half3 albedo = SAMPLE_TEXTURE2D(_BaseMap, sampler_BaseMap, i.uv).rgb * _BaseColor.rgb; Light sun = GetMainLight(); if (dot(n, view) < 0.0) n = -n;
                half3 light = SampleSH(n) + sun.color * saturate(dot(n, sun.direction)); return half4(albedo * light + _EmissionColor.rgb + _Glow.rgb * band, 1);
            }
            ENDHLSL
        }
    }
}
