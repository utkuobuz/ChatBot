# Calistirma Adimlari

Bu dosya projeyi sifirdan ayaga kaldirmak ve test etmek icin adim adim rehberdir.

---

## 0) Hizli Baslangic (Ozet)

Github'dan indirip calistirmak icin tek seferlik adimlar:

### Windows (PowerShell)

```powershell
git clone https://github.com/Biriz-Yazilim/Chatbot.git
cd Chatbot
python -m venv .venv
.venv\Scripts\activate
pip install --upgrade pip
pip install -r requirements.txt
copy .env.example .env
python scripts\run_tests.py
```

### macOS / Linux (bash)

```bash
git clone https://github.com/Biriz-Yazilim/Chatbot.git
cd Chatbot
python3 -m venv .venv
source .venv/bin/activate
pip install --upgrade pip
pip install -r requirements.txt
cp .env.example .env
python scripts/run_tests.py
```

Bundan sonra terminalde `Soru>` prompt'u acilir; soruyu yazip Enter'a bas.

Test/degerlendirme ve API icin:

```powershell
# Gold set uzerinde degerlendirme (348 soru)
python scripts\evaluate.py

# FastAPI sunucusu
uvicorn app.main:app --reload
# -> http://127.0.0.1:8000/docs
```

Ilk calistirmada E5 modeli (~470 MB) HuggingFace'ten indirilir; sonraki calistirmalar hizlidir.

---

## 1) On Sartlar

- Python 3.10+ (3.11 onerilir)
- Windows PowerShell veya Git Bash
- Internet baglantisi (ilk calistirmada embedding modeli indirilir)

Python surumunu kontrol et:

```powershell
python --version
```

---

## 2) Sanal Ortami Kur

Proje klasorunde:

```powershell
python -m venv .venv
.venv\Scripts\activate
```

Aktif oldugunu anlamak icin prompt basinda `(.venv)` gorunmeli.

---

## 3) Bagimliliklari Yukle

```powershell
pip install --upgrade pip
pip install -r requirements.txt
```

`requirements.txt` icerigi (surumler pinlenmistir):

- fastapi, uvicorn[standard], pydantic, python-dotenv  (API katmani)
- sentence-transformers, torch, transformers, huggingface-hub, numpy  (embedding)

Notlar:

- `torch` ~750 MB, `sentence-transformers` ~10 MB ama bagimliliklariyla birlikte indirme buyur.
- E5 modeli (`intfloat/multilingual-e5-small`) HuggingFace Hub'dan **ilk kullanimda** indirilir (~470 MB). Model adi `.env` icindeki `LOCAL_EMBEDDING_MODEL` ile degistirilebilir.
- CUDA'siz (CPU) kurulum varsayilan olarak calisir. GPU icin `torch` kurulumunu resmi talimatlara gore ayri yapman gerekir.

---

## 4) Ortam Degiskenlerini Ayarla

`.env.example` dosyasini `.env` olarak kopyala:

```powershell
copy .env.example .env
```

Varsayilan profil semantic local model kullanir (onerilen):

```
EMBEDDING_PROVIDER=local_model
LOCAL_EMBEDDING_MODE=semantic
LOCAL_EMBEDDING_MODEL=intfloat/multilingual-e5-small
LOCAL_EMBEDDING_DIMENSIONS=256
```

Alternatifler (istege bagli):

- Hash tabanli hizli fallback (model indirme yok):
  ```
  EMBEDDING_PROVIDER=local
  LOCAL_EMBEDDING_MODE=hash
  ```
- OpenAI embedding:
  ```
  EMBEDDING_PROVIDER=openai
  OPENAI_API_KEY=...
  OPENAI_EMBEDDING_MODEL=text-embedding-3-small
  ```

---

## 5) Ilk Calistirma (Cache Uretimi)

Pipeline ilk calistirildiginda `app/cache/schema_index_cache.json` olusur. Bu cache bir kez uretilir; `app/schema.json` degismedikce tekrar kullanilir.

Test scripti ile kaldirmak icin:

```powershell
python scripts\run_tests.py "bakim tarihi gecmis varliklari listele"
```

Ilk cagri ~30 sn surebilir (model + cache). Sonraki cagrilar hizlidir (~0.5-2 sn).

Cache'i elle temizlemek istersen:

```powershell
del app\cache\schema_index_cache.json
```

---

## 6) Calistirma Yollari

### 6.1 Interaktif Test (onerilen)

