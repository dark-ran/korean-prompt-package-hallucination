#!/bin/bash
# 본 실험(2판): 서버는 램 상한 12GB 안에서 돌리고(실행기의 프롬프트 캐시가 기본 8GB까지 차므로 8G 상한에서는 스왑·OOM이 났다), 모델마다 [받기 → 응답 생성 → 건수 확인 → 모델 삭제] 순서로 간다.
# 다음 모델은 현재 모델을 돌리는 동안 미리 받아 GPU가 쉬지 않게 한다. 이어 하기 가능.
cd "$(dirname "$0")" && . ./serve_env.sh
UNIT=icanews-ollama
ORDER=${ORDER:-"qwen2.5-coder:7b qwen3:14b phi4:14b qwen3:8b granite3.3:8b mistral:7b-instruct hf.co/DevQuasar/kakaocorp.kanana-1.5-8b-instruct-2505-GGUF:Q4_K_M qwen2.5-coder:14b"}
NEED=${NEED:-3195}
up(){ curl -s http://$OLLAMA_HOST/api/version >/dev/null; }
serve(){ up && return 0; systemctl --user reset-failed $UNIT.scope 2>/dev/null; systemd-run --user --scope -q --unit=$UNIT -p MemoryMax=12G -p MemorySwapMax=1G ollama serve 2>&1 | grep -iE --line-buffered "level=ERROR|panic|fatal|out of memory" >>../logs/serve_errors.log &
         for i in $(seq 30); do up && return 0; sleep 1; done; return 1; }
count(){ f="../results/${GEN_DIR:-gen}/$(echo "$1" | sed -E 's/[^A-Za-z0-9.]+/_/g').jsonl"; [ -f "$f" ] && wc -l < "$f" || echo 0; }
set -- $ORDER
rc=0; PULL=""
while [ $# -gt 0 ]; do
  m=$1; shift
  if [ "$(count "$m")" -ge $NEED ]; then echo "건너뜀(완료) $m"; serve && ollama rm "$m" >/dev/null 2>&1; continue; fi
  [ -n "$PULL" ] && wait $PULL; PULL=""
  # 모델마다 서버를 새로 띄운다: 2시간 넘게 켜 두면 서버 메모리가 상한(8G)에 닿아 스왑으로 느려졌다(2026-12-23)
  systemctl --user stop $UNIT.scope 2>/dev/null; sleep 2
  serve || { echo "서버 시작 실패"; rc=1; break; }
  ollama pull "$m" >/dev/null 2>&1 || { echo "받기 실패 $m"; rc=1; continue; }
  mkdir -p ../results/model_info; ollama show "$m" > "../results/model_info/$(echo "$m" | sed -E 's/[^A-Za-z0-9.]+/_/g').txt" 2>&1
  # 다음에 돌릴 모델을 미리 받는다
  for nx in "$@"; do [ "$(count "$nx")" -ge $NEED ] && continue; ollama pull "$nx" >/dev/null 2>&1 & PULL=$!; break; done
  # 서버 메모리가 50분쯤에 상한에 닿아 OOM으로 죽었다(2026-12-23). MAX_JOBS건마다 서버를 새로 띄워 이어 간다.
  ok=0; for try in $(seq 12); do serve; MAX_JOBS=${MAX_JOBS:-1000} python3 generate.py "$m" && { ok=1; break; }
    echo "이어 하기 $m ($try, $(count "$m")건)"; systemctl --user stop $UNIT.scope 2>/dev/null; sleep 3; done
  n=$(count "$m")
  if [ $ok = 1 ]; then ollama rm "$m" >/dev/null 2>&1; echo "완료·모델 삭제 $m ($n건) $(date +%T) SSD $(du -sh $OLLAMA_MODELS | cut -f1) 램가용 $(free -g | awk 'NR==2{print $7}')GB"
  else echo "미완료 $m ($n건)"; rc=1; fi
done
[ -n "$PULL" ] && wait $PULL
systemctl --user stop $UNIT.scope 2>/dev/null
echo "종료 코드 $rc $(date +%T)"
