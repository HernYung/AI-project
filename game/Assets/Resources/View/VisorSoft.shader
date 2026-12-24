// 투구 안쪽 테두리는 눈에서 10cm라 초점이 맞지 않는다. 가까운 것(깊이 _Near 안쪽)만 흐리고 조금 어둡게 덮는다. 뒤의 풍경은 그대로 둔다.
// 화면 가장자리만 그리는 고리 메시를 Visor.cs가 만든다. xy = 화면 좌표 -1~1.
Shader "RPG/VisorSoft"
{
    Properties
    {
        _Near ("이보다 가까우면 테두리(m)", Float) = 0.2
        _Blur ("흐림(화면 높이의 몫): 창 가, 화면 끝", Vector) = (0.0045, 0.012, 0, 0)
        _Dark ("밝기: 창 가, 화면 끝", Vector) = (0.95, 0.6, 0, 0)
    }
    SubShader
    {
        Tags { "RenderPipeline" = "UniversalPipeline" "Queue" = "Transparent+390" "RenderType" = "Transparent" "IgnoreProjector" = "True" }
        Pass
        {
            Tags { "LightMode" = "UniversalForward" }
            Blend One OneMinusSrcAlpha ZWrite Off ZTest Always Cull Off
            HLSLPROGRAM
            #pragma vertex Vert
            #pragma fragment Frag
            #include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Core.hlsl"
            #include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/DeclareDepthTexture.hlsl"
            #include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/DeclareOpaqueTexture.hlsl"
            CBUFFER_START(UnityPerMaterial)
                float4 _Blur, _Dark; float _Near;
            CBUFFER_END
            struct V { float4 cs : SV_POSITION; float2 p : TEXCOORD0; };
            V Vert(float4 v : POSITION) { V o; o.cs = float4(v.xy, UNITY_NEAR_CLIP_VALUE, 1); o.p = v.xy; return o; }

            #define TAPS 40
            half4 Frag(V i) : SV_Target
            {
                float2 uv = GetNormalizedScreenSpaceUV(i.cs), e = abs(i.p); float edge = saturate((max(max(e.x, e.y), (e.x + e.y) * 0.62) - 0.82) / 0.18), r = lerp(_Blur.x, _Blur.y, edge); float2 k = float2(_ScreenParams.y / _ScreenParams.x, 1) * r;
                half3 close = 0, far = 0; half n = 0; bool mine = LinearEyeDepth(SampleSceneDepth(uv), _ZBufferParams) < _Near;
                UNITY_LOOP for (int t = 0; t < TAPS; t++)
                {
                    float a = t * 2.39996, q = sqrt((t + 0.5) / TAPS); float2 at = saturate(uv + float2(cos(a), sin(a)) * q * k); half3 c = min(SampleSceneColor(at), 2.5); // 등 하나가 넓게 번져 하얗게 타지 않게
                    if (LinearEyeDepth(SampleSceneDepth(at), _ZBufferParams) < _Near) { close += c; n += 1; } else far += c;
                }
                if (n < 0.5) discard; half cover = n / TAPS; half3 c = close / n; half lit = saturate(max(c.r, max(c.g, c.b)) - 0.6); c *= lerp(lerp(_Dark.x, _Dark.y, edge), 1, lit); // 켜진 등은 어둡게 하지 않는다
                return mine ? half4(c * cover + far / TAPS, 1) : half4(c * cover, cover);
            }
            ENDHLSL
        }
    }
}
