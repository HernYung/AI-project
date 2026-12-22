// 위장: 몸 뒤 화면을 휘어 보인다. 테두리와 물결만 남는다. _Hide 1 = 다 숨음, _Hurt = 맞아서 지직거림
Shader "RPG/Fx/Cloak"
{
    Properties { [HDR] _Color("테두리 색", Color) = (0.35,0.8,1,1) _Hide("숨은 정도", Range(0,1)) = 1 _Hurt("지직거림", Range(0,1)) = 0 _Bend("휘는 정도", Float) = 0.05 }
    SubShader
    {
        Tags { "RenderPipeline" = "UniversalPipeline" "Queue" = "Transparent-60" "RenderType" = "Transparent" "IgnoreProjector" = "True" }
        Pass
        {
            Tags { "LightMode" = "UniversalForward" }
            Blend SrcAlpha OneMinusSrcAlpha ZWrite On Cull Back
            HLSLPROGRAM
            #pragma target 4.5
            #pragma vertex Vert
            #pragma fragment Frag
            #pragma multi_compile_instancing
            #include "FxCommon.hlsl"
            CBUFFER_START(UnityPerMaterial) float4 _Color; float _Hide, _Hurt, _Bend; CBUFFER_END
            struct A { float4 pos : POSITION; float3 n : NORMAL; float2 uv : TEXCOORD0; UNITY_VERTEX_INPUT_INSTANCE_ID }; struct V { float4 cs : SV_POSITION; float2 uv : TEXCOORD0; float3 ws : TEXCOORD1; float3 n : TEXCOORD2; };
            V Vert(A i) { UNITY_SETUP_INSTANCE_ID(i); V o; o.ws = TransformObjectToWorld(i.pos.xyz); o.cs = TransformWorldToHClip(o.ws); o.uv = i.uv; o.n = TransformObjectToWorldNormal(i.n); return o; }
            half4 Frag(V i) : SV_Target
            {
                float2 s = GetNormalizedScreenSpaceUV(i.cs); float3 v = GetWorldSpaceNormalizeViewDir(i.ws), n = normalize(i.n); float2 vn = TransformWorldToViewDir(n).xy; float t = _Time.y; float ripple = FxNoise(i.uv * 1.6 + float2(t * 0.05, -t * 0.08)).r - 0.5, edge = pow(1 - saturate(dot(n, v)), 2.6);
                float2 cell = floor(i.cs.xy / 6), jitter = float2(FxHash2(cell + floor(t * 24)), FxHash2(cell.yx + floor(t * 24) + 7)) - 0.5; float2 at = saturate(s - vn * _Bend * (0.35 + edge) / max(1, i.cs.w * 0.25) + ripple * 0.012 + jitter * 0.06 * _Hurt);
                float3 c = SampleSceneColor(at); c.r = SampleSceneColor(saturate(at + vn * 0.003)).r; float scan = smoothstep(0.75, 1, sin(i.ws.y * 90 - t * 9) * 0.5 + 0.5) * _Hurt; // 색이 살짝 갈라진다
                c = c * (0.94 + 0.1 * ripple) + _Color.rgb * (edge * (0.05 + 0.35 * (1 - _Hide)) + scan * 0.5 + _Hurt * step(0.93, FxHash2(cell + floor(t * 30))) * 1.5); return half4(max(c, 0), saturate(_Hide * 1.6 + edge * 0.5));
            }
            ENDHLSL
        }
    }
}
