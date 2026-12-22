// 바람에 흔들리기. 전역값은 Weather.cs가 매 프레임 넣는다. 없는 장면에서는 0이라 흔들리지 않는다.
// 다른 식물 셰이더도 이 파일을 넣고 정점에서 Sway(positionOS)를 부르면 된다.
#ifndef RPG_WIND_INCLUDED
#define RPG_WIND_INCLUDED
TEXTURE2D(_RpgNoise);
float4 _RpgWind;      // 바람이 가는 쪽 x, z, 빠르기(m/s), 돌풍 0~1
float4 _RpgWindShift; // 지금까지 분 거리 x, z(m, 4800에서 되감는다)

float3 WindPush(float3 ws, float3 root, bool tree)
{
    float h = max(ws.y - root.y, 0), gust = SAMPLE_TEXTURE2D_LOD(_RpgNoise, sampler_LinearRepeat, (root.xz - _RpgWindShift.xy) / 48, 0).r, s = min(_RpgWind.z, 24) * (.35 + gust * (.65 + _RpgWind.w * .5)), beat = _Time.y * (1.6 + s * .18) + dot(root.xz, float2(.71, .43));
    float bend = tree ? h * h * .00016 : min(h * h * .16, h * .055), shake = tree ? sin(beat * .8) * .35 : sin(beat * 2.7 + h * 3) * .3; float3 o = 0;
    o.xz = _RpgWind.xy * (s * bend * (1 + shake)); if (tree) { float leaf = sin(_Time.y * (4 + s * .3) + dot(ws, float3(2.1, 3.3, 1.7))); o += float3(.6, .5, .5) * (leaf * min(s, 14) * .0011 * saturate(h * .3)); } // 잎 떨림
    o.y -= dot(o.xz, o.xz) / max(h, .2) * .5; return o; // 휘면 키가 줄어든다
}

void Sway(inout float3 positionOS)
{
    #if defined(_WIND_TREE)
    const bool tree = true;
    #else
    const bool tree = false;
    #endif
    if (_RpgWind.z < .01) return; float3 ws = TransformObjectToWorld(positionOS); positionOS += TransformWorldToObjectDir(WindPush(ws, TransformObjectToWorld(float3(0, 0, 0)), tree), false);
}
#endif