Terminalde soru yazip Enter'a basarsin, cevabi gorursun.

```powershell
python scripts\run_tests.py
```

Prompt:

```
Soru> sigorta ve ruhsat tarihi yaklasan araclari getir
```

Cikmak: `exit`, `quit`, `q` veya bos satir.

Cikti:

- `Normalized`  : duzeltme sonrasi sorgu
- `Provider`    : embedding saglayicisi ve model adi
- `Mode`        : `single-table` veya `multi-table` (margin gate sonucu)
- `margin`      : top-1 ile top-2 tablo skor farki
- `selected`    : kolon secimine giren tablo(lar)
- `Top tablolar`: `*` isaretli olanlar secilen tablolar
- `Top kolonlar`: multi-table modda tablo tablo gruplanir

### 6.2 Tek Seferlik Argumanla

```powershell
python scripts\run_tests.py "vergi kurumu belediye olanlari getir"
```

### 6.3 Hazir Test Setleri

```powershell
python scripts\run_tests.py --set basic
python scripts\run_tests.py --set user_like
python scripts\run_tests.py --set noisy_20
```

### 6.4 FastAPI Servisi

```powershell
uvicorn app.main:app --reload
```

Uclar:

- Saglik: http://127.0.0.1:8000/health
- Swagger: http://127.0.0.1:8000/docs
- POST: http://127.0.0.1:8000/normalize-and-embed

Ornek istek (PowerShell):

```powershell
curl -Method POST http://127.0.0.1:8000/normalize-and-embed `
  -ContentType "application/json" `
  -Body '{"query":"bakim tarihi gecmis varliklari listele"}'
```

---

## 7) Scriptler

`scripts/` klasoru sadelestirildi; 4 ana script + 1 arsiv klasoru:

| Script | Amac |
|---|---|
| `scripts/run_tests.py` | Interaktif tester (soru yaz -> tablo/kolon cevabi) |
| `scripts/evaluate.py` | Gold set (348 soru) uzerinde retrieval degerlendirmesi |
| `scripts/sql_pipeline.py` | Filter + SQL + dogrulama tek dosyada |
| `scripts/build_finetune_dataset.py` | NL-SQL fine-tune dataseti uretir (JSONL) |
| `scripts/_archive/` | Eski asama_1..4 dosyalari (tarihce amacli) |

Ornekler:

```powershell
# Gold set degerlendirmesi (+ threshold sweep)
python scripts\evaluate.py

# Sadece Level 2 sorulari
python scripts\evaluate.py --level 2

# SQL pipeline demosu (mock LLM)
python scripts\sql_pipeline.py --mock

# SQL pipeline gercek Ollama ile (OLLAMA_URL, OLLAMA_MODEL .env'de)
python scripts\sql_pipeline.py

# Fine-tune JSONL ureticisi
python scripts\build_finetune_dataset.py --input-set all --variants-per-query 3 --use-mock
```

Not: Uretim hatti `app/services/sorgu_hatti.py` icinden akar (normalize -> embedding -> retrieval -> gate -> kolon secimi).

---

## 8) Sorun Giderme

| Belirti | Cozum |
|---|---|
| `ModuleNotFoundError: app` | Scripti proje kokunden calistir, `.venv` aktif olmali |
| Ilk cagri cok yavas | Normal. Model indiriliyor + cache uretiliyor. Sonra hizlanir |
| Hep ayni yanlis tablo | Cache eski olabilir. `app/cache/schema_index_cache.json` sil ve yeniden calistir |
| `sentence-transformers` kurulamiyor | `pip install --upgrade pip setuptools wheel` sonra tekrar dene |
| OpenAI modu 401 | `.env` icindeki `OPENAI_API_KEY` dogru mu? |
| Schema degisti ama sonuc ayni | Cache invalidate icin cache dosyasini sil ve yeniden calistir |

---

## 9) Kisa Referans

```powershell
# .venv ac
.venv\Scripts\activate

# Interaktif test
python scripts\run_tests.py

# Tek soru
python scripts\run_tests.py "muayene tarihi bitmek uzere olan ruhsatlari bul"

# Hazir set
python scripts\run_tests.py --set noisy_20

# Gold set degerlendirmesi
python scripts\evaluate.py

# SQL pipeline (mock)
python scripts\sql_pipeline.py --mock

# API
uvicorn app.main:app --reload

# Cache temizle
del app\cache\schema_index_cache.json
```
