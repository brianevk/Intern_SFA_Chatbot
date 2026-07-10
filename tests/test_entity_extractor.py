# -*- coding: utf-8 -*-
"""
tests/test_entity_extractor.py
Sprint 11 — Unit tests for Entity Extraction Layer
Run: python -m pytest tests/test_entity_extractor.py -v
"""
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from core.query_normalizer import QueryNormalizer
from core.intent_router import IntentRouter
from core.entity_extractor import EntityExtractor


def extract(q: str):
    norm = QueryNormalizer.normalize(q)
    route = IntentRouter.route(norm)
    return EntityExtractor.extract(route)


# ---------------------------------------------------------------------------
# PRODUCT EXTRACTION
# ---------------------------------------------------------------------------

def test_product_simple():
    res = extract("stok indomie sisa berapa?")
    d = res.to_dict()
    assert d.get("product_name") == "indomie"


def test_product_multi_word():
    res = extract("harga kopi kapal api")
    d = res.to_dict()
    assert d.get("product_name") == "kopi kapal api"


def test_product_with_ranking():
    res = extract("produk terlaris minggu ini apa")
    d = res.to_dict()
    assert d.get("product_name") is None
    assert d.get("ranking_metric") == "top"
    assert d.get("time_period") == "minggu ini"


def test_product_with_time():
    res = extract("stok chitato hari ini")
    d = res.to_dict()
    assert d.get("product_name") == "chitato"
    assert d.get("time_period") == "hari ini"


# ---------------------------------------------------------------------------
# STORE EXTRACTION
# ---------------------------------------------------------------------------

def test_store_simple():
    res = extract("toko sumber rejeki")
    d = res.to_dict()
    assert d.get("store_name") == "sumber rejeki"


def test_store_multi_word():
    res = extract("utang outlet abadi jaya")
    d = res.to_dict()
    assert d.get("store_name") == "abadi jaya"


def test_store_overdue():
    res = extract("toko abadi yang belum bayar")
    d = res.to_dict()
    assert d.get("store_name") == "abadi"
    assert d.get("receivable_status") == "overdue"


def test_store_no_order():
    res = extract("outlet yang belum order")
    d = res.to_dict()
    assert d.get("store_name") is None


# ---------------------------------------------------------------------------
# STOCK & OWNER SCOPE
# ---------------------------------------------------------------------------

def test_inventory_van_owner_saya():
    res = extract("stok di van gue")
    d = res.to_dict()
    assert d.get("inventory_scope") == "van"
    assert d.get("owner_scope") == "saya"


def test_inventory_gudang():
    res = extract("stok di gudang")
    d = res.to_dict()
    assert d.get("inventory_scope") == "gudang"


# ---------------------------------------------------------------------------
# RECEIVABLE STATUS
# ---------------------------------------------------------------------------

def test_receivable_overdue():
    res = extract("piutang yang nunggak")
    d = res.to_dict()
    assert d.get("receivable_status") == "overdue"


def test_receivable_lunas():
    res = extract("invoice yang sudah lunas")
    d = res.to_dict()
    assert d.get("receivable_status") == "lunas"


if __name__ == "__main__":
    import pytest
    pytest.main([__file__, "-v"])
