#!/usr/bin/env bash
# RunPod / Linux: repoyu klonla, venv kur, bagimliliklari yukle.
# Kullanim (ana dizinde):
#   curl -sSL https://raw.githubusercontent.com/Biriz-Yazilim/Chatbot/main/scripts/runpod_setup.sh | bash
# veya repoyu zaten actiysaniz:
#   bash scripts/runpod_setup.sh

set -euo pipefail

REPO_URL="${REPO_URL:-https://github.com/Biriz-Yazilim/Chatbot.git}"
DIR_NAME="${DIR_NAME:-Chatbot}"

if [ ! -d "$DIR_NAME/.git" ]; then
  echo ">>> Klonlaniyor: $REPO_URL"
  git clone "$REPO_URL" "$DIR_NAME"
fi

cd "$DIR_NAME"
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

# Fine-tune / GPU icin PyTorch+CUDA (RunPod imaji CUDA'li ise) — gerekiyorsa asagidaki
# satirin basindaki # isaretini kaldirin; CUDA surumu imajinizla uyumlu olmali.
# Ornek (CUDA 12.4 tekerlekleri):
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
echo ""
