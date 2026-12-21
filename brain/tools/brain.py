#!/usr/bin/env python3
"""설계 브레인 도구: 검색, 무결성 검사, 목차 생성, 다음 ID.

사용법:
  python3 brain/tools/brain.py search 비행 장비      # 동의어로 넓혀 전 영역 검색
  python3 brain/tools/brain.py search --all 비행     # superseded/rejected/resolved 포함
  python3 brain/tools/brain.py check                # 무결성 검사 (문제 있으면 종료 코드 1)
  python3 brain/tools/brain.py index                # brain/INDEX.md 재생성
  python3 brain/tools/brain.py next MON             # 다음 ID (MON, IDEA, Q 등)

표준 라이브러리만 쓴다.
"""
from __future__ import annotations

import re
import signal
import sys
from dataclasses import dataclass, field
from pathlib import Path

BRAIN = Path(__file__).resolve().parent.parent
DOMAINS = {
    "PRJ": "프로젝트·출시·범위",
    "TEC": "엔진·기술·빌드",
    "WLD": "세계관·우주·물리 법칙",
    "STY": "스토리·퀘스트·연대기",
    "CHR": "종족·인물·세력",
    "MON": "몬스터·적",
    "ITM": "장비·아이템·경제",
    "SYS": "게임 시스템",
    "LVL": "지역·행성·레벨",
    "ART": "아트·사운드·UI",
}
CANON_REQ = ["id", "title", "domain", "status", "certainty", "tags", "source", "created"]
Q_REQ = ["id", "title", "kind", "status", "priority", "involves", "created"]
IDEA_REQ = ["id", "date", "synced", "produced"]
ENUMS = {
    "canon": {"status": {"active", "superseded", "rejected"}, "certainty": {"확정", "선호", "구상"}},
    "question": {
        "status": {"open", "resolved", "dropped"},
        "kind": {"conflict", "ambiguity", "open"},
        "priority": {"high", "normal", "low"},
    },
}
INACTIVE = {"superseded", "rejected", "resolved", "dropped"}


@dataclass
class Entry:
    kind: str  # canon | question | idea
    path: Path
    meta: dict
    body: str
    errors: list = field(default_factory=list)

    @property
    def id(self) -> str:
        return str(self.meta.get("id", ""))

    @property
    def title(self) -> str:
        return str(self.meta.get("title", self.meta.get("date", "")))

    @property
    def status(self) -> str:
        return str(self.meta.get("status", "active"))

    def ids(self, key: str) -> list:
        v = self.meta.get(key) or []
        return v if isinstance(v, list) else [v]


def parse_value(raw: str):
    raw = raw.split(" #", 1)[0].strip()
    if raw.startswith("[") and raw.endswith("]"):
        inner = raw[1:-1].strip()
        return [x.strip().strip("'\"") for x in inner.split(",") if x.strip()] if inner else []
    if raw in ("true", "false"):
        return raw == "true"
    if raw in ("null", "~", ""):
        return None
    return raw.strip("'\"")


def load(path: Path, kind: str) -> Entry:
    text = path.read_text(encoding="utf-8")
    m = re.match(r"^---\n(.*?)\n---\n?(.*)$", text, re.S)
    if not m:
        return Entry(kind, path, {}, text, ["프런트매터 없음"])
    meta = {}
    for line in m.group(1).splitlines():
        if ":" in line and not line.startswith(" "):
            k, v = line.split(":", 1)
            meta[k.strip()] = parse_value(v)
    return Entry(kind, path, meta, m.group(2))


def load_all() -> list[Entry]:
    out = []
    for kind, pattern in (("canon", "canon/*/*.md"), ("question", "questions/*.md"), ("idea", "ideas/*.md")):
        out += [load(p, kind) for p in sorted(BRAIN.glob(pattern))]
    return out


def load_vocab() -> list[list[str]]:
    groups = []
    vf = BRAIN / "vocabulary.md"
    if not vf.exists():
        return groups
    for line in vf.read_text(encoding="utf-8").splitlines():
        m = re.match(r"^- ([^:]+):(.*)$", line)
        if m:
            words = [m.group(1).strip()] + [w.strip() for w in m.group(2).split(",") if w.strip()]
            groups.append(words)
    return groups


