
# ara_katman (NL2SQL ara katman)

Schema-bilincinde soru normalizasyonu, E5 tablo/kolon retrieval, margin gate ve `hedef_filtre_pipeline` ile filtre/SQL uretimini kapsayan ara katman kodu.

**Bu README:** Kurulum ve calistirma adimlari, mimari karar notlari ve kod/dosya rehberi tek dosyada toplanmistir.

## Icindekiler

- [Calistirma ve kurulum](#calistirma-ve-kurulum)
- [Mimari kararlar](#mimari-kararlar)
- [Kod ve dosya rehberi](#kod-ve-dosya-rehberi)

## Calistirma ve kurulum

Asagidaki adimlar projeyi sifirdan ayaga kaldirmak ve test etmek icin adim adim rehberdir.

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

---

## 0.1) Sifirdan Kurulum + Ollama (Uctan Uca)

Bu bolum, projeyi ilk kez kuracak kisi icin en pratik akisi verir.

### A) Projeyi indir

```bash
git clone https://github.com/Biriz-Yazilim/Chatbot.git
cd Chatbot
```

### B) Python ortami kur

#### Windows (PowerShell)

```powershell
python -m venv .venv
.venv\Scripts\activate
pip install --upgrade pip
pip install -r requirements.txt
copy .env.example .env
```

#### Linux / macOS

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install --upgrade pip
pip install -r requirements.txt
cp .env.example .env
```

### C) Ollama kur ve calistir

#### Windows

1. [Ollama indir](https://ollama.com/download)
2. Kurulumu tamamla.
3. Yeni terminal ac ve modeli indir:

```powershell
ollama pull qwen2.5:7b
```

#### Linux / RunPod

```bash
curl -fsSL https://ollama.com/install.sh | sh
ollama pull qwen2.5:7b
```

### D) Ollama'yi arkada acik tut

Ollama ayri terminalde calismali:

```bash
ollama serve
```

Bu terminal acik kalir. Diger komutlari ikinci terminalde calistir.

### E) API'yi baslat

#### Windows (PowerShell)

```powershell
cd <proje_klasoru>\Chatbot
.venv\Scripts\activate
python -m uvicorn app.main:app --host 0.0.0.0 --port 8000
```

#### Linux / RunPod

```bash
cd /workspace/Chatbot
source .venv/bin/activate
python -m uvicorn app.main:app --host 0.0.0.0 --port 8000
```

Swagger: `http://127.0.0.1:8000/docs`

### F) LLM test komutlari

Ayni makinede ayri terminalde (Ollama acikken):

```bash
cd /workspace/Chatbot
source .venv/bin/activate
python -m app.services.hedef_filtre_pipeline --source llm --output targets -q "Ankarada bulunan araclarimi getir"
python -m app.services.hedef_filtre_pipeline --source llm --output targets -q "muayene tarihi biten araclarimi getir"
python -m app.services.hedef_filtre_pipeline --source llm --output targets -q "06dt0790 plakali aracimin tescil tarihini nedir"
python -m app.services.hedef_filtre_pipeline --source llm --output targets -q "Bakim tipi yillik bakim olan bakimlari getir"
```

### G) Sik sorunlar

- `ollama: command not found`:
  - Ollama kurulu degil veya PATH'e eklenmemis.
- `No module named uvicorn`:
  - `.venv` aktif degil veya `pip install -r requirements.txt` calismamis.
- `No space left on device` (RunPod):
  - `/root/.cache` ve gecici dosyalari temizleyin, sonra kurulumu tekrar edin.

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

`scripts/` klasorundeki ana araclar:

| Script | Amac |
|---|---|
| `scripts/run_tests.py` | Interaktif tester (soru yaz -> tablo/kolon cevabi) |
| `scripts/evaluate.py` | Gold retrieval metrikleri; `analyze-json`, `gold-diff`, `custom-questions` alt komutlari |
| `app/services/hedef_filtre_pipeline.py` | Filter + SQL + dogrulama tek modulde |
| `scripts/build_finetune_dataset.py` | NL-SQL JSONL; ayrica `targets` alt komutu ile filtre hedefi (messages) JSONL |

Ornekler:

```powershell
# Gold set degerlendirmesi (+ threshold sweep)
python scripts\evaluate.py

# Sadece Level 2 sorulari
python scripts\evaluate.py --level 2

# Once --output-json ile rapor alindiysa ozet
python scripts\evaluate.py analyze-json data\eval_report.json

# SQL pipeline demosu (mock LLM)
python app\services\hedef_filtre_pipeline.py --mock

# SQL pipeline gercek Ollama ile (OLLAMA_URL, OLLAMA_MODEL .env'de)
python app\services\hedef_filtre_pipeline.py

# Fine-tune JSONL ureticisi
python scripts\build_finetune_dataset.py --input-set all --variants-per-query 3 --use-mock
python scripts\build_finetune_dataset.py targets --dedup --single-out data\finetune_targets_all.jsonl
```

Not: Uretim hatti `app/services/retrieval.py` icindedir (normalize → embed → tablo/kolon skoru → margin gate → kota).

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
python app\services\hedef_filtre_pipeline.py --mock

# API
uvicorn app.main:app --reload

# Cache temizle
del app\cache\schema_index_cache.json
```



## Mimari kararlar

Asagidaki maddeler NL2SQL ara katmaninin tasarim kararlarinin ozetidir.

### Sorun 1: Yazim hatali kullanici sorgusunu anlama (Busra)
#### Cozum yaklasimi
1. Spell correction (kutuphane/model tabanli)
2. Embedding ile normalize etme
3. LLM ara katmani (query rewrite)
4. (Opsiyonel) Speech-to-Text

#### Karar
- Once spell correction uygulanacak.
- Ardindan sorgu embedding + LLM rewrite katmanina gonderilecek.

---

### Sorun 2: Dogru tabloyu bulma (retrieval optimizasyonu) (Utku + Dogukan + Busra)
#### Cozum yaklasimi
1. Tablo bazli embedding olusturma
2. Kolon + tablo description embedding ekleme
3. Word-level yerine sentence-level embedding kullanma

#### Parametre
- Kucuk DB: `1 tablo = 1 embedding`
- Buyuk DB: tablo embedding + kolon/aciklama embedding ayri tutulur

#### Karar
- Ayirt edici ve unique description'larla embedding uretilecek.

---

### Sorun 3: Sorgu kac tabloyla ilgili?
#### Cozum yaklasimi
1. Similarity score threshold (margin gate)
2. Fallback: multi-table join mode

#### Parametre
- Threshold: `0.75-0.85` (ilk tahmin)
- Dusuk threshold -> recall artar (daha fazla tablo gelir)
- Yuksek threshold -> precision artar (daha az ama daha isabetli tablo gelir)

#### Karar
- Margin gate kullanilacak.
- **Kalibrasyon (2026-04-21):** 348 sorudaki gold set uzerinde 0.10-0.80 sweep sonucu **threshold = 0.30** secildi. Detay: `data/EVAL_REPORT.md`.
- **Sinonim bakimi (2026-04-21):** Eski hardcoded `TABLE_HINTS`, `HUMAN_TABLE_KEYWORDS`, `COLUMN_HINTS`, `HUMAN_COLUMN_KEYWORDS` sozlukleri `schema.json` icine tasindi. Her tablo/kolon kendi `hints` (tek-kelime token overlap) ve `phrases` (substring match) alanlarini tasiyor; ayri iki alan tutularak eski kalibrasyon (bir terim iki sozlukte olursa iki boost) bire-bir korundu. Boylece domain uzmani kod acmadan sinonim ekleyebilir.

---

### Sorun 4: Dogru kolonlari secme
#### Cozum yaklasimi
1. Secilen tablonun kolon embedding'leri karsilastirilir
2. Top-k kolon secilir

#### Parametre
- Top-k: `3-7`
- Basit/kisa sorgu: `k=3`
- Kompleks sorgu: `k>=5`

#### Karar
- Yalnizca secilen tabloya ait kolonlar degerlendirilecek.
- **Per-table quota (2026-04-21):** top-10 pencerede top-3 tablonun her biri icin en az 2 kolon garantisi eklendi. Gerekce: margin gate bazen gercek ikinci tabloyu top-3'te birakiyordu; global skor siralamasi tek bir tablonun kolonlarini domine ediyordu. Sonuc: ColRecall %75.29 -> **%77.83** (L3 +4.60). `apply_per_table_quota()` @ `app/services/retrieval.py`.

---

### Sorun 5: Kolon tipine gore filtre uretme
#### Cozum yaklasimi
1. Schema metadata tutulur (`int`, `text`, `date`)
2. LLM'e structured prompt verilir

#### Ornek tip-operator eslemesi
- `int` -> `=, >, <`
- `text` -> `LIKE`
- `date` -> `BETWEEN`

#### Karar
- LLM, kolon tipine gore filtre uretmeli.

---

### Sorun 6: LLM secimi ve fine-tune
#### Cozum yaklasimi
1. SQL generation'da guclu bir base model secimi
2. Domain'e uygun fine-tune dataset hazirlanmasi

#### Dataset icerigi
- NL -> SQL pair'leri
- Ambiguous/edge-case ornekleri

#### Parametre
- Minimum dataset: `10K`
- Hedef: `15K+`

#### Karar
- Domain-specific fine-tune yapilacak.
- **Embedding modeli kalibrasyonu (2026-04-21):** e5-small ve e5-base karsilastirildi.
  - e5-small: ALL Table@1 **98.28%**, ColRecall **88.27%**, latency 307 ms
  - e5-base:  ALL Table@1 97.13%, ColRecall 89.22%, latency 607 ms (2x)
  - e5-base %1 ColRecall kazanci icin latency iki katina cikiyor ve L1 Table@1 -2.58 puan regrese ediyor. **e5-small'da kalindi.**

---

### Sorun 7: SQL query olusturma
#### Cozum yaklasimi
1. Girdi: `(table, column, operator, value)`
2. Template-based + LLM hybrid uretim

#### Karar
- Structured -> SQL generation pipeline uygulanacak.
- **Retrieval-bagli SQL uretimi (2026-04-21):** `app/services/hedef_filtre_pipeline.py` icindeki `retrieval_based_filter_generate()` retrieval'in top-1 tablo+kolon ciktisini kullanir; value ve operator sorgudan regex ile cikarilir (tirnak, sayi, yil, "ustu/alti/sonra/once" ipuclari). LLM/Ollama opsiyonel, CLI bayragi `--source {retrieval|mock|llm}`. Demo: 8 sorgudan 6'sinda mukemmel SQL, 2'sinde safe fallback (reject). Tip-bazli SQL quoting var (int/float literal, text tirnakli).

---

### Sorun 8: Sonuc dogrulama
#### Cozum yaklasimi
1. Query validation (syntax + execution test)
2. LLM self-check (chain-of-thought olmadan)
3. Fallback: daha basit query uretimi

#### Karar
- Execution-based validation zorunlu.

---

### Sorun 9: Schema index cache invalidation (2026-04-21)
#### Sorun
- Onceki cache key "v5|embedding_sig|mtime_seconds|size" idi.
- Schema.json'a yeni `hints`/`phrases` alanlari eklendikten sonra retrieval olcumleri yaniltici sekilde dustu; fresh (silinmis) cache ile ayni setup %10+ daha yuksek skor verdi.
- Sebep: Python lru_cache ile disk cache'in kombinasyonu + mtime_seconds'in gecici olarak ayni kalabilmesi stale okumalara yol aciyordu.

#### Karar
- Cache key **schema.json icerik sha256 hash'i** uzerine kuruldu (`v6` prefix).
- Tek byte'lik schema degisikligi bile farkli bir key uretir, cache her zaman tutarli davranir. Maliyet: ~1 ms (schema ~30 KB).
- `warm_schema_index(force_rebuild=True)` ayrica tum lru_cache'leri siferlamek icin guncellendi.

---

## Kod ve dosya rehberi

Asagidaki bolum; projenin nasil calistigini, hangi dosyanin ne isi yaptigini, hangi
fonksiyonun kimi cagirdigini, veri akisinin nerden nereye gittigini adim adim
anlatir. Ozellikle `scripts/run_tests.py` uzerinden baslayip **tum zinciri**
takip eden bir rehberdir.

---

## 1) Proje Klasor Yapisi

```
ara_katman/
├── app/                        <- Asil uygulama (kutuphane + FastAPI)
│   ├── main.py                 <- FastAPI endpoint'leri
│   ├── models.py               <- Pydantic istek/cevap semalari
│   ├── schema.json             <- Tablolar + kolonlar + tipler (veri kaynagi)
│   ├── cache/                  <- Embedding cache (otomatik uretilir, git'e gitmez)
│   └── services/               <- Uretim kodu (import'lanan modüller)
│       ├── normalizasyon.py    <- Yazim hatasi duzeltme
│       ├── retrieval.py        <- Embedding + schema index + skor + run_query_pipeline
│       └── hedef_filtre_pipeline.py  <- Filter + SQL + dogrulama
│
├── scripts/                    <- CLI araclari
│   ├── run_tests.py            <- Interaktif tester (INSANIN KULLANDIGI)
│   ├── evaluate.py             <- Gold eval + analyze-json / gold-diff / custom-questions
│   ├── build_finetune_dataset.py <- NL-SQL + `targets` ile hedef JSONL
│
├── finetune/
│   └── train_qwen_targets.py   <- Unsloth SFT; `FT_OUT_DIR` (varsayilan: ft_artifacts/)
│
├── ft_artifacts/                 <- LoRA ciktisi: adapter + tokenizer + Modelfile (Ollama)
│
├── data/
│   ├── synthetic_questions_10k.json <- 10k kolon (expected_targets) + 10k tablo (sql_query) tek dosyada
│   ├── test_soruları.json      <- 348 etiketli soru (gold set)
│   ├── eval_report.json        <- evaluate.py ciktisi (JSON)
│   └── EVAL_REPORT.md          <- evaluate.py ciktisi (insan okur)
│
├── requirements.txt            <- Python bagimliliklari
├── .env.example                <- .env icin ornek
├── .gitignore                  <- Git'e gitmemesi gerekenler
└── README.md                   <- Kurulum, mimari kararlar, kod rehberi (tek dosya)
```

---

## 2) Ust Duzey Akis (Pipeline)

Kullanicidan bir soru geldiginde sistem su 5 asamadan geciyor:

```
┌─────────────┐    1. Normalizasyon          ┌─────────────┐
│  Ham soru   ├─────────────────────────────>│  Normalize  │
│ (typo'lu)   │   normalize_query()          │    soru     │
└─────────────┘                              └──────┬──────┘
                                                    │
                        2. Embedding (vektor)       │
                           embed_text()             ▼
                                             ┌─────────────┐
                                             │ Soru vektoru│
                                             │ (E5, 384-d) │
                                             └──────┬──────┘
                                                    │
            3. Tablo skorlama (semantic + lex + boosts)
               score_tables()                       │
                                                    ▼
                                             ┌─────────────┐
                                             │ Siralanmis  │
                                             │  tablolar   │
                                             └──────┬──────┘
                                                    │
                        4. Margin Gate (single/multi?)
                           decide_table_mode()      │
                                                    ▼
                                             ┌─────────────┐
                                             │ Secili 1-2  │
                                             │   tablo     │
                                             └──────┬──────┘
                                                    │
              5. Kolon skorlama (secili tablolar icinde)
                 score_columns()                    │
                                                    ▼
                                             ┌─────────────┐
                                             │ Top kolonlar│
                                             │ (tip dahil) │
                                             └─────────────┘
```

---

## 2.A) Normalizasyon Alt-Akisi

`normalize_query()` icinde ham sorgunun gectigi 7 adim:

```
┌──────────────────────────────────┐
│ Ham soru                         │
│ "Bakımı yapılan varliklarimi     │
│  listel"                         │
└─────────────┬────────────────────┘
              │
              ▼   1) _normalize_unicode_and_spaces
┌──────────────────────────────────┐
│ "Bakımı yapılan varliklarimi     │
│  listel"  (tek bosluk, NFKC)     │
└─────────────┬────────────────────┘
              │
              ▼   2) lower() + TR -> ASCII
┌──────────────────────────────────┐
│ "bakimi yapilan varliklarimi     │
│  listel"                         │
└─────────────┬────────────────────┘
              │
              ▼   3) Noktalama temizligi (regex)
┌──────────────────────────────────┐
│ ayni, sadece noktalama atildi    │
└─────────────┬────────────────────┘
              │
              ▼   4) _split_compound_tokens
┌──────────────────────────────────┐
│ bitisik yazilmislar ayrilir      │
│ orn. "odemetarihi" -> "odeme     │
│       tarihi"                    │
└─────────────┬────────────────────┘
              │
              ▼   5) TYPO_MAP (tam eslesme)
┌──────────────────────────────────┐
│ "bakumi"->"bakimi", "listel"     │
│ ->"listele", "zman"->"zaman" ... │
└─────────────┬────────────────────┘
              │
              ▼   6) DOMAIN_MAP (domain terimleri)
