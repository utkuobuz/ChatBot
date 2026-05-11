# Ozel Soru Test Raporu (LLM)

- Tarih: 2026-05-09T10:57:51
- Toplam soru: 111
- DOGRU: 63
- HATALI: 48

## Sonuclar

### 1. tapu türü mesken olanları getir
- Durum: **HATALI**
- Not: Target bos.
- Targets:
```json
[]
```

### 2. tokat niksarda bulunan varlıklarım neler
- Durum: **DOGRU**
- Not: Heuristic kontrolu gecti.
- Targets:
```json
[
  {
    "table": "Tasinmazlar",
    "column": "IlAd",
    "type": "text",
    "operator": "=",
    "value": "Tokat"
  }
]
```

### 3. erbadaki taşınmazlarımı listele
- Durum: **HATALI**
- Not: Target bos.
- Targets:
```json
[]
```

### 4. göztepede bulunan varlıklarımı getir
- Durum: **HATALI**
- Not: Target bos.
- Targets:
```json
[]
```

### 5. sancak mahaleesindeki taşınmazlarımı listele
- Durum: **HATALI**
- Not: Target bos.
- Targets:
```json
[]
```

### 6. ankarada bulunan abc mevkisindeki varlıklarım neler
- Durum: **HATALI**
- Not: Tasinmazlar.Ada beklenirdi.
- Targets:
```json
[
  {
    "table": "Tasinmazlar",
    "column": "IlAd",
    "type": "text",
    "operator": "=",
    "value": "Ankara"
  }
]
```

### 7. 10 ada da bulunan taşınmazım hangisi
- Durum: **DOGRU**
- Not: Heuristic kontrolu gecti.
- Targets:
```json
[
  {
    "table": "Tasinmazlar",
    "column": "Ada",
    "type": "text",
    "operator": "=",
    "value": "10"
  }
]
```

### 8. 20 parselde bulunan varlığımı listele
- Durum: **DOGRU**
- Not: Heuristic kontrolu gecti.
- Targets:
```json
[
  {
    "table": "Tasinmazlar",
    "column": "Parsel",
    "type": "text",
    "operator": "=",
    "value": "20"
  }
]
```

### 9. b blokta bulunan taşınmazlarım neler
- Durum: **HATALI**
- Not: Target bos.
- Targets:
```json
[]
```

### 10. balkon sayısı 2 den fazla olan varlıklarım
- Durum: **DOGRU**
- Not: Heuristic kontrolu gecti.
- Targets:
```json
[
  {
    "table": "Yapilar",
    "column": "BalkonSayisi",
    "type": "int",
    "operator": ">",
    "value": "2"
  }
]
```

### 11. 5. katta bulunan varlıklarımı listele
- Durum: **HATALI**
- Not: Target bos.
- Targets:
```json
[]
```

### 12. kullanım amacı konut olan taşınmazlarımı listele
- Durum: **HATALI**
- Not: Target bos.
- Targets:
```json
[]
```

### 13. ana taşınmaz yüz ölçümü 100mettre kareden fazla olan varlıklarımı getir
- Durum: **HATALI**
- Not: Target bos.
- Targets:
```json
[]
```

### 14. brüt metrekaresi 50 metrekareden fazla olan varlıklarımın listesi
- Durum: **DOGRU**
- Not: Heuristic kontrolu gecti.
- Targets:
```json
[
  {
    "table": "Mulkiyetler",
    "column": "HisseyeDusenMetreKare",
    "type": "float",
    "operator": ">",
    "value": "50"
  }
]
```

### 15. net metre karesi 70 metre kare ve daha fazla olan taşınmazlarımı listele
- Durum: **DOGRU**
- Not: Heuristic kontrolu gecti.
- Targets:
```json
[
  {
    "table": "Mulkiyetler",
    "column": "HisseyeDusenMetreKare",
    "type": "float",
    "operator": ">=",
    "value": "70"
  }
]
```

### 16. 1 den fazla wcsi olan yapılarımı listele
- Durum: **HATALI**
- Not: Target bos.
- Targets:
```json
[]
```