def expand(terms: list[str], vocab: list[list[str]]) -> dict[str, list[str]]:
    """검색어마다 확장된 단어 목록.

    검색어가 그룹의 단어와 같거나 그 단어를 포함하면(예: '비행몬스터' ⊃ '비행') 그룹 전체를 더한다.
    반대 방향(검색어가 더 긴 단어의 일부)은 넓히지 않는다. '비행'이 '비행선'의 탈것 그룹까지 끌고 오지 않게 하려는 것이다.
    검색어와 똑같은 단어가 있는 그룹이 있으면 그 그룹만 쓴다. '스팀펑크'가 '스팀'(출시) 그룹을 끌고 오지 않게 하려는 것이다.
    """
    out = {}
    for t in terms:
        tl = t.lower()
        words = {t}
        exact = [g for g in vocab if any(tl == w.lower() for w in g)]
        groups = exact or [g for g in vocab if any(len(w) >= 2 and w.lower() in tl for w in g)]
        for g in groups:
            words.update(g)
        out[t] = sorted(words, key=len, reverse=True)
    return out


def cmd_search(args: list[str]) -> int:
    include_all = "--all" in args
    terms = [a for a in args if a != "--all"]
    if not terms:
        print("검색어가 필요합니다.")
        return 2
    vocab = load_vocab()
    expanded = expand(terms, vocab)
    for t, ws in expanded.items():
        print(f"[{t}] → {', '.join(ws)}")
    print()
    results = []
    for e in load_all():
        if not include_all and e.status in INACTIVE:
            continue
        tags = " ".join(map(str, e.ids("tags"))).lower()
        title = e.title.lower()
        body = e.body.lower()
        score, hit_terms, lines = 0, set(), []
        for t, ws in expanded.items():
            for w in ws:
                wl = w.lower()
                # 한 글자 단어('적' 등)는 본문에서 다른 단어의 일부로 너무 자주 걸리므로 태그·제목에서만 센다.
                s = 3 * (wl in tags) + 2 * (wl in title) + (len(wl) >= 2 and wl in body)
                if s:
                    score += s
                    hit_terms.add(t)
        if not score:
            continue
        for ln in e.body.splitlines():
            if any(len(w) >= 2 and w.lower() in ln.lower() for ws in expanded.values() for w in ws) and ln.strip():
                lines.append(ln.strip())
        # 여러 검색어에 동시에 걸린 항목을 위로
        results.append((len(hit_terms), score, e, lines[:4]))
    results.sort(key=lambda r: (-r[0], -r[1], r[2].id))
    if not results:
        print("일치 항목 없음")
        return 0
    for n, score, e, lines in results:
        extra = f" {e.meta.get('certainty', '')}" if e.kind == "canon" else ""
        print(f"{e.id} [{e.kind}/{e.status}{extra}] {e.title}  (검색어 {n}개, 점수 {score})")
        print(f"   {e.path.relative_to(BRAIN.parent)}")
        for ln in lines:
            print(f"   | {ln[:160]}")
    return 0


def cmd_check(_: list[str]) -> int:
    entries = load_all()
    errs = []
    by_id = {}
    for e in entries:
        errs += [f"{e.path}: {x}" for x in e.errors]
        if not e.id:
            errs.append(f"{e.path}: id 없음")
            continue
        if e.id in by_id:
            errs.append(f"중복 ID {e.id}: {by_id[e.id].path}, {e.path}")
        by_id[e.id] = e
        if e.path.stem != e.id:
            errs.append(f"{e.path}: 파일명과 id({e.id}) 불일치")
        req = {"canon": CANON_REQ, "question": Q_REQ, "idea": IDEA_REQ}[e.kind]
        errs += [f"{e.id}: 필수 필드 '{k}' 없음" for k in req if k not in e.meta]
        for k, allowed in ENUMS.get(e.kind, {}).items():
            if k in e.meta and e.meta[k] not in allowed:
                errs.append(f"{e.id}: {k}='{e.meta[k]}'는 허용값 {sorted(allowed)}에 없음")
        if e.kind == "canon":
            dom = e.meta.get("domain")
            if dom not in DOMAINS:
                errs.append(f"{e.id}: 알 수 없는 domain '{dom}'")
            elif not e.id.startswith(dom + "-") or e.path.parent.name != dom:
                errs.append(f"{e.id}: id 접두어/폴더가 domain '{dom}'과 다름")
            if "## 함의" not in e.body:
                errs.append(f"{e.id}: '## 함의' 절 없음 (교차 충돌 탐지에 필요)")
    vocab_heads = {g[0] for g in load_vocab()}
    warns = []
    for e in entries:
        for key in ("source", "related", "supersedes", "involves", "produced"):
            for ref in e.ids(key):
                if ref not in by_id:
                    errs.append(f"{e.id}: {key}의 {ref}가 존재하지 않음")
        for old in e.ids("supersedes"):
            if old in by_id and by_id[old].status != "superseded":
                errs.append(f"{e.id}가 {old}를 대체하는데 {old}의 status가 superseded가 아님")
        if e.kind == "canon" and e.status == "active":
            for ref in e.ids("related"):
                if ref in by_id and by_id[ref].status in INACTIVE and by_id[ref].kind == "canon":
                    warns.append(f"{e.id}: 폐기된 항목 {ref}를 related로 참조")
            for t in e.ids("tags"):
                if t not in vocab_heads:
                    warns.append(f"{e.id}: 태그 '{t}'가 vocabulary.md 대표어에 없음")
    for w in warns:
        print("경고:", w)
    for x in errs:
        print("오류:", x)
    counts = {k: sum(1 for e in entries if e.kind == k) for k in ("canon", "question", "idea")}
    print(f"\n정사 {counts['canon']} · 질문 {counts['question']} · 아이디어 {counts['idea']} · 오류 {len(errs)} · 경고 {len(warns)}")
    return 1 if errs else 0