┌──────────────────────────────────┐
│ "ruhsat"->"ruhsatlar",           │
│ "vergi"->"vergiler" ...          │
└─────────────┬────────────────────┘
              │
              ▼   7) _fuzzy_fix_text (schema terimleri, cutoff=0.84)
┌──────────────────────────────────┐
│ "bakimi yapilan varliklarimi     │
│  listele"                        │
│ -> embedding/retrieval'a gider   │
└──────────────────────────────────┘
```

---

## 2.B) Schema Indexleme (baslangic/lazy)

Bu akis **her sorgu icin degil**, schema degisince veya ilk calistirmada tek sefer calisir:

```
┌──────────────┐
│ schema.json  │ (16 tablo, ~150 kolon)
└──────┬───────┘
       │
       ▼
┌──────────────────────┐
│ _schema_cache_key()  │
│  - mtime + model     │
│    imzasi            │
└──────┬───────────────┘
       │
       ▼
┌────────────────────────────────┐        ┌───────────────┐
│ _read_index_cache(cache_key)   ├─hit───>│ CACHE KULLAN  │
│   app/cache/schema_index_      │        │ (hizli yol)   │
│   cache.json                   │        └───────────────┘
└──────┬─────────────────────────┘
       │ miss
       ▼
┌────────────────────────────────┐
│ Her tablo icin:                │
│   table_text(ad, desc, kolon-  │
│   listesi) -> embed_text_local │
│ Her kolon icin:                │
│   column_text(tblo, ad, tip,   │
│   desc) -> embed_text_local    │
└──────┬─────────────────────────┘
       │
       ▼