### 17. katta bulunan yapılarımı listele
- Durum: **HATALI**
- Not: Target bos.
- Targets:
```json
[]
```

### 18. Kattaki konumu ön cephe olan varlıklarımı listele
- Durum: **HATALI**
- Not: Target bos.
- Targets:
```json
[]
```

### 19. kullanım türü işyeri olan varlıklarımı listele
- Durum: **HATALI**
- Not: Target bos.
- Targets:
```json
[]
```

### 20. cephe sayısı 1 den fazla olan yapılarımı listele
- Durum: **DOGRU**
- Not: Heuristic kontrolu gecti.
- Targets:
```json
[
  {
    "table": "Yapilar",
    "column": "CepheSayisi",
    "type": "int",
    "operator": ">",
    "value": "1"
  }
]
```

### 21. güney cephe olan dairelerimi getir
- Durum: **DOGRU**
- Not: Heuristic kontrolu gecti.
- Targets:
```json
[
  {
    "table": "Yapilar",
    "column": "CepheYonu",
    "type": "text",
    "operator": "LIKE",
    "value": "%guney%"
  }
]
```

### 22. oda sayısı 2 den fazla olan dairelerimi listele
- Durum: **DOGRU**
- Not: Heuristic kontrolu gecti.
- Targets:
```json
[
  {
    "table": "Yapilar",
    "column": "OdaSayisi",
    "type": "int",
    "operator": ">",
    "value": "2"
  }
]
```

### 23. 1 den fazla mutfağı olan dairelerimi listele
- Durum: **HATALI**
- Not: Target bos.
- Targets:
```json
[]
```

### 24. kileri olan dairelerimi listele
- Durum: **HATALI**
- Not: Target bos.
- Targets:
```json
[]
```

### 25. balkon sayısı 1 den fazla olan dairelerimi listele
- Durum: **DOGRU**
- Not: Heuristic kontrolu gecti.
- Targets:
```json
[
  {
    "table": "Yapilar",
    "column": "BalkonSayisi",
    "type": "int",
    "operator": ">",
    "value": "1"
  }
]
```

### 26. yapı kalitesi orta olan varlıklarımı listele
- Durum: **DOGRU**
- Not: Heuristic kontrolu gecti.
- Targets:
```json
[
  {
    "table": "Tasinmazlar",
    "column": "IlceAd",
    "type": "text",
    "operator": "=",
    "value": "Orta"
  }
]
```

### 27. toplam kat sayısı 5 den fazla olan varlıklarımı listele
- Durum: **DOGRU**
- Not: Heuristic kontrolu gecti.
- Targets:
```json
[
  {
    "table": "Yapilar",
    "column": "BinaToplamKatSayisi",
    "type": "int",
    "operator": ">",
    "value": "5"
  }
]
```

### 28. 17 daireden fazla olan varlıklarımı listele
- Durum: **DOGRU**
- Not: Heuristic kontrolu gecti.
- Targets:
```json
[
  {
    "table": "Varliklar",
    "column": "Kod",
    "type": "text",
    "operator": "LIKE",
    "value": ">17"
  }
]
```

### 29. varlık tipi demirbaş olan varlıklarımı listele
- Durum: **HATALI**
- Not: Target bos.
- Targets:
```json
[]
```

### 30. durumu aktif varlıklarımı listele
- Durum: **HATALI**
- Not: Target bos.
- Targets:
```json
[]
```

### 31. Vergisi bu ay içinde bitecek olan varlıklarımı listele
- Durum: **DOGRU**
- Not: Heuristic kontrolu gecti.
- Targets:
```json
[
  {
    "table": "Vergiler",
    "column": "SonrakiVergiTarihi",
    "type": "timestamptz",
    "operator": "BETWEEN",
    "value": "2026-05-01 AND 2026-05-31"
  }
]
```

