// 광맥의 결: 갈라진 틈에서 새는 빛. 정점 색 r = 틈 가운데에서의 거리(1 가장자리), g = 뿌리에서 끝까지. _Grow만큼만 벌어진다.
Shader "RPG/SeamGlow"
{
    Properties { [HDR] _Color("빛", Color) = (0.4, 1.6, 2.6, 1) _Grow("벌어진 정도", Range(0,1)) = 0.5 _Hot("노리는 중", Range(0,1)) = 0 }
    SubShader
    {
        Tags { "RenderType"="Transparent" "Queue"="Transparent" "RenderPipeline"="UniversalPipeline" }
        Pass
        {
            Blend One OneMinusSrcAlpha ZWrite Off Cull Off Offset -2, -2
            HLSLPROGRAM
            #pragma vertex vert
            #pragma fragment frag
            #pragma multi_compile_fog
            #include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Core.hlsl"
            CBUFFER_START(UnityPerMaterial)
            half4 _Color; half _Grow, _Hot;
            CBUFFER_END
            struct A { float4 p : POSITION; half4 c : COLOR; };
            struct V { float4 p : SV_POSITION; half3 k : TEXCOORD0; half fog : TEXCOORD1; };
            V vert(A i) { V o; o.p = TransformObjectToHClip(i.p.xyz); o.k = i.c.rgb; float3 w = TransformObjectToWorld(i.p.xyz); float4 q = TransformWorldToHClip(w + normalize(GetCameraPositionWS() - w) * 0.14); o.p.z = q.z / q.w * o.p.w; /* 울퉁불퉁한 겉면에 묻히지 않게 깊이만 14cm 앞으로 */ o.fog = ComputeFogFactor(o.p.z); return o; }
            half4 frag(V i) : SV_Target
            {
                if (i.k.z > 0.5h) { half soft = saturate(1.0h - i.k.x); half b = 0.8h + 0.2h * sin(_Time.y * (4.0h + 9.0h * _Hot)); return half4(MixFog(_Color.rgb * soft * soft * (0.16h + 0.3h * _Hot) * b * saturate(_Grow * 2.0h), i.fog), smoothstep(0.0h, 0.7h, soft) * 0.72h * saturate(_Grow * 2.0h)); }
                half open = saturate((_Grow * 1.08h - i.k.y) * 9.0h); half core = pow(saturate(1.0h - i.k.x), 1.5h), rim = smoothstep(1.0h, 0.55h, i.k.x);
                half beat = 0.72h + 0.28h * sin(_Time.y * (4.0h + 9.0h * _Hot) - i.k.y * 5.0h); half3 glow = _Color.rgb * core * beat * (1.0h + 1.4h * _Hot) + core * core * (1.1h + 1.6h * _Hot);
                half a = rim * open * 0.8h; return half4(MixFog(glow * open, i.fog) * step(0.001h, open), a);
            }
            ENDHLSL
        }
    }
}
