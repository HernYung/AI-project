# 리깅 1차 (rigged_v1, 2026-12-20)

`art/ai3d_v1/`의 AI 3D 모델에 뼈대와 스킨, 동작을 넣은 결과다. IDEA-0013 요청분.
같은 이름의 `.glb`(미리보기·웹)와 `.fbx`(Unity 가져오기용, 텍스처 포함)가 한 쌍이다.
`*_anim.jpg`는 동작별 프레임 시트다.

| 모델 | 방식 | 동작 |
|---|---|---|
| soldier, engineer, hive_warrior | 인간형 뼈대(Unity Humanoid 이름) | Idle, Walk, Attack |
| siege_beast | 사족 뼈대 + 자동 가중치 | Idle, Walk, Attack |
| walker_mech | 부품 단단 묶기(기계식) | Idle, Walk, Fire, ClawStrike |
| cargo_truck_6x6 | 바퀴 6개 회전 + 차체 | Idle, Drive |
| blast_door | 문짝 + 톱니 3개 | Open, Close |
| energy_rifle | 탄창 + 총구 기준점 | Fire, Reload |

만든 도구: `tools/blender/rig_humanoid.py`, `tools/blender/rig_rigid.py`, 설정 `tools/blender/rig_configs/`.

한계(1차):
- 손가락 뼈가 없다. 손은 한 덩어리로 움직인다.
- AI 메시는 작은 조각 수백 개로 되어 있어 관절이 고무처럼 휘지 않고 판이 겹치듯 움직인다.
- 동작은 시험용 몇 개뿐이다. 실제 게임용 동작 세트는 다음 차수에서 늘린다.