### 32. Vergisi önümüzdeki ay bitecek olan varlıklarımı listele
- Durum: **DOGRU**
- Not: Heuristic kontrolu gecti.
- Targets:
```json
[
  {
    "table": "Vergiler",
    "column": "SonrakiVergiTarihi",
    "type": "timestamptz",
    "operator": "BETWEEN",
    "value": "2026-06-01 AND 2026-06-30"
  }
]
```

### 33. vergi tipi mtv olan varlıklarımı listele
- Durum: **HATALI**
- Not: Target bos.
- Targets:
```json
[]
```

### 34. sonraki vergi tarihi geçmiş olan varlıklarımı listele
- Durum: **DOGRU**
- Not: Heuristic kontrolu gecti.
- Targets:
```json
[
  {
    "table": "Vergiler",
    "column": "SonrakiVergiTarihi",
    "type": "timestamptz",
    "operator": "BETWEEN",
    "value": "2026-05-09"
  }
]
```

### 35. bir yıl içinde vergisi ödenmiş varlıklarımı listele
- Durum: **DOGRU**
- Not: Heuristic kontrolu gecti.
- Targets:
```json
[
  {
    "table": "Tasinmazlar",
    "column": "IlceAd",
    "type": "text",
    "operator": "=",
    "value": "Odemis"
  },
  {
    "table": "Vergiler",
    "column": "VergiTarihi",
    "type": "timestamptz",
    "operator": "BETWEEN",
    "value": "2025-05-09 AND 2026-05-09"
  }
]
```

### 36. vergi tutarı 1000 tl ve 5000 tl arasında olan bakımlarımı getir
- Durum: **HATALI**
- Not: Target bos.
- Targets:
```json
[]
```

### 37. vergi tutarı 500 dolardan fazla olanları getir
- Durum: **DOGRU**
- Not: Heuristic kontrolu gecti.
- Targets:
```json
[
  {
    "table": "Vergiler",
    "column": "TutarUSD",
    "type": "float",
    "operator": ">",
    "value": "500"
  }
]
```

### 38. vergi tutarı 1500 eurodan az olan varlıklarımı getir
- Durum: **DOGRU**
- Not: Heuristic kontrolu gecti.
- Targets:
```json
[
  {
    "table": "Vergiler",
    "column": "TutarEUR",
    "type": "float",
    "operator": "<",
    "value": "1500"
  }
]
```

### 39. sözleşme tipi kira olan varlıklarımı listele
- Durum: **DOGRU**
- Not: Heuristic kontrolu gecti.
- Targets:
```json
[
  {
    "table": "Tasinmazlar",
    "column": "IlceAd",
    "type": "text",
    "operator": "=",
    "value": "Kiraz"
  }
]
```

### 40. sözleşme tipi inşaat sözleşmesi olan varlıklarımı getir
- Durum: **HATALI**
- Not: Target bos.
- Targets:
```json
[]
```

### 41. kontrat başlangıç tarihi 1 ay önce olanları getir
- Durum: **DOGRU**
- Not: Heuristic kontrolu gecti.
- Targets:
```json
[
  {
    "table": "Sozlesmeler",
    "column": "BaslangicTarihi",
    "type": "timestamptz",
    "operator": "BETWEEN",
    "value": "BUGUN - INTERVAL '1 MONTH' AND BUGUN"
  }
]
```

### 42. abc isimli varlığımın sözleşmesi ne zaman imzalandı
- Durum: **DOGRU**
- Not: Heuristic kontrolu gecti.
- Targets:
```json
[
  {
    "table": "Sozlesmeler",
    "column": "BaslangicTarihi",
    "type": "timestamptz",
    "operator": "=",
    "value": "'abc'::text"
  }
]
```

### 43. sözleşme bitiş günü bu ay dolacak varlıklarım neler
- Durum: **DOGRU**
- Not: Heuristic kontrolu gecti.
- Targets:
```json
[
  {
    "table": "Sozlesmeler",
    "column": "BitisTarihi",
    "type": "timestamptz",
    "operator": "BETWEEN",
    "value": "2026-05-01 AND 2026-05-31"
  }
]
```

