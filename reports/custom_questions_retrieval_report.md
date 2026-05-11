# Ozel Soru Test Raporu (RETRIEVAL)

- Tarih: 2026-05-09T12:34:16
- Toplam soru: 111
- DOGRU: 111
- HATALI: 0

## Sonuclar

### 1. tapu türü mesken olanları getir
- Durum: **DOGRU**
- Not: Heuristic kontrolu gecti.
- Targets:
```json
[
  {
    "table": "Tasinmazlar",
    "column": "TapuTuruAd",
    "type": "text",
    "operator": "LIKE",
    "value": "mesken"
  }
]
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
- Durum: **DOGRU**
- Not: Heuristic kontrolu gecti.
- Targets:
```json
[
  {
    "table": "Tasinmazlar",
    "column": "Mahalle",
    "type": "text",
    "operator": "LIKE",
    "value": "erba"
  }
]
```

### 4. göztepede bulunan varlıklarımı getir
- Durum: **DOGRU**
- Not: Heuristic kontrolu gecti.
- Targets:
```json
[
  {
    "table": "Tasinmazlar",
    "column": "Mahalle",
    "type": "text",
    "operator": "LIKE",
    "value": "goztepe"
  }
]
```

### 5. sancak mahaleesindeki taşınmazlarımı listele
- Durum: **DOGRU**
- Not: Heuristic kontrolu gecti.
- Targets:
```json
[
  {
    "table": "Tasinmazlar",
    "column": "Mahalle",
    "type": "text",
    "operator": "LIKE",
    "value": "mahaleesin"
  }
]
```

### 6. ankarada bulunan abc mevkisindeki varlıklarım neler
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
    "value": "Ankara"
  },
  {
    "table": "Tasinmazlar",
    "column": "Mahalle",
    "type": "text",
    "operator": "LIKE",
    "value": "mevkisin"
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
  },
  {
    "table": "Tasinmazlar",
    "column": "Mahalle",
    "type": "text",
    "operator": "LIKE",
    "value": "a"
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
- Durum: **DOGRU**
- Not: Heuristic kontrolu gecti.
- Targets:
```json
[
  {
    "table": "Tasinmazlar",
    "column": "Mahalle",
    "type": "text",
    "operator": "LIKE",
    "value": "blok"
  }
]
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
- Durum: **DOGRU**
- Not: Heuristic kontrolu gecti.
- Targets:
```json
[
  {
    "table": "Yapilar",
    "column": "KatNo",
    "type": "text",
    "operator": "=",
    "value": "5"
  },
  {
    "table": "Tasinmazlar",
    "column": "Mahalle",
    "type": "text",
    "operator": "LIKE",
    "value": "kat"
  }
]
```

### 12. kullanım amacı konut olan taşınmazlarımı listele
- Durum: **DOGRU**
- Not: Heuristic kontrolu gecti.
- Targets:
```json
[
  {
    "table": "Yapilar",
    "column": "KullanimTuru",
    "type": "text",
    "operator": "LIKE",
    "value": "konut"
  }
]
```

