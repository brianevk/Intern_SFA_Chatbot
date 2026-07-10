# -*- coding: utf-8 -*-
"""
tests/test_intent_router.py
Sprint 10 — Unit tests for Intent Router
Run: python -m pytest tests/test_intent_router.py -v
"""
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from core.query_normalizer import QueryNormalizer
from core.intent_router import IntentRouter


def route(q: str):
    norm_result = QueryNormalizer.normalize(q)
    return IntentRouter.route(norm_result)


# ---------------------------------------------------------------------------
# 1. STORE PERFORMANCE
# ---------------------------------------------------------------------------

def test_store_top():
    res = route("toko mana yang paling rame?")
    assert res.domain == "store_performance"
    assert res.intent == "top_store"
    assert res.confidence >= 0.9


def test_store_bottom():
    res = route("toko mana yang boncos?")
    assert res.domain == "store_performance"
    assert res.intent == "bottom_store"
    assert res.confidence >= 0.9


def test_store_no_order():
    res = route("outlet yang belum order siapa?")
    assert res.domain == "store_performance"
    assert res.intent == "store_no_order"


def test_store_list_fallback():
    res = route("daftar toko di bandung")
    assert res.domain == "store_performance"
    assert res.intent == "store_list"


# ---------------------------------------------------------------------------
# 2. PRODUCT PERFORMANCE
# ---------------------------------------------------------------------------

def test_product_top():
    res = route("produk paling gacor minggu ini apa?")
    assert res.domain == "product_performance"
    assert res.intent == "top_product"


def test_product_bottom():
    res = route("barang yang sepi apa?")
    assert res.domain == "product_performance"
    assert res.intent == "bottom_product"


def test_product_price():
    res = route("harga barang indomie")
    assert res.domain == "product_performance"
    assert res.intent == "product_price"


def test_product_list_fallback():
    res = route("apa aja produknya")
    assert res.domain == "product_performance"
    assert res.intent == "product_list"


# ---------------------------------------------------------------------------
# 3. STOCK INVENTORY
# ---------------------------------------------------------------------------

def test_stock_van_summary():
    res = route("stok gue berapa?")
    assert res.domain == "stock_inventory"
    assert res.intent == "van_stock_summary"


def test_stock_low():
    res = route("stok habis produk apa?")
    assert res.domain == "stock_inventory"
    assert res.intent == "low_stock_check"


def test_stock_product():
    res = route("stok indomie sisa berapa?")
    assert res.domain == "stock_inventory"
    assert res.intent == "product_stock_lookup"


# ---------------------------------------------------------------------------
# 4. RECEIVABLES (PIUTANG)
# ---------------------------------------------------------------------------

def test_receivable_overdue():
    res = route("utang toko mana yg telat?")
    assert res.domain == "receivables"
    assert res.intent == "overdue_list"


def test_receivable_store_lookup():
    res = route("utang toko abadi berapa?")
    assert res.domain == "receivables"
    assert res.intent in ["receivable_list", "store_receivable_lookup"]


def test_receivable_list():
    res = route("daftar piutang")
    assert res.domain == "receivables"
    assert res.intent == "receivable_list"


# ---------------------------------------------------------------------------
# 5. VISIT PLANNING
# ---------------------------------------------------------------------------

def test_visit_priority():
    res = route("hari ini gue harus ke toko mana dulu?")
    assert res.domain == "visit_planning"
    assert res.intent == "priority_visit"


def test_visit_route():
    res = route("rute saya hari ini")
    assert res.domain == "visit_planning"
    assert res.intent == "route_today"


def test_visit_list_fallback():
    res = route("kunjungan minggu ini")
    assert res.domain == "visit_planning"
    assert res.intent == "visit_list"


# ---------------------------------------------------------------------------
# 6. DAILY BRIEFING
# ---------------------------------------------------------------------------

def test_briefing_summary():
    res = route("briefing gue dong pagi ini")
    assert res.domain == "daily_briefing"
    assert res.intent == "briefing_summary"


def test_briefing_agenda():
    res = route("agenda saya hari ini apa?")
    assert res.domain == "daily_briefing"
    assert res.intent == "briefing_summary"


# ---------------------------------------------------------------------------
# UNKNOWN / LOW CONFIDENCE
# ---------------------------------------------------------------------------

def test_unknown_query():
    res = route("halo selamat pagi")
    assert res.domain == "unknown"
    assert res.intent == "unknown"
    assert res.needs_clarification is True
    assert res.confidence < 0.6


if __name__ == "__main__":
    import pytest
    pytest.main([__file__, "-v"])
