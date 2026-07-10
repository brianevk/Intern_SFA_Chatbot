# -*- coding: utf-8 -*-
"""
tests/test_final_answer_composer.py
Sprint 14 — Unit tests for Final Answer Composer
Run: python -m pytest tests/test_final_answer_composer.py -v
"""
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from core.entity_extractor import ExtractedEntities
from core.query_planner import ExecutionPlan
from core.response_decision_engine import (
    ResponseDecision,
    DECISION_ANSWER_DIRECTLY,
    DECISION_ASK_CLARIFICATION,
    DECISION_NO_DATA_FOUND,
)
from core.final_answer_composer import FinalAnswerComposer, ChatbotResponse

def make_decision(type_val, allow=True, msg="", domain="test", intent="test"):
    return ResponseDecision(
        decision_type=type_val,
        domain=domain,
        intent=intent,
        original_query="test",
        normalized_query="test",
        entities={},
        allow_answer_generation=allow,
        user_safe_message=msg,
    )

def make_entities(**kwargs):
    e = ExtractedEntities()
    for k, v in kwargs.items():
        setattr(e, k, v)
    return e

def make_plan():
    return ExecutionPlan("test", "test", {}, "ready", "test", "test")

def test_safe_response_composition():
    # If decision does not allow answering, it should return a safe response
    dec = make_decision(DECISION_ASK_CLARIFICATION, allow=False, msg="Pilih satu:")
    dec.clarification_options = ["Opsi A", "Opsi B"]
    
    resp = FinalAnswerComposer.compose(dec, [], [], make_entities(), make_plan())
    
    assert resp.response_type == "clarification"
    assert "Pilih satu:" in resp.main_text
    assert "- Opsi A" in resp.main_text
    assert "Opsi A" in resp.followup_suggestions

def test_stock_van_summary_composition():
    dec = make_decision(DECISION_ANSWER_DIRECTLY, True, "", "stock_inventory", "van_stock_summary")
    rows = [
        {"nama_produk": "Aqua", "qty_karton": 5, "qty_pcs": 10},
        {"nama_produk": "Indomie", "qty_karton": 0, "qty_pcs": 0}
    ]
    cols = ["nama_produk", "qty_karton", "qty_pcs"]
    
    resp = FinalAnswerComposer.compose(dec, rows, cols, make_entities(), make_plan())
    
    assert resp.response_type == "direct_answer"
    assert "2 item" in resp.main_text
    assert len(resp.cards) == 2
    
    # Check card formatting
    c1 = resp.cards[0]
    assert c1.title == "Aqua"
    assert c1.value == "5 karton, 10 pcs"
    assert c1.badge_color == "green"
    
    c2 = resp.cards[1]
    assert c2.title == "Indomie"
    assert c2.value == "0 karton, 0 pcs"
    assert c2.badge_color == "red"
    assert c2.badge == "Habis"

def test_receivables_overdue_composition():
    dec = make_decision(DECISION_ANSWER_DIRECTLY, True, "", "receivables", "overdue_list")
    rows = [
        {"nama_toko": "Toko A", "sisa_tagihan": 1500000, "jatuh_tempo": "2023-01-01", "status_bayar": "Overdue"}
    ]
    cols = ["nama_toko", "sisa_tagihan", "jatuh_tempo", "status_bayar"]
    
    resp = FinalAnswerComposer.compose(dec, rows, cols, make_entities(), make_plan())
    
    assert resp.response_type == "direct_answer"
    assert "1 tagihan overdue" in resp.main_text
    assert "1,5 jt" in resp.main_text or "1,500,000" in resp.main_text or "1.500.000" in resp.main_text
    
    assert len(resp.cards) == 1
    c = resp.cards[0]
    assert c.title == "Toko A"
    assert "1,5" in c.value or "15" in c.value
    assert c.badge == "Overdue"
    assert c.badge_color == "red"

def test_store_top_composition():
    dec = make_decision(DECISION_ANSWER_DIRECTLY, True, "", "store_performance", "top_store")
    rows = [
        {"nama_toko": "Toko C", "omzet": 5000000, "kelas_pareto": "A"},
        {"nama_toko": "Toko D", "omzet": 3000000, "kelas_pareto": "B"}
    ]
    cols = ["nama_toko", "omzet", "kelas_pareto"]
    
    resp = FinalAnswerComposer.compose(dec, rows, cols, make_entities(), make_plan())
    
    assert resp.response_type == "ranking_summary"
    assert "🏆" in resp.main_text
    assert "Toko C" in resp.main_text
    assert len(resp.cards) == 2
    
    c = resp.cards[0]
    assert c.title == "Toko C"
    assert c.badge == "A"
    assert c.badge_color == "green"

def test_daily_briefing_composition():
    dec = make_decision(DECISION_ANSWER_DIRECTLY, True, "", "daily_briefing", "morning_briefing")
    rows = [{"visit_selesai": 2, "omzet_hari_ini": 1500000, "sisa_visit": 5}]
    cols = ["visit_selesai", "omzet_hari_ini", "sisa_visit"]
    
    resp = FinalAnswerComposer.compose(dec, rows, cols, make_entities(), make_plan())
    
    assert resp.response_type == "briefing_summary"
    assert "Briefing pagi ini" in resp.main_text
    assert "2 kunjungan" in resp.main_text
    assert "1.5" in resp.main_text or "1,5" in resp.main_text or "15" in resp.main_text
    assert "5 outlet" in resp.main_text
    
    assert len(resp.cards) == 3

if __name__ == "__main__":
    import pytest
    pytest.main([__file__, "-v"])
