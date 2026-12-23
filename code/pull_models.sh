#!/bin/bash
# 실험 대상 모델 내려받기(순차). 끝나면 서버를 끈다.
cd "$(dirname "$0")/.." && . code/serve_env.sh
start_server logs/serve_pull.log || { echo "서버 시작 실패"; exit 1; }
rc=0
for m in $MODELS; do echo "== $m $(date +%T)"; ollama pull "$m" 2>&1 | tail -1 || rc=1; done
ollama list
stop_server
echo "종료 코드 $rc"
