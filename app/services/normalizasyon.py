"""
Yazim duzeltme / normalize katmani.

Dis api:
    normalize_query(text) -> str
    load_schema_terms()   -> retrieval.py'den re-export (kendi icinde kullaniliyor)

normalize_query akisi (sirayla):
    1) Unicode normalize + whitespace toparla
    2) Lowercase + Turkce karakterleri ASCII'ye cevir (ç->c, ğ->g, ı->i, ...)
    3) Noktalama temizle
    4) Bitisik kelimeleri ayir (ornegin "odemetarihi" -> "odeme tarihi")
    5) TYPO_MAP ile bilinen yanlis yazimlari duzelt
    6) DOMAIN_MAP ile domain terimlerini standartlastir
    7) Fuzzy match: geriye kalan bilinmeyen token'lari schema terimlerinin
       en yakinina cevir (cutoff=0.84)
"""

import re
import unicodedata
from difflib import get_close_matches
from typing import Dict, List

from app.services.geo_tr import load_il_ilce_tokens
from app.services.retrieval import load_schema_terms


TYPO_MAP = {
    "naisl": "nasil",
    "sorcagi": "soracagi",
    "uollanacak": "yollanacak",
    "baklasaylim": "baslayalim",
    "tarihii": "tarihi",
    "vergii": "vergi",
    "bakumi": "bakimi",
    "varliklarimi": "varliklarimi",
    "listel": "listele",
    "listi": "listele",
    "garatisi": "garantisi",
    "zman": "zaman",
    "tarhii": "tarihi",
    "gecerlilk": "gecerlilik",
}

DOMAIN_MAP = {
    "bakiim": "bakim",
    "bakim": "bakim",
    "sozlesme": "sozlesme",
    "ruhsatlar": "ruhsatlar",
    "ruhsat": "ruhsatlar",
    "garanti": "garantiler",
    "vergi": "vergiler",
    "varlik": "varliklar",
    "tapu": "tapular",
    "degerleme": "degerleme",
    "degerlemeler": "degerlemeler",
}

STATIC_KNOWN_TERMS = {
    "bakim",
    "bakimi",
    "yapilan",
    "varlik",
    "varliklar",
    "varliklarim",
    "varliklarimi",
    "listele",
    "listesi",
    "tapular",
    "ruhsatlar",
    "vergiler",
    "giderler",
    "bakimlar",
    "degerleme",
    "degerlemeler",
}

TR_ASCII_MAP = str.maketrans(
    {"ç": "c", "ğ": "g", "ı": "i", "ö": "o", "ş": "s", "ü": "u", "Ç": "c", "Ğ": "g", "İ": "i", "I": "i", "Ö": "o", "Ş": "s", "Ü": "u"}
)


def _normalize_unicode_and_spaces(text: str) -> str:
    text = unicodedata.normalize("NFKC", text)
    text = text.replace("\n", " ")
    return re.sub(r"\s+", " ", text).strip()


def _token_level_replace(text: str, mapping: Dict[str, str]) -> str:
    return " ".join(mapping.get(token, token) for token in text.split(" "))


def _split_compound_token(token: str) -> List[str]:
    known_terms = {
        *STATIC_KNOWN_TERMS,
        *load_schema_terms(),
        *load_il_ilce_tokens(),
        *TYPO_MAP.keys(),
        *TYPO_MAP.values(),
        *DOMAIN_MAP.keys(),
        *DOMAIN_MAP.values(),
        "odeme",
        "tarihi",
        "firmasi",
        "gecerlilik",
    }
    if len(token) < 8:
        return [token]

    parts: List[str] = []
    remaining = token
    while remaining:
        candidates = [
            term for term in known_terms if len(term) >= 3 and remaining.startswith(term)
        ]
        if not candidates:
            if parts:
                parts.append(remaining)
                return parts
            return [token]
        best = max(candidates, key=len)
        parts.append(best)
        remaining = remaining[len(best):]
    return parts or [token]


def _refine_compound_parts(parts: List[str]) -> List[str]:
    refined: List[str] = []
    for part in parts:
        if part == "odemetarihi":
            refined.extend(["odeme", "tarihi"])
        elif part == "bakimfirmasi":
            refined.extend(["bakim", "firmasi"])
        elif part == "muayenegecerliliktarihi":
            refined.extend(["muayene", "gecerlilik", "tarihi"])
        else:
            refined.append(part)
    return refined


def _split_compound_tokens(text: str) -> str:
    split_tokens: List[str] = []
    for token in text.split(" "):
        split_tokens.extend(_refine_compound_parts(_split_compound_token(token)))
    return " ".join(split_tokens)


def _fuzzy_fix_token(token: str) -> str:
    known_terms = STATIC_KNOWN_TERMS | load_schema_terms() | load_il_ilce_tokens()
    if len(token) < 4 or token in known_terms or token.isdigit():
        return token
    match = get_close_matches(token, list(known_terms), n=1, cutoff=0.84)
    return match[0] if match else token


def _fuzzy_fix_text(text: str) -> str:
    return " ".join(_fuzzy_fix_token(token) for token in text.split(" "))


def normalize_query(text: str) -> str:
    """
    Kullanici sorgusunu pipeline'in geri kalani icin standard hale getirir.

    Ornek:
        "Bakımı yapılan varliklarimi listel"
        -> "bakimi yapilan varliklarimi listele"

    Adimlar dosyanin ust docstring'inde.
    """
    normalized = _normalize_unicode_and_spaces(text).lower().translate(TR_ASCII_MAP)
    normalized = re.sub(r"[^\w\s/]", " ", normalized)
    normalized = re.sub(r"\s+", " ", normalized).strip()
    normalized = _split_compound_tokens(normalized)
    normalized = _token_level_replace(normalized, TYPO_MAP)
    normalized = _token_level_replace(normalized, DOMAIN_MAP)
    return _fuzzy_fix_text(normalized)
