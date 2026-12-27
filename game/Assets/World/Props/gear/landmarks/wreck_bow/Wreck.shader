// 난파선 재질. 함선 텍스처를 그대로 쓰고 꼭짓점 색 Wear(R 그을음, G 흙먼지, B 새로 생긴 면, A 벗겨진 도장)와 세부 무늬 한 장을 얹는다. 양면이고, 외피의 뒷면은 안쪽 도장이다.
// _Kind: 0 텍스처 그대로(방, 짐), 1 외피, 2 안쪽 도장, 3 단열재, 4 단색, 5 벗겨진 번호와 줄무늬(Wear.b로 오려 낸다)
// 식은 tools/world/wreck_ship.py의 material()과 같다. uv2 = 배의 원래 자리 투영(2m), uv3.x = 땅에서 잰 높이(m)
Shader "RPG/Wreck"
{
    Properties
    {
        _BaseMap("색", 2D) = "white" {} _BaseColor("색 곱", Color) = (1,1,1,1) _BumpMap("노멀", 2D) = "bump" {} _BumpScale("노멀 세기", Float) = 1
        _MetallicGlossMap("쇠, 가림, 매끈함", 2D) = "white" {} _HasMask("위 그림이 있다", Float) = 0 _Metallic("쇠", Range(0,1)) = 0 _Smoothness("매끈함", Range(0,1)) = 0.3
        _WreckMap("난파선 세부 무늬", 2D) = "gray" {} _BasePaint("외피 바탕색", Color) = (0.30,0.30,0.28,1) _DustColor("흙먼지 색", Color) = (0.636,0.557,0.444,1)
        _Sat("채도", Range(0,1)) = 1 _Kind("종류", Float) = 0
    }
    HLSLINCLUDE
    #pragma target 4.5
    #include_with_pragmas "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Fog.hlsl"
    #include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Lighting.hlsl"
    TEXTURE2D(_BaseMap); SAMPLER(sampler_BaseMap); TEXTURE2D(_BumpMap); TEXTURE2D(_MetallicGlossMap); TEXTURE2D(_WreckMap); SAMPLER(sampler_WreckMap);
    CBUFFER_START(UnityPerMaterial)
    float4 _BaseMap_ST; half4 _BaseColor, _BasePaint, _DustColor; float _BumpScale, _HasMask, _Metallic, _Smoothness, _Sat, _Kind;
    CBUFFER_END
    float Hash(float3 p) { p = frac(p * 0.3183099 + 0.1); p *= 17; return frac(p.x * p.y * p.z * (p.x + p.y + p.z)); }
    float Noise(float3 p)
    {
        float3 i = floor(p), f = frac(p); f = f * f * (3 - 2 * f);
        return lerp(lerp(lerp(Hash(i), Hash(i + float3(1,0,0)), f.x), lerp(Hash(i + float3(0,1,0)), Hash(i + float3(1,1,0)), f.x), f.y), lerp(lerp(Hash(i + float3(0,0,1)), Hash(i + float3(1,0,1)), f.x), lerp(Hash(i + float3(0,1,1)), Hash(i + 1), f.x), f.y), f.z);
    }
    float Fbm(float3 p) { return Noise(p) * 0.46 + Noise(p * 2.03 + 7.1) * 0.29 + Noise(p * 4.11 + 3.7) * 0.16 + Noise(p * 9.2) * 0.09; }
    float Worn(float3 ws, float wear) { return _Kind > 4.5 ? 0.5 - smoothstep(0.10, 0.20, wear + (Fbm(ws * 0.9) - 0.5) * 0.9) : 1; } // 번호와 줄무늬가 벗겨진 자리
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
            struct A { float4 pos : POSITION; float3 n : NORMAL; float4 t : TANGENT; float2 uv : TEXCOORD0; float2 uv2 : TEXCOORD1; float2 uv3 : TEXCOORD2; half4 wear : COLOR; UNITY_VERTEX_INPUT_INSTANCE_ID };
            struct V { float4 cs : SV_POSITION; float4 uv : TEXCOORD0; float4 ws : TEXCOORD1; float3 n : TEXCOORD2; float4 t : TEXCOORD3; half3 sh : TEXCOORD4; half4 wear : COLOR; UNITY_VERTEX_INPUT_INSTANCE_ID UNITY_VERTEX_OUTPUT_STEREO };
            V Vert(A i)
            {
                V o = (V)0; UNITY_SETUP_INSTANCE_ID(i); UNITY_TRANSFER_INSTANCE_ID(i, o); UNITY_INITIALIZE_VERTEX_OUTPUT_STEREO(o); VertexNormalInputs k = GetVertexNormalInputs(i.n, i.t);
                o.ws = float4(TransformObjectToWorld(i.pos.xyz), i.uv3.x); o.cs = TransformWorldToHClip(o.ws.xyz); o.uv = float4(TRANSFORM_TEX(i.uv, _BaseMap), i.uv2); o.n = k.normalWS; o.t = float4(k.tangentWS, i.t.w * GetOddNegativeScale()); o.sh = SampleSHVertex((half3)o.n); o.wear = i.wear; return o;
            }
            /// 높이(m) 그림을 노멀에 더한다.
            float3 Bump(float3 n, float3 p, float h)
            {
                float3 dx = ddx(p), dy = ddy(p), a = cross(dy, n), b = cross(n, dx); float det = dot(dx, a); float3 g = (ddx(h) * a + ddy(h) * b) * (det < 0 ? -1 : 1); return normalize(abs(det) * n - g + n * 1e-12);
            }
            /// 배 안쪽 도장: 회녹색, 옅은 때, 벗겨져 드러난 금속.
            void Inner(float3 p, float n, out float3 c, out float rough, out float metal)
            {
                float m = Fbm(p * 11), chip = smoothstep(0.655, 0.69, m + (n - 0.5) * 0.55); c = lerp(float3(0.062, 0.066, 0.052), float3(0.122, 0.129, 0.098), saturate((n * 0.75 + m * 0.25 - 0.30) / 0.32)); c = lerp(c, float3(0.205, 0.195, 0.175), chip); rough = 0.72 - chip * 0.28; metal = chip * 0.7;
            }
            half4 Frag(V i, bool front : SV_IsFrontFace) : SV_Target
            {
                UNITY_SETUP_INSTANCE_ID(i); float3 p = i.ws.xyz; clip(Worn(p, i.wear.b)); float n = Fbm(p * 0.9), far = distance(p, _WorldSpaceCameraPos), hull = _Kind > 0.5 && _Kind < 1.5;
                float3 up = normalize(i.n) * (front ? 1 : -1), tan = dot(i.t.xyz, i.t.xyz) > 0.01 ? normalize(i.t.xyz) : normalize(cross(up, float3(0.31, 0.95, 0.11))), v = GetWorldSpaceNormalizeViewDir(p);
                float3 c = SAMPLE_TEXTURE2D(_BaseMap, sampler_BaseMap, i.uv.xy).rgb; c = lerp(dot(c, float3(0.2126, 0.7152, 0.0722)), c, _Sat) * _BaseColor.rgb; float4 mask = SAMPLE_TEXTURE2D(_MetallicGlossMap, sampler_BaseMap, i.uv.xy);
                float rough = 1 - lerp(_Smoothness, mask.a, _HasMask), metal = lerp(_Metallic, mask.r, _HasMask), occ = lerp(1, lerp(1, mask.g, 0.6), _HasMask), bump = _BumpScale, h = 0; float3 src = c;
                float low = 1, near = 0; float3 d = SAMPLE_TEXTURE2D(_WreckMap, sampler_WreckMap, i.uv.zw * (hull ? 0.62 : 1)).rgb;
                if (hull)
                {
                    low = lerp(1, 0.35, smoothstep(3.8, 7.0, i.ws.w)); c *= min(1, 0.27 / max(Luminance(c), 0.001)); float3 paint = _BasePaint.rgb * lerp(0.85, 1.6, saturate((n - 0.32) / 0.34));
                    float fresh = smoothstep(0.25, 0.70, i.wear.b + (n - 0.5) * 0.5); c = lerp(c, paint, fresh); rough = lerp(rough, 0.64, fresh); metal = lerp(metal, 0.25, fresh);
                    float hi = max(src.r, max(src.g, src.b)), sat = hi > 0.10 ? (hi - min(src.r, min(src.g, src.b))) / hi : 0, calm = low * (1 - smoothstep(0.45, 0.68, sat)) * 0.40; c = lerp(c, paint * min(1.25, 0.45 + Luminance(c) * 6), calm); bump *= (1 - fresh * 0.9) * (1 - calm * 0.7); rough = max(rough, 0.78); metal *= 0.35;
                    if (!front) { Inner(p, n, c, rough, metal); bump = 0; }
                    near = 1 - smoothstep(6, 25, far / (1 + low * 0.6));
                }
                else if (_Kind > 1.5 && _Kind < 2.5) { Inner(p, n, c, rough, metal); c *= lerp(1, pow(abs(d.r * 2), 1.3), 0.8); }
                else if (_Kind > 2.5 && _Kind < 3.5) { c = lerp(float3(0.110, 0.104, 0.086), float3(0.255, 0.243, 0.200), saturate((n - 0.34) / 0.32)); float2 q = abs(frac(i.uv.zw * 12) - 0.5); float t = smoothstep(0.30, 0.49, max(q.x, q.y)); c = lerp(c, float3(0.050, 0.047, 0.038), t * 0.62); h = -0.03 * t; }
                // 찢긴 자리 둘레의 벗겨진 도장, 가까이서만 살아나는 세부 무늬
                if (hull) { float scr = smoothstep(0.70, 0.73, i.wear.a * 0.16 + Fbm(p * 6)) * (i.wear.a > 0.2); c = lerp(c, float3(0.165, 0.16, 0.15), scr * 0.26); c *= lerp(1, pow(abs(d.r * 2), 1.4 + 0.5 * low), near); rough = saturate(rough + (d.g - 0.5) * near * 0.9); h = d.b * 0.014 * near * 0.9; }
                float soot = smoothstep(0.16, 0.80, i.wear.r + (n - 0.5) * 1.1), sand = 1 - smoothstep(0.04, 0.20, i.ws.w + (Fbm(p * 4.5) - 0.5) * 0.40), dust = max(smoothstep(0.25, 0.85, i.wear.g + (n - 0.5)), sand);
                c = lerp(c, float3(0.017, 0.016, 0.015), soot * 0.80); c = lerp(c, _DustColor.rgb, dust * 0.8); float cover = max(soot, dust); rough = lerp(rough, 0.88, cover); metal *= 1 - cover * 0.85;
                float3 ts = UnpackNormalScale(SAMPLE_TEXTURE2D(_BumpMap, sampler_BaseMap, i.uv.xy), bump), nn = normalize(tan * ts.x + cross(up, tan) * i.t.w * ts.y + up * ts.z); if (h != 0) nn = Bump(nn, p, h);
                SurfaceData s = (SurfaceData)0; s.albedo = saturate(c); s.metallic = metal; s.smoothness = 1 - rough; s.normalTS = ts; s.occlusion = occ * lerp(1, 0.75, soot); s.alpha = 1;
                InputData g = (InputData)0; g.positionWS = p; g.positionCS = i.cs; g.normalWS = nn; g.viewDirectionWS = v; g.shadowCoord = TransformWorldToShadowCoord(p); g.fogCoord = InitializeInputDataFog(float4(p, 1), ComputeFogFactor(i.cs.z)); g.normalizedScreenSpaceUV = GetNormalizedScreenSpaceUV(i.cs); g.bakedGI = SampleSHPixel(i.sh, (half3)nn); g.shadowMask = 1;
            #if defined(_MAIN_LIGHT_SHADOWS_SCREEN)
                g.shadowCoord = float4(g.normalizedScreenSpaceUV, 0, 1);
            #endif
                half4 o = UniversalFragmentPBR(g, s); o.rgb = MixFog(o.rgb, g.fogCoord); return half4(o.rgb, 1);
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
            #include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Shadows.hlsl"
            float3 _LightDirection, _LightPosition;
            struct A { float4 pos : POSITION; float3 n : NORMAL; UNITY_VERTEX_INPUT_INSTANCE_ID };
            float4 Vert(A i) : SV_POSITION
            {
                UNITY_SETUP_INSTANCE_ID(i); float3 w = TransformObjectToWorld(i.pos.xyz), n = TransformObjectToWorldNormal(i.n);
            #if defined(_CASTING_PUNCTUAL_LIGHT_SHADOW)
                float3 l = normalize(_LightPosition - w);
            #else
                float3 l = _LightDirection;
            #endif
                return ApplyShadowClamping(TransformWorldToHClip(ApplyShadowBias(w, n, l)));
            }
            half4 Frag() : SV_Target { return 0; }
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
            struct A { float4 pos : POSITION; half4 wear : COLOR; UNITY_VERTEX_INPUT_INSTANCE_ID }; struct V { float4 cs : SV_POSITION; float3 ws : TEXCOORD0; half wear : TEXCOORD1; };
            V Vert(A i) { UNITY_SETUP_INSTANCE_ID(i); V o; o.ws = TransformObjectToWorld(i.pos.xyz); o.cs = TransformWorldToHClip(o.ws); o.wear = i.wear.b; return o; }
            half Frag(V i) : SV_Target { clip(Worn(i.ws, i.wear)); return i.cs.z; }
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
            struct A { float4 pos : POSITION; float3 n : NORMAL; half4 wear : COLOR; UNITY_VERTEX_INPUT_INSTANCE_ID }; struct V { float4 cs : SV_POSITION; float3 ws : TEXCOORD0; float3 n : TEXCOORD1; half wear : TEXCOORD2; };
            V Vert(A i) { UNITY_SETUP_INSTANCE_ID(i); V o; o.ws = TransformObjectToWorld(i.pos.xyz); o.cs = TransformWorldToHClip(o.ws); o.n = TransformObjectToWorldNormal(i.n); o.wear = i.wear.b; return o; }
            half4 Frag(V i, bool front : SV_IsFrontFace) : SV_Target
            {
                clip(Worn(i.ws, i.wear)); float3 n = normalize(i.n) * (front ? 1 : -1);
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
