// 보호막: 여섯모 칸, 가장자리와 물체가 닿는 곳이 밝고, 맞은 자리에서 물결이 퍼진다(_Hits, 여덟까지 돌려쓴다).
Shader "RPG/Fx/Shield"
{
    Properties { [HDR] _Color("색", Color) = (0.35,1.1,2.2,1) _Power("켜진 정도", Range(0,1)) = 1 _Cell("칸 크기(m)", Float) = 0.16 }
    SubShader
    {
        Tags { "RenderPipeline" = "UniversalPipeline" "Queue" = "Transparent+5" "RenderType" = "Transparent" "IgnoreProjector" = "True" }
        Pass
        {
            Tags { "LightMode" = "UniversalForward" }
            Blend One OneMinusSrcAlpha ZWrite Off Cull Off
            HLSLPROGRAM
            #pragma target 4.5
            #pragma vertex Vert
            #pragma fragment Frag
            #include_with_pragmas "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Fog.hlsl"
            #include "FxCommon.hlsl"
            float4 _Color; float _Power, _Cell; float4 _Hits[8]; float _Radius; // 맞은 자리(물체 기준 m), 지난 시간. 음수면 없음
            struct V { float4 cs : SV_POSITION; float3 ws : TEXCOORD0; float3 n : TEXCOORD1; float3 os : TEXCOORD2; };
            V Vert(float4 pos : POSITION, float3 n : NORMAL) { V o; o.ws = TransformObjectToWorld(pos.xyz); o.cs = TransformWorldToHClip(o.ws); o.n = TransformObjectToWorldNormal(n); o.os = o.ws - TransformObjectToWorld(float3(0, 0, 0)); return o; }
            float Hex(float2 p) { const float2 s = float2(1, 1.7320508); float2 a = fmod(abs(p), s) - s * 0.5, b = fmod(abs(p) + s * 0.5, s) - s * 0.5; float2 g = abs(dot(a, a) < dot(b, b) ? a : b); return max(dot(g, s * 0.5), g.x) * 2; } // 0 가운데, 1 변
            half4 Frag(V i, bool front : SV_IsFrontFace) : SV_Target
            {
                float3 v = GetWorldSpaceNormalizeViewDir(i.ws), n = normalize(i.n) * (front ? 1 : -1), w = pow(abs(n), 6); w /= w.x + w.y + w.z; float cell = max(_Cell, 0.02), line_ = Hex(i.os.zy / cell) * w.x + Hex(i.os.xz / cell) * w.y + Hex(i.os.xy / cell) * w.z; float rim = smoothstep(0.86, 0.98, line_);
                float edge = pow(1 - saturate(dot(n, v)), 3), touch = 1 - saturate((FxSceneEye(GetNormalizedScreenSpaceUV(i.cs)) - i.cs.w) / 0.25), k = 0, heat = 0;
                [unroll] for (int h = 0; h < 8; h++) { float t = _Hits[h].w; if (t < 0) continue; float d = distance(i.os, _Hits[h].xyz), fade = saturate(1 - t / 0.9); k += (exp(-pow((d - t * 3.2) * 6, 2)) + 0.5 * exp(-pow((d - t * 2.0) * 9, 2))) * fade * fade; heat += exp(-d * d * 14) * pow(saturate(1 - t / 0.5), 2); }
                float idle = 0.10 * smoothstep(0.6, 0.9, FxNoise(i.os.xy * 0.13 + i.os.z * 0.11 + _Time.y * 0.02).r), glow = edge * 0.55 + touch * 0.9 + rim * (idle + edge * 0.35 + k * 1.3 + heat) + k * 0.5 + heat * 1.6; float up = saturate((_Power * 1.15 - (i.os.y / max(_Radius, 0.1) * 0.5 + 0.5)) * 8); // 켜질 때 아래서 위로 닫힌다
                float seam = up * (1 - up) * 4; float3 c = lerp(_Color.rgb, 2.5, saturate(heat * 0.8)) * (glow * up + seam * (0.4 + rim)) * (front ? 1 : 0.35) * smoothstep(0.05, 0.4, i.cs.w); return half4(MixFogColor(c, float3(0, 0, 0), (float)FxFog(i.ws)), saturate(edge * 0.12 + heat * 0.3) * up);
            }
            ENDHLSL
        }
    }
}
