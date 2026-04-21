# Gold Set Degerlendirme Raporu

**Tarih:** 2026-04-21
**Gold set:** `data/test_soruları.json` (348 soru: 116 L1 + 116 L2 + 116 L3)
**Model:** `intfloat/multilingual-e5-small`
**Script:** `scripts/evaluate.py`

---

## 1) Genel Metrikler

| Level | N | Table@1 | Table@K | TblRecall | ColRecall | ModeOK | Lat (ms) |
|---|---|---|---|---|---|---|---|
| L1 | 116 | 78.45% | 82.76% | 82.76% | 81.03% | 6.03%  | 156 |
| L2 | 116 | 89.66% | 100.00% | 81.03% | 74.14% | 97.41% | 103 |
| L3 | 116 | 92.24% | 100.00% | 78.16% | 70.69% | 99.14% | 118 |
| **ALL** | **348** | **86.78%** | **94.25%** | **80.65%** | **75.29%** | **67.53%** | **126** |

Terimler:

- **Table@1**: en az bir beklenen tablo top-1 ise +1.
- **Table@K (K=3)**: beklenen tablolardan en az biri top-3 icinde.
- **TblRecall**: beklenen tablolarin top-3 icinde ne kadari dondu (0-1 ortalama).
- **ColRecall**: beklenen (tablo, kolon) ikililerinin top-10 icinde ne kadari dondu.
- **ModeOK**: pipeline'in single/multi-table karari beklenenle eslesiyor mu.

---

## 2) Threshold Sweep (Margin Gate)

`ModeOK` metriginin farkli esik degerlerine duyarliligi:

| Level | 0.10 | 0.20 | **0.30** | 0.40 | 0.50 | 0.65 | 0.80 |
|---|---|---|---|---|---|---|---|
| L1 | 82.76 | 67.24 | **50.86** | 30.17 | 17.24 | 6.03 | 0.86 |
| L2 | 28.45 | 56.90 | **73.28** | 81.90 | 88.79 | 97.41 | 100.00 |
| L3 | 34.48 | 63.79 | **81.90** | 91.38 | 96.55 | 99.14 | 99.14 |
| **ALL** | 48.56 | 62.64 | **68.68** | 67.82 | 67.53 | 67.53 | 66.67 |

**Secim: threshold = 0.30** — overall ModeOK maksimum. Onceki 0.65 deger L1'de cok katiydi (her sorgu multi-table).

Not: Bu optimum "overall maximum" kriterine gore. Eger L1 icin daha toleransli bir pipeline istenirse 0.10 yapilip kolon eleme asamasinda filtreleme yapilabilir.

---

## 3) Zayif Noktalar (Ornek Kaciiilar)

### L1 (22 kacis)

Single-target sorularin kucuk bir kisminda Top-1 yanlis tabloyu veriyor:

- "Satis durumu 'Satisi Guc' olarak isaretlenmis mulkleri listeler misin?"
  - Beklenen: `Degerlemeler.SatilabilirlikTuruAdi`
  - Gelen: Top-1 `Tasinmazlar` (Degerlemeler Top-3'te bile degil)
- "Odemesi 'Merkez Kasa'dan yapilan masraflari bul."
  - Beklenen: `Giderler.OdemeYeri`
  - Top-1 dogru (Giderler) ama kolonlar icinde `OdemeYeri` yok (Yapilar kolonlari kapladi).

### L2 (59 kacis)

Ikili tablo sorularinda tipik problem: **ikinci tablonun kolonlari Top-10'dan disari dusuyor**.

- "Son bir ay icinde bakima giren varliklarin mulkiyetlerindeki hisse pay oranlarini getir."
  - Beklenen: Bakimlar.BakimTarihi + Mulkiyetler.HissePay
  - Gelen pairs: Mulkiyetler tum kolonlari dolmus, Bakimlar.BakimTarihi yok
- "Bakim faturasi 10.000 TL'yi gecen binalarin insaat ruhsat tarihlerini gormek istiyorum."
  - Beklenen: Bakimlar.TutarTL + Yapilar.BinaRuhsatTarihi
  - Top-K'da Yapilar Top-3'e girmemis (EmlakBeyan, Giderler yerine)

### L3 (92 kacis)

Uclu sorularda kolonlarin Top-10'a sigmasi zorlasiyor; 3 tablodan 1'i sahiplenmeyebiliyor.

---

## 4) Gozlemler ve Oneriler

### Guclu yanlar
- **Table@K = %94.25**: retrieval tablo duzeyinde cok saglam; beklenen tablolar hemen hemen her zaman Top-3'e giriyor.
- Latency makul (~125 ms).

### Zayif yanlar
- **ColRecall %75**: kolon sectiriminde iyilestirme gerekli. Sebepleri:
  1. Multi-table sorularda `top_k_columns=10` darboazi; 3 tablodan 3-4'er kolon dondurmek istiyoruz ama dagilim dengesiz.
  2. Bazi kolonlar semantic olarak benzer ("TutarTL" birden fazla tabloda var); ayrim zayif.
- **Table@1 %86.78**: multi-table sorgularda "ana tablo" karari bazen yanlis tabloya donuyor. Pipeline zaten multi-table karari verdiginde top-1'e fazla guvenmiyoruz; bu beklenen bir durum.

### Yapilacaklar

1. **Threshold guncelle**: 0.65 -> 0.30. (`app/services/sorgu_hatti.py`)
2. **Kolon secimi stratejisi**: multi-table icin "her secili tablo icin top-k" garantile (orn. her tablo icin >=3 kolon).
3. **Sinonim sozlukleri** (`TABLE_HINTS`, `HUMAN_TABLE_KEYWORDS` vs.) schema.json icine tasiyarak bakimi kolaylastir.
4. **L1 yanlislari** icin sinonim eklemeleri: "satilabilirlik", "odeme yeri", "kasa" vb. anahtar kelimeleri ilgili tablolara bagla.

---

## 5) Reproduce Etme

```powershell
python scripts\evaluate.py --output-json data\eval_report.json
```

Sadece belirli bir seviye:

```powershell
python scripts\evaluate.py --level 2 --show-misses 10
```

Farkli top-k:

```powershell
python scripts\evaluate.py --top-k-columns 20
```
