"""
Turkiye il / ilce isimleri (normalize edilmis token kumesi).

Kaynak: data/tr_il_ilce_source.json (tek dosya; eksik ilce kalirsa bu JSON'a
eklenir, ayri patch dosyasi yok).
normalize_query icinde fuzzy duzeltmede bu token'lar bilinen terim sayilir.
"""

from __future__ import annotations

import json
import os
from functools import lru_cache
from typing import Dict, FrozenSet, List, Set

_TR_ASCII_MAP = str.maketrans(
    {
        "ç": "c",
        "ğ": "g",
        "ı": "i",
        "ö": "o",
        "ş": "s",
        "ü": "u",
        "Ç": "c",
        "Ğ": "g",
        "İ": "i",
        "I": "i",
        "Ö": "o",
        "Ş": "s",
        "Ü": "u",
    }
)


def _to_ascii_lower(text: str) -> str:
    return str(text).lower().translate(_TR_ASCII_MAP)


def _source_path() -> str:
    base = os.path.dirname(os.path.dirname(os.path.dirname(__file__)))
    return os.path.join(base, "data", "tr_il_ilce_source.json")


@lru_cache(maxsize=1)
def load_il_ilce_tokens() -> FrozenSet[str]:
    path = _source_path()
    tokens: set[str] = set()
    if os.path.exists(path):
        try:
            with open(path, "r", encoding="utf-8") as f:
                data = json.load(f)
        except (OSError, json.JSONDecodeError):
            data = None
        if isinstance(data, list):
            for prov in data:
                if not isinstance(prov, dict):
                    continue
                name = prov.get("name")
                if isinstance(name, str) and len(name) >= 2:
                    tokens.add(_to_ascii_lower(name))
                for d in prov.get("districts") or []:
                    if isinstance(d, dict):
                        dn = d.get("name")
                        if isinstance(dn, str) and len(dn) >= 2:
                            tokens.add(_to_ascii_lower(dn))
    return frozenset(tokens)


@lru_cache(maxsize=1)
def load_il_ilce_name_types() -> Dict[str, str]:
    """
    Il/ilce isimlerini normalize ASCII karsiliklari ile ayirir.

    Dondurulen dict:
      - anahtar  : normalize edilmis isim (lower+ASCII)
      - deger    : "il" veya "ilce"
    """
    path = _source_path()
    il_names: set[str] = set()
    ilce_names: set[str] = set()

    if os.path.exists(path):
        try:
            with open(path, "r", encoding="utf-8") as f:
                data = json.load(f)
        except (OSError, json.JSONDecodeError):
            data = None

        if isinstance(data, list):
            for prov in data:
                if not isinstance(prov, dict):
                    continue
                name = prov.get("name")
                if isinstance(name, str) and len(name) >= 2:
                    il_names.add(_to_ascii_lower(name))
                for d in prov.get("districts") or []:
                    if isinstance(d, dict):
                        dn = d.get("name")
                        if isinstance(dn, str) and len(dn) >= 2:
                            ilce_names.add(_to_ascii_lower(dn))

    # Eger hem il hem ilce isim listesinde ayni token varsa "il" sec (daha genel).
    out: Dict[str, str] = {n: "il" for n in il_names}
    for n in ilce_names:
        out.setdefault(n, "ilce")
    return out


# Lokatif / ayrilma eki: "ankarada" -> "ankara" gibi il-ilce eslestirmesi icin
_LOCATIVE_SUFFIXES = ("dan", "den", "tan", "ten", "da", "de", "ta", "te", "daki", "dakiler", "deki", "dekiler", "taki", "takiler", "taki", "takiler",)


def token_variants_for_geo_match(token: str) -> Set[str]:
    """Kucuk harf ASCII token (normalize_query ciktisi) icin olasi kokler."""
    t = str(token).strip().lower()
    out: Set[str] = {t}
    if len(t) < 4:
        return out
    for suf in _LOCATIVE_SUFFIXES:
        if len(t) > len(suf) + 2 and t.endswith(suf):
            out.add(t[: -len(suf)])
    return out


def query_touches_geo_name(query_tokens: List[str]) -> bool:
    """Sorgu il veya ilce adina degiyor mu (tam token veya lokatif ekli)."""
    geo = load_il_ilce_tokens()
    if not geo:
        return False
    for tok in query_tokens:
        for v in token_variants_for_geo_match(tok):
            if v in geo:
                return True
    return False
