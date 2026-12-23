# 실험 전용 ollama 서버 설정(시스템 서비스와 분리)
export OLLAMA_HOST=127.0.0.1:11500
export OLLAMA_MODELS="${OLLAMA_MODELS:-$HOME/.ollama/models}"
export OLLAMA_NUM_PARALLEL=8
export OLLAMA_MAX_LOADED_MODELS=1
export OLLAMA_KEEP_ALIVE=5m
MODELS="qwen3:14b phi4:14b qwen2.5-coder:7b qwen3:8b granite3.3:8b mistral:7b-instruct hf.co/DevQuasar/kakaocorp.kanana-1.5-8b-instruct-2505-GGUF:Q4_K_M qwen2.5-coder:14b"
start_server(){ SRV=""; curl -s http://$OLLAMA_HOST/api/version >/dev/null && return 0; ollama serve >"$1" 2>&1 & SRV=$!; for i in $(seq 30); do curl -s http://$OLLAMA_HOST/api/version >/dev/null && return 0; sleep 1; done; return 1; }
stop_server(){ [ -n "$SRV" ] && { kill $SRV 2>/dev/null; wait $SRV 2>/dev/null; }; return 0; }  # 이미 떠 있던 서버는 끄지 않는다
