Shader "RPG/Glow"
{
    // 더하는 빛: 먼 등대 불빛(카메라를 보는 네모, 멀어도 화면에서 _Shape.y보다 작아지지 않는다)과 번개 줄기(_Board 0). 안개 뒤에 그려 안개 너머로 비친다.
    Properties { [HDR] _Color ("색", Color) = (4, .5, .2, 1) _Shape ("반지름(m), 화면에서 가장 작은 크기, 깜빡임(초당), 켜진 비율", Vector) = (.6, .006, .5, .3) _Board ("카메라를 본다", Float) = 1 }
    SubShader
    {
        Tags { "Queue" = "Transparent+20" "RenderType" = "Transparent" "RenderPipeline" = "UniversalPipeline" "IgnoreProjector" = "True" }
        Cull Off ZWrite Off Blend One One
        Pass
        {
            HLSLPROGRAM
            #pragma target 3.5
            #pragma vertex Vert
            #pragma fragment Frag
            #include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Core.hlsl"
            CBUFFER_START(UnityPerMaterial)
            float4 _Color, _Shape; float _Board;
            CBUFFER_END
            struct Attributes { float3 pos : POSITION; float2 uv : TEXCOORD0; half4 color : COLOR; };
            struct Varyings { float4 pos : SV_POSITION; float2 uv : TEXCOORD0; half4 color : COLOR; };
            Varyings Vert(Attributes i)
            {
                Varyings o; o.uv = i.uv * 2 - 1; o.color = i.color;
                if (_Board < .5) { o.pos = TransformObjectToHClip(i.pos); return o; }
                float3 view = TransformWorldToView(TransformObjectToWorld(float3(0, 0, 0))); view.xy += o.uv * max(_Shape.x, -view.z * _Shape.y); o.pos = TransformWViewToHClip(view);
                float blink = _Shape.z <= 0 ? 1 : smoothstep(0, .06, _Shape.w - frac(_Time.y * _Shape.z)); o.color = half4(1, 1, 1, blink); return o;
            }
            half4 Frag(Varyings i) : SV_Target
            {
                float r = _Board < .5 ? abs(i.uv.y) : length(i.uv), k = saturate(1 - r); return half4(_Color.rgb * i.color.rgb * (i.color.a * (k * k * .35 + pow(k, 8))), 0);
            }
            ENDHLSL
        }
    }
}
