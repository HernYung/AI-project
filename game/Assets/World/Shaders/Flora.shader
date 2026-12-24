// 외계 식물·자연물 셰이더(URP 17, Forward+). 양면, 바람, 잎 투과빛, LOD 페이드, 그림자·깊이 패스.
// 정점 색: R 줄기 휨, G 잎 떨림, B 위상, A 가림(메시에 구움). 마스크: R 투과, G 가림, B 은은한 빛, A 매끈함.
// 재질: flora_leaf와 flora_far는 _ALPHATEST_ON을 켠다(_AlphaClip 1). flora_far는 노멀·마스크를 비운다.
// _TRUNK(flora_trunk): UV 대신 물체 좌표로 세 방향에서 껍질을 비춘다. 뿌리가 벌어져도 1m당 무늬 수가 같다. 이끼는 위를 보는 면과 그늘에 덩어리로 앉는다.
// 바람은 전역 값으로 한꺼번에 바꿀 수 있다: Shader.SetGlobalVector("_FloraWind", (방향 x, 방향 z, 세기, 돌풍)). 정하지 않으면(0) 재질의 _WindDefault를 쓴다.
// 정적 배칭(Batching Static)을 켜면 바람이 틀어진다. 지형 나무·GPU 인스턴싱·SRP Batcher는 된다.
Shader "RPG/Flora"
{
    Properties
    {
        [MainTexture] _BaseMap("색 (A 잎 모양)", 2D) = "white" {}
        [MainColor] _BaseColor("물들임", Color) = (1, 1, 1, 1)
        [Normal] _BumpMap("노멀", 2D) = "bump" {}
        _BumpScale("노멀 세기", Range(0, 2)) = 1
        _MaskMap("마스크 (투과, 가림, 빛, 매끈함)", 2D) = "gray" {}
        _UseMask("마스크 쓰기", Range(0, 1)) = 1
        _Smoothness("매끈함 배율", Range(0, 1.5)) = 1
        _Occlusion("가림 세기", Range(0, 1)) = 1
        [Toggle(_ALPHATEST_ON)] _AlphaClip("알파 잘라내기", Float) = 0
        _Cutoff("알파 기준", Range(0, 1)) = 0.4
        _TransColor("투과빛 색", Color) = (1, 0.86, 0.62, 1)
        _TransStrength("투과빛 세기", Range(0, 3)) = 1.1
        [HDR] _GlowColor("은은한 빛", Color) = (0.02, 0.05, 0.02, 1)
        _WindDefault("바람 (방향 x, z, 세기, 돌풍)", Vector) = (0.8, 0.6, 0.35, 0.5)
        _BendMeters("줄기 휨 (R = 1에서 m)", Range(0, 3)) = 1.1
        _FlutterMeters("잎 떨림 (G = 1에서 m)", Range(0, 0.3)) = 0.05
        [Toggle(_TRUNK)] _Trunk("줄기: 세 방향 투영", Float) = 0
        _MossMap("이끼 색 (A 높이)", 2D) = "gray" {}
        [Normal] _MossBump("이끼 노멀", 2D) = "bump" {}
        _TrunkTile("1m당 무늬 (껍질, 이끼), 이끼 양, 이끼가 옅어지는 높이 m", Vector) = (0.5, 1, 0, 13)
        [Enum(UnityEngine.Rendering.CullMode)] _Cull("뒷면 버리기", Float) = 0
    }

    SubShader
    {
        Tags { "RenderPipeline" = "UniversalPipeline" "RenderType" = "Opaque" "Queue" = "Geometry" "UniversalMaterialType" = "Lit" }
        LOD 300
        Cull [_Cull]

        HLSLINCLUDE
        #pragma target 3.5
        #include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Core.hlsl"
        #if defined(LOD_FADE_CROSSFADE)
            #include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/LODCrossFade.hlsl"
        #endif

        CBUFFER_START(UnityPerMaterial)
            float4 _BaseMap_ST;
            half4 _BaseColor, _TransColor, _GlowColor;
            float4 _WindDefault;
            half _BumpScale, _UseMask, _Smoothness, _Occlusion, _AlphaClip, _Cutoff, _TransStrength, _Cull;
            float _BendMeters, _FlutterMeters;
            float4 _TrunkTile; half _Trunk;
        CBUFFER_END
        float4 _FloraWind;

        TEXTURE2D(_BaseMap); SAMPLER(sampler_BaseMap);
        TEXTURE2D(_BumpMap); SAMPLER(sampler_BumpMap);
        TEXTURE2D(_MaskMap); SAMPLER(sampler_MaskMap);
        TEXTURE2D(_MossMap); TEXTURE2D(_MossBump);

        // 월드 자리에 바람을 더한다. 큰 물결은 땅 위를 흘러가고, 나무마다 뿌리 자리로 위상이 다르다.
        float3 FloraWind(float3 positionWS, float3 normalWS, float4 weight)
        {
            float4 w = dot(_FloraWind, _FloraWind) > 0 ? _FloraWind : _WindDefault;
            float2 dir = w.xy / max(length(w.xy), 1e-3);
            float3 root = float3(UNITY_MATRIX_M._m03, UNITY_MATRIX_M._m13, UNITY_MATRIX_M._m23);
            float size = length(float3(UNITY_MATRIX_M._m01, UNITY_MATRIX_M._m11, UNITY_MATRIX_M._m21));
            float t = _Time.y, travel = dot(root.xz, dir) * 0.045, own = frac(dot(root.xz, float2(0.137, 0.271))) * 6.283;
            float gust = saturate(0.5 + 0.5 * sin(t * 0.37 - travel) * sin(t * 0.21 - travel * 0.6 + 1.3)) * w.w;
            float sway = 0.45 + 0.35 * sin(t * 0.9 - travel * 3 + own) + 0.20 * sin(t * 2.1 + own * 2 + weight.b * 2.5);
            float side = 0.30 * sin(t * 1.3 + own * 1.7 + weight.b * 3);
            float bend = weight.r * _BendMeters * size * w.z * (0.55 + 1.6 * gust);
            float2 push = (dir * sway + float2(-dir.y, dir.x) * side) * bend;
            positionWS.xz += push;
            positionWS.y -= dot(push, push) * 0.12 / max(size, 0.1);     // 휘면 조금 낮아진다
            float phase = weight.b * 6.283 + dot(positionWS.xz, float2(1.7, 1.3));
            float flutter = sin(t * 5.3 + phase) * 0.6 + sin(t * 9.1 + phase * 1.7) * 0.4;
            positionWS += (normalWS * 0.8 + float3(dir.x, 0.35, dir.y) * 0.4) * flutter * weight.g * _FlutterMeters * size * w.z * (0.6 + 2 * gust);
            return positionWS;
        }

        void FloraClip(half alpha, float4 positionCS)
        {
            #if defined(_ALPHATEST_ON)
                clip(alpha * _BaseColor.a - _Cutoff);
            #endif
            #if defined(LOD_FADE_CROSSFADE)
                LODFadeCrossFade(positionCS);
            #endif
        }
        ENDHLSL

        Pass
        {
            Name "ForwardLit"
            Tags { "LightMode" = "UniversalForward" }
            HLSLPROGRAM
            #pragma vertex Vert
            #pragma fragment Frag
            #pragma shader_feature_local_fragment _ALPHATEST_ON
            #pragma shader_feature_local _TRUNK
            #pragma multi_compile _ _MAIN_LIGHT_SHADOWS _MAIN_LIGHT_SHADOWS_CASCADE _MAIN_LIGHT_SHADOWS_SCREEN
            #pragma multi_compile _ _ADDITIONAL_LIGHTS_VERTEX _ADDITIONAL_LIGHTS
            #pragma multi_compile_fragment _ _ADDITIONAL_LIGHT_SHADOWS
            #pragma multi_compile_fragment _ _REFLECTION_PROBE_BLENDING
            #pragma multi_compile_fragment _ _REFLECTION_PROBE_BOX_PROJECTION
            #pragma multi_compile_fragment _ _REFLECTION_PROBE_ATLAS
            #pragma multi_compile_fragment _ _SHADOWS_SOFT _SHADOWS_SOFT_LOW _SHADOWS_SOFT_MEDIUM _SHADOWS_SOFT_HIGH
            #pragma multi_compile_fragment _ _SCREEN_SPACE_OCCLUSION
            #pragma multi_compile_fragment _ _LIGHT_COOKIES
            #pragma multi_compile _ _LIGHT_LAYERS
            #pragma multi_compile _ _CLUSTER_LIGHT_LOOP
            #pragma multi_compile _ LOD_FADE_CROSSFADE
            #pragma multi_compile_instancing
            #pragma instancing_options renderinglayer
            #include_with_pragmas "Packages/com.unity.render-pipelines.universal/ShaderLibrary/RenderingLayers.hlsl"
            #include_with_pragmas "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Fog.hlsl"
            #include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Lighting.hlsl"

            struct Attributes
            {
                float4 positionOS : POSITION; float3 normalOS : NORMAL; float4 tangentOS : TANGENT; float4 color : COLOR; float2 uv : TEXCOORD0;
                UNITY_VERTEX_INPUT_INSTANCE_ID
            };
            struct Varyings
            {
                float4 positionCS : SV_POSITION; float2 uv : TEXCOORD0; float3 positionWS : TEXCOORD1; float3 normalWS : TEXCOORD2; float4 tangentWS : TEXCOORD3;
                half4 fogAndVertexLight : TEXCOORD4; half occlusion : TEXCOORD5;
                #if defined(_TRUNK)
                    float3 trunkPos : TEXCOORD6; half3 trunkNormal : TEXCOORD7;
                #endif
                UNITY_VERTEX_INPUT_INSTANCE_ID
                UNITY_VERTEX_OUTPUT_STEREO
            };

            Varyings Vert(Attributes v)
            {
                Varyings o = (Varyings)0;
                UNITY_SETUP_INSTANCE_ID(v); UNITY_TRANSFER_INSTANCE_ID(v, o); UNITY_INITIALIZE_VERTEX_OUTPUT_STEREO(o);
                VertexNormalInputs n = GetVertexNormalInputs(v.normalOS, v.tangentOS);
                o.positionWS = FloraWind(TransformObjectToWorld(v.positionOS.xyz), n.normalWS, v.color);
                o.positionCS = TransformWorldToHClip(o.positionWS);
                o.normalWS = n.normalWS;
                o.tangentWS = float4(n.tangentWS, v.tangentOS.w * GetOddNegativeScale());
                o.uv = TRANSFORM_TEX(v.uv, _BaseMap);
                o.occlusion = v.color.a;
                #if defined(_TRUNK)
                    o.trunkPos = v.positionOS.xyz * length(float3(UNITY_MATRIX_M._m01, UNITY_MATRIX_M._m11, UNITY_MATRIX_M._m21)); o.trunkNormal = v.normalOS;
                #endif
                half fog = 0;
                #if !defined(_FOG_FRAGMENT)
                    fog = ComputeFogFactor(o.positionCS.z);
                #endif
                o.fogAndVertexLight = half4(fog, VertexLighting(o.positionWS, n.normalWS));
                return o;
            }

            #if defined(_TRUNK)
            // 한 텍스처를 세 방향에서 비춰 섞는다. 결은 언제나 위아래다. 돌려주는 bump는 물체 좌표의 기울기.
            half4 Around(TEXTURE2D_PARAM(map, sampler_map), TEXTURE2D_PARAM(bump, sampler_bump), float3 p, half3 w, float tile, out half3 slope)
            {
                float3 q = p * tile; half2 x = UnpackNormal(SAMPLE_TEXTURE2D(bump, sampler_bump, q.zy)).xy, y = UnpackNormal(SAMPLE_TEXTURE2D(bump, sampler_bump, q.xz)).xy, z = UnpackNormal(SAMPLE_TEXTURE2D(bump, sampler_bump, q.xy)).xy;
                slope = half3(0, x.y, x.x) * w.x + half3(y.x, 0, y.y) * w.y + half3(z.x, z.y, 0) * w.z;
                return SAMPLE_TEXTURE2D(map, sampler_map, q.zy) * w.x + SAMPLE_TEXTURE2D(map, sampler_map, q.xz) * w.y + SAMPLE_TEXTURE2D(map, sampler_map, q.xy) * w.z;
            }

            half3 Trunk(float3 p, half3 normalOS, half shade, out half3 albedo, out half cavity)
            {
                half3 w = pow(abs(normalOS), 5); w /= w.x + w.y + w.z; half3 barkSlope, mossSlope;
                half4 bark = Around(TEXTURE2D_ARGS(_BaseMap, sampler_BaseMap), TEXTURE2D_ARGS(_BumpMap, sampler_BumpMap), p, w, _TrunkTile.x, barkSlope);
                half4 moss = Around(TEXTURE2D_ARGS(_MossMap, sampler_BaseMap), TEXTURE2D_ARGS(_MossBump, sampler_BumpMap), p, w, _TrunkTile.y, mossSlope);
                half macro = SAMPLE_TEXTURE2D(_BaseMap, sampler_BaseMap, float2((p.x + p.z) * 0.083 + 0.3, p.y * 0.061)).a;
                half clump = SAMPLE_TEXTURE2D(_MossMap, sampler_BaseMap, float2((p.x - p.z) * 0.16, p.y * 0.11 + p.z * 0.07)).a;
                half up = normalize(normalOS + barkSlope).y, low = saturate(1 - p.y / 5.5);
                half m = 0.85 * saturate(up * 1.25 - 0.18) + 0.55 * (1 - shade) * low + 0.75 * (clump - 0.5) + 0.35 * (macro - 0.5) + 0.20 * low - 0.35 * bark.a + _TrunkTile.z;
                m = saturate((m - 0.16) / 0.16) * saturate(1.25 - p.y / _TrunkTile.w);
                albedo = lerp(bark.rgb * (0.78 + 0.5 * macro), moss.rgb, m); cavity = 0.55 + 0.45 * lerp(bark.a, moss.a, m);
                return normalize(normalOS + (barkSlope * (1 - m) + mossSlope * m) * _BumpScale);
            }
            #endif

            // 잎 뒤에서 들어온 빛: 빛을 마주 볼 때 가장 밝다. 그림자 안에서는 빛나지 않는다.
            half3 Through(Light light, half3 normalWS, half3 viewWS, half3 albedo, half amount)
            {
                half behind = saturate(dot(-normalWS, light.direction)) * 0.55 + 0.15;
                half facing = pow(saturate(dot(-viewWS, normalize(light.direction + normalWS * 0.35))), 4);
                return albedo * _TransColor.rgb * light.color * (light.distanceAttenuation * light.shadowAttenuation * (behind + facing * 1.4) * amount);
            }

            void Frag(Varyings i, bool front : SV_IsFrontFace, out half4 outColor : SV_Target0
            #ifdef _WRITE_RENDERING_LAYERS
                , out uint outRenderingLayers : SV_Target1
            #endif
            )
            {
                UNITY_SETUP_INSTANCE_ID(i); UNITY_SETUP_STEREO_EYE_INDEX_POST_VERTEX(i);
                half4 base = SAMPLE_TEXTURE2D(_BaseMap, sampler_BaseMap, i.uv);
                FloraClip(base.a, i.positionCS);
                half4 mask = lerp(half4(0.4, 1, 0, 0.1), SAMPLE_TEXTURE2D(_MaskMap, sampler_MaskMap, i.uv), _UseMask);
                half3 nTS = UnpackNormalScale(SAMPLE_TEXTURE2D(_BumpMap, sampler_BumpMap, i.uv), _BumpScale);
                half face = front ? 1 : -1;
                #if defined(_TRUNK)
                    half3 albedo; half cavity; half3 n = TransformObjectToWorldNormal(Trunk(i.trunkPos, normalize(i.trunkNormal), i.occlusion, albedo, cavity));
                    base.rgb = albedo; mask = half4(0, cavity, 0, 0.12); nTS = half3(0, 0, 1);
                #else
                float3 t = i.tangentWS.xyz, b = i.tangentWS.w * cross(i.normalWS, t);
                half3 n = NormalizeNormalPerPixel(TransformTangentToWorld(nTS, half3x3(t, b, i.normalWS)));
                #endif
                #if defined(_ALPHATEST_ON)
                    n = normalize(lerp(n * face, n, 0.35));              // 잎은 뒷면도 잎더미의 둥근 빛을 조금 따른다
                #else
                    n *= face;
                #endif

                InputData d = (InputData)0;
                d.positionWS = i.positionWS; d.positionCS = i.positionCS; d.normalWS = n; d.viewDirectionWS = GetWorldSpaceNormalizeViewDir(i.positionWS);
                #if defined(_MAIN_LIGHT_SHADOWS_SCREEN)
                    d.shadowCoord = ComputeScreenPos(TransformWorldToHClip(i.positionWS));
                #else
                    d.shadowCoord = TransformWorldToShadowCoord(i.positionWS);
                #endif
                d.fogCoord = InitializeInputDataFog(float4(i.positionWS, 1), i.fogAndVertexLight.x);
                d.vertexLighting = i.fogAndVertexLight.yzw;
                d.normalizedScreenSpaceUV = GetNormalizedScreenSpaceUV(i.positionCS);
                d.bakedGI = SampleSH(n);
                d.shadowMask = half4(1, 1, 1, 1);

                SurfaceData s = (SurfaceData)0;
                s.albedo = base.rgb * _BaseColor.rgb; s.alpha = 1; s.normalTS = nTS; s.metallic = 0;
                s.smoothness = saturate(mask.a * _Smoothness);
                s.occlusion = lerp(1, mask.g * i.occlusion, _Occlusion);
                s.emission = _GlowColor.rgb * mask.b;
                half4 c = UniversalFragmentPBR(d, s);

                half amount = mask.r * _TransStrength * i.occlusion;
                uint layers = GetMeshRenderingLayer();
                AmbientOcclusionFactor ao = CreateAmbientOcclusionFactor(d.normalizedScreenSpaceUV, s.occlusion);
                Light main = GetMainLight(d, d.shadowMask, ao);
                #ifdef _LIGHT_LAYERS
                if (IsMatchingLightLayer(main.layerMask, layers))
                #endif
                c.rgb += Through(main, n, d.viewDirectionWS, s.albedo, amount);
                #if defined(_ADDITIONAL_LIGHTS)
                    InputData inputData = d;                             // LIGHT_LOOP_BEGIN이 이 이름을 찾는다
                    uint count = GetAdditionalLightsCount();
                    LIGHT_LOOP_BEGIN(count)
                        Light extra = GetAdditionalLight(lightIndex, inputData, inputData.shadowMask, ao);
                        #ifdef _LIGHT_LAYERS
                        if (IsMatchingLightLayer(extra.layerMask, layers))
                        #endif
                        c.rgb += Through(extra, n, d.viewDirectionWS, s.albedo, amount);
                    LIGHT_LOOP_END
                #endif
                c.rgb = MixFog(c.rgb, d.fogCoord);
                outColor = half4(c.rgb, 1);
                #ifdef _WRITE_RENDERING_LAYERS
                    outRenderingLayers = EncodeMeshRenderingLayer();
                #endif
            }
            ENDHLSL
        }

        Pass
        {
            Name "ShadowCaster"
            Tags { "LightMode" = "ShadowCaster" }
            ZWrite On ZTest LEqual ColorMask 0
            HLSLPROGRAM
            #pragma vertex Vert
            #pragma fragment Frag
            #pragma shader_feature_local_fragment _ALPHATEST_ON
            #pragma multi_compile _ LOD_FADE_CROSSFADE
            #pragma multi_compile_instancing
            #pragma multi_compile_vertex _ _CASTING_PUNCTUAL_LIGHT_SHADOW
            #include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Shadows.hlsl"
            float3 _LightDirection, _LightPosition;
            struct Attributes { float4 positionOS : POSITION; float3 normalOS : NORMAL; float4 color : COLOR; float2 uv : TEXCOORD0; UNITY_VERTEX_INPUT_INSTANCE_ID };
            struct Varyings { float4 positionCS : SV_POSITION; float2 uv : TEXCOORD0; UNITY_VERTEX_INPUT_INSTANCE_ID };
            Varyings Vert(Attributes v)
            {
                Varyings o = (Varyings)0; UNITY_SETUP_INSTANCE_ID(v); UNITY_TRANSFER_INSTANCE_ID(v, o);
                float3 n = TransformObjectToWorldNormal(v.normalOS), p = FloraWind(TransformObjectToWorld(v.positionOS.xyz), n, v.color);
                #if defined(_CASTING_PUNCTUAL_LIGHT_SHADOW)
                    float3 dir = normalize(_LightPosition - p);
                #else
                    float3 dir = _LightDirection;
                #endif
                n = dot(n, dir) < 0 ? -n : n;                            // 양면이라 빛 쪽 노멀로 밀어낸다
                o.positionCS = ApplyShadowClamping(TransformWorldToHClip(ApplyShadowBias(p, n, dir)));
                o.uv = TRANSFORM_TEX(v.uv, _BaseMap); return o;
            }
            half4 Frag(Varyings i) : SV_Target { UNITY_SETUP_INSTANCE_ID(i); FloraClip(SAMPLE_TEXTURE2D(_BaseMap, sampler_BaseMap, i.uv).a, i.positionCS); return 0; }
            ENDHLSL
        }

        Pass
        {
            Name "DepthOnly"
            Tags { "LightMode" = "DepthOnly" }
            ZWrite On ColorMask R
            HLSLPROGRAM
            #pragma vertex Vert
            #pragma fragment Frag
            #pragma shader_feature_local_fragment _ALPHATEST_ON
            #pragma multi_compile _ LOD_FADE_CROSSFADE
            #pragma multi_compile_instancing
            struct Attributes { float4 positionOS : POSITION; float3 normalOS : NORMAL; float4 color : COLOR; float2 uv : TEXCOORD0; UNITY_VERTEX_INPUT_INSTANCE_ID };
            struct Varyings { float4 positionCS : SV_POSITION; float2 uv : TEXCOORD0; UNITY_VERTEX_INPUT_INSTANCE_ID UNITY_VERTEX_OUTPUT_STEREO };
            Varyings Vert(Attributes v)
            {
                Varyings o = (Varyings)0; UNITY_SETUP_INSTANCE_ID(v); UNITY_TRANSFER_INSTANCE_ID(v, o); UNITY_INITIALIZE_VERTEX_OUTPUT_STEREO(o);
                o.positionCS = TransformWorldToHClip(FloraWind(TransformObjectToWorld(v.positionOS.xyz), TransformObjectToWorldNormal(v.normalOS), v.color)); o.uv = TRANSFORM_TEX(v.uv, _BaseMap); return o;
            }
            half Frag(Varyings i) : SV_Target { UNITY_SETUP_INSTANCE_ID(i); UNITY_SETUP_STEREO_EYE_INDEX_POST_VERTEX(i); FloraClip(SAMPLE_TEXTURE2D(_BaseMap, sampler_BaseMap, i.uv).a, i.positionCS); return i.positionCS.z; }
            ENDHLSL
        }

        Pass
        {
            Name "DepthNormals"
            Tags { "LightMode" = "DepthNormals" }
            ZWrite On
            HLSLPROGRAM
            #pragma vertex Vert
            #pragma fragment Frag
            #pragma shader_feature_local_fragment _ALPHATEST_ON
            #pragma multi_compile _ LOD_FADE_CROSSFADE
            #pragma multi_compile_instancing
            #pragma multi_compile_fragment _ _GBUFFER_NORMALS_OCT
            #include_with_pragmas "Packages/com.unity.render-pipelines.universal/ShaderLibrary/RenderingLayers.hlsl"
            struct Attributes { float4 positionOS : POSITION; float3 normalOS : NORMAL; float4 color : COLOR; float2 uv : TEXCOORD0; UNITY_VERTEX_INPUT_INSTANCE_ID };
            struct Varyings { float4 positionCS : SV_POSITION; float2 uv : TEXCOORD0; float3 normalWS : TEXCOORD1; UNITY_VERTEX_INPUT_INSTANCE_ID UNITY_VERTEX_OUTPUT_STEREO };
            Varyings Vert(Attributes v)
            {
                Varyings o = (Varyings)0; UNITY_SETUP_INSTANCE_ID(v); UNITY_TRANSFER_INSTANCE_ID(v, o); UNITY_INITIALIZE_VERTEX_OUTPUT_STEREO(o);
                o.normalWS = TransformObjectToWorldNormal(v.normalOS); o.positionCS = TransformWorldToHClip(FloraWind(TransformObjectToWorld(v.positionOS.xyz), o.normalWS, v.color)); o.uv = TRANSFORM_TEX(v.uv, _BaseMap); return o;
            }
            void Frag(Varyings i, bool front : SV_IsFrontFace, out half4 outNormalWS : SV_Target0
            #ifdef _WRITE_RENDERING_LAYERS
                , out uint outRenderingLayers : SV_Target1
            #endif
            )
            {
                UNITY_SETUP_INSTANCE_ID(i); UNITY_SETUP_STEREO_EYE_INDEX_POST_VERTEX(i);
                FloraClip(SAMPLE_TEXTURE2D(_BaseMap, sampler_BaseMap, i.uv).a, i.positionCS);
                float3 n = normalize(i.normalWS) * (front ? 1 : -1);
                #if defined(_GBUFFER_NORMALS_OCT)
                    outNormalWS = half4(PackFloat2To888(saturate(PackNormalOctQuadEncode(n) * 0.5 + 0.5)), 0);
                #else
                    outNormalWS = half4(n, 0);
                #endif
                #ifdef _WRITE_RENDERING_LAYERS
                    outRenderingLayers = EncodeMeshRenderingLayer();
                #endif
            }
            ENDHLSL
        }
    }
    FallBack "Hidden/Universal Render Pipeline/FallbackError"
}