### 44. süresi dolmuş sözleşmelerimi listele
- Durum: **DOGRU**
- Not: Heuristic kontrolu gecti.
- Targets:
```json
[
  {
    "table": "Sozlesmeler",
    "column": "BitisTarihi",
    "type": "timestamptz",
    "operator": "BETWEEN",
    "value": "2026-05-09"
  }
]
```

### 45. cba kurumuyla olan anlaşmalarımı listele
- Durum: **DOGRU**
- Not: Heuristic kontrolu gecti.
- Targets:
```json
[
  {
    "table": "Tasinmazlar",
    "column": "IlceAd",
    "type": "text",
    "operator": "=",
    "value": "Ula"
  }
]
```

### 46. sözleşme tutarı 1000 tl ve 5000 tl arasında olan sözleşmelerimi getir
- Durum: **HATALI**
- Not: Target bos.
- Targets:
```json
[]
```

### 47. sözleşme tutarı 500 dolardan fazla olanları getir
- Durum: **DOGRU**
- Not: Heuristic kontrolu gecti.
- Targets:
```json
[
  {
    "table": "Sozlesmeler",
    "column": "TutarUSD",
    "type": "float",
    "operator": ">",
    "value": "500"
  }
]
```

### 48. ssözleşme tutarı 1500 eurodan az olan varlıklarımı getir
- Durum: **DOGRU**
- Not: Heuristic kontrolu gecti.
- Targets:
```json
[
  {
    "table": "Sozlesmeler",
    "column": "TutarEUR",
    "type": "float",
    "operator": "<",
    "value": "1500"
  }
]
```

### 49. Sigortası bu ay içinde bitecek olan varlıklarımı listele
- Durum: **DOGRU**
- Not: Heuristic kontrolu gecti.
- Targets:
```json
[
  {
    "table": "Sigortalar",
    "column": "BitisTarihi",
    "type": "timestamptz",
    "operator": "BETWEEN",
    "value": "2026-05-01 AND 2026-05-31"
  }
]
```

### 50. Sigortası önümüzdeki ay bitecek olan varlıklarımı listele
- Durum: **DOGRU**
- Not: Heuristic kontrolu gecti.
- Targets:
```json
[
  {
    "table": "Sigortalar",
    "column": "BitisTarihi",
    "type": "timestamptz",
    "operator": "BETWEEN",
    "value": "2026-06-01 AND 2026-06-30"
  }
]
```

### 51. sigorta tipi yangın olan varlıklarımı listele
- Durum: **HATALI**
- Not: Target bos.
- Targets:
```json
[]
```

### 52. sonraki sigorta tarihi geçmiş olan varlıklarımı listele
- Durum: **DOGRU**
- Not: Heuristic kontrolu gecti.
- Targets:
```json
[
  {
    "table": "Sigortalar",
    "column": "BitisTarihi",
    "type": "timestamptz",
    "operator": "BETWEEN",
    "value": "2026-05-09"
  }
]
```

### 53. bir yıl içinde sigortası yapılmış varlıklarımı listele
- Durum: **DOGRU**
- Not: Heuristic kontrolu gecti.
- Targets:
```json
[
  {
    "table": "Sigortalar",
    "column": "BaslangicTarihi",
    "type": "timestamptz",
    "operator": "BETWEEN",
    "value": "2025-05-09 AND 2026-05-09"
  }
]
```

### 54. sigorta firması APC olan varlıklarımı listele
- Durum: **HATALI**
- Not: Target bos.
- Targets:
```json
[]
```

### 55. sigorta tutarı 1000 tl ve 5000 tl arasında olan bakımlarımı getir
- Durum: **HATALI**
- Not: Target bos.
- Targets:
```json
[]
```

### 56. sigorta tutarı 500 dolardan fazla olanları getir
- Durum: **DOGRU**
- Not: Heuristic kontrolu gecti.
- Targets:
```json
[
  {
    "table": "Sigortalar",
    "column": "TutarUSD",
    "type": "float",
    "operator": ">",
    "value": "500"
  }
]
```

