// 연기·불·물방울. 미리 곱한 알파라 연기(가림)와 불(더함)이 한 번에 뒤에서 앞으로 그려진다. 종류: 0 연기, 1 불꽃, 2 물방울, 3 재·홀씨 알갱이
Shader "RPG/Fx/Smoke"
{
    Properties { _SmokeA("오른쪽 위 뒤 빛, 알파", 2D) = "black" {} _SmokeB("왼쪽 아래 앞 빛, 열", 2D) = "black" {} _Flame("불꽃", 2D) = "black" {} _Liquid("물방울", 2D) = "black" {} }
    SubShader
    {
        Tags { "RenderPipeline" = "UniversalPipeline" "Queue" = "Transparent" "RenderType" = "Transparent" "IgnoreProjector" = "True" }
        Pass
        {
            Tags { "LightMode" = "UniversalForward" }
            Blend One OneMinusSrcAlpha ZWrite Off ZTest LEqual Cull Off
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
            TEXTURE2D(_SmokeA); SAMPLER(sampler_SmokeA); TEXTURE2D(_SmokeB); TEXTURE2D(_Flame); TEXTURE2D(_Liquid);

            struct V { float4 cs : SV_POSITION; float4 uv : TEXCOORD0; float4 color : TEXCOORD1; float4 d : TEXCOORD2; float4 ws : TEXCOORD3; float3 sun : TEXCOORD4; float3 sunDir : TEXCOORD5; float3 lamp : TEXCOORD6; float3 lampDir : TEXCOORD7; float3 right : TEXCOORD8; float3 up : TEXCOORD9; };

            V Vert(uint vid : SV_VertexID)
            {
                FxP p = _FxP[vid / 6 + _FxStart]; FxQuad q = FxExpand(p, vid); V o; o.cs = TransformWorldToHClip(q.ws); o.color = p.c; o.d = p.d; o.ws = float4(q.ws, p.a.w); o.right = q.right; o.up = q.up;
                float frames = p.d.z < 0.5 ? saturate(p.d.x) * 63 : p.d.x * 63; o.uv = float4(q.uv, frames, 0);
                Light m = GetMainLight(TransformWorldToShadowCoord(p.a.xyz)); o.sun = m.color * m.shadowAttenuation; float3 f = -UNITY_MATRIX_V[2].xyz; o.sunDir = float3(dot(m.direction, q.right), dot(m.direction, q.up), dot(m.direction, f));
                float4 mid = TransformWorldToHClip(p.a.xyz); float2 s = mid.w > 0 ? mid.xy / mid.w * float2(0.5, 0.5 * _ProjectionParams.x) + 0.5 : 0.5; float3 ld; FxLamps(p.a.xyz, s, o.lamp, ld); o.lampDir = float3(dot(ld, q.right), dot(ld, q.up), dot(ld, f)); return o;
            }

            float2 Cell(float2 uv, float f, float n) { f = floor(f); return (float2(fmod(f, n), n - 1 - floor(f / n)) + clamp(uv, 0.02, 0.98)) / n; }
            float Six(float3 d, float4 a, float4 b) { float3 w = d * d; return w.x * (d.x > 0 ? a.r : b.r) + w.y * (d.y > 0 ? a.g : b.g) + w.z * (d.z > 0 ? a.b : b.b); }

            half4 Frag(V i) : SV_Target
            {
                float2 screen = GetNormalizedScreenSpaceUV(i.cs); float eye = i.cs.w, soft = FxSoft(screen, eye, clamp(i.ws.w * 0.35, 0.04, 1.2), clamp(i.ws.w * 0.5, 0.05, 0.8)); clip(soft - 0.002);
                float kind = i.d.z, heat = i.d.y; float3 rgb; float alpha;
                if (kind < 0.5)
                {
                    float f = min(i.uv.z, 62.99), k = frac(f); float2 u0 = Cell(i.uv.xy, f, 8), u1 = Cell(i.uv.xy, f + 1, 8);
                    float4 a = lerp(SAMPLE_TEXTURE2D(_SmokeA, sampler_SmokeA, u0), SAMPLE_TEXTURE2D(_SmokeA, sampler_SmokeA, u1), k), b = lerp(SAMPLE_TEXTURE2D(_SmokeB, sampler_SmokeA, u0), SAMPLE_TEXTURE2D(_SmokeB, sampler_SmokeA, u1), k);
                    alpha = saturate(a.a * i.color.a); float side = (a.r + b.r + a.b + b.b) * 0.25; float3 amb = _FxAmbUp.rgb * a.g * 0.34 + _FxAmbSide.rgb * side * 0.45 + _FxAmbDown.rgb * b.g * 0.3;
                    rgb = i.color.rgb * (i.sun * Six(i.sunDir, a, b) + i.lamp * (Six(i.lampDir, a, b) * 0.7 + side * 0.3) + amb);
                    if (heat > 0) { float h = saturate(b.a * heat * 1.15); rgb = rgb * (1 - h * 0.8) + FxHeat(h); } // 속이 달궈진 연기
                    else rgb += i.color.rgb * (-heat * (0.35 + b.b * 0.65)); // 스스로 빛나는 가스
                    rgb *= alpha;
                }
                else if (kind < 1.5)
                {
                    float f = i.uv.z, k = frac(f); float2 uv = float2(lerp(0.14, 0.86, frac(i.d.w * 7.0) > 0.5 ? i.uv.x : 1 - i.uv.x), i.uv.y);
                    float2 a = lerp(SAMPLE_TEXTURE2D(_Flame, sampler_SmokeA, Cell(uv, fmod(f, 64), 8)).rg, SAMPLE_TEXTURE2D(_Flame, sampler_SmokeA, Cell(uv, fmod(f + 1, 64), 8)).rg, k);
                    rgb = FxHeat(a.r * heat) * i.color.rgb * i.color.a; alpha = a.g * i.color.a * 0.35; rgb += alpha * 0.02;
                }
                else if (kind < 2.5)
                {
                    float2 c = float2(min(floor(saturate(i.d.x) * 4), 3), floor(i.d.w * 3.99)); float4 t = SAMPLE_TEXTURE2D(_Liquid, sampler_SmokeA, (float2(c.x, 3 - c.y) + clamp(i.uv.xy, 0.02, 0.98)) / 4); alpha = t.a * i.color.a; clip(alpha - 0.01);
                    float3 v = GetWorldSpaceNormalizeViewDir(i.ws.xyz); float2 xy = t.rg * 2 - 1; float3 n = normalize(i.right * xy.x + i.up * xy.y + v * sqrt(saturate(1 - dot(xy, xy)) + 0.02)); float3 l = i.right * i.sunDir.x + i.up * i.sunDir.y - UNITY_MATRIX_V[2].xyz * i.sunDir.z, ll = i.right * i.lampDir.x + i.up * i.lampDir.y - UNITY_MATRIX_V[2].xyz * i.lampDir.z;
                    float3 col = i.color.rgb * lerp(1.5, 0.75, t.b); rgb = col * (i.sun * saturate(dot(n, l) * 0.6 + 0.4) + i.lamp * saturate(dot(n, ll) * 0.6 + 0.4) + FxAmbient(n)) + i.sun * pow(saturate(dot(n, normalize(l + v))), 90) * 1.6 + i.lamp * pow(saturate(dot(n, normalize(ll + v))), 60) + FxAmbient(reflect(-v, n)) * 0.12 + i.color.rgb * max(0, -heat); rgb *= alpha;
                }
                else
                {
                    float2 p = i.uv.xy * 2 - 1; float r = length(p) + 0.25 * sin(atan2(p.y, p.x) * 3 + i.d.w * 40); alpha = smoothstep(0.8, 0.5, r) * i.color.a; rgb = (i.color.rgb * (i.sun * 0.6 + i.lamp * 0.6 + _FxAmbSide.rgb) + i.color.rgb * max(0, -heat) + FxHeat(heat)) * alpha;
                }
                alpha *= soft; rgb = MixFogColor(rgb * soft, unity_FogColor.rgb * alpha, (float)FxFog(i.ws.xyz)); return half4(max(rgb, 0), alpha);
            }
            ENDHLSL
        }
    }
}
