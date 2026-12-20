#!/usr/bin/env bash
# 사람형 3종 리타깃 + 시트 + 수치 검사. 사용: bash run_humans.sh <npz폴더> <출력폴더> [모델...]   (BLENDER 환경변수로 경로 지정 가능)
NP="$1"; OUT="$2"; shift 2; MS="${*:-soldier engineer hive_warrior}"
B="${BLENDER:-/c/Program Files/Blender Foundation/Blender 5.3/blender.exe}"
cd "$(dirname "$0")/../../.."; mkdir -p "$OUT"; T=tools/blender
for m in $MS; do (
  "$B" -b --factory-startup --python-exit-code 1 --python $T/retarget_mocap.py -- art/rigged_v2/$m.glb "$NP" $T/mocap_configs/$m.json "$OUT/$m.glb" > "$OUT/$m.log" 2>&1 || { echo "실패 $m"; tail -5 "$OUT/$m.log"; exit; }
  "$B" -b --factory-startup --python-exit-code 1 --python $T/mocap/anim_preview.py -- "$OUT/$m.glb" "$OUT/$m.jpg" 10 > "$OUT/$m.prev.log" 2>&1 || tail -5 "$OUT/$m.prev.log"
  "$B" -b --factory-startup --python $T/mocap/motion_check.py -- "$OUT/$m.glb" > "$OUT/$m.chk" 2>&1
  grep -hE "SPEED" "$OUT/$m.log"; grep -hE "^==|cm |Error" "$OUT/$m.chk" ) & done; wait