┌────────────────────────────────┐
│ _write_index_cache(...)        │
│   -> app/cache/schema_index_   │
│      cache.json                │
└──────┬─────────────────────────┘
       │
       ▼
┌────────────────────────────────┐
│ load_schema_index() -> dict    │
│   {"tables": [...],            │
│    "columns":[...]}            │
└────────────────────────────────┘
```

---

## 2.C) Skor Hesabi Detayi

Her tablo (ve her kolon) icin skor formulu:

```
TABLO SKORU
┌─────────────────────────────────────────────────────────┐
│ normalized_query                                        │
└─────────────┬───────────────────────────────────────────┘
              │
         ┌────┴────┐
         ▼         ▼
  embed_text    tokenize
  _local()      ()
         │         │
         ▼         ▼
┌────────────────┐  ┌────────────────┐
│ cosine         │  │ token overlap  │
│ similarity     │  │ (query ∩ item) │
│ = sem          │  │ = lex          │
└───────┬────────┘  └───────┬────────┘
        │                   │
        └─────────┬─────────┘
                  ▼
     score = 0.7*lex + 0.2*sem
           + rule_boost_table           (TABLE_HINTS, token-based)
           + human_phrase_table_boost   (HUMAN_TABLE_KEYWORDS, substring)
           + contextual_table_boost     (ozel durumlar)
                  │
                  ▼
           (tablo skoru)