### 57. sigorta tutarı 1500 eurodan az olan varlıklarımı getir
- Durum: **DOGRU**
- Not: Heuristic kontrolu gecti.
- Targets:
```json
[
  {
    "table": "Sigortalar",
    "column": "TutarEUR",
    "type": "float",
    "operator": "<",
    "value": "1500"
  }
]
```

### 58. Bakımları bu ay içinde bitecek olan varlıklarımı listele
- Durum: **DOGRU**
- Not: Heuristic kontrolu gecti.
- Targets:
```json
[
  {
    "table": "Bakimlar",
    "column": "SonrakiBakimTarihi",
    "type": "timestamptz",
    "operator": "BETWEEN",
    "value": "2026-05-01 AND 2026-05-31"
  }
]
```

### 59. Bakımları önümüzdeki ay bitecek olan varlıklarımı listele
- Durum: **DOGRU**
- Not: Heuristic kontrolu gecti.
- Targets:
```json
[
  {
    "table": "Bakimlar",
    "column": "SonrakiBakimTarihi",
    "type": "timestamptz",
    "operator": "BETWEEN",
    "value": "2026-06-01 AND 2026-06-30"
  }
]
```

### 60. bakım tipi yıllık bakım olan bakımlarımı listele
- Durum: **DOGRU**
- Not: Heuristic kontrolu gecti.
- Targets:
```json
[
  {
    "table": "Bakimlar",
    "column": "BakimTipiAdi",
    "type": "text",
    "operator": "=",
    "value": "yillik"
  }
]
```

### 61. sonraki bakım tarihi geçmiş olan varlıklarımı listele
- Durum: **DOGRU**
- Not: Heuristic kontrolu gecti.
- Targets:
```json
[
  {
    "table": "Bakimlar",
    "column": "SonrakiBakimTarihi",
    "type": "timestamptz",
    "operator": "BETWEEN",
    "value": "2026-05-09"
  }
]
```

### 62. bir yıl içinde bakım yapılmış varlıklarımı listele
- Durum: **DOGRU**
- Not: Heuristic kontrolu gecti.
- Targets:
```json
[
  {
    "table": "Bakimlar",
    "column": "BakimTarihi",
    "type": "timestamptz",
    "operator": "BETWEEN",
    "value": "2025-05-09 AND 2026-05-09"
  }
]
```

### 63. bakım firması beko olan varlıklarımı listele
- Durum: **DOGRU**
- Not: Heuristic kontrolu gecti.
- Targets:
```json
[
  {
    "table": "Bakimlar",
    "column": "BakimFirmasi",
    "type": "text",
    "operator": "=",
    "value": "'beko'"
  }
]
```

### 64. bakım tutarı 1000 tl ve 5000 tl arasında olan bakımlarımı getir
- Durum: **HATALI**
- Not: Target bos.
- Targets:
```json
[]
```

### 65. bakım tutarı 500 dolardan fazla olanları getir
- Durum: **DOGRU**
- Not: Heuristic kontrolu gecti.
- Targets:
```json
[
  {
    "table": "Bakimlar",
    "column": "TutarUSD",
    "type": "float",
    "operator": ">",
    "value": "500"
  }
]
```

### 66. bakım tutarı 1500 eurodan az olan varlıklarımı getir
- Durum: **DOGRU**
- Not: Heuristic kontrolu gecti.
- Targets:
```json
[
  {
    "table": "Bakimlar",
    "column": "TutarEUR",
    "type": "float",
    "operator": "<",
    "value": "1500"
  }
]
```

### 67. değerlemesi 1000 tl yi aşan rapor tutarlarımı listele
- Durum: **DOGRU**
- Not: Heuristic kontrolu gecti.
- Targets:
```json
[
  {
    "table": "Bakimlar",
    "column": "TutarTL",
    "type": "float",
    "operator": ">",
    "value": "1000"
  }
]
```

### 68. değerlemesi 9000 Euro altında olanları listele
- Durum: **DOGRU**
- Not: Heuristic kontrolu gecti.
- Targets:
```json
[
  {
    "table": "Tasinmazlar",
    "column": "IlceAd",
    "type": "text",
    "operator": "=",
    "value": "Altindag"
  }
]
```

