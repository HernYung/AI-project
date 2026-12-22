Shader "RPG/Sky"
{
    SubShader
    {
        Tags { "Queue" = "Background" "RenderType" = "Background" "PreviewType" = "Skybox" "RenderPipeline" = "UniversalPipeline" }
        Cull Off ZWrite Off
        Pass
        {
            HLSLPROGRAM
            #pragma target 3.5
            #pragma vertex Vert
            #pragma fragment Frag
            #include "Sky.hlsl"
            struct Varyings { float4 pos : SV_POSITION; float3 dir : TEXCOORD0; UNITY_VERTEX_OUTPUT_STEREO };
            Varyings Vert(float4 v : POSITION) { Varyings o; UNITY_INITIALIZE_VERTEX_OUTPUT_STEREO(o); o.pos = TransformObjectToHClip(v.xyz); o.dir = v.xyz; return o; }
            half4 Frag(Varyings i) : SV_Target { return half4(SkyColor(normalize(i.dir), true), 1); }
            ENDHLSL
        }
    }
}
