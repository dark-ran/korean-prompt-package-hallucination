#!/bin/bash
# 본 실험: 모델마다 응답 생성(이어 하기). 서버가 죽거나 모델이 아직 없으면 잠시 뒤 다시 시도한다.
cd "$(dirname "$0")" && . ./serve_env.sh
ORDER="qwen2.5-coder:7b qwen3:14b phi4:14b qwen3:8b granite3.3:8b mistral:7b-instruct hf.co/DevQuasar/kakaocorp.kanana-1.5-8b-instruct-2505-GGUF:Q4_K_M qwen2.5-coder:14b"
rc=0
for m in $ORDER; do
  for try in 1 2 3 4 5 6; do
    start_server ../logs/serve_run.log
    python3 generate.py "$m" && break
    echo "재시도 $m ($try)"; sleep 60
    [ $try = 6 ] && rc=1
  done
done
stop_server
echo "종료 코드 $rc $(date +%T)"; wc -l ../results/gen/*.jsonl
