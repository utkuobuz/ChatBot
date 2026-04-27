#!/usr/bin/env bash
# RunPod / Linux: venv + pip. Istege bagli: uzak repodan klon.
#
# 1) Public mirror (RunPod, sifre yok):
#    git clone https://github.com/busraminal/sqlcoder.git
#    cd /workspace/sqlcoder   # veya: cd sqlcoder
#    bash scripts/runpod_setup.sh here
#
# 2) Tek satirda klon + kurulum (klasor DIR_NAME):
#    REPO_URL=https://github.com/busraminal/sqlcoder.git DIR_NAME=sqlcoder bash scripts/runpod_setup.sh
#
# 3) Zaten proje kokundesin:
#    bash scripts/runpod_setup.sh here
#
# 4) LLM (Ollama) testi — ayri terminalde: ollama serve
#    ollama pull qwen2.5:7b
#    cd .../sqlcoder && source .venv/bin/activate
#    bash scripts/runpod_llm.sh
#    # veya: python scripts/sql_pipeline.py --source llm --debug
#
# Eski: Biriz/Chatbot icin: REPO_URL=... DIR_NAME=Chatbot bash scripts/runpod_setup.sh

set -euo pipefail

REPO_URL="${REPO_URL:-https://github.com/Biriz-Yazilim/Chatbot.git}"
DIR_NAME="${DIR_NAME:-Chatbot}"
HERE="${1:-}"

if [ "$HERE" = "here" ] || [ "${HERE}" = "." ] || [ "${SKIP_CLONE:-0}" = "1" ]; then
  if [ ! -f requirements.txt ]; then
    echo "HATA: requirements.txt yok. Komutu proje kokunde calistirin (ornek: cd sqlcoder && bash scripts/runpod_setup.sh here)" >&2
    exit 1
  fi
  echo ">>> Mevcut repo (klon atlandi): $(pwd)"
else
  if [ ! -d "$DIR_NAME/.git" ]; then
    echo ">>> Klonlaniyor: $REPO_URL -> $DIR_NAME"
    git clone "$REPO_URL" "$DIR_NAME"
  fi
  cd "$DIR_NAME"
fi

echo ">>> Dizin: $(pwd)"

if [ ! -d .venv ]; then
  echo ">>> venv olusturuluyor"
  python3 -m venv .venv
fi
# shellcheck source=/dev/null
source .venv/bin/activate

echo ">>> pip guncelleme + requirements"
pip install -U pip wheel
pip install -r requirements.txt

# Fine-tune / GPU: CUDA tekerlekleri — imajiniza gore # kaldirin
# pip install --upgrade torch torchvision torchaudio --index-url https://download.pytorch.org/whl/cu124

if [ ! -f .env ]; then
  cp .env.example .env
  echo ">>> .env yaratildi (.env.example'dan). Gerekirse duzenleyin."
fi

echo ""
echo "=== Tamam ==="
echo " Her oturumda:  cd $(pwd) && source .venv/bin/activate"
echo " Retrieval:     python scripts/prep_pre_llm.py all"
echo " Hizli test:    python scripts/run_tests.py \"bakima giren araclari listele\""
echo " LLM (Ollama):  ollama serve  # baska terminal"
echo "                ollama pull qwen2.5:7b"
echo "                bash scripts/runpod_llm.sh -i   # terminalde soru-cevap dongusu"
echo "                bash scripts/runpod_llm.sh      # demo listesi"
echo ""
