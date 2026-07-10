# -*- coding: utf-8 -*-
"""
tests/test_query_normalizer.py
Sprint 9 — Unit tests for Indonesian Query Normalization Layer
Run: python -m pytest tests/test_query_normalizer.py -v
"""
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from core.query_normalizer import QueryNormalizer


def norm(q: str) -> str:
    return QueryNormalizer.normalize(q).normalized_query


def rules(q: str):
    return QueryNormalizer.normalize(q).applied_rules


def hint(q: str):
    return QueryNormalizer.normalize(q).context_hint


# ---------------------------------------------------------------------------
# STOCK / VAN INVENTORY
# ---------------------------------------------------------------------------

def test_stock_stok_gue():
    assert "stok van saya" in norm("stok gue berapa?")
    assert "stock" in hint("stok gue berapa?")


def test_stock_barang_van():
    r = QueryNormalizer.normalize("barang di van gw masih ada apa aja?")
    assert "stok van" in r.normalized_query
    assert r.context_hint == "stock"


def test_stock_sisa_stok():
    r = QueryNormalizer.normalize("sisa stok barang saya tinggal berapa?")
    assert "stok van" in r.normalized_query


def test_stock_habis():
    r = QueryNormalizer.normalize("stok habis produk apa?")
    assert "stok habis" in r.normalized_query or "stok" in r.normalized_query


# ---------------------------------------------------------------------------
# RECEIVABLES / PIUTANG
# ---------------------------------------------------------------------------

def test_receivable_utang_overdue():
    r = QueryNormalizer.normalize("utang toko mana yg telat?")
    assert "piutang" in r.normalized_query
    assert r.context_hint == "receivable"


def test_receivable_invoice_nunggak():
    r = QueryNormalizer.normalize("invoice yg nunggak apa aja?")
    assert "piutang" in r.normalized_query or "overdue" in r.normalized_query


def test_receivable_piutang_overdue():
    r = QueryNormalizer.normalize("piutang yang nunggak bulan ini?")
    assert "overdue" in r.normalized_query


def test_receivable_toko_belum_bayar():
    r = QueryNormalizer.normalize("toko mana yang belum bayar?")
    assert "piutang" in r.normalized_query


def test_receivable_tagihan_overdue():
    r = QueryNormalizer.normalize("tagihan yang overdue ada berapa?")
    assert "piutang" in r.normalized_query


# ---------------------------------------------------------------------------
# BRIEFING / OPERATIONAL SUMMARY
# ---------------------------------------------------------------------------

def test_briefing_gue_dong():
    r = QueryNormalizer.normalize("briefing gue dong pagi ini")
    assert "briefing" in r.normalized_query
    assert r.context_hint == "briefing"


def test_briefing_kasih():
    r = QueryNormalizer.normalize("kasih gue briefing hari ini")
    assert "briefing" in r.normalized_query


def test_briefing_summary():
    r = QueryNormalizer.normalize("summary gue hari ini apa")
    assert "ringkasan" in r.normalized_query or "briefing" in r.normalized_query


def test_briefing_laporan_harian():
    r = QueryNormalizer.normalize("laporan harian saya")
    assert "ringkasan" in r.normalized_query or "briefing" in r.normalized_query


# ---------------------------------------------------------------------------
# VISIT PLANNING
# ---------------------------------------------------------------------------

def test_visit_enaknya():
    r = QueryNormalizer.normalize("hari ini gue harus ke toko mana dulu?")
    assert "prioritas" in r.normalized_query or "kunjungan" in r.normalized_query
    assert r.context_hint == "visit"


def test_visit_toko_prioritas():
    r = QueryNormalizer.normalize("toko mana yang harus dikunjungi duluan?")
    assert "prioritas" in r.normalized_query


def test_visit_jadwal():
    r = QueryNormalizer.normalize("jadwal saya hari ini apa?")
    assert "kunjungan" in r.normalized_query or "jadwal" in r.normalized_query


# ---------------------------------------------------------------------------
# STORE PERFORMANCE
# ---------------------------------------------------------------------------

def test_store_terlaris():
    r = QueryNormalizer.normalize("toko mana yang paling rame?")
    assert "tertinggi" in r.normalized_query or "terlaris" in r.normalized_query
    assert r.context_hint == "store"


def test_store_terendah():
    r = QueryNormalizer.normalize("toko mana yang sepi?")
    assert "terendah" in r.normalized_query


# ---------------------------------------------------------------------------
# PRODUCT PERFORMANCE
# ---------------------------------------------------------------------------

def test_product_terlaris():
    r = QueryNormalizer.normalize("produk paling gacor minggu ini apa?")
    assert "terlaris" in r.normalized_query
    assert r.context_hint == "product"


def test_product_list():
    r = QueryNormalizer.normalize("barang apa aja yang ada?")
    assert "produk" in r.normalized_query or "daftar" in r.normalized_query


# ---------------------------------------------------------------------------
# TOKEN-LEVEL NORMALIZATION (filler / pronoun / abbreviation)
# ---------------------------------------------------------------------------

def test_pronoun_gue():
    r = QueryNormalizer.normalize("stok saya berapa di gudang?")
    assert "pronoun" not in " ".join(r.applied_rules) or "saya" in r.normalized_query


def test_filler_removal():
    r = QueryNormalizer.normalize("tampilkan daftar toko dong sih")
    assert "dong" not in r.normalized_query
    assert "sih" not in r.normalized_query


def test_abbrev_yg():
    r = QueryNormalizer.normalize("toko yg ada piutang")
    assert "yang" in r.normalized_query


def test_temporal_hr_ini():
    r = QueryNormalizer.normalize("jadwal hr ini apa?")
    assert "hari ini" in r.normalized_query


# ---------------------------------------------------------------------------
# SAFE PASSTHROUGH (no false rewrites)
# ---------------------------------------------------------------------------

def test_passthrough_simple():
    r = QueryNormalizer.normalize("tampilkan daftar toko di Bandung")
    # Should not break a clean query
    assert "toko" in r.normalized_query


def test_passthrough_empty():
    r = QueryNormalizer.normalize("")
    assert r.normalized_query == ""


def test_passthrough_whitespace():
    r = QueryNormalizer.normalize("   ")
    assert r.normalized_query.strip() == ""


if __name__ == "__main__":
    import pytest
    pytest.main([__file__, "-v"])
