# AI 3D 시험 모델 v1 (2026-12-20)

승인된 콘셉트 세트 v1(ART-0003, IDEA-0012)에서 만든 시험 모델 11종.

- 만든 방법:
  1. 콘셉트 이미지에서 배경 없는 단독 이미지를 AI로 만든다.
  2. 그 이미지를 AI 이미지→3D 변환에 넣는다(Runway, Seed3D 3.0). 원본은 50만 삼각형, 4K 텍스처다.
  3. Blender에서 게임용으로 줄인다(`tools/blender` 밖 임시 스크립트, Decimate 접기 방식). 텍스처는 2K JPEG로 낮춘다.
- 재질: 기본색과 금속·거칠기 맵 2장만 있다. 노멀 맵과 발광 맵은 없다.
- **AI 생성물이다.** 출시본에 쓰면 Steam에 AI 사용을 공개해야 한다(PRJ-0002).
- 아직 Unity 프로젝트(`game/`)에 넣지 않았다. 제작 방식 결정을 기다린다.

| 파일 | 내용 | 삼각형 | 3D 작업 ID |
|---|---|---|---|
| colonist_soldier.glb | 개척민 병사 | 50,000 | cab4d616-9ffd-4a20-92ed-eb8c3014489b |
| engineer.glb | 정비공 | 50,000 | e9e38028-b71a-4736-8b79-4c72248b7ad8 |
| hive_warrior.glb | 하이브 전사 | 50,000 | fc68dd27-169f-4a0d-900c-3bb39828694d |
| siege_beast.glb | 공성 야수 | 80,000 | 2ee6aaa8-93be-4899-80e5-2cc4c22f5f02 |
| energy_rifle.glb | 에너지 소총 | 40,000 | 1c9aa8f5-c47a-4152-8564-78c2c83c30e4 |
| respirator_helmet.glb | 호흡기 헬멧 | 20,000 | bea40141-9b75-49d1-be84-87a90ea49f3c |
| cargo_truck_6x6.glb | 6륜 장갑 트럭 | 60,000 | b5f0cd21-ddaf-4d3d-a095-0200947f1c66 |
| walker_mech.glb | 2족 보행 기계 | 70,000 | 8eedfff4-65fd-4879-8fbd-8cd669dc675c |
| blast_door.glb | 격납고 문 | 30,000 | a7c0aea3-62fa-4a58-8db5-0df20f77f622 |
| refinery_module.glb | 정유 모듈 | 80,000 | 34bd7869-3e93-4b01-b8a7-8efef5eb42c6 |
| hive_spire.glb | 하이브 첨탑 | 80,000 | a43cafb0-3be0-45ce-9abf-94b6e6c867b7 |

알려진 문제:
- 모두 한 덩어리 메시다. 문짝, 바퀴, 다리 같은 움직이는 부품은 따로 잘라야 한다.
- 인물·몬스터에 뼈대가 없다.
- 하이브 첨탑은 색이 연분홍으로 빠졌다.
- 격납고 문은 원형 해치가 아니라 양문형으로 나왔다.
- 보행 기계 한쪽 팔이 기관총으로 나왔다.
