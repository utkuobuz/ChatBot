#!/usr/bin/env bash
# RunPod / Linux: venv + pip. Istege bagli: uzak repodan klon.
#
# 1) Once herkese acik repoyu klonla (sifre gerekmez):
#    git clone https://github.com/busraminal/sqlcoder.git
#    cd sqlcoder
#    bash scripts/runpod_setup.sh here
#
# 2) Veya tek satir (klasor adi DIR_NAME):
#    REPO_URL=https://github.com/busraminal/sqlcoder.git DIR_NAME=sqlcoder bash scripts/runpod_setup.sh
#
# 3) Mevcut dizin zaten repo koku ise:
#    bash scripts/runpod_setup.sh here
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
echo ""