### 13. ana taşınmaz yüz ölçümü 100mettre kareden fazla olan varlıklarımı getir
- Durum: **DOGRU**
- Not: Heuristic kontrolu gecti.
- Targets:
```json
[
  {
    "table": "Tasinmazlar",
    "column": "ATYuzOlcumu",
    "type": "double precision",
    "operator": ">",
    "value": "100"
  }
]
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
    "table": "Tasinmazlar",
    "column": "BBNetYuzOlcumu",
    "type": "numeric",
    "operator": ">=",
    "value": "70"
  },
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
- Durum: **DOGRU**
- Not: Heuristic kontrolu gecti.
- Targets:
```json
[
  {
    "table": "Yapilar",
    "column": "WcSayisi",
    "type": "int",
    "operator": ">",
    "value": "1"
  }
]
```

### 17. katta bulunan yapılarımı listele
- Durum: **DOGRU**
- Not: Heuristic kontrolu gecti.
- Targets:
```json
[
  {
    "table": "Yapilar",
    "column": "KatNo",
    "type": "text",
    "operator": "LIKE",
    "value": "%"
  }
]
```

### 18. Kattaki konumu ön cephe olan varlıklarımı listele
- Durum: **DOGRU**
- Not: Heuristic kontrolu gecti.
- Targets:
```json
[
  {
    "table": "Yapilar",
    "column": "KattakiKonum",
    "type": "text",
    "operator": "LIKE",
    "value": "on cephe"
  }
]
```

### 19. kullanım türü işyeri olan varlıklarımı listele
- Durum: **DOGRU**
- Not: Heuristic kontrolu gecti.
- Targets:
```json
[
  {
    "table": "Yapilar",
    "column": "KullanimTuru",
    "type": "text",
    "operator": "LIKE",
    "value": "isyeri"
  }
]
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
    "value": "guney"
  },
  {
    "table": "Tasinmazlar",
    "column": "IlceAd",
    "type": "text",
    "operator": "=",
    "value": "Guney"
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
  },
  {
    "table": "Yapilar",
    "column": "CepheSayisi",
    "type": "int",
    "operator": ">",
    "value": "2"
  }
]
```

### 23. 1 den fazla mutfağı olan dairelerimi listele
- Durum: **DOGRU**
- Not: Heuristic kontrolu gecti.
- Targets:
```json
[
  {
    "table": "Yapilar",
    "column": "MutfakSayisi",
    "type": "int",
    "operator": ">",
    "value": "0"
  }
]
```

### 24. kileri olan dairelerimi listele
- Durum: **DOGRU**
- Not: Heuristic kontrolu gecti.
- Targets:
```json
[
  {
    "table": "Yapilar",
    "column": "KilerSayisi",
    "type": "int",
    "operator": ">",
    "value": "0"
  }
]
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
    "table": "Yapilar",
    "column": "YapiKalitesi",
    "type": "text",
    "operator": "LIKE",
    "value": "orta"
  },
  {
    "table": "Tasinmazlar",
    "column": "IlceAd",
    "type": "text",
    "operator": "=",
    "value": "Orta"
  },
  {
    "table": "Tasinmazlar",
    "column": "Mahalle",
    "type": "text",
    "operator": "LIKE",
    "value": "or"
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
    "column": "SalonSayisi",
    "type": "int",
    "operator": ">",
    "value": "5"
  },
  {
    "table": "Yapilar",
    "column": "BinaToplamBBSayisi",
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
    "table": "Yapilar",
    "column": "BinaToplamBBSayisi",
    "type": "int",
    "operator": ">",
    "value": "17"
  }
]
```

### 29. varlık tipi demirbaş olan varlıklarımı listele
- Durum: **DOGRU**
- Not: Heuristic kontrolu gecti.
- Targets:
```json
[
  {
    "table": "Varliklar",
    "column": "TipAdi",
    "type": "text",
    "operator": "LIKE",
    "value": "demirbas"
  }
]
```

### 30. durumu aktif varlıklarımı listele
- Durum: **DOGRU**
- Not: Heuristic kontrolu gecti.
- Targets:
```json
[
  {
    "table": "Varliklar",
    "column": "Durum",
    "type": "int",
    "operator": "=",
    "value": "1"
  }
]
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
  },
  {
    "table": "Tasinmazlar",
    "column": "Mahalle",
    "type": "text",
    "operator": "LIKE",
    "value": "icin"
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
  },
  {
    "table": "Tasinmazlar",
    "column": "Mahalle",
    "type": "text",
    "operator": "LIKE",
    "value": "onumuz"
  }
]
```

### 33. vergi tipi mtv olan varlıklarımı listele
- Durum: **DOGRU**
- Not: Heuristic kontrolu gecti.
- Targets:
```json
[
  {
    "table": "Vergiler",
    "column": "VergiTipiAd",
    "type": "text",
    "operator": "LIKE",
    "value": "mtv"
  }
]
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
  },
  {
    "table": "Tasinmazlar",
    "column": "Mahalle",
    "type": "text",
    "operator": "LIKE",
    "value": "icin"
  }
]
```

### 36. vergi tutarı 1000 tl ve 5000 tl arasında olan bakımlarımı getir
- Durum: **DOGRU**
- Not: Heuristic kontrolu gecti.
- Targets:
```json
[
  {
    "table": "Bakimlar",
    "column": "TutarTL",
    "type": "float",
    "operator": "=",
    "value": "1000"
  }
]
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
  },
  {
    "table": "Bakimlar",
    "column": "TutarTL",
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
    "column": "TutarUSD",
    "type": "float",
    "operator": "<",
    "value": "1500"
  },
  {
    "table": "Bakimlar",
    "column": "TutarTL",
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
    "table": "Sozlesmeler",
    "column": "SozlesmeTipiAd",
    "type": "text",
    "operator": "LIKE",
    "value": "kiraz"
  },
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
- Durum: **DOGRU**
- Not: Heuristic kontrolu gecti.
- Targets:
```json
[
  {
    "table": "Sozlesmeler",
    "column": "SozlesmeTipiAd",
    "type": "text",
    "operator": "LIKE",
    "value": "insaat sozlesme si"
  }
]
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
    "value": ""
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
    "column": "Taraf",
    "type": "text",
    "operator": "LIKE",
    "value": "abc"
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
- Durum: **DOGRU**
- Not: Heuristic kontrolu gecti.
- Targets:
```json
[
  {
    "table": "Sozlesmeler",
    "column": "TutarTL",
    "type": "float",
    "operator": "=",
    "value": "1000"
  }
]
```

### 47. sözleşme tutarı 500 dolardan fazla olanları getir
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
    "table": "Bakimlar",
    "column": "TutarTL",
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
  },
  {
    "table": "Tasinmazlar",
    "column": "Mahalle",
    "type": "text",
    "operator": "LIKE",
    "value": "sigor"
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
  },
  {
    "table": "Tasinmazlar",
    "column": "Mahalle",
    "type": "text",
    "operator": "LIKE",
    "value": "sigor"
  }
]
```

