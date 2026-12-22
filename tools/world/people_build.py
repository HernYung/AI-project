"""사람의 흔적(갈래 people): 사람이 살았고, 잠들어 있고, 사라졌다는 것을 말없이 보여 주는 물건들.
  cryo_crew 동면한 사람 4종 · cryo_pod_states 동면 장치의 상태 조각 (people_crew.py)   remains 황무지의 흔적 6종 (people_remains.py)
  camp_life 살림 14종 (people_camp.py)   lost_pod, lost_pod_wreck 떨어진 탈출정 (people_pod.py)   공용 도구는 people_kit.py
사용: bash gb.sh people_build.py 출력폴더 이름[,이름…]|all [텍스처 크기=4096, 0이면 굽지 않고 모양만] [force = 끝난 것도 다시]
결과: 출력폴더/<이름>/<이름>.fbx 등과 확인 그림(clay_* 또는 bake_*). 구운 것은 done_<크기> 표시를 남기고 다음 실행에서 건너뛴다. 하나가 실패해도 다음으로 간다."""
import sys, os, time, traceback; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from people_kit import *
import people_kit as pk
from people_crew import cryo_crew, cryo_pod_states
from people_remains import remains
from people_camp import camp_life
from people_pod import lost_pod, lost_pod_wreck
ARG = sys.argv[sys.argv.index("--") + 1:]; ROOT = ARG[0]; SIZE = int(ARG[2]) if len(ARG) > 2 else 4096; ENV["TAG"] = "bake" if SIZE else "clay"
if not SIZE: gk._bake = flat
ALL = [cryo_crew, cryo_pod_states, remains, camp_life, lost_pod, lost_pod_wreck]; names = [f.__name__ for f in ALL] if len(ARG) < 2 or ARG[1] == "all" else ARG[1].split(","); bad = []
for f in ALL:
    n = f.__name__; out = f"{ROOT}/{n}"; done = f"{out}/done_{SIZE}"; t0 = time.time()
    if n not in names or (os.path.exists(done) and "force" not in ARG): continue
    os.makedirs(out, exist_ok=True); ENV["OUT"] = out
    try:
        fresh(); P, kw, mo, shots = f(); drop_src(); print("G", n, "모양", round(time.time() - t0), "초", flush=True); finish(n, P, out, size=SIZE, **kw)
        if mo: mk.write(out, n, mo)
        if SIZE: open(done, "w").write("ok")
        shots(out); print("G", n, "끝", round(time.time() - t0), "초", flush=True)
    except Exception: bad.append(n); print("# 실패", n, " | ".join(x.strip() for x in traceback.format_exc().strip().splitlines()[-9:])[:1500], flush=True)
print("# 실패 목록", bad)
