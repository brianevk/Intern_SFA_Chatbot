# -*- coding: utf-8 -*-
"""
tests/test_query_planner.py
Sprint 12 — Unit tests for Query Planner
Run: python -m pytest tests/test_query_planner.py -v
"""
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from core.intent_router import RoutingResult
from core.entity_extractor import ExtractedEntities
from core.query_planner import QueryPlanner


def plan(domain: str, intent: str, entities: dict):
    route = RoutingResult(
        original_query="test",
        normalized_query="test",
        domain=domain,
        intent=intent,
        confidence=1.0,
        needs_clarification=False
    )
    ext = ExtractedEntities()
    for k, v in entities.items():
        setattr(ext, k, v)
        
    return QueryPlanner.plan(route, ext)

def test_plan_van_stock_summary():
    p = plan("stock_inventory", "van_stock_summary", {})
    assert p.plan_status == "ready"
    assert p.operation_name == "get_van_stock_summary"
    assert p.execution_target == "stock_repository"

def test_plan_product_stock_lookup_ready():
    p = plan("stock_inventory", "product_stock_lookup", {"product_name": "chitato"})
    assert p.plan_status == "ready"
    assert p.operation_name == "get_product_stock"
    assert p.operation_params["product_name"] == "chitato"

def test_plan_product_stock_lookup_clarification():
    p = plan("stock_inventory", "product_stock_lookup", {})
    assert p.plan_status == "clarification_needed"
    assert "Produk apa" in p.unsupported_reason

def test_plan_overdue_receivables():
    p = plan("receivables", "overdue_list", {})
    assert p.plan_status == "ready"
    assert p.operation_name == "get_overdue_receivables"
    assert p.execution_target == "receivables_repository"

def test_plan_store_receivables_ready():
    p = plan("receivables", "store_receivable_lookup", {"store_name": "abadi jaya"})
    assert p.plan_status == "ready"
    assert p.operation_name == "get_store_receivables"
    assert p.operation_params["store_name"] == "abadi jaya"

def test_plan_store_ranking_top():
    p = plan("store_performance", "top_store", {})
    assert p.plan_status == "ready"
    assert p.operation_name == "get_store_ranking"
    assert p.operation_params["ranking_metric"] == "top"

def test_plan_briefing():
    p = plan("daily_briefing", "briefing_summary", {})
    assert p.plan_status == "ready"
    assert p.operation_name == "get_daily_briefing"
    assert p.execution_target == "briefing_repository"

if __name__ == "__main__":
    import pytest
    pytest.main([__file__, "-v"])