### 69. değerlesi 3000 dolar ve 5000 dolar arası olanları getir
- Durum: **HATALI**
- Not: Target bos.
- Targets:
```json
[]
```

### 70. rapor tarihi 2017 den önce olmuş değerlemeleri listele
- Durum: **HATALI**
- Not: Target bos.
- Targets:
```json
[]
```

### 71. rapor tarihi 2006 dan sonra olmuş değerlemeleri listele
- Durum: **HATALI**
- Not: Target bos.
- Targets:
```json
[]
```

### 72. satılabilirlik türü satışı zor olan raporlarımı listele
- Durum: **HATALI**
- Not: Target bos.
- Targets:
```json
[]
```

### 73. satılabilirlik türü satılabilir olan raporlarımı listele
- Durum: **HATALI**
- Not: Target bos.
- Targets:
```json
[]
```

### 74. beyan dönemi 20025-2026 olan beyannamemi getir
- Durum: **HATALI**
- Not: Target bos.
- Targets:
```json
[]
```

### 75. garanti tutarı 1000 ve 5000 arasında olan bakımlarımı getir
- Durum: **HATALI**
- Not: Target bos.
- Targets:
```json
[]
```

### 76. garanti tutarı 500 dolardan fazla olanları getir
- Durum: **DOGRU**
- Not: Heuristic kontrolu gecti.
- Targets:
```json
[
  {
    "table": "Garantiler",
    "column": "BitisTarihi",
    "type": "timestamptz",
    "operator": ">",
    "value": "500.0"
  }
]
```

### 77. garanti tutarı 1500 eurodan az olan varlıklarımı getir
- Durum: **DOGRU**
- Not: Heuristic kontrolu gecti.
- Targets:
```json
[
  {
    "table": "Garantiler",
    "column": "BaslangicTarihi",
    "type": "timestamptz",
    "operator": "BETWEEN",
    "value": "BUGUN AND '2099-12-31'"
  }
]
```

### 78. garanti tipi genişletilmiş garanti olanları getir
- Durum: **HATALI**
- Not: Target bos.
- Targets:
```json
[]
```

### 79. garantileri bu ay içinde bitecek olan varlıklarımı listele
- Durum: **DOGRU**
- Not: Heuristic kontrolu gecti.
- Targets:
```json
[
  {
    "table": "Garantiler",
    "column": "BitisTarihi",
    "type": "timestamptz",
    "operator": "BETWEEN",
    "value": "2026-05-01 AND 2026-05-31"
  }
]
```

### 80. garantileri önümüzdeki ay bitecek olan varlıklarımı listele
- Durum: **DOGRU**
- Not: Heuristic kontrolu gecti.
- Targets:
```json
[
  {
    "table": "Garantiler",
    "column": "BitisTarihi",
    "type": "timestamptz",
    "operator": "BETWEEN",
    "value": "2026-06-01 AND 2026-06-30"
  }
]
```

### 81. garatinti tipi yıllık bakım olan bakımlarımı listele
- Durum: **HATALI**
- Not: Target bos.
- Targets:
```json
[]
```

### 82. garanti süresi bitmiş olan varlıklarımı listele
- Durum: **HATALI**
- Not: Target bos.
- Targets:
```json
[]
```

### 83. bir yıl içinde garanti yapılmış varlıklarımı listele
- Durum: **DOGRU**
- Not: Heuristic kontrolu gecti.
- Targets:
```json
[
  {
    "table": "Garantiler",
    "column": "BaslangicTarihi",
    "type": "timestamptz",
    "operator": "BETWEEN",
    "value": "2025-05-09 AND 2026-05-09"
  }
]
```

### 84. garanti firması samsung olan varlıklarımı listele
- Durum: **DOGRU**
- Not: Heuristic kontrolu gecti.
- Targets:
```json
[
  {
    "table": "Tasinmazlar",
    "column": "IlAd",
    "type": "text",
    "operator": "=",
    "value": "Samsun"
  }
]
```