KOLON SKORU
     score = 0.65*lex + 0.25*sem
           + 0.12 eger kolonun tablosu top_table_names icindeyse
           + 0.22 eger kolonun tablosu == top_table_name (multi-table'da "" gonderilir)
           + rule_boost_column
           + human_phrase_column_boost
           + contextual_column_boost
```

---

## 2.D) Margin Gate Karari

`decide_table_mode()` nasil karar verir:

```
top_tables = [
  {"name": "Vergiler",  "score": 1.22},  <- top-1
  {"name": "Giderler",  "score": 0.68},  <- top-2
  {"name": "Bakimlar",  "score": 0.31},
  ...
]
                │
                ▼
   margin = top-1.score - top-2.score = 0.54
                │
                ▼
        ┌──────────────────┐
        │ margin >= 0.30 ? │
        └─────┬───────┬────┘
              │       │
         evet │       │ hayir
              ▼       ▼
    single-table   multi-table
    selected=      selected=
      [top1]         [top1, top2]


Etkisi:
  single-table  -> score_columns(..., top_table_name=top1)
                   top1'in kolonlari +0.34 bonus alir (0.22+0.12)
  multi-table   -> score_columns(..., top_table_name="")
                   sadece selected tablolarin kolonlari +0.12 alir
                   iki tablo esit sanslu yarisir
```

---

## 2.E) SQL Pipeline (hedef_filtre_pipeline.py)

NL sorgudan uretilen SQL nasil dogrulaniyor:

```
┌─────────────────────────────┐
│ Sorgu (NL)                  │
│ "belediye vergilerini getir"│
└──────────────┬──────────────┘
               │
               ▼
┌─────────────────────────────┐
│ llm_filter_generate()       │
│  ├─ _embedding_llm_schema_and_hints │  (embedding: 2-3 tablo + kolon skoru JSON)
│  ├─ Ollama HTTP POST        │
│  │    model=qwen2.5:7b      │
│  │    format=json           │
│  ├─ _try_parse_json_value   │
│  └─ _coerce_filter_to_schema│  (fuzzy: halusinasyonu schema'ya sabitler)
└──────────────┬──────────────┘
               │
               ▼
  {table, column, type, operator, value}
               │
               ▼
┌─────────────────────────────┐
│ generate_sql(filter_info)   │  (deterministik)
│  LIKE   -> '%value%'        │
│  BETWEEN-> a AND b          │
│  digerleri -> {op} {value}  │
└──────────────┬──────────────┘
               │
               ▼
        "SELECT * FROM T
         WHERE C op V;"
               │
               ▼
┌─────────────────────────────┐
│ validate_and_finalize_sql() │
│  1) validate_sql   (token)  │
│  2) _looks_reasonable       │
│  3) _llm_self_check_stub    │
│  4) (opsiyonel)             │
│     _try_execute_sqlite     │
└─────────┬───────────┬───────┘
          │           │
     valid│           │invalid
          ▼           ▼
    (ok, sql)   fallback_sql() -> "SELECT * FROM T WHERE 1=1 LIMIT 10;"
```

---

## 2.F) Evaluate Akisi (scripts/evaluate.py)

Gold set uzerinde retrieval degerlendirmesi:

```
┌──────────────────────────────────┐
│ data/test_soruları.json          │
│   [{level, question, targets}]   │
└──────────────┬───────────────────┘
               │ load_gold()
               ▼
┌──────────────────────────────────┐
│ Her soru icin:                   │
│   extract_expected               │
│     -> exp_tables, exp_pairs     │
│   normalize_and_embed(q)         │
│     -> r.top_tables, r.top_col.  │
│   hesapla:                       │
│     Table@1, Table@K             │
│     TblRecall, ColRecall         │
│     ModeOK                       │
│   varsa sweep thresholds:        │
│     _gate_mode(r.top_tables, th) │
└──────────────┬───────────────────┘
               │
               ▼
┌──────────────────────────────────┐
│ Level bazli biriktirilir (L1/2/3)│
│   by_level[level]["*"] listeleri │
└──────────────┬───────────────────┘
               │
               ▼
┌──────────────────────────────────┐
│ Ozet dict:                       │
│   by_level -> her level metrik   │
│   overall  -> tum setin metrigi  │
│   sweep    -> her threshold icin │
│              ModeOK %            │
└──────────────┬───────────────────┘
               │
               ▼