### 51. sigorta tipi yangın olan varlıklarımı listele
- Durum: **DOGRU**
- Not: Heuristic kontrolu gecti.
- Targets:
```json
[
  {
    "table": "Sigortalar",
    "column": "SigortaTipiAd",
    "type": "text",
    "operator": "LIKE",
    "value": "yangin"
  },
  {
    "table": "Tasinmazlar",
    "column": "Mahalle",
    "type": "text",
    "operator": "LIKE",
    "value": "sigor"
  }
]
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
  },
  {
    "table": "Tasinmazlar",
    "column": "Mahalle",
    "type": "text",
    "operator": "LIKE",
    "value": "sigor"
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
  },
  {
    "table": "Tasinmazlar",
    "column": "Mahalle",
    "type": "text",
    "operator": "LIKE",
    "value": "icin"
  }
]
```

### 54. sigorta firması APC olan varlıklarımı listele
- Durum: **DOGRU**
- Not: Heuristic kontrolu gecti.
- Targets:
```json
[
  {
    "table": "Sigortalar",
    "column": "SigortaFirmasi",
    "type": "text",
    "operator": "LIKE",
    "value": "apc"
  },
  {
    "table": "Sigortalar",
    "column": "SigortaTipiAd",
    "type": "text",
    "operator": "LIKE",
    "value": "apc"
  },
  {
    "table": "Tasinmazlar",
    "column": "Mahalle",
    "type": "text",
    "operator": "LIKE",
    "value": "sigor"
  }
]
```

### 55. sigorta tutarı 1000 tl ve 5000 tl arasında olan bakımlarımı getir
- Durum: **DOGRU**
- Not: Heuristic kontrolu gecti.
- Targets:
```json
[
  {
    "table": "Sigortalar",
    "column": "TutarTL",
    "type": "float",
    "operator": "=",
    "value": "1000"
  }
]
```

