# -*- coding: utf-8 -*-
"""
core/intent_router.py
Sprint 10 — Intent Router and Classification Layer

Classifies a normalized user query into one of 6 business domains and a specific sub-intent.
"""

from __future__ import annotations
import re
from dataclasses import dataclass, field
from typing import List, Optional, Tuple

from core.query_normalizer import NormalizationResult


@dataclass
class RoutingResult:
    original_query: str
    normalized_query: str
    domain: str
    intent: str
    confidence: float
    matched_signals: List[str] = field(default_factory=list)
    needs_clarification: bool = False


class IntentRouter:
    """
    Domain-aware intent router for the SFA chatbot.
    Maps a normalized query to a specific business intent.
    """

    # Domain -> List of (Sub-Intent, Regex Pattern, Base Confidence)
    _ROUTING_RULES: List[Tuple[str, str, str, float]] = [
        # -----------------------------------------------------------------------
        # 1. STORE PERFORMANCE
        # -----------------------------------------------------------------------
        ("store_performance", "top_store", 
         r"\b(?:toko|outlet)\s+.*(?:tertinggi|terlaris|rame|top|terbaik)\b", 0.9),
        ("store_performance", "bottom_store", 
         r"\b(?:toko|outlet)\s+.*(?:terendah|boncos|zonk|mati|buruk|lesu|sepi)\b", 0.9),
        ("store_performance", "store_no_order", 
         r"\b(?:toko|outlet)\s+.*(?:belum\s+.*(?:transaksi|order|pesan)|tidak\s+(?:beli|pesan|transaksi))\b", 0.9),
        ("store_performance", "store_performance_lookup", 
         r"\b(?:performa|kinerja|performance)\s+(?:toko|outlet)\b", 0.9),
        ("store_performance", "store_list", 
         r"\b(?:daftar|nama|list)\s+(?:toko|outlet)\b", 0.8),
        ("store_performance", "store_performance_lookup", 
         r"\bomzet\s+(?:toko|outlet)\b", 0.8),

        # -----------------------------------------------------------------------
        # 2. PRODUCT PERFORMANCE
        # -----------------------------------------------------------------------
        ("product_performance", "top_product", 
         r"\b(?:produk|barang|sku|item)\s+.*(?:terlaris|terbaik|top|gacor)\b", 0.9),
        ("product_performance", "bottom_product", 
         r"\b(?:produk|barang|sku|item)\s+.*(?:terendah|tidak\s+laku|sepi|lesu)\b", 0.9),
        ("product_performance", "product_price", 
         r"\b(?:harga|price)\b", 0.9),
        ("product_performance", "product_list", 
         r"\b(?:daftar\s+)?(?:produk|barang|sku|item)\b", 0.7),

        # -----------------------------------------------------------------------
        # 3. STOCK INVENTORY
        # -----------------------------------------------------------------------
        ("stock_inventory", "van_stock_summary", 
         r"\b(?:stok|stock)\s+(?:van|mobil|gudang)\b", 0.9),
        ("stock_inventory", "low_stock_check", 
         r"\b(?:stok|stock)\s+(?:habis|menipis|kosong|tipis)\b", 0.9),
        ("stock_inventory", "product_stock_lookup", 
         r"\b(?:stok|stock)\s+(?:produk|barang|sku)\b", 0.8),

        # -----------------------------------------------------------------------
        # 4. RECEIVABLES (PIUTANG)
        # -----------------------------------------------------------------------
        ("receivables", "overdue_list", 
         r"\b(?:overdue|nunggak|telat|jatuh\s+tempo|belum\s+bayar)\b", 0.9),
        ("receivables", "receivable_list", 
         r"\b(?:piutang|utang|tagihan|invoice)\s+.*(?:outlet|toko)\b", 0.8),
        ("receivables", "receivable_list", 
         r"\bdaftar\s+(?:piutang|utang|invoice|faktur)\b", 0.8),
        ("receivables", "store_receivable_lookup", 
         r"\b(?:piutang|utang)\s+(?:toko|outlet)\b", 0.8),

        # -----------------------------------------------------------------------
        # 5. VISIT PLANNING
        # -----------------------------------------------------------------------
        ("visit_planning", "priority_visit", 
         r"\b(?:prioritas|harus\s+dikunjungi)\b", 0.9),
        ("visit_planning", "route_today", 
         r"\b(?:jadwal|route|rute|kunjungan)\s+(?:saya|hari\s+ini)\b", 0.9),
        ("visit_planning", "visit_list", 
         r"\b(?:daftar\s+)?(?:kunjungan|visit)\b", 0.7),

        # -----------------------------------------------------------------------
        # 6. DAILY BRIEFING
        # -----------------------------------------------------------------------
        ("daily_briefing", "briefing_summary", 
         r"\b(?:briefing|brifing|ringkasan|rekap|summary|laporan)\s+(?:saya|operasional|hari\s+ini)\b", 0.9),
        ("daily_briefing", "agenda_lookup", 
         r"\b(?:agenda|apa\s+yang\s+harus)\s+.*(?:hari\s+ini)\b", 0.9),
    ]

    @classmethod
    def route(cls, norm_result: NormalizationResult) -> RoutingResult:
        query = norm_result.normalized_query.lower()
        signals: List[str] = []
        
        best_domain = "unknown"
        best_intent = "unknown"
        best_confidence = 0.0

        for domain, intent, pattern, base_conf in cls._ROUTING_RULES:
            if re.search(pattern, query, re.IGNORECASE):
                conf = base_conf
                matched_signal = f"{domain}.{intent}"
                
                # Boost confidence if the normalization context hint matches the matched domain
                if norm_result.context_hint and norm_result.context_hint in domain:
                    conf = min(1.0, conf + 0.1)
                    signals.append(f"hint_boost:{norm_result.context_hint}")
                
                if conf > best_confidence:
                    best_confidence = conf
                    best_domain = domain
                    best_intent = intent
                    signals.insert(0, matched_signal)

        # Fallback keyword checks if no strong regex match
        if best_confidence == 0.0:
            if "toko" in query or "outlet" in query:
                best_domain = "store_performance"
                best_intent = "store_list"
                best_confidence = 0.4
                signals.append("fallback_keyword:toko")
            elif "produk" in query or "barang" in query or "sku" in query:
                best_domain = "product_performance"
                best_intent = "product_list"
                best_confidence = 0.4
                signals.append("fallback_keyword:produk")
            elif "stok" in query or "stock" in query:
                best_domain = "stock_inventory"
                best_intent = "product_stock_lookup"
                best_confidence = 0.4
                signals.append("fallback_keyword:stok")
            elif "piutang" in query or "utang" in query or "invoice" in query:
                best_domain = "receivables"
                best_intent = "receivable_list"
                best_confidence = 0.4
                signals.append("fallback_keyword:piutang")
            elif "kunjungan" in query or "visit" in query:
                best_domain = "visit_planning"
                best_intent = "visit_list"
                best_confidence = 0.4
                signals.append("fallback_keyword:kunjungan")

        needs_clarification = best_confidence < 0.6

        return RoutingResult(
            original_query=norm_result.original_query,
            normalized_query=norm_result.normalized_query,
            domain=best_domain,
            intent=best_intent,
            confidence=best_confidence,
            matched_signals=signals,
            needs_clarification=needs_clarification
        )
