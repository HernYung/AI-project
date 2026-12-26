// 투구 유리에 낀 것: 김(숨), 물방울(비), 먼지(모래), 금 3단계. 그림의 채널은 visor_marks.json대로다. UV 0~1 = 거리 1에서 u ±1.4, v ±.7875
// 가운데 시야는 아주 옅게 한다. 뒤의 장면은 읽지 않고 빛과 그늘만 얹는다. 깨끗하면 Visor.cs가 이 메시를 끈다.
Shader "RPG/VisorGlass"
{
    Properties
    {
        [NoScaleOffset] _BreathMap ("김", 2D) = "black" {}
        [NoScaleOffset] _RainMap ("물방울(선형)", 2D) = "black" {}
        [NoScaleOffset] _DustMap ("먼지", 2D) = "black" {}
        [NoScaleOffset] _CrackMap ("금(선형)", 2D) = "black" {}
        _Breath ("김 0~1", Range(0, 1)) = 0
        _Rain ("물 0~1", Range(0, 1)) = 0
        _Dust ("먼지 0~1", Range(0, 1)) = 0
        _Crack ("금 0~3", Range(0, 3)) = 0
        _Show ("전체 세기", Range(0, 1)) = 1
        _Centre ("가운데에 남는 정도", Range(0, 1)) = 0.1
    }
    SubShader
    {
        Tags { "RenderPipeline" = "UniversalPipeline" "Queue" = "Transparent+400" "RenderType" = "Transparent" "IgnoreProjector" = "True" }
        Pass
        {
            Tags { "LightMode" = "UniversalForward" }
            Blend One OneMinusSrcAlpha ZWrite Off ZTest LEqual Cull Off
            HLSLPROGRAM
            #pragma vertex Vert
            #pragma fragment Frag
            #include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Core.hlsl"
            #include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Lighting.hlsl"

            CBUFFER_START(UnityPerMaterial)
                float _Breath, _Rain, _Dust, _Crack, _Show, _Centre;
            CBUFFER_END
            TEXTURE2D(_BreathMap); SAMPLER(sampler_BreathMap);
            TEXTURE2D(_RainMap); SAMPLER(sampler_RainMap);
            TEXTURE2D(_DustMap); SAMPLER(sampler_DustMap);
            TEXTURE2D(_CrackMap); SAMPLER(sampler_CrackMap);

            struct A { float4 os : POSITION; float2 uv : TEXCOORD0; };
            struct V { float4 cs : SV_POSITION; float2 uv : TEXCOORD0; half3 around : TEXCOORD1; half3 sun : TEXCOORD2; };

            V Vert(A i)
            {
                V o; o.cs = TransformObjectToHClip(i.os.xyz); o.uv = i.uv; float3 ahead = -GetWorldToViewMatrix()[2].xyz; Light l = GetMainLight();
                o.around = max(SampleSH(half3(ahead)), 0) * 0.6 + max(SampleSH(half3(0, 1, 0)), 0) * 0.4; o.sun = l.color * pow(saturate(dot(ahead, l.direction)), 6); return o; // 해를 보면 때가 환하게 뜬다
            }

            /// 물방울 한 겹: rgb = 미리 곱한 빛, a = 덮는 정도. wet이 클수록 얇은 방울까지 나온다
            half4 Drops(float2 uv, float wet, half3 around, half3 sun)
            {
                half4 m = SAMPLE_TEXTURE2D(_RainMap, sampler_RainMap, uv); float on = m.a * smoothstep(1.02 - wet, 1.3 - wet, m.b + 0.3) * saturate(wet * 8); float2 slope = m.rg * 2 - 1;
                float up = saturate(0.5 - slope.y * 0.9), rim = saturate(dot(slope, slope) * 1.6); half3 c = around * (0.35 + 1.1 * up * up) + sun * 0.6 * up; return half4(c * rim, rim * 0.55) * on; // 방울 안은 위아래가 뒤집혀 아래쪽이 밝다
            }

            half4 Frag(V i) : SV_Target
            {
                float2 uv = i.uv, c = (uv - 0.5) * float2(1.78, 1.12); float edge = smoothstep(0.16, 0.62, length(c)), soft = lerp(_Centre, 1, edge); half3 light = i.around + i.sun * 0.5; half4 o;
                half4 dust = SAMPLE_TEXTURE2D(_DustMap, sampler_DustMap, uv); half a = dust.a * smoothstep(0, 1, _Dust * 1.15) * soft * 0.8; o = half4(dust.rgb * light * a, a);
                half4 fog = SAMPLE_TEXTURE2D(_BreathMap, sampler_BreathMap, uv); a = fog.a * _Breath * soft * 0.7; o = half4(fog.rgb * light * a, a) + o * (1 - a);
                float lane = uv.x * 9, seed = frac(floor(lane) * 0.37); // 흘러내리는 줄 아홉
                half4 still = Drops(uv, _Rain, i.around, i.sun), slide = Drops(float2(uv.x * 1.3 + 0.17, uv.y * 0.55 + _Time.y * 0.05 * (0.6 + seed)), _Rain * 0.8, i.around, i.sun) * smoothstep(0.5, 0.35, abs(frac(lane) - 0.5));
                half4 r = max(still, slide * 0.7) * soft; o = r + o * (1 - r.a);
                half3 k = SAMPLE_TEXTURE2D(_CrackMap, sampler_CrackMap, uv).rgb; float cut = max(k.r * saturate(_Crack), max(k.g * saturate(_Crack - 1), k.b * saturate(_Crack - 2))) * lerp(0.35, 1, edge); r = half4((i.around * 1.2 + i.sun * 2) * cut, cut * 0.75); o = r + o * (1 - r.a);
                return o * _Show;
            }
            ENDHLSL
        }
    }
}
