# Query Normalization API

Kullanici sorgusunu normalize eden ve istege bagli embedding ureten FastAPI servisi.

> Adim adim calistirma rehberi: [`CALISTIRMA.md`](./CALISTIRMA.md)

## Kurulum

```bash
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
```

## Calistirma

```bash
uvicorn app.main:app --reload
```

Swagger:

- http://127.0.0.1:8000/docs

## Endpoint

- `POST /normalize-and-embed` (tek is endpoint'i)
  - Request:
    ```json
    {
      "query": "bakim masrafları ne kadar ve vergi ne zmn"
    }
    ```
  - Response:
    ```json
    {
      "original_query": "bakim masrafları ne kadar ve vergi ne zmn",
      "normalized_query": "bakimi masraflari ne kadar ve vergi ne zmn",
      "provider": "local",
      "model": "hash-v1",
      "embedding": [0.0, 0.12, -0.08],
      "top_tables": [
        { "name": "Vergiler", "score": 0.72 },
        { "name": "Bakimlar", "score": 0.68 }
      ],
      "top_columns": [
        { "table": "Vergiler", "column": "TutarTL", "type": "float", "score": 0.83 },
        { "table": "Bakimlar", "column": "BakimTarihi", "type": "timestamptz", "score": 0.79 }
      ]
    }
    ```

## Embedding provider ayari

`.env.example` dosyasini `.env` olarak kopyalayip ayar yapabilirsin:

- Varsayilan: `EMBEDDING_PROVIDER=local`
- Onerilen local model:
  - `EMBEDDING_PROVIDER=local_model`
  - `LOCAL_EMBEDDING_MODE=semantic`
  - `LOCAL_EMBEDDING_MODEL=intfloat/multilingual-e5-small`
- Hash fallback:
  - `EMBEDDING_PROVIDER=local`
  - `LOCAL_EMBEDDING_MODE=hash`
- OpenAI icin:
  - `EMBEDDING_PROVIDER=openai`
  - `OPENAI_API_KEY=...`
  - `OPENAI_EMBEDDING_MODEL=text-embedding-3-small`

## Schema tabanli normalize

`app/schema.json` dosyasindaki tablo ve kolon isimleri otomatik olarak normalize sozlugune eklenir.
Bu sayede yeni tablo/kolon eklendiginde fuzzy duzeltme daha iyi calisir.

## Test scripti

Tum test scriptleri tek dosyada birlestirildi:

```bash
python scripts/run_tests.py
```

Alternatif setler:

```bash
python scripts/run_tests.py basic
python scripts/run_tests.py user_like
python scripts/run_tests.py noisy_20
```
