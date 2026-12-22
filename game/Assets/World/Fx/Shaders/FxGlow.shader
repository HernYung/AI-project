// 빛나는 것: 모두 식으로 그린다(그림 없음). 종류: 0 둥근 빛, 1 불똥, 2 가우스 총구 섬광, 3 퍼지는 고리, 4 광선·궤적, 5 전기 줄기, 6 모이는 빛, 7 레이저
Shader "RPG/Fx/Glow"
{
    SubShader
    {
        Tags { "RenderPipeline" = "UniversalPipeline" "Queue" = "Transparent+10" "RenderType" = "Transparent" "IgnoreProjector" = "True" }
        Pass
        {
            Tags { "LightMode" = "UniversalForward" }
            Blend One One ZWrite Off ZTest LEqual Cull Off
            HLSLPROGRAM
            #pragma target 4.5
            #pragma vertex Vert
            #pragma fragment Frag
            #include_with_pragmas "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Fog.hlsl"
            #include "FxCommon.hlsl"
            struct V { float4 cs : SV_POSITION; float2 uv : TEXCOORD0; float4 color : TEXCOORD1; nointerpolation float4 d : TEXCOORD2; float4 ws : TEXCOORD3; nointerpolation float len : TEXCOORD4; };

            V Vert(uint vid : SV_VertexID)
            {
                FxP p = _FxP[vid / 6 + _FxStart]; float len = length(p.b.xyz) * 2; if (p.d.z > 0.5 && p.d.z < 1.5) p.a.w = max(p.a.w, distance(GetCameraPositionWS(), p.a.xyz) * 0.0016); // 먼 불똥이 깜박이지 않게
                FxQuad q = FxExpand(p, vid); V o; o.cs = TransformWorldToHClip(q.ws); o.uv = q.uv * 2 - 1; o.color = p.c; o.d = p.d; o.ws = float4(q.ws, p.a.w); o.len = len; return o;
            }

            /// 가로 -1~1 안에서 꺾이며 흐르는 줄. 끝은 붙어 있다.
            float Bolt(float2 uv, float len, float seed, float tick, float amp, float thin)
            {
                float t = uv.y * 0.5 + 0.5, s = t * max(len, 0.5) * 2.2 + seed * 57.0 + tick * 13.7; float off = FxLine(s) * 0.55 + FxLine(s * 2.7 + 5) * 0.3 + FxLine(s * 7.1 + 9) * 0.15; off *= amp * pow(saturate(4 * t * (1 - t)), 0.55); float d = abs(uv.x - off);
                return thin / (d * d * 900 * thin + thin) * smoothstep(1, 0.8, abs(uv.x));
            }

            half4 Frag(V i) : SV_Target
            {
                float2 p = i.uv; float r = length(p), k = 0, age = i.d.x, seed = i.d.w; float3 c = i.color.rgb; float kind = floor(i.d.z + 0.5), core = 0, near = 0.08, soft = clamp(i.ws.w * 0.4, 0.02, 0.6);
                [branch] if (kind == 0) { k = pow(saturate(1 - r), 2.6); core = pow(saturate(1 - r), 9) * 1.5; }
                else if (kind == 1) { k = pow(saturate(1 - abs(p.x)), 1.5) * smoothstep(-1, 0.75, p.y) * smoothstep(1, 0.8, p.y); core = k * k; soft = 0.02; }
                else if (kind == 2)
                {   // 자기장이 풀리며 갈라지는 빛: 가는 가시와 납작한 고리, 전기 실밥
                    float a = atan2(p.y, p.x), s = 0; [unroll] for (int n = 0; n < 3; n++) { float w = FxLine(a * (2.0 + n) * 1.2732 + seed * 91 + n * 17); s += pow(saturate(w), 5) * smoothstep(0.55 + 0.4 * FxHash(seed * 31 + n), 0.05, r); }
                    float ring = exp(-pow((r - 0.18 - age * 0.55) * 14, 2)) * (0.4 + 0.6 * FxNoise(float2(a * 0.477, seed * 9)).r); k = s * 0.7 + ring * 0.8 * (1 - age) + pow(saturate(1 - r), 5) * 0.8; core = pow(saturate(1 - r * 2.2), 4) * 2 * (1 - age); soft = 0.05; near = 0.02;
                }
                else if (kind == 3) { float w = 0.05 + age * 0.1; k = exp(-pow((r - 0.9 + w) / w, 2)) * step(r, 1) * (0.6 + 0.8 * FxNoise(p * 0.3 + seed).r); core = k * k * 0.4; }
                else if (kind == 4) { float t = p.y * 0.5 + 0.5; k = exp(-p.x * p.x * 9) * smoothstep(0, 0.12, t) * smoothstep(1, 0.97, t); core = exp(-p.x * p.x * 90) * smoothstep(0, 0.4, t) * 1.5; soft = 0.03; }
                else if (kind == 5)
                {
                    float tick = floor(_Time.y * 26 + seed * 40); k = Bolt(p, i.len, seed, tick, 0.62, 0.004) + 0.45 * Bolt(p, i.len, seed + 0.37, tick + 3, 0.8, 0.002); core = Bolt(p, i.len, seed, tick, 0.62, 0.0009) * 1.6; k += exp(-p.x * p.x * 7) * 0.05; k *= 0.55 + 0.45 * FxHash(tick + seed * 7); soft = 0.05;
                }
                else if (kind == 6) { float a = atan2(p.y, p.x), w = pow(saturate(FxLine(a * 3.8197 + seed * 13)), 3), q = frac(r + _Time.y * 3 + FxHash(floor(a * 6 / 6.2832 + 3) + seed)); k = w * smoothstep(0.75, 1, q) * smoothstep(1, 0.5, r) + pow(saturate(1 - r), 6); core = pow(saturate(1 - r * 1.8), 4); near = 0.02; soft = 0.05; }
                else { float flow = FxNoise(float2(seed, (p.y * 0.5 + 0.5) * i.len * 0.6 - _Time.y * 1.7)).r; k = exp(-p.x * p.x * 12) * (0.35 + 0.35 * flow); core = exp(-p.x * p.x * 260) * (0.8 + 0.35 * flow); k += core * 0.4; soft = 0.02; }
                float2 screen = GetNormalizedScreenSpaceUV(i.cs); float s = FxSoft(screen, i.cs.w, soft, near) * i.color.a * i.d.y; float3 rgb = (c * k + lerp(c, 1, 0.75) * core) * s;
                rgb = MixFogColor(rgb, float3(0, 0, 0), (float)FxFog(i.ws.xyz)); return half4(max(rgb, 0), 0);
            }
            ENDHLSL
        }
    }
}