### 85. garantisi bitmiş varlıklarımı listele
- Durum: **HATALI**
- Not: Target bos.
- Targets:
```json
[]
```

### 86. garantisi önümüzdeki ay bitecek varlıklarımı listele
- Durum: **DOGRU**
- Not: Heuristic kontrolu gecti.
- Targets:
```json
[
  {
    "table": "Garantiler",
    "column": "BitisTarihi",
    "type": "timestamptz",
    "operator": "BETWEEN",
    "value": "2026-06-01 AND 2026-06-30"
  }
]
```

### 87. garantisi geçmiş ay bitmiş olan varlıklarımı listele
- Durum: **DOGRU**
- Not: Heuristic kontrolu gecti.
- Targets:
```json
[
  {
    "table": "Garantiler",
    "column": "BitisTarihi",
    "type": "timestamptz",
    "operator": "BETWEEN",
    "value": "2026-04-01 AND 2026-04-30"
  }
]
```

### 88. gider tutarı 1000 ve 5000 arasında olan giderlerimi getir
- Durum: **HATALI**
- Not: Target bos.
- Targets:
```json
[]
```

### 89. gider tutarı 500 dolardan fazla olanları getir
- Durum: **DOGRU**
- Not: Heuristic kontrolu gecti.
- Targets:
```json
[
  {
    "table": "Giderler",
    "column": "TutarUSD",
    "type": "float",
    "operator": ">",
    "value": "500"
  }
]
```

### 90. gider tutarı 1500 eurodan az olan varlıklarımı getir
- Durum: **DOGRU**
- Not: Heuristic kontrolu gecti.
- Targets:
```json
[
  {
    "table": "Bakimlar",
    "column": "TutarTL",
    "type": "float",
    "operator": "<",
    "value": "1500"
  }
]
```

### 91. gider tipi resmi kurum olanları getir
- Durum: **DOGRU**
- Not: Heuristic kontrolu gecti.
- Targets:
```json
[
  {
    "table": "Giderler",
    "column": "GiderTipiAdi",
    "type": "text",
    "operator": "LIKE",
    "value": "%resmi kurum%"
  }
]
```

### 92. yapı nizamı bitişik olan imarlarımı getir
- Durum: **HATALI**
- Not: Target bos.
- Targets:
```json
[]
```

### 93. toplam alanı 120 metrekare olan imarımı getir
- Durum: **HATALI**
- Not: Target bos.
- Targets:
```json
[]
```

### 94. toplam alanı 1000 dönümden fazla olan imarlı arsamı getir
- Durum: **DOGRU**
- Not: Heuristic kontrolu gecti.
- Targets:
```json
[
  {
    "table": "EmlakBeyan",
    "column": "AsgariToplamEmlakBeyanDegeri",
    "type": "float",
    "operator": ">",
    "value": "1000"
  }
]
```

### 95. toplam alanı 1000 dönümden az olan imarlarımı getir
- Durum: **DOGRU**
- Not: Heuristic kontrolu gecti.
- Targets:
```json
[
  {
    "table": "EmlakBeyan",
    "column": "AsgariToplamEmlakBeyanDegeri",
    "type": "float",
    "operator": ">=",
    "value": "1000"
  }
]
```

### 96. bina derinliği 10 metreden fazla olan yerlerimi getir
- Durum: **DOGRU**
- Not: Heuristic kontrolu gecti.
- Targets:
```json
[
  {
    "table": "Yapilar",
    "column": "BinaTicariAdedi",
    "type": "int",
    "operator": ">",
    "value": "10"
  }
]
```

### 97. mülkiyetimin terkin günü nedir
- Durum: **HATALI**
- Not: Target bos.
- Targets:
```json
[]
```

### 98. mülkiyetimin son terkin günü nedir
- Durum: **HATALI**
- Not: Target bos.
- Targets:
```json
[]
```

### 99. mülkiyetimin sonlanma sebebi nedir
- Durum: **HATALI**
- Not: Target bos.
- Targets:
```json
[]
```