┌──────────────────────────────────┐
│ print_report(summary)            │
│   Tablo + Sweep tablosu          │
│   + level basina kacis ornekleri │
│                                  │
│ --output-json => data/eval_*.json│
└──────────────────────────────────┘
```

---

## 2.G) Fine-tune Dataset Uretimi (build_finetune_dataset.py)

NL -> SQL pair'lerinin JSONL'e yazilma akisi:

```
┌──────────────────────────────┐
│ --input-set                  │
│  basic / user_like /         │
│  noisy_20 / holdout / all    │
└──────────────┬───────────────┘
               │
               ▼
┌──────────────────────────────┐
│ Her base sorgu icin:         │
│   generate_edgecase_variants │
│   (typo + abbrev varyantlar) │
└──────────────┬───────────────┘
               │
               ▼
┌──────────────────────────────┐
│ Her varyant icin:            │
│   build_one_sql              │
│    ├─ llm_filter_generate    │
│    │    (ollama veya mock)   │
│    ├─ basarisizsa retrieval  │
│    │    top-1 ile basit      │
│    │    WHERE uret           │
│    ├─ generate_sql           │
│    └─ validate_sql           │
└──────────────┬───────────────┘
               │
               ▼
┌──────────────────────────────┐
│ Dedup (prompt, sql)          │
│ rows listesine ekle          │
│ limit -> erken cik           │
└──────────────┬───────────────┘
               │
               ▼
┌──────────────────────────────┐
│ write_jsonl(--output)        │
│   her satir:                 │
│   {"prompt": nl, "completion"│
│    : sql}                    │
└──────────────────────────────┘
```

**Hedef (filtre) JSONL:** Gold table/column dosyalarindan chat `messages` formati:  
`python scripts/build_finetune_dataset.py targets --help`

---

## 2.H) run_tests.py Uc Modu

Ayni giris noktasi, uc farkli davranis:

```
┌────────────────────────────────┐
│ main() argparse                │
└───────────┬────────────────────┘
            │
  ┌─────────┼─────────┐
  │         │         │
  ▼         ▼         ▼
--set X  "arg soru"   (bos)
  │         │         │
  ▼         ▼         ▼
run_set _print_  run_interactive
(TEST_ result       while True:
 SETS[X])             input()
  │         │         │
  └─────────┼─────────┘
            ▼
       _print_result(query)
            │
            ▼
   normalize_and_embed
            │
            ▼
   run_query_pipeline
            │
            ▼
    terminal ciktisi
```

---

## 3) Dosya Dosya Aciklamasi

### 3.1 `app/main.py` — FastAPI uygulamasi

| Fonksiyon | Ne yapar |
|---|---|
| `startup_warm_cache()` | Servis ayaga kalkarken schema embedding cache'ini onceden hazirlar. Ilk istek daha hizli olsun diye. |
| `root()` | `GET /` — "API ayakta" mesaji. |
| `health()` | `GET /health` — `{"status":"ok"}`. |
| `normalize_and_embed(payload)` | `POST /normalize-and-embed` — ASIL endpoint. Tek satirda `run_query_pipeline(payload.query)` cagirir ve `NormalizeAndEmbedResponse` dondurur. |

**Bagli oldugu modüller:**
- `app.models` (istek/cevap tipleri)
- `app.services.retrieval.run_query_pipeline` (tum is burada)
- `app.services.retrieval.warm_schema_index` (cache isitma)

---

### 3.2 `app/models.py` — Veri semasi (Pydantic)

```
NormalizeRequest          -> {"query": "..."}
ScoredTable               -> {"name": "...", "score": 0.72}
ScoredColumn              -> {"table": "...", "column": "...", "type": "...", "score": 0.65}
NormalizeAndEmbedResponse -> Butun alanlar (asagida)
```

`NormalizeAndEmbedResponse` alanlari:

| Alan | Aciklama |
|---|---|
| `original_query` | Kullanicinin yazdigi ham sorgu |
| `normalized_query` | Yazim duzeltilmis hali |
| `provider` | `"local_model"` veya `"local"` (hash) |
| `model` | Ornegin `"intfloat/multilingual-e5-small"` |
| `embedding` | Soru vektoru (list[float]) |
| `top_tables` | `[{name, score}, ...]` tum tablolar skor sirasiyla |
| `top_columns` | `[{table, column, type, score}, ...]` |
| `table_mode` | `"single-table"` veya `"multi-table"` |
| `margin` | Top-1 ile Top-2 skor farki |
| `selected_tables` | Kolon secimine giren tablo(lar) |

---

### 3.3 `app/services/normalizasyon.py` — Yazim duzeltme

Amac: kullanicinin `"bakumı yapılan varliklarimi listel"` gibi bozuk yazilmis
sorgusunu `"bakimi yapilan varliklarimi listele"` gibi duzgun hale getirmek.

**Dis api (digerlerinin cagirdigi):**

- `normalize_query(text: str) -> str` — tek giris noktasi.
- `load_schema_terms() -> Set[str]` — retrieval.py'ye export edilmis.

**Ic islem sirasi (`normalize_query` adimlari):**

1. `_normalize_unicode_and_spaces(text)` — unicode normalize + fazla bosluklari temizle.
2. `lower().translate(TR_ASCII_MAP)` — `ç->c`, `ğ->g`, `ı->i`, `İ->i` vs.
3. Regex ile noktalama temizligi.
4. `_split_compound_tokens(text)` — bitisik yazilmis kelimeleri ayirir (ornegin `odemetarihi -> odeme tarihi`).
5. `_token_level_replace(text, TYPO_MAP)` — bilinen yanlis yazimlari duzeltir (`zman->zaman`).
6. `_token_level_replace(text, DOMAIN_MAP)` — domain terimlerini standart formlarina cevirir (`ruhsat->ruhsatlar`).
7. `_fuzzy_fix_text(text)` — kalan bilinmeyen token'lari schema'daki terimlerle fuzzy match yapip en yakinina cevirir (cutoff=0.84).

**TYPO_MAP** / **DOMAIN_MAP** / **STATIC_KNOWN_TERMS** elle yazilmis
sozluklerdir; yeni terim eklenecekse buralara yazilir.

---

### 3.4 Embedding (`retrieval.py` icinde)

`embed_text`, `embed_text_local`, `get_local_embedding_signature` artik `retrieval.py` dosyasinin basinda; ayri `embedding.py` yok. Mantik ayni: `.env` ile semantic (E5) veya hash fallback.

---

### 3.5 `app/services/retrieval.py` — Schema index + skorlama + `run_query_pipeline`

#### A) Schema indexleme (bir kereye mahsus)

```
load_schema_dict()       -> app/schema.json'u yukle
load_schema_index()      -> her tablo ve her kolon icin embedding uret
warm_schema_index()      -> cache'i zorla yeniden uret
_read/_write_index_cache -> app/cache/schema_index_cache.json
```

Fikir: schema'daki ~16 tablo ve ~150 kolon icin **baştan** embedding hesaplanir, `app/cache/` icine yazilir. Her soruda tekrar hesaplama yapilmaz. Cache key schema dosyasinin mtime'i + model imzasi; schema degisince otomatik invalidate olur.

#### B) Skorlama

**`score_tables(normalized_query, top_k_tables)`:**

- Sorgunun embedding'ini al.
- Her tablo icin:
  - `sem` = `cosine_similarity(soru_vektoru, tablo_vektoru)`
  - `lex` = ortak token orani (lexical overlap)
  - `score = 0.7*lex + 0.2*sem + rule_boost + human_phrase_boost + contextual_boost`
- Skora gore sirala, top-k doneriz.
- Kolon skorlama icin gereken 3 bilgi doner: `(sirali_liste, sirali_isim_listesi, top_1_isim)`.

**`score_columns(normalized_query, top_k_columns, top_table_names, top_table_name)`:**

- Her kolon icin benzer skor hesabi + iki ozel bonus:
  - `+0.12` eger kolonun tablosu `top_table_names` setinde
  - `+0.22` ekstra eger kolonun tablosu = `top_table_name` (yani multi-table'da verilmez)
- Siralar, top-k doner.

#### C) Boost sozlukleri

- **`TABLE_HINTS`** : token bazli `{Bakimlar: {"bakim","servis"}, ...}`
- **`HUMAN_TABLE_KEYWORDS`** : insan diliyle ifadeler `{Sigortalar: {"kasko","dask"}, ...}`
- **`COLUMN_HINTS`**, **`HUMAN_COLUMN_KEYWORDS`** : ayni mantigin kolon hali
- **`contextual_table_boost` / `contextual_column_boost`** : "vergi + tarih birlikte varsa Vergiler++" gibi kuralli spot bonuslar

Bu sozlukler E5 modelinin eksik kaldigi yerlerde domain bilgisi enjekte eder.
Schema buyurse bakim yuku olur; ileride `schema.json` icine gomulmesi tartisiliyor (bkz `EVAL_REPORT.md`).

---

### 3.6 `run_query_pipeline` (ayni dosyada)

```python
MARGIN_GATE_THRESHOLD = 0.30   # gold set sweep ile secilen esik

