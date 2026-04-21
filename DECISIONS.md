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

---

## Sorun 7: SQL query olusturma
### Cozum yaklasimi
1. Girdi: `(table, column, operator, value)`
2. Template-based + LLM hybrid uretim

### Karar
- Structured -> SQL generation pipeline uygulanacak.

---

## Sorun 8: Sonuc dogrulama
### Cozum yaklasimi
1. Query validation (syntax + execution test)
2. LLM self-check (chain-of-thought olmadan)
3. Fallback: daha basit query uretimi

### Karar
- Execution-based validation zorunlu.
