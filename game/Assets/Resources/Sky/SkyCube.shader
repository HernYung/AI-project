Shader "Hidden/RPG/SkyCube"
{
    // 비침용 작은 하늘 큐브의 한 면. DayCycle이 CommandBuffer로 직접 그린다.
    SubShader
    {
        Tags { "RenderPipeline" = "UniversalPipeline" }
        Cull Off ZWrite Off ZTest Always
        Pass
        {
            HLSLPROGRAM
            #pragma target 3.5
            #pragma vertex Vert
            #pragma fragment Frag
            #include "Sky.hlsl"
            float4 _FaceForward, _FaceRight, _FaceDown; // w = 한 변의 픽셀 수
            float4 Vert(uint id : SV_VertexID) : SV_POSITION { return GetFullScreenTriangleVertexPosition(id); }
            half4 Frag(float4 p : SV_POSITION) : SV_Target { float2 q = p.xy / _FaceForward.w * 2 - 1; return half4(min(SkyColor(normalize(_FaceForward.xyz + _FaceRight.xyz * q.x + _FaceDown.xyz * q.y), false), 12), 1); }
            ENDHLSL
        }
    }
}
