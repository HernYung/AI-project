// 물체에 덧씌우는 재질. URP Lit과 같은 값을 읽고 그 위에 더한다: 질량 변환(층층이 차오름), 녹아 없어짐, 삭음, 그을음, 생체광 줄무늬, 살 투과, 젖은 광택, 결정.
Shader "RPG/Fx/Surface"
{
    Properties
    {
        _BaseMap("색", 2D) = "white" {} _BaseColor("색 곱", Color) = (1,1,1,1) _BumpMap("노멀", 2D) = "bump" {} _BumpScale("노멀 세기", Float) = 1 _MetallicGlossMap("쇠, 매끈함", 2D) = "white" {} _Metallic("쇠", Range(0,1)) = 0 _Smoothness("매끈함", Range(0,1)) = 0.5
        _OcclusionMap("가림", 2D) = "white" {} _OcclusionStrength("가림 세기", Range(0,1)) = 1 _EmissionMap("빛", 2D) = "white" {} [HDR] _EmissionColor("빛 색", Color) = (0,0,0,1) _Cutoff("알파 자르기", Range(0,1)) = 0.5
        _HasMask("쇠·매끈함 그림이 있다", Float) = 0 _AlphaClip("알파로 자른다", Float) = 0 _UvScale("잡음 배율", Float) = 1
        [Header(Build)] _Build("찬 정도", Range(0,1)) = 1 _BuildLow("아래 높이", Float) = 0 _BuildHigh("위 높이", Float) = 1 _BuildX("가운데 x", Float) = 0 _BuildZ("가운데 z", Float) = 0
        [Header(Dissolve)] _Dissolve("녹은 정도", Range(0,1)) = 0 _DissolveKind("0 빛으로 흩어짐, 1 삭음", Range(0,1)) = 0 [HDR] _EdgeColor("경계 색", Color) = (0.9,2.4,4,1)
        [Header(Body)] [HDR] _BioColor("생체광", Color) = (0.2,1.9,1.7,1) _Bio("생체광 세기", Range(0,2)) = 0 _BioFlow("흐르는 빠르기", Float) = 0.5 _TransColor("살 투과 색", Color) = (0.9,0.16,0.10,1) _Trans("살 투과", Range(0,1)) = 0 _Wet("젖음", Range(0,1)) = 0 _Char("그을음", Range(0,1)) = 0 _Rot("삭음", Range(0,1)) = 0
        [HDR] _CrystalColor("결정 속빛", Color) = (0.5,1.6,2.4,1) _Crystal("결정", Range(0,1)) = 0 _Flash("번쩍", Range(0,1)) = 0
    }
    HLSLINCLUDE
    #pragma target 4.5
    #include_with_pragmas "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Fog.hlsl"
    #define _CLEARCOAT 1
    ENDHLSL
    SubShader
    {
        Tags { "RenderPipeline" = "UniversalPipeline" "Queue" = "Geometry" "RenderType" = "Opaque" "UniversalMaterialType" = "Lit" }
        Pass
        {
            Name "ForwardLit" Tags { "LightMode" = "UniversalForward" }
            Cull Off
            HLSLPROGRAM
            #pragma vertex Vert
            #pragma fragment Frag
            #pragma multi_compile _ _MAIN_LIGHT_SHADOWS _MAIN_LIGHT_SHADOWS_CASCADE _MAIN_LIGHT_SHADOWS_SCREEN
            #pragma multi_compile _ _ADDITIONAL_LIGHTS
            #pragma multi_compile_fragment _ _ADDITIONAL_LIGHT_SHADOWS
            #pragma multi_compile_fragment _ _REFLECTION_PROBE_BLENDING
            #pragma multi_compile_fragment _ _REFLECTION_PROBE_BOX_PROJECTION
            #pragma multi_compile_fragment _ _REFLECTION_PROBE_ATLAS
            #pragma multi_compile_fragment _ _SHADOWS_SOFT _SHADOWS_SOFT_LOW _SHADOWS_SOFT_MEDIUM _SHADOWS_SOFT_HIGH
            #pragma multi_compile_fragment _ _SCREEN_SPACE_OCCLUSION
            #pragma multi_compile _ _CLUSTER_LIGHT_LOOP
            #pragma multi_compile _ _LIGHT_COOKIES
            #pragma multi_compile_instancing
            #include "FxSurface.hlsl"
            struct A { float4 pos : POSITION; float3 n : NORMAL; float4 t : TANGENT; float2 uv : TEXCOORD0; UNITY_VERTEX_INPUT_INSTANCE_ID };
            struct V { float4 cs : SV_POSITION; float2 uv : TEXCOORD0; float3 ws : TEXCOORD1; float3 n : TEXCOORD2; float4 t : TEXCOORD3; half3 sh : TEXCOORD4; UNITY_VERTEX_INPUT_INSTANCE_ID UNITY_VERTEX_OUTPUT_STEREO };
            V Vert(A i)
            {
                V o = (V)0; UNITY_SETUP_INSTANCE_ID(i); UNITY_TRANSFER_INSTANCE_ID(i, o); UNITY_INITIALIZE_VERTEX_OUTPUT_STEREO(o); VertexNormalInputs k = GetVertexNormalInputs(i.n, i.t);
                o.ws = TransformObjectToWorld(i.pos.xyz); o.cs = TransformWorldToHClip(o.ws); o.uv = TRANSFORM_TEX(i.uv, _BaseMap); o.n = k.normalWS; o.t = float4(k.tangentWS, i.t.w * GetOddNegativeScale()); o.sh = SampleSHVertex((half3)o.n); return o;
            }
            half4 Frag(V i, bool front : SV_IsFrontFace) : SV_Target
            {
                UNITY_SETUP_INSTANCE_ID(i); float4 base = SAMPLE_TEXTURE2D(_BaseMap, sampler_BaseMap, i.uv) * _BaseColor; float band; clip(FxKeep(i.ws, i.uv, base.a, band));
                float4 mask = SAMPLE_TEXTURE2D(_MetallicGlossMap, sampler_BaseMap, i.uv); float occ = lerp(1, SAMPLE_TEXTURE2D(_OcclusionMap, sampler_BaseMap, i.uv).g, _OcclusionStrength);
                float3 ts = UnpackNormalScale(SAMPLE_TEXTURE2D(_BumpMap, sampler_BaseMap, i.uv), _BumpScale); float2 p = i.uv * 2.2 * _UvScale; float4 noise = FxNoise(p); float grain = FxNoise(p * 4.1).a;
                float3 up = normalize(i.n) * (front ? 1 : -1), tan = dot(i.t.xyz, i.t.xyz) > 0.01 ? normalize(i.t.xyz) : normalize(cross(up, float3(0.31, 0.95, 0.11))), n = normalize(tan * ts.x + cross(up, tan) * i.t.w * ts.y + up * ts.z), v = GetWorldSpaceNormalizeViewDir(i.ws);
                SurfaceData s = (SurfaceData)0; s.albedo = base.rgb; s.metallic = lerp(_Metallic, mask.r, _HasMask); s.smoothness = lerp(_Smoothness, mask.a * _Smoothness, _HasMask); s.normalTS = ts; s.occlusion = occ; s.alpha = 1; s.emission = SAMPLE_TEXTURE2D(_EmissionMap, sampler_BaseMap, i.uv).rgb * _EmissionColor.rgb; s.clearCoatSmoothness = 0.9;
                float nv = saturate(dot(n, v));
                // 삭음: 빛이 빠지고 색이 죽고 곳곳이 꺼멓게 꺼진다
                float decay = saturate(_Rot * 1.5 - noise.r * 0.5); s.albedo = lerp(s.albedo, lerp(dot(s.albedo, 0.333), s.albedo, 0.35) * float3(0.46, 0.42, 0.30), decay); s.smoothness *= 1 - decay * 0.5;
                float burn = saturate(_Char * 1.6 - noise.b * 0.35 - noise.r * 0.35); s.albedo = lerp(s.albedo, 0.014 + 0.02 * grain, burn); s.smoothness = lerp(s.smoothness, 0.18, burn); s.metallic *= 1 - burn; s.emission += FxHeat(burn * (1 - burn) * 3.2 * smoothstep(0.55, 0.9, noise.g + 0.25 * sin(_Time.y * 2 + noise.r * 20)) * _Char);
                // 젖은 막: 얼룩지게 고이고 천천히 흐른다
                float film = saturate(_Wet * (0.65 + 0.6 * FxNoise(p * 0.7 + float2(0, _Time.y * 0.01)).r)) * (1 - burn); s.clearCoatMask = film; s.smoothness = lerp(s.smoothness, max(s.smoothness, 0.72), film); s.albedo *= 1 - 0.28 * film * (1 - s.metallic);
                // 생체광: 핏줄을 따라 물결이 지나간다
                float stripe = smoothstep(0.35, 0.95, noise.g), wave = pow(0.5 + 0.5 * sin(noise.r * 26 + i.uv.y * 9 * _UvScale - _Time.y * _BioFlow * 6.2832), 4); s.emission += _BioColor.rgb * (_Bio * (1 - _Rot) * (1 - burn) * stripe * (0.12 + wave)) + _BioColor.rgb * _Bio * (1 - _Rot) * 0.05 * pow(1 - nv, 3);
                // 결정: 속에서 비치는 금과 돌아가며 반짝이는 면
                if (_Crystal > 0)
                {
                    float3 vt = float3(dot(v, tan), dot(v, cross(up, tan)), dot(v, up)); float2 deep = p - vt.xy / max(vt.z, 0.25) * 0.09; float inner = FxNoise(deep).b * 0.6 + FxNoise(deep * 0.5 + 0.2).g * 0.6, glint = pow(saturate(dot(n, normalize(v + float3(sin(noise.a * 40), cos(noise.a * 57), sin(noise.a * 91))))), 60);
                    s.smoothness = lerp(s.smoothness, 0.94, _Crystal); s.albedo = lerp(s.albedo, _CrystalColor.rgb * 0.12, _Crystal * 0.8); s.emission += _CrystalColor.rgb * _Crystal * ((0.18 + 0.55 * inner * inner) * (0.8 + 0.2 * sin(_Time.y * 1.3 + noise.r * 9)) + pow(1 - nv, 3) * 0.7 + glint * 3);
                }
                s.emission += _EdgeColor.rgb * saturate(band) * (1 - 0.75 * _DissolveKind) + _EdgeColor.rgb * _Flash * (0.4 + pow(1 - nv, 2) * 2); if (_DissolveKind > 0.5) s.albedo *= 1 - 0.8 * saturate(band); s.albedo = saturate(s.albedo);
                InputData d = (InputData)0; d.positionWS = i.ws; d.positionCS = i.cs; d.normalWS = n; d.viewDirectionWS = v; d.shadowCoord = TransformWorldToShadowCoord(i.ws); d.fogCoord = FxFog(i.ws); d.normalizedScreenSpaceUV = GetNormalizedScreenSpaceUV(i.cs); d.bakedGI = SampleSHPixel(i.sh, (half3)n); d.shadowMask = half4(1, 1, 1, 1);
            #if defined(_MAIN_LIGHT_SHADOWS_SCREEN)
                d.shadowCoord = float4(d.normalizedScreenSpaceUV, 0, 1);
            #endif
                half4 c = UniversalFragmentPBR(d, s);
                if (_Trans > 0)
                {   // 얇은 살: 뒤에서 온 빛이 붉게 비친다
                    float thin = saturate(0.25 + pow(1 - nv, 1.5) + 0.5 * noise.g) * occ * _Trans * (1 - burn); Light m = GetMainLight(d.shadowCoord); float3 back = m.color * (pow(saturate(dot(v, -normalize(m.direction + n * 0.35))), 3) * 1.6 + saturate(dot(-n, m.direction)) * 0.35) * lerp(0.4, 1, m.shadowAttenuation); c.rgb += _TransColor.rgb * thin * (back + 0.12 * FxAmbient(-v));
                }
                c.rgb = MixFog(c.rgb, d.fogCoord); return half4(c.rgb, 1);
            }
            ENDHLSL
        }
        Pass
        {
            Name "ShadowCaster" Tags { "LightMode" = "ShadowCaster" }
            ZWrite On ZTest LEqual ColorMask 0 Cull Off
            HLSLPROGRAM
            #pragma vertex Vert
            #pragma fragment Frag
            #pragma multi_compile_instancing
            #pragma multi_compile_vertex _ _CASTING_PUNCTUAL_LIGHT_SHADOW
            #include "FxSurface.hlsl"
            float3 _LightDirection, _LightPosition;
            struct A { float4 pos : POSITION; float3 n : NORMAL; float2 uv : TEXCOORD0; UNITY_VERTEX_INPUT_INSTANCE_ID }; struct V { float4 cs : SV_POSITION; float2 uv : TEXCOORD0; float3 ws : TEXCOORD1; };
            V Vert(A i)
            {
                UNITY_SETUP_INSTANCE_ID(i); V o; o.ws = TransformObjectToWorld(i.pos.xyz); o.uv = TRANSFORM_TEX(i.uv, _BaseMap); float3 n = TransformObjectToWorldNormal(i.n);
            #if defined(_CASTING_PUNCTUAL_LIGHT_SHADOW)
                float3 l = normalize(_LightPosition - o.ws);
            #else
                float3 l = _LightDirection;
            #endif
                o.cs = ApplyShadowClamping(TransformWorldToHClip(ApplyShadowBias(o.ws, n, l))); return o;
            }
            half4 Frag(V i) : SV_Target { float b; clip(FxKeep(i.ws, i.uv, SAMPLE_TEXTURE2D(_BaseMap, sampler_BaseMap, i.uv).a * _BaseColor.a, b)); return 0; }
            ENDHLSL
        }
        Pass
        {
            Name "DepthOnly" Tags { "LightMode" = "DepthOnly" }
            ZWrite On ColorMask R Cull Off
            HLSLPROGRAM
            #pragma vertex Vert
            #pragma fragment Frag
            #pragma multi_compile_instancing
            #include "FxSurface.hlsl"
            struct A { float4 pos : POSITION; float2 uv : TEXCOORD0; UNITY_VERTEX_INPUT_INSTANCE_ID }; struct V { float4 cs : SV_POSITION; float2 uv : TEXCOORD0; float3 ws : TEXCOORD1; };
            V Vert(A i) { UNITY_SETUP_INSTANCE_ID(i); V o; o.ws = TransformObjectToWorld(i.pos.xyz); o.cs = TransformWorldToHClip(o.ws); o.uv = TRANSFORM_TEX(i.uv, _BaseMap); return o; }
            half Frag(V i) : SV_Target { float b; clip(FxKeep(i.ws, i.uv, SAMPLE_TEXTURE2D(_BaseMap, sampler_BaseMap, i.uv).a * _BaseColor.a, b)); return i.cs.z; }
            ENDHLSL
        }
        Pass
        {
            Name "DepthNormals" Tags { "LightMode" = "DepthNormals" }
            ZWrite On Cull Off
            HLSLPROGRAM
            #pragma vertex Vert
            #pragma fragment Frag
            #pragma multi_compile_instancing
            #pragma multi_compile_fragment _ _GBUFFER_NORMALS_OCT
            #include "FxSurface.hlsl"
            struct A { float4 pos : POSITION; float3 n : NORMAL; float2 uv : TEXCOORD0; UNITY_VERTEX_INPUT_INSTANCE_ID }; struct V { float4 cs : SV_POSITION; float2 uv : TEXCOORD0; float3 ws : TEXCOORD1; float3 n : TEXCOORD2; };
            V Vert(A i) { UNITY_SETUP_INSTANCE_ID(i); V o; o.ws = TransformObjectToWorld(i.pos.xyz); o.cs = TransformWorldToHClip(o.ws); o.uv = TRANSFORM_TEX(i.uv, _BaseMap); o.n = TransformObjectToWorldNormal(i.n); return o; }
            half4 Frag(V i, bool front : SV_IsFrontFace) : SV_Target
            {
                float b; clip(FxKeep(i.ws, i.uv, SAMPLE_TEXTURE2D(_BaseMap, sampler_BaseMap, i.uv).a * _BaseColor.a, b)); float3 n = normalize(i.n) * (front ? 1 : -1);
            #if defined(_GBUFFER_NORMALS_OCT)
                return half4(PackFloat2To888(saturate(PackNormalOctQuadEncode(n) * 0.5 + 0.5)), 0);
            #else
                return half4(n, 0);
            #endif
            }
            ENDHLSL
        }
    }
}
