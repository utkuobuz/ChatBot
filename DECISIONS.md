# NL2SQL Ara Katman Karar Notlari

## Sorun 1: Yazim hatali kullanici sorgusunu anlama (Busra)
### Cozum yaklasimi
1. Spell correction (kutuphane/model tabanli)
2. Embedding ile normalize etme
3. LLM ara katmani (query rewrite)
4. (Opsiyonel) Speech-to-Text

### Karar
- Once spell correction uygulanacak.
- Ardindan sorgu embedding + LLM rewrite katmanina gonderilecek.

---

## Sorun 2: Dogru tabloyu bulma (retrieval optimizasyonu) (Utku + Dogukan + Busra)
### Cozum yaklasimi
1. Tablo bazli embedding olusturma
2. Kolon + tablo description embedding ekleme
3. Word-level yerine sentence-level embedding kullanma

### Parametre
- Kucuk DB: `1 tablo = 1 embedding`
- Buyuk DB: tablo embedding + kolon/aciklama embedding ayri tutulur

### Karar
- Ayirt edici ve unique description'larla embedding uretilecek.

---

## Sorun 3: Sorgu kac tabloyla ilgili?
### Cozum yaklasimi
1. Similarity score threshold (margin gate)
2. Fallback: multi-table join mode

### Parametre
- Threshold: `0.75-0.85` (ilk tahmin)
- Dusuk threshold -> recall artar (daha fazla tablo gelir)
- Yuksek threshold -> precision artar (daha az ama daha isabetli tablo gelir)

### Karar
- Margin gate kullanilacak.
- **Kalibrasyon (2026-04-21):** 348 sorudaki gold set uzerinde 0.10-0.80 sweep sonucu **threshold = 0.30** secildi. Detay: `data/EVAL_REPORT.md`.
- **Sinonim bakimi (2026-04-21):** Eski hardcoded `TABLE_HINTS`, `HUMAN_TABLE_KEYWORDS`, `COLUMN_HINTS`, `HUMAN_COLUMN_KEYWORDS` sozlukleri `schema.json` icine tasindi. Her tablo/kolon kendi `hints` (tek-kelime token overlap) ve `phrases` (substring match) alanlarini tasiyor; ayri iki alan tutularak eski kalibrasyon (bir terim iki sozlukte olursa iki boost) bire-bir korundu. Boylece domain uzmani kod acmadan sinonim ekleyebilir.

---

## Sorun 4: Dogru kolonlari secme
### Cozum yaklasimi
1. Secilen tablonun kolon embedding'leri karsilastirilir
2. Top-k kolon secilir

### Parametre
- Top-k: `3-7`
- Basit/kisa sorgu: `k=3`
- Kompleks sorgu: `k>=5`

### Karar
- Yalnizca secilen tabloya ait kolonlar degerlendirilecek.
- **Per-table quota (2026-04-21):** top-10 pencerede top-3 tablonun her biri icin en az 2 kolon garantisi eklendi. Gerekce: margin gate bazen gercek ikinci tabloyu top-3'te birakiyordu; global skor siralamasi tek bir tablonun kolonlarini domine ediyordu. Sonuc: ColRecall %75.29 -> **%77.83** (L3 +4.60). `apply_per_table_quota()` @ `app/services/retrieval.py`.

---

## Sorun 5: Kolon tipine gore filtre uretme
### Cozum yaklasimi
1. Schema metadata tutulur (`int`, `text`, `date`)
2. LLM'e structured prompt verilir

### Ornek tip-operator eslemesi
- `int` -> `=, >, <`
- `text` -> `LIKE`
- `date` -> `BETWEEN`

### Karar
- LLM, kolon tipine gore filtre uretmeli.

---

## Sorun 6: LLM secimi ve fine-tune
### Cozum yaklasimi
1. SQL generation'da guclu bir base model secimi
2. Domain'e uygun fine-tune dataset hazirlanmasi

### Dataset icerigi
- NL -> SQL pair'leri
- Ambiguous/edge-case ornekleri

### Parametre
- Minimum dataset: `10K`
- Hedef: `15K+`

### Karar
- Domain-specific fine-tune yapilacak.
- **Embedding modeli kalibrasyonu (2026-04-21):** e5-small ve e5-base karsilastirildi.
  - e5-small: ALL Table@1 **98.28%**, ColRecall **88.27%**, latency 307 ms
  - e5-base:  ALL Table@1 97.13%, ColRecall 89.22%, latency 607 ms (2x)
  - e5-base %1 ColRecall kazanci icin latency iki katina cikiyor ve L1 Table@1 -2.58 puan regrese ediyor. **e5-small'da kalindi.**

---

## Sorun 7: SQL query olusturma
### Cozum yaklasimi
1. Girdi: `(table, column, operator, value)`
2. Template-based + LLM hybrid uretim

### Karar
- Structured -> SQL generation pipeline uygulanacak.
- **Retrieval-bagli SQL uretimi (2026-04-21):** `scripts/sql_pipeline.py` icindeki `retrieval_based_filter_generate()` retrieval'in top-1 tablo+kolon ciktisini kullanir; value ve operator sorgudan regex ile cikarilir (tirnak, sayi, yil, "ustu/alti/sonra/once" ipuclari). LLM/Ollama opsiyonel, CLI bayragi `--source {retrieval|mock|llm}`. Demo: 8 sorgudan 6'sinda mukemmel SQL, 2'sinde safe fallback (reject). Tip-bazli SQL quoting var (int/float literal, text tirnakli).

---

## Sorun 8: Sonuc dogrulama
### Cozum yaklasimi
1. Query validation (syntax + execution test)
2. LLM self-check (chain-of-thought olmadan)
3. Fallback: daha basit query uretimi

### Karar
- Execution-based validation zorunlu.

---

## Sorun 9: Schema index cache invalidation (2026-04-21)
### Sorun
- Onceki cache key "v5|embedding_sig|mtime_seconds|size" idi.
- Schema.json'a yeni `hints`/`phrases` alanlari eklendikten sonra retrieval olcumleri yaniltici sekilde dustu; fresh (silinmis) cache ile ayni setup %10+ daha yuksek skor verdi.
- Sebep: Python lru_cache ile disk cache'in kombinasyonu + mtime_seconds'in gecici olarak ayni kalabilmesi stale okumalara yol aciyordu.

### Karar
- Cache key **schema.json icerik sha256 hash'i** uzerine kuruldu (`v6` prefix).
- Tek byte'lik schema degisikligi bile farkli bir key uretir, cache her zaman tutarli davranir. Maliyet: ~1 ms (schema ~30 KB).
- `warm_schema_index(force_rebuild=True)` ayrica tum lru_cache'leri siferlamek icin guncellendi.
