#!/bin/bash
# Renderiza os vídeos do dia: html -> out/<ID>.mp4, com cues alinhados à narração
cd "$(dirname "$0")"
declare -A H=( [C1]=c1-pfas [C5]=c5-planetas [T1]=t1-rhystic [T2]=t2-startrek [T3]=t3-bans [T4]=t4-trek-wars [C6]=c6-dados-sorteados [T5]=t5-commander-update [T6]=t6-griselbrand [T7]=t7-sylvan [C7]=c7-ceti [T8]=t8-griselbrand-preco )
for id in "${@:-C1 C5 T1 T2 T3}"; do
  for v in $id; do
    cues=$(python3 align.py $v) && node render.js ${H[$v]}.html audio/$v.mp3 out/$v.mp4 "$cues"
  done
done
