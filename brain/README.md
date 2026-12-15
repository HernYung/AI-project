# 설계 브레인: 구조와 형식

운영 절차는 저장소 루트의 `CLAUDE.md`에 있다. 이 문서는 파일 형식만 다룬다.

## 폴더

| 경로 | 내용 |
|---|---|
| `ideas/IDEA-NNNN.md` | 사용자가 던진 덩어리 원문과 분해 결과. 원문은 고치지 않는다. |
| `canon/<영역>/<ID>.md` | 정사 항목. 주장 하나가 파일 하나다. |
| `questions/Q-NNNN.md` | 충돌, 모호함, 열린 질문과 그 결론 |
| `vocabulary.md` | 동의어 사전. 검색할 때 단어를 넓히는 데 쓴다. |
| `INDEX.md` | 자동 생성 목차. 손으로 고치지 않는다. |
| `tools/brain.py` | 검색, 무결성 검사, 목차 생성 |

## 영역 코드

| 코드 | 영역 |
|---|---|
| PRJ | 프로젝트, 출시, 범위 |
| TEC | 엔진, 기술, 빌드 |
| WLD | 세계관, 우주, 물리 법칙(마법, 기술) |
| STY | 스토리, 퀘스트, 연대기 |
| CHR | 종족, 인물, 세력 |
| MON | 몬스터, 적 |
| ITM | 장비, 아이템, 경제 |
| SYS | 게임 시스템(전투, 성장, 스탯, 조작) |
| LVL | 지역, 행성, 레벨 디자인 |
| ART | 아트, 사운드, UI/UX |

## 정사 항목 형식

```markdown
---
id: MON-0001
title: 한 줄 제목
domain: MON
status: active        # active | superseded | rejected
certainty: 선호        # 확정 | 선호 | 구상
tags: [비행, 몬스터]   # vocabulary.md의 대표어를 쓴다
source: [IDEA-0003]   # 출처 덩어리
related: []           # 관련 항목 ID
supersedes: []        # 이 항목이 대체한 항목 ID
created: 2026-12-15
updated: 2026-12-15
---

## 내용
사용자가 말한 것. 해석은 최소로 한다.

## 함의
이 설정이 **다른 영역**에 거는 제약이나 결과. 충돌 탐지는 여기서 이뤄진다.
- SYS: ...
- ITM: ...

## 열린 점
아직 정해지지 않은 부분. 질문 파일이 있으면 ID로 연결한다.
```

## 질문 형식

```markdown
---
id: Q-0001
title: ...
kind: conflict        # conflict | ambiguity | open
status: open          # open | resolved | dropped
priority: high        # high(작업을 막음) | normal | low
involves: [MON-0001, ITM-0004]
created: 2026-12-15
resolved: null
---
## 상황
## 선택지
## 결론
```

## 아이디어 형식

```markdown
---
id: IDEA-0001
date: 2026-12-15
synced: false          # 세컨드 브레인 공유 여부
produced: [WLD-0001]   # 이 덩어리에서 나온 항목과 질문
---
## 원문
> 사용자 원문 그대로

## 분해
| 주장 | 영역 | 확실성 | 판정 | 결과 |
```