def cmd_index(_: list[str]) -> int:
    entries = load_all()
    canon = [e for e in entries if e.kind == "canon"]
    qs = [e for e in entries if e.kind == "question"]
    ideas = [e for e in entries if e.kind == "idea"]
    out = ["# 설계 브레인 목차", "", "> `python3 brain/tools/brain.py index`로 자동 생성. 손으로 고치지 않는다.", ""]
    open_q = [q for q in qs if q.status == "open"]
    order = {"high": 0, "normal": 1, "low": 2}
    out += ["## 열린 질문", ""]
    if open_q:
        out += ["| ID | 우선 | 종류 | 제목 | 관련 |", "|---|---|---|---|---|"]
        for q in sorted(open_q, key=lambda q: (order.get(q.meta.get("priority"), 9), q.id)):
            rel = ", ".join(q.ids("involves"))
            out.append(f"| [{q.id}](questions/{q.id}.md) | {q.meta.get('priority')} | {q.meta.get('kind')} | {q.title} | {rel} |")
    else:
        out.append("없음")
    out += ["", "## 정사 (active)", ""]
    for dom, name in DOMAINS.items():
        items = [e for e in canon if e.meta.get("domain") == dom and e.status == "active"]
        if not items:
            continue
        out += [f"### {dom} · {name}", "", "| ID | 확실성 | 제목 | 태그 |", "|---|---|---|---|"]
        for e in items:
            out.append(f"| [{e.id}](canon/{dom}/{e.id}.md) | {e.meta.get('certainty')} | {e.title} | {', '.join(e.ids('tags'))} |")
        out.append("")
    dead = [e for e in canon if e.status != "active"]
    if dead:
        out += ["## 폐기·대체된 항목", "", "| ID | 상태 | 제목 |", "|---|---|---|"]
        out += [f"| [{e.id}](canon/{e.meta.get('domain')}/{e.id}.md) | {e.status} | {e.title} |" for e in dead]
        out.append("")
    tag_map: dict[str, list[str]] = {}
    for e in canon:
        if e.status == "active":
            for t in e.ids("tags"):
                tag_map.setdefault(t, []).append(e.id)
    out += ["## 태그 색인", ""]
    out += [f"- **{t}**: {', '.join(ids)}" for t, ids in sorted(tag_map.items())]
    done_q = [q for q in qs if q.status != "open"]
    if done_q:
        out += ["", "## 해결된 질문", ""]
        out += [f"- [{q.id}](questions/{q.id}.md) ({q.status}) {q.title}" for q in done_q]
    out += ["", "## 아이디어 기록", ""]
    for i in ideas:
        sync = "공유됨" if i.meta.get("synced") else "미공유"
        out.append(f"- [{i.id}](ideas/{i.id}.md) {i.meta.get('date')} · {sync} · → {', '.join(i.ids('produced'))}")
    (BRAIN / "INDEX.md").write_text("\n".join(out) + "\n", encoding="utf-8")
    print(f"INDEX.md 갱신: 정사 {len(canon)}, 질문 {len(qs)}, 아이디어 {len(ideas)}")
    return 0


def cmd_next(args: list[str]) -> int:
    if not args:
        print("접두어가 필요합니다. 예: MON, IDEA, Q")
        return 2
    prefix = args[0].upper()
    nums = [int(m.group(1)) for e in load_all() if (m := re.match(rf"^{re.escape(prefix)}-(\d+)$", e.id))]
    print(f"{prefix}-{(max(nums) + 1 if nums else 1):04d}")
    return 0


def main() -> int:
    if hasattr(signal, "SIGPIPE"):
        signal.signal(signal.SIGPIPE, signal.SIG_DFL)  # `| head`로 잘라도 오류를 내지 않는다
    cmds = {"search": cmd_search, "check": cmd_check, "index": cmd_index, "next": cmd_next}
    if len(sys.argv) < 2 or sys.argv[1] not in cmds:
        print(__doc__)
        return 2
    return cmds[sys.argv[1]](sys.argv[2:])


if __name__ == "__main__":
    sys.exit(main())
