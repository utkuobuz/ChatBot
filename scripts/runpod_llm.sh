#!/usr/bin/env bash
# RunPod / Linux: Ollama ayakta + venv aktif -> sql_pipeline LLM demo.
# Proje kokunden:  bash scripts/runpod_llm.sh
# veya:            bash scripts/runpod_llm.sh --no-check   # Ollama HTTP kontrolu atla
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"

NO_CHECK=0
for a in "$@"; do
  if [ "$a" = "--no-check" ]; then NO_CHECK=1; fi
done

if [ ! -f .venv/bin/activate ]; then
  echo "Once bagimliliklar:  cd $ROOT && bash scripts/runpod_setup.sh here" >&2
  exit 1
fi
# shellcheck source=/dev/null
source .venv/bin/activate

if [ "$NO_CHECK" = "0" ]; then
  if ! curl -sf --connect-timeout 2 "http://127.0.0.1:11434/api/tags" >/dev/null; then
    echo "HATA: Ollama 127.0.0.1:11434 yanit vermiyor." >&2
    echo "  Ayri terminal:  ollama serve" >&2
    echo "  Model:         ollama pull \${OLLAMA_MODEL:-qwen2.5:7b}" >&2
    echo "  (HTTP kontrolunu atlamak: bash scripts/runpod_llm.sh --no-check)" >&2
    exit 1
  fi
fi

export OLLAMA_URL="${OLLAMA_URL:-http://127.0.0.1:11434/api/generate}"
export OLLAMA_MODEL="${OLLAMA_MODEL:-qwen2.5:7b}"
export OLLAMA_TIMEOUT_SEC="${OLLAMA_TIMEOUT_SEC:-120}"

echo ">>> OLLAMA_URL=$OLLAMA_URL  OLLAMA_MODEL=$OLLAMA_MODEL"
# Ozel soru:      bash scripts/runpod_llm.sh -q "Plakasi 34 olan arac"
# Etkilesim REPL: bash scripts/runpod_llm.sh -i
# Varsayilan cikti: sadece targets JSON
exec python scripts/sql_pipeline.py --source llm --output targets "$@"