def decide_table_mode(top_tables, threshold) -> (mode, margin, selected):
    # margin gate: top1 - top2 >= threshold ise single, degilse multi

def run_query_pipeline(user_query) -> NormalizeAndEmbedResponse:
    1. normalize_query(user_query)            # normalizasyon.py
    2. embed_text(normalized)                  # retrieval.py
    3. score_tables(normalized, total_tables)  # retrieval.py -> sirali liste
    4. decide_table_mode(top_tables)           # retrieval.py (margin gate)
    5. score_columns(normalized, total_columns, selected_tables, effective_top1)
    6. NormalizeAndEmbedResponse(...) doner
```


Bu script "insanca deneme" amaciyla yazildi. Uc moddan biri calisir:

1. **Interaktif** : `python scripts/run_tests.py` → Soru> prompt'u
2. **Tek seferlik** : `python scripts/run_tests.py "soru..."` → bir soru calistir, cikis
3. **Hazir set** : `python scripts/run_tests.py --set basic|user_like|noisy_20`

#### 3.7.1 Import akisi

```python
sys.path.append(os.path.dirname(os.path.dirname(__file__)))
# -> ara_katman/ klasorunu PYTHONPATH'e ekler. Boylece `from app....` calisir.

from app.main import normalize_and_embed
from app.models import NormalizeRequest
```

- `normalize_and_embed` : `app/main.py` icindeki FastAPI handler fonksiyonu.
  Bu fonksiyon aslinda FastAPI endpoint'i; ama Python fonksiyonu oldugu icin dogrudan cagrilabilir. Icinde `run_query_pipeline(payload.query)` var.
- `NormalizeRequest` : sadece `{"query": "..."}` tasiyan Pydantic modeli.

**Kritik:** Burada HTTP sunucusu/uvicorn kullanilmiyor. Script `run_query_pipeline`'i dogrudan fonksiyon cagrisi olarak kullaniyor; bu yuzden API acmaya gerek kalmadan hizli test yapabiliyoruz.

#### 3.7.2 `TEST_SETS` — hazir soru seti sozlukleri

Uc liste:

- `basic` : 5 hafif typo'lu soru
- `user_like` : 5 "dogru yazilmis" soru
- `noisy_20` : 20 agir typo/kisaltmali zor soru

**Not:** Bu setler kuculuk/hizli smoke-test icin. Asil degerlendirme
`data/test_soruları.json` (348 soru) uzerinden `evaluate.py` ile yapilir.

#### 3.7.3 `_print_result(query, top_k_tables=3, top_k_cols=5)` — kalbin atligi yer

Adim adim ne oluyor:

```python
r = normalize_and_embed(NormalizeRequest(query=query))
```

Bu cagri `app/main.py → normalize_and_embed → run_query_pipeline` zincirini calistirir. Donen `r` bir `NormalizeAndEmbedResponse`; yukarida listelenen tum alanlar icinde olur.

Ardindan `print` kisminda:

- `r.normalized_query` → normalizasyondan cikan hali
- `r.provider`, `r.model` → hangi embedding modeli kullandi
- `r.table_mode`, `r.margin`, `r.selected_tables` → margin gate karari

**Top tablolar basimi** (top-3):

```python
for t in r.top_tables[:top_k_tables]:
    marker = " *" if t.name in r.selected_tables else "  "
    print(f" {marker} {t.name:<30s} score={t.score:.4f}")
