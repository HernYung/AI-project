// 불시착 동안의 창밖. 창 바로 바깥의 상자 안쪽에 그린다: 불길 → 구름 → 하늘에서 본 실제 지역(_World, 둘째 카메라).
// 값은 Story/CrashView.cs가 넣는다. _View: x 불이 남은 정도, y 불이 번진 정도, z 구름, w 흐른 시간(초). _Nose: xyz 기류가 갈라지는 방향(월드), w 빠르기
Shader "RPG/CrashView"
{
    Properties { _World ("World", 2D) = "black" {} _Noise ("Noise", 2D) = "gray" {} }
    SubShader
    {
        Tags { "RenderType" = "Opaque" "Queue" = "Geometry+10" "RenderPipeline" = "UniversalPipeline" }
        Pass
        {
            Tags { "LightMode" = "UniversalForward" } Cull Off ZWrite On
            HLSLPROGRAM
            #pragma target 3.5
            #pragma vertex Vert
            #pragma fragment Frag
            #include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Core.hlsl"
            TEXTURE2D(_World); TEXTURE2D(_Noise);
            CBUFFER_START(UnityPerMaterial) float4 _View, _Nose, _Sun; CBUFFER_END
            struct V { float4 at : SV_POSITION; float3 to : TEXCOORD0; };
            V Vert(float3 p : POSITION) { V o; float3 w = TransformObjectToWorld(p); o.at = TransformWorldToHClip(w); o.to = w - _WorldSpaceCameraPos; return o; }
            float F(float a, float r, float k, float s, float t) { return SAMPLE_TEXTURE2D_LOD(_Noise, sampler_LinearRepeat, float2(a * k, r * s - t), 0).r; } // k는 정수라 한 바퀴를 돌아 이어진다
            float Puff(float a, float r, float s, float m, float turn) { return F(a + turn, r, s, .16 * s, m) * .55 + F(a, r, s * 3, .48 * s, m * 2.6) * .29 + F(a, r, s * 7, 1.1 * s, m * 5.4) * .16; }

            float4 Frag(V i) : SV_Target
            {
                float3 d = normalize(i.to), n = normalize(_Nose.xyz), x = normalize(cross(float3(0, 1, 0), n)), y = cross(n, x); float t = _View.w;
                float2 q = float2(dot(d, x), dot(d, y)); float r = acos(clamp(dot(d, n), -1, 1)), a = atan2(q.y, q.x) / 6.2831853, far = log(r + .12);

                // 하늘과 땅. 빠르기만큼 바깥으로 번진다
                float2 uv = GetNormalizedScreenSpaceUV(i.at); float3 col = 0;
                [unroll] for (int k = 0; k < 6; k++) col += SAMPLE_TEXTURE2D_LOD(_World, sampler_LinearClamp, .5 + (uv - .5) * (1 - k * .004 * _Nose.w), 0).rgb; col /= 6;

                // 구름 두 겹: 앞에서 생겨 커지며 옆을 스친다
                float near = smoothstep(.03, .30, r), cut = lerp(1.0, .42, _View.z);
                [unroll] for (int l = 0; l < 2; l++)
                {
                    float s = l ? 2 : 1, m = t * (l ? .62 : .40), f = Puff(a, far, s, m, l * .37), up = Puff(a + .012, far - .10, s, m, l * .37), body = smoothstep(cut, cut + .24, f) * near;
                    float lit = saturate(.42 + (f - up) * 2.6 + (dot(d, _Sun.xyz) - .5) * .5 + (.62 - f) * .5); col = lerp(col, lerp(float3(.115, .075, .075), float3(.80, .47, .30), lit) * _Sun.w, body * .96);
                }

                // 불길: 가장자리에서 가운데로 번진다. 가운데는 밝고 바깥은 짙다. 걷힐 때는 무늬를 따라 벗겨진다
                float big = F(a, far, 2, .30, t * .95) * .50 + F(a, far, 5, .55, t * 1.9) * .30 + F(a, far, 11, .9, t * 3.6) * .20, thin = smoothstep(.55, .97, F(a, far, 13, .10, t * 2.3) * F(a, far, 23, .16, t * 3.4)) * smoothstep(.05, .5, r);
                float heat = saturate((big - .28) * 1.25 + exp(-r * r * 5) * .42 - .10 * r), reach = smoothstep(1 - _View.y * 1.5, 1.35 - _View.y * 1.5, r / 1.3 + (big - .5) * .8);
                float3 fire = lerp(float3(.075, .010, .004), float3(.42, .055, .008), smoothstep(0, .35, heat)); fire = lerp(fire, float3(1.25, .36, .05), smoothstep(.30, .62, heat)); fire = lerp(fire, float3(2.0, 1.05, .38), smoothstep(.62, 1.0, heat)) + float3(1.1, .42, .10) * thin * (.4 + heat);
                float peel = lerp(1.0, -.3, _View.x), on = reach * smoothstep(peel, peel + .22, big); col = lerp(col, fire, on) + float3(.9, .26, .04) * on * (1 - on) * 1.4;
                return float4(col, 1);
            }
            ENDHLSL
        }
    }
}