### 100. mülkiyeti Büşra olan varlıkları getir
- Durum: **HATALI**
- Not: Target bos.
- Targets:
```json
[]
```

### 101. hisse tipi müşterek olanları getir
- Durum: **DOGRU**
- Not: Heuristic kontrolu gecti.
- Targets:
```json
[
  {
    "table": "Tasinmazlar",
    "column": "IlAd",
    "type": "text",
    "operator": "=",
    "value": "Mus"
  }
]
```

### 102. Terkin sebebi miras olanları getir
- Durum: **HATALI**
- Not: Target bos.
- Targets:
```json
[]
```

### 103. 06dt0724 plakalı aracımın sasi numarasını getir
- Durum: **HATALI**
- Not: Ruhsatlar.Plaka beklenirdi.
- Targets:
```json
[
  {
    "table": "Ruhsatlar",
    "column": "SasiNo",
    "type": "text",
    "operator": "=",
    "value": "'06dt0724'"
  }
]
```

### 104. 06dt0724 plakalı aracımın tescil tarihini getir
- Durum: **DOGRU**
- Not: Heuristic kontrolu gecti.
- Targets:
```json
[
  {
    "table": "Ruhsatlar",
    "column": "Plaka",
    "type": "text",
    "operator": "=",
    "value": "06DT0724"
  },
  {
    "table": "Ruhsatlar",
    "column": "TescilTarihi",
    "operator": "=",
    "value": "",
    "type": "timestamptz"
  }
]
```

### 105. muayene geçerlilik tarihi geçmiş olan araçlarımı getir
- Durum: **DOGRU**
- Not: Heuristic kontrolu gecti.
- Targets:
```json
[
  {
    "table": "Ruhsatlar",
    "column": "MuayeneGecerlilikTarihi",
    "operator": "<=",
    "value": "2026-05-09",
    "type": "timestamptz"
  }
]
```

### 106. model yılı 2000 üstü olan araçlarımı getir
- Durum: **DOGRU**
- Not: Heuristic kontrolu gecti.
- Targets:
```json
[
  {
    "table": "Ruhsatlar",
    "column": "ModelYili",
    "type": "int",
    "operator": ">",
    "value": "2000"
  }
]
```

### 107. markası ford olan araçlarımı listele
- Durum: **HATALI**
- Not: Target bos.
- Targets:
```json
[]
```

### 108. 34abc456 plakalı aracımın giderlerini ve bakımlarını getir
- Durum: **DOGRU**
- Not: Heuristic kontrolu gecti.
- Targets:
```json
[
  {
    "table": "Ruhsatlar",
    "column": "Plaka",
    "type": "text",
    "operator": "=",
    "value": "34ABC456"
  }
]
```

### 109. ankaradaki 3 balkondan fazla olan taşınmazlarımı listele
- Durum: **HATALI**
- Not: Tasinmazlar.Ada beklenirdi.
- Targets:
```json
[
  {
    "table": "Tasinmazlar",
    "column": "IlAd",
    "type": "text",
    "operator": "=",
    "value": "Ankara"
  },
  {
    "table": "Yapilar",
    "column": "BalkonSayisi",
    "type": "int",
    "operator": ">",
    "value": "3"
  }
]
```

### 110. yozgatta 10 ada 20 parsel olan arsamı getir
- Durum: **DOGRU**
- Not: Heuristic kontrolu gecti.
- Targets:
```json
[
  {
    "table": "Tasinmazlar",
    "column": "Ada",
    "type": "text",
    "operator": "=",
    "value": "10"
  },
  {
    "table": "Tasinmazlar",
    "column": "Parsel",
    "type": "text",
    "operator": "=",
    "value": "20"
  },
  {
    "table": "Tasinmazlar",
    "column": "IlAd",
    "type": "text",
    "operator": "=",
    "value": "Yozgat"
  }
]
```

### 111. bakımı ve garantisi gelecek ay bitecek olan varlıklarımı getir
- Durum: **HATALI**
- Not: Target bos.
- Targets:
```json
[]
```
