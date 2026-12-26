// 자국: 상자 안에 든 화면 화소에 그림을 붙인다(깊이로 자리를 찾는다). URP 데칼 기능이 필요 없고 한 번에 다 그린다.
Shader "RPG/Fx/Decal"
{
    Properties { _DecalA("색, 알파", 2D) = "black" {} _DecalB("노멀 xy, 매끈함, 잔불", 2D) = "gray" {} }
    SubShader
    {
        Tags { "RenderPipeline" = "UniversalPipeline" "Queue" = "Transparent-120" "RenderType" = "Transparent" "IgnoreProjector" = "True" }
        Pass
        {
            Tags { "LightMode" = "UniversalForward" }
            Blend One OneMinusSrcAlpha ZWrite Off ZTest GEqual Cull Front
            HLSLPROGRAM
            #pragma target 4.5
            #pragma vertex Vert
            #pragma fragment Frag
            #pragma multi_compile _ _MAIN_LIGHT_SHADOWS _MAIN_LIGHT_SHADOWS_CASCADE
            #pragma multi_compile _ _ADDITIONAL_LIGHTS
            #pragma multi_compile_fragment _ _SHADOWS_SOFT _SHADOWS_SOFT_LOW _SHADOWS_SOFT_MEDIUM _SHADOWS_SOFT_HIGH
            #pragma multi_compile _ _CLUSTER_LIGHT_LOOP
            #pragma multi_compile _ _LIGHT_COOKIES
            #define _SURFACE_TYPE_TRANSPARENT 1
            #include_with_pragmas "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Fog.hlsl"
            #include "FxCommon.hlsl"
            struct D { float4 a, b, c, d, e; }; // a: 자리, 반 너비  b: 면 방향, 반 깊이  c: 가로 축, 반 높이  d: 칸, 진하기, 열, 번짐 0~1  e: 색, 젖음
            StructuredBuffer<D> _FxD; TEXTURE2D(_DecalA); SAMPLER(sampler_DecalA); TEXTURE2D(_DecalB);
            struct V { float4 cs : SV_POSITION; nointerpolation uint id : TEXCOORD0; };

            V Vert(float3 pos : POSITION, uint id : SV_InstanceID)
            {
                D d = _FxD[id]; float3 y = cross(d.b.xyz, d.c.xyz); V o; o.cs = TransformWorldToHClip(d.a.xyz + d.c.xyz * (pos.x * 2 * d.a.w) + y * (pos.y * 2 * d.c.w) + d.b.xyz * (pos.z * 2 * d.b.w)); o.id = id; return o;
            }

            /// 내려친 땅: 그림 없이 셈으로 그린다. 가운데서 퍼지는 금이 흙판을 나누고, 판마다 조금씩 기울어 해를 다르게 받는다. 색은 밑에 있는 땅의 것을 쓴다.
            // 판을 통째로 남기거나 뺀다. 바깥일수록 성기게 남아 둥근 테두리가 생기지 않는다
            float Kept(float2 id, float seed) { float far = exp((id.y - seed + 0.12 + 0.76 * FxHash2(id + 17.3)) / 2.1); return step(FxHash2(id + 3.1), 1.35 - 1.45 * far); }

            half4 Crack(D d, float2 q, float3 g, float3 tx, float3 ty, float3 ws, float2 screen, float face, float pixel)
            {
                float seed = frac(dot(d.a.xz, float2(0.137, 0.271))) * 40, r = length(q), half_ = d.a.w; const float N = 11; float4 bend = FxNoise(q * 0.35 + seed), fine = FxNoise(q * half_ * 0.45 + seed);
                float2 p = float2(atan2(q.y, q.x) / 6.28318 * N, log(max(r, 0.24)) * 2.1) + (bend.rg - 0.5) * 1.5 + (fine.rg - 0.5) * 0.22, base = floor(p), one = 0, two = 0; float f1 = 9, f2 = 9;
                [unroll] for (int y = -1; y <= 1; y++) [unroll] for (int x = -1; x <= 1; x++)
                {
                    float2 c = base + float2(x, y), id = float2(c.x - N * floor(c.x / N), c.y) + seed; float2 o = c + 0.12 + 0.76 * float2(FxHash2(id), FxHash2(id + 17.3)) - p; float l = length(o);
                    if (l < f1) { f2 = f1; two = one; f1 = l; one = id; } else if (l < f2) { f2 = l; two = id; }
                }
                float size = max(r, 0.24) * half_ * 6.28318 / N, gap = (f2 - f1) * 0.5 * size, out_ = 1 - smoothstep(0.78, 1, r + (fine.r - 0.5) * 0.3); // 판마다 깨지는 거리가 달라 바깥선이 들쭉날쭉하다
                float broke = Kept(one, seed) * out_, near_ = max(broke, Kept(two, seed) * out_), wide = lerp(0.030, 0.008, saturate(r * 1.15)) * (0.4 + 1.2 * fine.r); // 금의 반 너비(m)
                float crack = near_ * (1 - smoothstep(wide * 0.55, wide + pixel, gap)) * saturate(wide * 2 / pixel), lip = broke * (1 - smoothstep(wide, wide * 3.2 + pixel, gap)); float2 lean = (float2(FxHash2(one + 5.7), FxHash2(one + 9.2)) - 0.5) * (1 - r * 0.7) + q / max(r, 0.05) * lip * 0.45;
                float crumb = broke * (1 - smoothstep(0.08, 0.36, r + (fine.r - 0.5) * 0.3)), grain = broke * 0.4 + crumb; crack *= 1 - crumb * 0.75; // 가운데는 금 대신 잘게 부서진 흙
                Light m = GetMainLight(TransformWorldToShadowCoord(ws)); float3 n = normalize(g + (tx * lean.x + ty * lean.y) * broke * (1 - crumb * 0.7) + (tx * (fine.a - 0.5) + ty * (fine.b - 0.5)) * grain); float lit = saturate(dot(g, m.direction)), shade = lerp(1, (saturate(dot(n, m.direction)) + 0.35) / (lit + 0.35), 0.85 * lerp(0.35, 1, m.shadowAttenuation));
                shade *= 1 - 0.22 * crumb * (0.5 + fine.a); float dark = saturate(1 - min(shade, 1) + crack * 0.62), a = d.d.y * face; float3 up = SampleSceneColor(screen) * clamp(shade - 1, 0, 0.45) * (1 - crack);
                clip(dark + dot(up, 1) - 0.004); return half4(up * a, dark * a);
            }

            half4 Frag(V i) : SV_Target
            {
                D d = _FxD[i.id]; float2 screen = GetNormalizedScreenSpaceUV(i.cs); float3 ws = FxSceneWorld(screen), at = ws - d.a.xyz, tx = d.c.xyz, n = d.b.xyz, ty = cross(n, tx); float3 g = normalize(cross(ddy(ws), ddx(ws))); // 갈라지는 가지보다 먼저 센다
                float3 v = GetWorldSpaceNormalizeViewDir(ws); if (dot(g, v) < 0) g = -g; float3 q = float3(dot(at, tx) / d.a.w, dot(at, ty) / d.c.w, dot(at, n) / d.b.w); clip(1 - max(abs(q.x), max(abs(q.y), abs(q.z)))); float face = smoothstep(0.25, 0.6, dot(g, n)); clip(face - 0.01);
                float eye = dot(ws - GetCameraPositionWS(), -UNITY_MATRIX_V[2].xyz), texel = 256 * eye * 2 / (UNITY_MATRIX_P._m11 * _ScreenParams.y) / (2 * d.a.w) * (UNITY_MATRIX_P._m11 < 0 ? -1 : 1), lod = clamp(log2(max(texel, 1)), 0, 5), edge = 0.5 * exp2(lod) / 256;
                if (d.d.x > 15.5) return Crack(d, q.xy, g, tx, ty, ws, screen, face * smoothstep(1, 0.7, abs(q.z)), eye * 2 / (abs(UNITY_MATRIX_P._m11) * _ScreenParams.y));
                float grow = lerp(0.35, 1, d.d.w); float2 uv = q.xy / grow; clip(1 - max(abs(uv.x), abs(uv.y))); uv = clamp(uv * 0.5 + 0.5, edge, 1 - edge); float2 cell = float2(fmod(d.d.x, 4), 3 - floor(d.d.x / 4)); uv = (cell + uv) / 4;
                float4 a = SAMPLE_TEXTURE2D_LOD(_DecalA, sampler_DecalA, uv, lod), b = SAMPLE_TEXTURE2D_LOD(_DecalB, sampler_DecalA, uv, lod); float alpha = saturate(a.a * d.d.y) * face * smoothstep(1, 0.7, abs(q.z)); clip(alpha - 0.004);
                float2 xy = (b.rg * 2 - 1) * saturate(a.a * 1.5); float3 nn = normalize(tx * xy.x + ty * xy.y + lerp(g, n, 0.35) * sqrt(saturate(1 - dot(xy, xy)))); float wet = d.e.w;
                float3 rgb = FxLit(a.rgb * d.e.rgb, nn, v, ws, lerp(b.b * 0.6, b.b, wet), 0, screen, nn, wet * 0.8 * b.b) * alpha; float ember = b.a * d.d.z; if (d.d.z > 0) rgb += FxHeat(ember * (0.75 + 0.35 * FxNoise(uv * 3 + _Time.y * 0.05).r)) * alpha; else rgb += d.e.rgb * b.a * -d.d.z * alpha; // 식어 가는 잔불, 또는 제 색으로 빛남
                return half4(MixFogColor(rgb, unity_FogColor.rgb * alpha, (float)FxFog(ws)), alpha);
            }
            ENDHLSL
        }
    }
}