```

Seçili tablolar `*` ile isaretlenir.

**Top kolonlar basimi** — iki farkli format:

```python
if r.table_mode == "multi-table" and r.selected_tables:
    # Her secili tablo icin ayri grupla. Tablo basina per_table_k kolon.
    per_table_k = max(3, top_k_cols // max(1, len(r.selected_tables)))
    for tbl in r.selected_tables:
        tbl_cols = [c for c in r.top_columns if c.table == tbl][:per_table_k]
        ...
else:
    # Single-table: duz liste
    for c in r.top_columns[:top_k_cols]:
        ...
```

Multi-table modda kullanicinin iki tablonun da kolonlarini gormesi icin ozellikle gruplanir.

#### 3.7.4 `run_set(name)` — hazir set ile toplu test

Basitce `TEST_SETS[name]`'den soru listesini alir, her biri icin `_print_result`.

#### 3.7.5 `run_interactive()` — terminalden giris alan dongu

```python
while True:
    q = input("\nSoru> ").strip()
    if not q or q.lower() in {"exit", "quit", "q"}:
        break
    _print_result(q)
```

- Bos satir, `exit`, `quit`, `q` → cikis
- `EOFError` / `KeyboardInterrupt` (Ctrl+C) → temiz cikis

#### 3.7.6 `main()` + argparse

```python
parser.add_argument("query", nargs="*")
parser.add_argument("--set", choices=[...])
```

- `--set X` verilmis → `run_set(X)`
- Pozisyonel arg verilmis → tek soru
- Hicbiri yoksa → `run_interactive()`

#### 3.7.7 run_tests.py'nin bagli oldugu her sey

```
run_tests.py
  └─ from app.main import normalize_and_embed
       └─ from app.services.retrieval import run_query_pipeline
            ├─ from app.services.normalizasyon import normalize_query
            │    └─ from app.services.retrieval import load_schema_terms
            ├─ from app.services.retrieval import embed_text
            │    └─ sentence-transformers / hash fallback
            └─ from app.services.retrieval import
                 ├─ get_schema_item_counts
                 ├─ score_tables
                 │    └─ embed_text_local + cosine_similarity + boost'lar
                 └─ score_columns
                      └─ embed_text_local + cosine_similarity + boost'lar
  └─ from app.models import NormalizeRequest
```

Yani `run_tests.py`, tek satir `normalize_and_embed(...)` cagrisi ile **tum** normalize+embedding+retrieval+gate pipeline'ini tetiklemis oluyor.

---

### 3.8 `scripts/evaluate.py` — Gold set degerlendirici

- `data/test_soruları.json` yukler (348 etiketli soru).
- Her soruda `normalize_and_embed` cagirir, sonucu **beklenen hedef** ile karsilastirir:
  - `Table@1` : top-1 tablo dogrulugu
  - `Table@K` : top-k icinde en az biri var mi
  - `TblRecall` : beklenen tablolarin top-k icinde ne kadari var
  - `ColRecall` : beklenen (tablo, kolon) ikililerinin top-k kolon icinde ne kadari var
  - `ModeOK` : single/multi karari dogru mu
- `--sweep` argumani ile ayni turdan uretilen `top_tables`'lari birden fazla threshold icin post-hoc yeniden degerlendirir. Bu sayede ayni modeli tekrar tekrar calistirmadan threshold sweep yapar.
- Cikti: konsola tablo + `data/eval_report.json` + (isterse) kacan sorular listesi.

**Alt komutlar (ilk CLI argumani):**

- `analyze-json <dosya.json>` — `evaluate.py --output-json` ile uretilmis raporun ozet istatistikleri.
- `gold-diff` — Gold dosyada soru soru beklenen vs gelen tablo/kolon/margin (eski `gold_diff.py`).
- `custom-questions` — Gomulu ozel soru listesiyle `_generate_filters` raporu (`EVAL_SOURCE` ortam degiskeni).

---

### 3.9 `app/services/hedef_filtre_pipeline.py` — Filter + SQL + Dogrulama

Uc adim tek modulde (`app/services/hedef_filtre_pipeline.py`):

1. **`llm_filter_generate(query, use_mock=False)`** — Ollama'ya HTTP POST edip structured filter ister (`{table, column, type, operator, value}`). Ollama kapaliysa / mock moddaysa `mock_llm_filter_generate` kullanilir. `_coerce_filter_to_schema` fuzzy match ile LLM'in verdigi isimleri schema'ya sabitler (halüsinasyon koruma).
2. **`generate_sql(filter_info)`** — deterministik olarak `SELECT * FROM T WHERE C op V;` uretir. `LIKE` icin `'%...%'`, `BETWEEN` icin `BETWEEN a AND b`.
3. **`validate_and_finalize_sql(sql, filter_info)`** — `validate_sql` + `_looks_reasonable` + (opsiyonel) SQLite execution. Invalid ise `fallback_sql` dondurur.

CLI demo: `python -m app.services.hedef_filtre_pipeline --mock` → 3 ornek sorguyu uctan uca gosterir.

**Kimler import eder:** `app/main.py` (`_generate_filters`), `scripts/evaluate.py` (`custom-questions` modu), `scripts/build_finetune_dataset.py`.

---

### 3.10 `scripts/build_finetune_dataset.py` — JSONL uretici

**NL-SQL modu (varsayilan):** `python scripts/build_finetune_dataset.py --input-set ...`

- `TEST_SETS` veya holdout setinden baslangic sorgulari.
- Her sorgu icin `generate_edgecase_variants` ile typo'lu varyantlar uretir.
- Her varyanti `build_one_sql` uzerinden SQL'e cevirir:
  - Oncelik: `llm_filter_generate` → `generate_sql`
  - Basarisiz: retrieval top-1 ile basit WHERE uretip fallback
- `validate_sql` ile filtreler.
- Dedup yapar, `data/nl2sql_finetune.jsonl` dosyasina yazar.

Format: `{"prompt": "<nl soru>", "completion": "<sql>;"}`.

**`targets` alt komutu:** Varsayilan girdi `data/synthetic_questions_10k.json` (`column_questions` + `table_questions`). Chat fine-tune icin `messages` JSONL (`python scripts/build_finetune_dataset.py targets --help`). Iki ayri JSON icin `--table-json` / `--column-json`. Eski iki dosyayi tekrar uretmek: `python scripts/merge_synthetic_10k.py`.

---

### 3.11 Eski asama scriptleri

`scripts/_archive/` ve icindeki asama_1..4 dosyalari repodan kaldirildi; eski deney koduna ihtiyac varsa git gecmisine bakin.

---

## 4) Veri Akisi Ornegi (uctan uca)

Diyelim kullanici sunu yazdi:

```
Soru> bakumı yapılan varliklarimi listel
```

Ne oluyor, adim adim:

1. **`run_tests.py:_print_result`** cagirir →
   `normalize_and_embed(NormalizeRequest(query="bakumı yapılan varliklarimi listel"))`.

2. **`app/main.py:normalize_and_embed`** → `run_query_pipeline(query)`.

3. **`app/services/retrieval.py:run_query_pipeline`**:

   a. `normalize_query("bakumı yapılan varliklarimi listel")` →
      `"bakimi yapilan varliklarimi listele"`
      (TR_ASCII + typo_map: `bakumı->bakimi`, `listel->listele`).

   b. `embed_text("bakimi yapilan varliklarimi listele")` →
      `("local_model", "intfloat/multilingual-e5-small", [0.12, -0.08, ...])`.

   c. `score_tables(...)` tum 16 tabloyu skorlar. Ornek top-3:
      ```
      Bakimlar  score=1.18
      Varliklar score=0.43
      Bakimlar'dan farki = 0.75 > 0.30
      ```

   d. `decide_table_mode(top_tables, 0.30)` →
      `("single-table", 0.75, ["Bakimlar"])`.

   e. `score_columns(..., top_table_names=["Bakimlar"], top_table_name="Bakimlar")`
      kolonlari skorlar. Bakimlar'a ait kolonlar +0.12+0.22 bonus alir, top-5'e girer:
      ```
      Bakimlar.BakimTarihi       (timestamptz)
      Bakimlar.BakimTipiAdi      (text)
      Bakimlar.SonrakiBakimTarihi(timestamptz)
      ...
      ```

   f. `NormalizeAndEmbedResponse(...)` doner.

4. **`run_tests.py:_print_result`** cevap uzerinde format yapar ve terminale basar:

```
Soru        : bakumı yapılan varliklarimi listel
Normalized  : bakimi yapilan varliklarimi listele
Provider    : local_model (intfloat/multilingual-e5-small)
Mode        : single-table  (margin=0.7500, selected=Bakimlar)
Top tablolar:
  * Bakimlar      score=1.1800
    Varliklar     score=0.4300
    ...
Top kolonlar:
  - Bakimlar BakimTarihi        (timestamptz) score=0.9200
  - Bakimlar BakimTipiAdi       (text       ) score=0.8500
  ...
```

---

## 5) Cagri Grafi (kim kimi cagiriyor)

```
run_tests.py       ───┐
evaluate.py        ───┼──> app.main.normalize_and_embed ──> retrieval.run_query_pipeline
build_finetune_dataset.py ──┤                                          │
                      │                                          ├──> normalizasyon.normalize_query
                      │                                          │        └──> retrieval.load_schema_terms
                      │                                          ├──> embedding.embed_text
                      │                                          ├──> retrieval.score_tables
                      │                                          │        └──> embedding.embed_text_local
                      │                                          ├──> retrieval.decide_table_mode
                      │                                          └──> retrieval.score_columns
                      │                                                   └──> embedding.embed_text_local
                      │
                      └──> hedef_filtre_pipeline.llm_filter_generate (Ollama)
                             ├──> retrieval.score_tables  (schema map aday indirme)
                             └──> _coerce_filter_to_schema
```

Ve `hedef_filtre_pipeline.generate_sql` + `validate_and_finalize_sql` stringler uzerinde calisir; baska modul cagirmaz.

---

## 6) Sik Sorulan Sorular

**S: Neden `run_tests.py` icinde uvicorn/HTTP yok?**

Yok, cünkü `normalize_and_embed` bir Python fonksiyonu; FastAPI decorator'u onu endpoint yapar ama dogrudan da cagrilabilir. Test iceriginde HTTP katmanina gerek yok; ayni pipeline daha hizli calisir.

**S: Schema degistirince ne olur?**

`app/schema.json` degistiginde `_schema_cache_key()` degisir, cache otomatik yeniden uretilir. Elle temizlemek istenirse `app/cache/` silinebilir.

**S: `threshold=0.30` nerede kullaniliyor?**

`app/services/retrieval.py:MARGIN_GATE_THRESHOLD`. `decide_table_mode`'un default argumani. Calibration sonucu secildi (bkz. `data/EVAL_REPORT.md`).

**S: E5 modeli indirilemezse?**

`retrieval.py:_load_sentence_transformer()` model yukleyemezse `None` doner → hash fallback devreye girer (`_local_embedding`). Kalite dusuk ama sistem ayakta kalir.

**S: Boost sozluklerini nereye ekleyeyim?**

Yeni bir table synonym → `retrieval.py:HUMAN_TABLE_KEYWORDS[tablo]` setine ekle.
Yeni bir kolon synonym → `retrieval.py:HUMAN_COLUMN_KEYWORDS[(tablo, kolon)]`.
Ileride `schema.json` icine tasinacak (tech-debt).

---

## 7) Ekleme/Degisiklik Yapmak Isterken

| Ihtiyac | Dokunulacak yer |
|---|---|
| Yeni tablo eklemek | `app/schema.json` + gerekirse `retrieval.py:TABLE_HINTS` |
| Yeni typo eslemesi | `app/services/normalizasyon.py:TYPO_MAP` |
| Threshold degistirmek | `app/services/retrieval.py:MARGIN_GATE_THRESHOLD` |
| Kolon sinonimi | `retrieval.py:HUMAN_COLUMN_KEYWORDS` |
| Yeni endpoint | `app/main.py` |
| Farkli embedding modeli | `.env` icinde `LOCAL_EMBEDDING_MODEL` |
| Yeni test seti | `run_tests.py:TEST_SETS` sozlugune ekle |
| Gold set eval metrigi | `evaluate.py:evaluate()` |