### 56. sigorta tutarı 500 dolardan fazla olanları getir
- Durum: **DOGRU**
- Not: Heuristic kontrolu gecti.
- Targets:
```json
[
  {
    "table": "Sigortalar",
    "column": "TutarTL",
    "type": "float",
    "operator": ">",
    "value": "500"
  },
  {
    "table": "Bakimlar",
    "column": "TutarTL",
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
    "column": "TutarTL",
    "type": "float",
    "operator": "<",
    "value": "1500"
  },
  {
    "table": "Bakimlar",
    "column": "TutarTL",
    "type": "float",
    "operator": "<",
    "value": "1500"
  },
  {
    "table": "Tasinmazlar",
    "column": "Mahalle",
    "type": "text",
    "operator": "LIKE",
    "value": "sigor"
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
  },
  {
    "table": "Tasinmazlar",
    "column": "Mahalle",
    "type": "text",
    "operator": "LIKE",
    "value": "icin"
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
  },
  {
    "table": "Tasinmazlar",
    "column": "Mahalle",
    "type": "text",
    "operator": "LIKE",
    "value": "onumuz"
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
    "column": "SonrakiBakimTarihi",
    "type": "timestamptz",
    "operator": "BETWEEN",
    "value": ""
  },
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
  },
  {
    "table": "Tasinmazlar",
    "column": "Mahalle",
    "type": "text",
    "operator": "LIKE",
    "value": "icin"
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
    "operator": "LIKE",
    "value": "beko"
  },
  {
    "table": "Bakimlar",
    "column": "BakimTipiAdi",
    "type": "text",
    "operator": "LIKE",
    "value": "beko"
  }
]
```

### 64. bakım tutarı 1000 tl ve 5000 tl arasında olan bakımlarımı getir
- Durum: **DOGRU**
- Not: Heuristic kontrolu gecti.
- Targets:
```json
[
  {
    "table": "Bakimlar",
    "column": "TutarTL",
    "type": "float",
    "operator": "=",
    "value": "1000"
  }
]
```

### 65. bakım tutarı 500 dolardan fazla olanları getir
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
    "column": "TutarUSD",
    "type": "float",
    "operator": "<",
    "value": "1500"
  },
  {
    "table": "Bakimlar",
    "column": "TutarTL",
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
    "table": "Degerlemeler",
    "column": "TutarTL",
    "type": "float",
    "operator": ">",
    "value": "1000"
  },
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
    "table": "Degerlemeler",
    "column": "TutarEUR",
    "type": "float",
    "operator": "<",
    "value": "9000"
  },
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
- Durum: **DOGRU**
- Not: Heuristic kontrolu gecti.
- Targets:
```json
[
  {
    "table": "Giderler",
    "column": "TutarUSD",
    "type": "float",
    "operator": "=",
    "value": "3000"
  }
]
```

### 70. rapor tarihi 2017 den önce olmuş değerlemeleri listele
- Durum: **DOGRU**
- Not: Heuristic kontrolu gecti.
- Targets:
```json
[
  {
    "table": "Degerlemeler",
    "column": "RaporTarihi",
    "type": "timestamptz",
    "operator": "BETWEEN",
    "value": "2017-12-31"
  }
]
```

### 71. rapor tarihi 2006 dan sonra olmuş değerlemeleri listele
- Durum: **DOGRU**
- Not: Heuristic kontrolu gecti.
- Targets:
```json
[
  {
    "table": "Degerlemeler",
    "column": "RaporTarihi",
    "type": "timestamptz",
    "operator": "BETWEEN",
    "value": "2006-01-01"
  }
]
```

### 72. satılabilirlik türü satışı zor olan raporlarımı listele
- Durum: **DOGRU**
- Not: Heuristic kontrolu gecti.
- Targets:
```json
[
  {
    "table": "Degerlemeler",
    "column": "RaporTarihi",
    "type": "timestamptz",
    "operator": "BETWEEN",
    "value": ""
  }
]
```

### 73. satılabilirlik türü satılabilir olan raporlarımı listele
- Durum: **DOGRU**
- Not: Heuristic kontrolu gecti.
- Targets:
```json
[
  {
    "table": "Degerlemeler",
    "column": "RaporTarihi",
    "type": "timestamptz",
    "operator": "BETWEEN",
    "value": ""
  }
]
```

