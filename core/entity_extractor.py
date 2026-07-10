# -*- coding: utf-8 -*-
"""
core/entity_extractor.py
Sprint 11 — Entity Extraction & Parameter Parsing Layer

Extracts structured business entities from the normalized query and routing result.
"""

from __future__ import annotations
import re
from dataclasses import dataclass, asdict
from typing import Optional, Dict, Any

from core.intent_router import RoutingResult


@dataclass
class ExtractedEntities:
    product_name: Optional[str] = None
    store_name: Optional[str] = None
    time_period: Optional[str] = None
    inventory_scope: Optional[str] = None
    owner_scope: Optional[str] = None
    ranking_metric: Optional[str] = None
    receivable_status: Optional[str] = None
    
    def to_dict(self) -> Dict[str, Any]:
        return {k: v for k, v in asdict(self).items() if v is not None}


class EntityExtractor:
    """
    Extracts business entities from queries to serve as downstream parameters.
    Uses regex rules to parse the query safely.
    """
    
    # Common stop words/boundaries to end entity capture
    _BOUNDARY = r"(?:\s+(?:di|hari|minggu|bulan|terlaris|terendah|paling|sepi|overdue|nunggak|belum|yang|yg|buat|untuk|tertinggi|boncos|telat|lunas)|$)"

    _PATTERNS = {
        "time_period": [
            (r"\b(hari\s+ini|minggu\s+ini|bulan\s+ini|kemarin|terbaru|hari\s+lalu|minggu\s+lalu|bulan\s+lalu)\b", 1),
        ],
        "inventory_scope": [
            (r"\b(van|mobil|gudang|pusat|cabang)\b", 1),
        ],
        "owner_scope": [
            (r"\b(saya|semua)\b", 1),
        ],
        "ranking_metric": [
            (r"\b(top|terlaris|tertinggi|terbaik|gacor|rame)\b", "top"),
            (r"\b(bottom|terendah|boncos|sepi|lesu|buruk|mati)\b", "bottom"),
        ],
        "receivable_status": [
            (r"\b(overdue|nunggak|telat|jatuh\s+tempo|belum\s+bayar|belum\s+lunas)\b", "overdue"),
            (r"\b(lunas|sudah\s+bayar)\b", "lunas"),
        ],
    }

    @classmethod
    def extract(cls, route_result: RoutingResult) -> ExtractedEntities:
        # Use both original and normalized queries to maximize entity capture.
        # But for names (product/store), search the original query because the 
        # normalizer often rewrites the whole string and destroys the raw names.
        orig_text = route_result.original_query.lower()
        norm_text = route_result.normalized_query.lower()
        text = f"{orig_text} {norm_text}"
        
        entities = ExtractedEntities()

        # Stop words to cut off entity names
        stop_words = {"di", "hari", "minggu", "bulan", "terlaris", "terendah", "paling", "sepi", "overdue", "nunggak", "belum", "yang", "yg", "buat", "untuk", "tertinggi", "boncos", "telat", "lunas", "sisa", "berapa", "apa", "aja", "saja", "mana", "nya", "beserta", "harga", "mengandung", "namanya", "ada", "gacor", "mati", "buruk", "lesu", "sudah", "bayar", "jatuh", "tempo", "van", "mobil", "gudang", "saya", "semua", "pusat"}

        def extract_name(keywords_pattern: str, text: str) -> Optional[str]:
            match = re.search(rf"\b(?:{keywords_pattern})\s+([a-z0-9\-\s]+)", text)
            if not match:
                return None
            
            raw_name = match.group(1).strip()
            words = raw_name.split()
            valid_words = []
            
            for w in words:
                # Remove punctuation from word before checking
                clean_w = re.sub(r'[^\w\s]', '', w)
                if clean_w in stop_words or len(valid_words) >= 3:
                    break
                valid_words.append(clean_w)
                
            return " ".join(valid_words).strip() if valid_words else None

        # 1. Product Name Extraction
        prod_name = extract_name(r"produk|barang|stok|stock|harga|sku|item", orig_text)
        if prod_name:
            entities.product_name = prod_name

        # 2. Store Name Extraction
        store_name = extract_name(r"toko|outlet|pelanggan|(?:utang|piutang)(?:\s+(?:toko|outlet))?", orig_text)
        if store_name:
            entities.store_name = store_name

        # 3. Simple Pattern Matching (time, scope, metrics, status)
        for field_name, rules in cls._PATTERNS.items():
            for pattern, capture_strategy in rules:
                match = re.search(pattern, text)
                if match:
                    val = match.group(capture_strategy) if isinstance(capture_strategy, int) else capture_strategy
                    setattr(entities, field_name, val.strip())
                    break  # Stop at first match for this field

        return entities
