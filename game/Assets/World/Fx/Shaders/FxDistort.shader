// 공기 일그러짐: 뒤 화면을 밀어서 다시 그린다. 연기보다 먼저 그린다. 종류: 0 충격파 고리, 1 아지랑이, 2 탄이 지난 길, 3 둥근 렌즈
Shader "RPG/Fx/Distort"
{
    SubShader
    {
        Tags { "RenderPipeline" = "UniversalPipeline" "Queue" = "Transparent-20" "RenderType" = "Transparent" "IgnoreProjector" = "True" }
        Pass
        {
            Tags { "LightMode" = "UniversalForward" }
            Blend SrcAlpha OneMinusSrcAlpha ZWrite Off ZTest LEqual Cull Off
            HLSLPROGRAM
            #pragma target 4.5
            #pragma vertex Vert
            #pragma fragment Frag
            #include "FxCommon.hlsl"
            struct V { float4 cs : SV_POSITION; float2 uv : TEXCOORD0; float4 color : TEXCOORD1; nointerpolation float4 d : TEXCOORD2; nointerpolation float2 size : TEXCOORD3; float2 side : TEXCOORD4; };
            V Vert(uint vid : SV_VertexID)
            {
                FxP p = _FxP[vid / 6 + _FxStart]; FxQuad q = FxExpand(p, vid); V o; o.cs = TransformWorldToHClip(q.ws); o.uv = q.uv * 2 - 1; o.color = p.c; o.d = p.d; o.size = float2(p.a.w, length(p.b.xyz) * 2); o.side = TransformWorldToViewDir(q.right).xy; return o;
            }
            half4 Frag(V i) : SV_Target
            {
                float2 p = i.uv, push; float r = length(p), kind = floor(i.d.z + 0.5), a; float2 out_ = p / max(r, 1e-3);
                if (kind == 0) { float w = 0.16; float x = (r - 0.8) / w; a = exp(-x * x) * step(r, 1); push = out_ * -x * a; }
                else if (kind == 1) { float2 n = float2(FxNoise(p * 0.18 + float2(i.d.w, -_Time.y * 0.35)).r, FxNoise(p * 0.18 + float2(0.5 + i.d.w, -_Time.y * 0.29)).r) - 0.5; a = smoothstep(1, 0.35, r); push = n * a * 1.6; }
                else if (kind == 2) { float t = p.y * 0.5 + 0.5, w = 1 - abs(p.x); a = w * w * smoothstep(0, 0.2, t) * smoothstep(1, 0.9, t); float s = FxNoise(float2(p.x * 0.05 + i.d.w, t * i.size.y * 0.25)).r - 0.5; push = i.side * (p.x * 0.7 + s * 1.5) * a; }
                else { a = smoothstep(1, 0.8, r); push = out_ * -r * r * a * 1.4; }
                float2 screen = GetNormalizedScreenSpaceUV(i.cs); float soft = FxSoft(screen, i.cs.w, 0.15, 0.1); push *= i.color.a * i.d.y * 0.045 * soft * min(1, i.size.x * 4 / max(i.cs.w, 0.3) + 0.25); push.x *= _ScreenParams.y / _ScreenParams.x; float2 at = screen + push;
                if (FxSceneEye(at) < i.cs.w) at = screen; // 앞에 있는 물체를 끌어오지 않는다
                return half4(SampleSceneColor(saturate(at)), saturate(a * 6) * saturate(i.color.a * 4) * soft);
            }
            ENDHLSL
        }
    }
}