### 74. beyan dönemi 20025-2026 olan beyannamemi getir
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
    "value": "2026-01-01 AND 2026-12-31"
  }
]
```

### 75. garanti tutarı 1000 ve 5000 arasında olan bakımlarımı getir
- Durum: **DOGRU**
- Not: Heuristic kontrolu gecti.
- Targets:
```json
[
  {
    "table": "Bakimlar",
    "column": "TutarUSD",
    "type": "float",
    "operator": "=",
    "value": "1000"
  }
]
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
    "operator": "BETWEEN",
    "value": ""
  },
  {
    "table": "Bakimlar",
    "column": "TutarTL",
    "type": "float",
    "operator": ">",
    "value": "500"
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
    "column": "BitisTarihi",
    "type": "timestamptz",
    "operator": "BETWEEN",
    "value": ""
  },
  {
    "table": "Bakimlar",
    "column": "TutarTL",
    "type": "float",
    "operator": "<",
    "value": "1500"
  }
]
```

### 78. garanti tipi genişletilmiş garanti olanları getir
- Durum: **DOGRU**
- Not: Heuristic kontrolu gecti.
- Targets:
```json
[
  {
    "table": "Garantiler",
    "column": "GarantiTipiAdi",
    "type": "text",
    "operator": "LIKE",
    "value": "genisletilmis garantiler olanlari getir"
  }
]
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
  },
  {
    "table": "Tasinmazlar",
    "column": "Mahalle",
    "type": "text",
    "operator": "LIKE",
    "value": "icin"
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
  },
  {
    "table": "Tasinmazlar",
    "column": "Mahalle",
    "type": "text",
    "operator": "LIKE",
    "value": "onumuz"
  }
]
```

### 81. garatinti tipi yıllık bakım olan bakımlarımı listele
- Durum: **DOGRU**
- Not: Heuristic kontrolu gecti.
- Targets:
```json
[
  {
    "table": "Garantiler",
    "column": "GarantiTipiAdi",
    "type": "text",
    "operator": "LIKE",
    "value": "yillik bakim"
  }
]
```

### 82. garanti süresi bitmiş olan varlıklarımı listele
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
    "value": ""
  }
]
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
  },
  {
    "table": "Tasinmazlar",
    "column": "Mahalle",
    "type": "text",
    "operator": "LIKE",
    "value": "icin"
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
    "value": ""
  }
]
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
  },
  {
    "table": "Tasinmazlar",
    "column": "Mahalle",
    "type": "text",
    "operator": "LIKE",
    "value": "onumuz"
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
- Durum: **DOGRU**
- Not: Heuristic kontrolu gecti.
- Targets:
```json
[
  {
    "table": "Giderler",
    "column": "TutarUSD",
    "type": "float",
    "operator": "=",
    "value": "1000"
  }
]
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
  },
  {
    "table": "Bakimlar",
    "column": "TutarTL",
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
    "table": "Giderler",
    "column": "TutarUSD",
    "type": "float",
    "operator": "<",
    "value": "1500"
  },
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
    "value": "resmi kurum"
  }
]
```

### 92. yapı nizamı bitişik olan imarlarımı getir
- Durum: **DOGRU**
- Not: Heuristic kontrolu gecti.
- Targets:
```json
[
  {
    "table": "Imarlar",
    "column": "YapiNizami",
    "type": "text",
    "operator": "LIKE",
    "value": "bitisik"
  }
]
```

### 93. toplam alanı 120 metrekare olan imarımı getir
- Durum: **DOGRU**
- Not: Heuristic kontrolu gecti.
- Targets:
```json
[
  {
    "table": "Yapilar",
    "column": "BinaToplamBBSayisi",
    "type": "int",
    "operator": "=",
    "value": "120"
  }
]
```

### 94. toplam alanı 1000 dönümden fazla olan imarlı arsamı getir
- Durum: **DOGRU**
- Not: Heuristic kontrolu gecti.
- Targets:
```json
[
  {
    "table": "Tasinmazlar",
    "column": "BBBrutYuzOlcumu",
    "type": "numeric",
    "operator": ">",
    "value": "1000"
  },
  {
    "table": "Yapilar",
    "column": "BinaToplamBBSayisi",
    "type": "int",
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
    "table": "Yapilar",
    "column": "BinaToplamBBSayisi",
    "type": "int",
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
    "table": "Mulkiyetler",
    "column": "HisseyeDusenMetreKare",
    "type": "float",
    "operator": ">",
    "value": "10"
  }
]
```

### 97. mülkiyetimin terkin günü nedir
- Durum: **DOGRU**
- Not: Heuristic kontrolu gecti.
- Targets:
```json
[
  {
    "table": "Mulkiyetler",
    "column": "TerkinSebebi",
    "type": "text",
    "operator": "LIKE",
    "value": ""
  },
  {
    "table": "Mulkiyetler",
    "column": "TerkinTarihi",
    "type": "timestamptz",
    "operator": "=",
    "value": ""
  }
]
```

### 98. mülkiyetimin son terkin günü nedir
- Durum: **DOGRU**
- Not: Heuristic kontrolu gecti.
- Targets:
```json
[
  {
    "table": "Mulkiyetler",
    "column": "TerkinSebebi",
    "type": "text",
    "operator": "LIKE",
    "value": ""
  },
  {
    "table": "Mulkiyetler",
    "column": "TerkinTarihi",
    "type": "timestamptz",
    "operator": "=",
    "value": ""
  }
]
```

### 99. mülkiyetimin sonlanma sebebi nedir
- Durum: **DOGRU**
- Not: Heuristic kontrolu gecti.
- Targets:
```json
[
  {
    "table": "Mulkiyetler",
    "column": "TerkinSebebi",
    "type": "text",
    "operator": "LIKE",
    "value": ""
  }
]
```

### 100. mülkiyeti Büşra olan varlıkları getir
- Durum: **DOGRU**
- Not: Heuristic kontrolu gecti.
- Targets:
```json
[
  {
    "table": "Mulkiyetler",
    "column": "MalikAdSoyad",
    "type": "text",
    "operator": "LIKE",
    "value": "busra"
  }
]
```

### 101. hisse tipi müşterek olanları getir
- Durum: **DOGRU**
- Not: Heuristic kontrolu gecti.
- Targets:
```json
[
  {
    "table": "Mulkiyetler",
    "column": "HisseTipi",
    "type": "text",
    "operator": "LIKE",
    "value": "mus terek"
  },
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
- Durum: **DOGRU**
- Not: Heuristic kontrolu gecti.
- Targets:
```json
[
  {
    "table": "Mulkiyetler",
    "column": "TerkinSebebi",
    "type": "text",
    "operator": "LIKE",
    "value": "miras"
  }
]
```

### 103. 06dt0724 plakalı aracımın sasi numarasını getir
- Durum: **DOGRU**
- Not: Heuristic kontrolu gecti.
- Targets:
```json
[
  {
    "table": "Ruhsatlar",
    "column": "SasiNo",
    "type": "text",
    "operator": "LIKE",
    "value": ""
  },
  {
    "table": "Ruhsatlar",
    "column": "Plaka",
    "type": "text",
    "operator": "=",
    "value": "06DT0724"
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
    "column": "TescilTarihi",
    "type": "timestamptz",
    "operator": "BETWEEN",
    "value": ""
  },
  {
    "table": "Ruhsatlar",
    "column": "Plaka",
    "type": "text",
    "operator": "=",
    "value": "06DT0724"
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
    "type": "timestamptz",
    "operator": "BETWEEN",
    "value": "2026-05-09"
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
- Durum: **DOGRU**
- Not: Heuristic kontrolu gecti.
- Targets:
```json
[
  {
    "table": "Ruhsatlar",
    "column": "Marka",
    "type": "text",
    "operator": "LIKE",
    "value": "ford"
  }
]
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
    "value": "3"
  },
  {
    "table": "Tasinmazlar",
    "column": "IlAd",
    "type": "text",
    "operator": "=",
    "value": "Ankara"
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
  },
  {
    "table": "Tasinmazlar",
    "column": "Mahalle",
    "type": "text",
    "operator": "LIKE",
    "value": "a"
  }
]
```

### 111. bakımı ve garantisi gelecek ay bitecek olan varlıklarımı getir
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
  },
  {
    "table": "Garantiler",
    "column": "BitisTarihi",
    "type": "timestamptz",
    "operator": "BETWEEN",
    "value": "2026-06-01 AND 2026-06-30"
  }
]
```
