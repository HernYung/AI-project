Shader "RPG/Precip"
{
    // 비와 모래알. 점 하나가 네모 하나이고, 자리는 모두 여기서 계산한다(CPU 일 없음). 카메라 둘레 상자 안을 되풀이해 채운다.
    Properties { _Box ("상자 크기", Vector) = (30, 18, 30, 0) _Shape ("너비, 길이, 흐림", Vector) = (.006, .55, .5, 0) _Color ("색", Color) = (1, 1, 1, .4) _Fall ("속도, 양", Vector) = (0, -9, 0, 0) _Shift ("움직인 거리", Vector) = (0, 0, 0, 0) }
    SubShader
    {
        Tags { "Queue" = "Transparent+50" "RenderType" = "Transparent" "RenderPipeline" = "UniversalPipeline" "IgnoreProjector" = "True" }
        Cull Off ZWrite Off Blend SrcAlpha OneMinusSrcAlpha
        Pass
        {
            HLSLPROGRAM
            #pragma target 3.5
            #pragma vertex Vert
            #pragma fragment Frag
            #include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Core.hlsl"
            #include "../../World/Shaders/Indoor.hlsl"
            CBUFFER_START(UnityPerMaterial)
            float4 _Box, _Shape, _Color, _Fall, _Shift; // _Fall = 속도(m/s), w = 양(0~1). _Shift = 움직인 거리(상자 크기로 되감은 값)
            CBUFFER_END
            float4 _RpgPrecipLight;
            struct Attributes { float3 seed : POSITION; float3 corner : TEXCOORD0; }; // corner.z = 양이 이보다 많을 때만 보인다
            struct Varyings { float4 pos : SV_POSITION; float3 uv : TEXCOORD0; };

            Varyings Vert(Attributes i)
            {
                Varyings o; o.pos = float4(0, 0, -10, 1); o.uv = 0; if (i.corner.z >= _Fall.w) return o; // 화면 밖으로 버린다
                float3 cam = _WorldSpaceCameraPos, p = cam + (frac(i.seed + (_Shift.xyz - cam) / _Box.xyz) - .5) * _Box.xyz; if (Sheltered(p)) return o;
                float3 v = normalize(_Fall.xyz), see = p - cam; float dist = length(see); float3 side = normalize(cross(v, see) + 1e-5); float thin = _Shape.x, wide = max(thin, dist * .0011);
                float3 at = p + v * (_Shape.y * (i.corner.y - .5)) + side * (wide * (i.corner.x - .5)); float3 rim = abs(see) / (_Box.xyz * .5);
                o.pos = TransformWorldToHClip(at); o.uv = float3(i.corner.xy, saturate(dist - .5) * saturate((1 - max(rim.x, max(rim.y, rim.z))) * 5) * thin / wide); return o;
            }
            half4 Frag(Varyings i) : SV_Target { float2 q = abs(i.uv.xy * 2 - 1); return half4(_Color.rgb * _RpgPrecipLight.rgb, _Color.a * i.uv.z * saturate((1 - q.x) / max(_Shape.z, .01)) * (1 - q.y * q.y)); }
            ENDHLSL
        }
    }
}
