Shader "Hidden/RPG/CampFog"
{
    // 화면 한 장으로 끼는 안개. 색을 복사하지 않고 섞기(더할 빛 + 남는 비율)만으로 그린다. 값은 CampFog.cs가 넣는다.
    SubShader
    {
        Tags { "RenderPipeline" = "UniversalPipeline" }
        Cull Off ZWrite Off ZTest Always
        Blend One SrcAlpha, Zero One
        Pass
        {
            Name "CampFog"
            HLSLPROGRAM
            #pragma target 3.5
            #pragma vertex Vert
            #pragma fragment Frag
            #include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Core.hlsl"
            #include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/DeclareDepthTexture.hlsl"
            #include "../../World/Shaders/Indoor.hlsl"
            TEXTURE2D(_FogClearTex);
            TEXTURE2D(_RpgNoise);
            float4 _FogArea;     // 지도 왼쪽 아래 x, z, 1/크기, 바닥 높이
            float4 _FogLocked;   // 안 걷힌 땅: 1m에 끼는 정도, 1/높이, 가장 짙을 때 남는 비율, 재는 거리
            float4 _FogLow;      // 바닥 안개: 1m에 끼는 정도, 1/높이, 바닥 높이, 재는 거리
            float4 _FogHaze;     // 날씨: 1m에 끼는 정도, 두께(m), 뭉치는 정도
            float4 _FogColor, _FogHazeColor, _FogSunColor;
            float4 _RpgWindShift, _SkySun;

            float4 Vert(uint id : SV_VertexID) : SV_POSITION { return GetFullScreenTriangleVertexPosition(id); }

            half4 Frag(float4 pos : SV_POSITION) : SV_Target
            {
                float raw = LoadSceneDepth(uint2(pos.xy)); float2 uv = pos.xy / _ScaledScreenParams.xy;
                #if !UNITY_REVERSED_Z
                raw = lerp(UNITY_NEAR_CLIP_VALUE, 1, raw);
                #endif
                float3 eye = _WorldSpaceCameraPos, d = ComputeWorldSpacePosition(uv, raw, UNITY_MATRIX_I_VP) - eye; float far = length(d); d /= far;
                float near = 0; UNITY_BRANCH if (_RpgIndoorInfo.z > 0) near = LeaveRooms(eye, d);
                if (near >= far - .02) return half4(0, 0, 0, 1);

                float locked = 0;
                UNITY_BRANCH if (_FogLocked.x > 0)
                {
                    const int N = 8; float run = min(far, _FogLocked.w) - near, dt = max(run, 0) / N, t = near + dt * InterleavedGradientNoise(pos.xy, 0);
                    for (int i = 0; i < N; i++, t += dt)
                    {
                        float3 p = eye + d * t; float clear = SAMPLE_TEXTURE2D_LOD(_FogClearTex, sampler_LinearClamp, (p.xz - _FogArea.xy) * _FogArea.z, 0).r;
                        locked += (1 - clear) * exp(-max(p.y - _FogArea.w, 0) * _FogLocked.y);
                    }
                    locked *= dt * _FogLocked.x;
                }
                UNITY_BRANCH if (_FogLow.x > 0) // 움푹한 땅에 깔린 안개. 눈앞 몇 m는 비운다. 높이만 보므로 시선 위에서 바로 적분된다
                {
                    float a = max(near, 7), b = min(far, _FogLow.w), k = d.y * _FogLow.y; if (abs(k) < 1e-4) k = 1e-4; float h0 = (eye.y - _FogLow.z) * _FogLow.y;
                    UNITY_BRANCH if (b > a) { float run = (exp(-clamp(h0 + k * a, -1, 40)) - exp(-clamp(h0 + k * b, -1, 40))) / k; float2 q = (eye + d * min(b, 60)).xz - _RpgWindShift.xy; float n = SAMPLE_TEXTURE2D_LOD(_RpgNoise, sampler_LinearRepeat, q / 140, 0).r; locked += max(run, 0) * _FogLow.x * smoothstep(7, 45, b) * (.45 + 1.1 * n); }
                }
                float haze = 0;
                UNITY_BRANCH if (_FogHaze.x > 0)
                {
                    float run = min(far - near, d.y > 0 ? _FogHaze.y / max(d.y, 1e-3) : 1e5); haze = run * _FogHaze.x;
                    UNITY_BRANCH if (_FogHaze.z > 0) // 바람에 뭉쳐 지나가는 모래: 가까운 두 겹에서 무늬를 읽는다
                    {
                        float2 a = (eye + d * 9).xz, b = (eye + d * 26).xz; float high = d.y * .8; float n = SAMPLE_TEXTURE2D_LOD(_RpgNoise, sampler_LinearRepeat, (a - _RpgWindShift.xy) / 24 + high, 0).r * .5 + SAMPLE_TEXTURE2D_LOD(_RpgNoise, sampler_LinearRepeat, (b - _RpgWindShift.xy) / 75 - high, 0).g * .5;
                        haze *= lerp(1, .35 + 1.3 * n, _FogHaze.z * saturate(far / 12));
                    }
                }
                float keep = max(exp(-locked), _FogLocked.z) * exp(-haze); float s = saturate(dot(d, _SkySun.xyz) * .5 + .5); s *= s; s *= s; s *= s; s *= s * s;
                float3 c = lerp(_FogColor.rgb, _FogHazeColor.rgb, haze / max(haze + locked, 1e-5)) + _FogSunColor.rgb * s;
                return half4(c * (1 - keep), keep);
            }
            ENDHLSL
        }
    }
}
