#!/usr/bin/env bash
# CMU 모션캡처(Hugging Face codepawl/cmu-mocap-glb의 skeleton/ 뼈대 GLB)를 받아 30fps 배열(npz)로 뽑는다.
# 원본 데이터는 저장소에 넣지 않는다(CMU 조건: 데이터 자체 재판매 금지. 게임에 넣는 것은 허용).
# 사용: bash fetch_cmu.sh <받을 폴더> <npz 폴더> <blender 파이썬>
#   예: bash fetch_cmu.sh ~/mocap_dl ~/mocap_np "python -m bpy 대신 bpy 가상환경의 python"
set -e
DL="$1"; NP="$2"; PY="${3:-python}"
HERE="$(cd "$(dirname "$0")" && pwd)"
mkdir -p "$DL" "$NP"
while read -r p; do
  [ -z "$p" ] && continue
  f="$DL/$(basename "$p")"
  [ -f "$f" ] || curl -sL -m 120 -o "$f" "https://huggingface.co/datasets/codepawl/cmu-mocap-glb/resolve/main/$p"
done < "$HERE/cmu_clips.txt"
"$PY" "$HERE/run.py" "$HERE/mc_dump.py" "$NP" "$DL"/*.glb
