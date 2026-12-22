// 실내 상자(Indoor.cs). 상자 안은 -0.5~0.5인 좌표로 바꾸는 행렬들.
#ifndef RPG_INDOOR_INCLUDED
#define RPG_INDOOR_INCLUDED
float4x4 _RpgIndoor[16];
float4 _RpgIndoorInfo; // x = 안개를 막는 상자 수, y = 전체 수(뒤쪽은 비만 막는 지붕), z = 카메라가 실내면 1

bool Sheltered(float3 p)
{
    for (int i = 0; i < (int)_RpgIndoorInfo.y; i++) { float3 q = abs(mul(_RpgIndoor[i], float4(p, 1)).xyz); if (max(q.x, max(q.y, q.z)) < .5) return true; }
    return false;
}

/// 카메라에서 나간 빛줄기가 이어진 방들을 다 빠져나가는 거리.
float LeaveRooms(float3 from, float3 d)
{
    float t = 0;
    for (int k = 0; k < 2; k++) for (int i = 0; i < (int)_RpgIndoorInfo.x; i++)
    {
        float3 o = mul(_RpgIndoor[i], float4(from, 1)).xyz, v = mul((float3x3)_RpgIndoor[i], d); v = abs(v) < 1e-6 ? 1e-6 : v;
        float3 a = (-.5 - o) / v, b = (.5 - o) / v, lo = min(a, b), hi = max(a, b); float enter = max(lo.x, max(lo.y, lo.z)), leave = min(hi.x, min(hi.y, hi.z));
        if (enter < leave && enter <= t + .4 && leave > t) t = leave; // 벽 두께만큼은 이어진 것으로 본다
    }
    return t;
}
#endif
