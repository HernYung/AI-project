# 크레딧

## 모션캡처
사람 동작의 일부는 CMU Graphics Lab Motion Capture Database의 공개 자료를 우리 뼈대에 옮겨 만들었다. 원본 자료는 이 저장소에 넣지 않는다.

> The data used in this project was obtained from mocap.cs.cmu.edu. The database was created with funding from NSF EIA-0196217.

쓴 자료(과제_동작): 02_03, 09_01, 17_08, 111_12, 111_28, 139_02, 143_23

## 함선 AI 음성
`game/Assets/Resources/Voice/ship_*.ogg`는 Runway에서 Eleven v4 모델로 만든 합성 음성을 `tools/world/ship_voice.py`로 가공한 것이다. 실제 사람의 목소리를 녹음한 것이 아니다.

- Runway 이용약관(2026-10-23 갱신, 2026-12-24 확인) 4.4절: 회사는 결과물을 소유한다고 주장하지 않고, 약관을 지키는 한 상업 이용을 제한하지 않는다.
- 결과물로 경쟁 모델을 만들거나 개선하는 데 쓰지 않는다(5절).
- 아직 확인하지 못한 것: 외부 모델(ElevenLabs) 음성에 따로 붙는 조건. 출시 전에 확인한다.
- Steam에 올릴 때 AI로 만든 콘텐츠로 밝힌다.
- 가공 도구: pyworld(MIT), WORLD(수정 BSD). 게임에는 들어가지 않는다.

## 100STYLE 동작 자료
Ian Mason, Sebastian Starke, Taku Komura, "100STYLE Dataset" (DOI 10.1145/3522618), CC BY 4.0. 인물 동작에 쓰려고 골라 변환하는 중이며, 원본은 저장소에 넣지 않는다.
