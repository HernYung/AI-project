# 리깅 2차 (rigged_v2, 2026-12-20)

`art/ai3d_v1/`의 AI 3D 모델을 움직이게 만든 결과다. 1차(rigged_v1)를 대신한다(1차는 git 기록에만 남김).
요청: IDEA-0013(리깅), IDEA-0014(더 섬세하게, 트리포 방식을 직접), IDEA-0015(강화복은 기계처럼).

## 파일
모델마다 네 가지가 한 묶음이다.
- `.fbx`: Unity 가져오기용. 텍스처를 품고 있다.
- `.glb`: 웹 미리보기용. 발광까지 들어 있다.
- `_emission.png`: Unity 재질의 Emission Map에 넣을 발광 맵.
- `_metallic.png`: Unity URP Lit용 금속도 맵(R=금속도, A=매끈함, Smoothness Source = Metallic Alpha). FBX가 이 정보를 넘기지 못해 따로 뽑았다(`tools/blender/glb_metallic_map.py`).
- `_anim.jpg`: 동작별 프레임 시트. 줄 순서는 동작 이름 가나다(알파벳)순이다.

FBX는 최종 GLB에서 `tools/blender/glb_to_fbx.py`로 만든다(PC 세션 수정판: 모든 동작을 굽고 텍스처에 확장자를 붙인다).
리깅 스크립트가 직접 내보내는 FBX는 쓰지 않는다. 음소거된 NLA 트랙이 빠져 동작이 0개가 된다.

정지물 크기(기본값, 바꿔도 된다): 호흡기 헬멧 긴 변 0.5m(어깨 받침 포함), 정유 모듈 높이 12m, 하이브 첨탑 높이 18m.

## 모델과 동작
| 모델 | 뼈대 | 동작 |
|---|---|---|
| soldier, engineer, hive_warrior | Unity Humanoid 이름. 몸통 21개 + 손가락 30개(엄지·검지·중지·약지·소지 각 3마디). soldier는 피스톤 뼈 8개 더 | Idle, Walk, Run, Attack, Hit, Death |
| siege_beast | 사족. 척추·목·머리·턱·큰턱 2·꼬리 6·다리 4×3마디(발 포함) | Idle, Walk, Run, Attack, Roar, Hit, Death |
| walker_mech | 기계 부품. 다리·팔·몸통 + 개틀링 총열, 집게 위·아래 | Idle, Walk, Fire(총열 회전), ClawStrike(집게 개폐), Hit, Death |
| cargo_truck_6x6 | 바퀴 6개 + 바퀴별 서스펜션 + 앞바퀴 조향 | Idle, Drive, DriveTurnLeft, Brake |
| blast_door | 문짝, 잠금 걸쇠 위·아래, 톱니 3, 밸브 | Open, Close(걸쇠 → 문짝 → 톱니 순서) |
| energy_rifle | 몸체, 탄창, 총구 기준점 | Fire, Reload |
| respirator_helmet, refinery_module, hive_spire | 뼈대 없음(정지물) | 없음. hive_spire는 진홍으로 색을 고쳤다 |

## 강화복 병사(soldier)는 기계 방식
강화복이 고무처럼 휘면 안 되므로 따로 만들었다. 메시가 셋이다.
- 장갑판: 원래 AI 메시. 조각마다 가장 센 뼈 하나에 100% 붙는다. 접히면 판끼리 겹치고 밀려 들어간다.
- 속 슈트(UnderSuit): 다시 뜬 한 장 메시를 안쪽으로 1.2cm 줄이고 어두운 건메탈로 칠했다. 판 사이가 벌어지면 빈속 대신 이게 보인다.
- 피스톤(Pistons): 무릎 바깥·팔꿈치 뒤 유압 피스톤 4개. 실린더는 윗마디, 막대는 아랫마디에 붙고 매 프레임 서로를 겨눠 막대가 들락날락한다.
삼각형은 합쳐 약 9만 개다. 설정: `rig_configs/soldier.json`(UNDER_PATH 자리에 다시 뜬 메시 경로).

## 만든 방법(생물·천 옷 3종: 정비공, 하이브 전사, 공성 괴수)
AI 메시는 작은 조각 수백 개라 관절이 판처럼 깨졌다. 그래서 상용 도구(Tripo 등)와 같은 원리를 직접 했다.
1. `tools/blender/retopo_bake.py`: 복셀로 다시 떠서 구멍 없는 한 장 피부로 만들고, 면 수를 줄이고, UV를 새로 편 뒤
   원래 색·금속도·거칠기를 굽고 굴곡은 노멀 맵으로 굽는다.
2. `tools/blender/rig_humanoid.py` / `rig_rigid.py`: 관절을 찾아 뼈를 심고, 자동 가중치를 준 뒤 관절 경계를 다듬는다.
   손가락은 손 모양을 재서 손 가중치를 마디별로 나눈다.
3. `tools/blender/glb_emission.py`: 텍스처에서 네온·생체광 색을 골라 발광 맵을 만든다.
설정은 `tools/blender/rig_configs/`에 있다(괴수는 `gen_siege_beast.py`로 만든다).

## 한계
- 손가락은 장갑처럼 붙은 모양이라 세밀한 손 연기(총 방아쇠 등)는 못 한다. 주먹 쥐기·펴기는 된다.
- 동작은 직접 짠 기본 세트라 아직 어색하다(무게감, 발 디딤, 예비 동작이 약하고 발이 미끄러진다). 사람형은 모션 캡처 데이터로 바꿀 계획이다.
- 동작은 직접 짠 기본 세트다. Unity Humanoid라서 다른 사람형 동작(Mixamo·에셋 스토어)을 그대로 입힐 수 있다.
- 메크의 유압 피스톤, 소총의 방아쇠는 별도 부품이 아니라 아직 안 움직인다.
- 출시 시 스팀에 AI 생성 콘텐츠 사용을 밝혀야 한다(PRJ-0002).
