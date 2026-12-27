// 유리에 간 금. 꼭짓점 색의 투명도로 그리고, 둘레 빛에 맞춰 밝기가 변한다(밤에 혼자 빛나지 않는다).
Shader "RPG/GlassWeb"
{
    Properties { _Color ("색", Color) = (0.86, 0.93, 0.96, 1) }
    SubShader
    {
        Tags { "RenderPipeline" = "UniversalPipeline" "Queue" = "Transparent+20" "RenderType" = "Transparent" "IgnoreProjector" = "True" }
        Pass
        {
            Tags { "LightMode" = "UniversalForward" }
            Blend SrcAlpha OneMinusSrcAlpha ZWrite Off Cull Off Offset -1, -1
            HLSLPROGRAM
            #pragma vertex Vert
            #pragma fragment Frag
            #pragma multi_compile_fog
            #include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Core.hlsl"
            #include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Lighting.hlsl"
            CBUFFER_START(UnityPerMaterial)
                float4 _Color;
            CBUFFER_END
            struct A { float4 v : POSITION; half4 c : COLOR; };
            struct V { float4 cs : SV_POSITION; half4 c : COLOR; float3 n : TEXCOORD0; float fog : TEXCOORD1; };
            V Vert(A i) { V o; o.cs = TransformObjectToHClip(i.v.xyz); o.c = i.c; o.n = TransformObjectToWorldNormal(float3(0, 0, 1)); o.fog = ComputeFogFactor(o.cs.z); return o; }
            half4 Frag(V i) : SV_Target { Light sun = GetMainLight(); half3 lit = SampleSH(i.n) + SampleSH(-i.n) + sun.color * 0.25; half3 c = _Color.rgb * (lit * 0.5 + 0.015); return half4(MixFog(c, i.fog), i.c.a * _Color.a); }
            ENDHLSL
        }
    }
}
