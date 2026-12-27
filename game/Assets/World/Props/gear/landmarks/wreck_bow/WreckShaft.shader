// 찢긴 천장으로 드는 햇빛 줄기. 더하는 빛이고, 옆에서 볼 때 옅고 카메라가 들어가면 사라진다. 세기는 _Color로만 바꾼다(밤에는 0).
Shader "RPG/WreckShaft"
{
    Properties { [HDR] _Color("빛 색", Color) = (1,0.94,0.81,1) _Strength("세기", Range(0,1)) = 0.06 }
    SubShader
    {
        Tags { "RenderPipeline" = "UniversalPipeline" "Queue" = "Transparent" "RenderType" = "Transparent" }
        Pass
        {
            Blend One One ZWrite Off Cull Off
            HLSLPROGRAM
            #pragma vertex Vert
            #pragma fragment Frag
            #include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Core.hlsl"
            CBUFFER_START(UnityPerMaterial)
            half4 _Color; float _Strength;
            CBUFFER_END
            struct A { float4 pos : POSITION; float3 n : NORMAL; half4 wear : COLOR; }; struct V { float4 cs : SV_POSITION; float3 ws : TEXCOORD0; float3 n : TEXCOORD1; half a : TEXCOORD2; };
            V Vert(A i) { V o; o.ws = TransformObjectToWorld(i.pos.xyz); o.cs = TransformWorldToHClip(o.ws); o.n = TransformObjectToWorldNormal(i.n); o.a = i.wear.a; return o; }
            half4 Frag(V i) : SV_Target { float3 v = _WorldSpaceCameraPos - i.ws; float d = length(v); float side = abs(dot(normalize(i.n), v / d)); return half4(_Color.rgb * (_Strength * i.a * side * smoothstep(0.4, 2.5, d)), 0); }
            ENDHLSL
        }
    }
}
