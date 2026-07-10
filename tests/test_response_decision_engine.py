# -*- coding: utf-8 -*-
"""
tests/test_response_decision_engine.py
Sprint 13 — Unit tests for Safe Answer Decision Engine
Run: python -m pytest tests/test_response_decision_engine.py -v
"""
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from core.intent_router import RoutingResult
from core.entity_extractor import ExtractedEntities
from core.query_planner import ExecutionPlan, QueryPlanner
from core.response_decision_engine import (
    ResponseDecisionEngine,
    DECISION_ANSWER_DIRECTLY,
    DECISION_ASK_CLARIFICATION,
    DECISION_NO_DATA_FOUND,
    DECISION_ENTITY_NOT_FOUND,
    DECISION_UNSUPPORTED_QUERY,
    DECISION_EXECUTION_ERROR,
    DECISION_INSUFFICIENT_CTX,
)


def make_route(domain, intent, confidence=0.9, needs_clarification=False):
    return RoutingResult(
        original_query="test",
        normalized_query="test",
        domain=domain,
        intent=intent,
        confidence=confidence,
        needs_clarification=needs_clarification,
    )


def make_plan(status, operation_name="op", unsupported_reason=None):
    return ExecutionPlan(
        domain="test",
        intent="test",
        entities={},
        plan_status=status,
        execution_target="test",
        operation_name=operation_name,
        unsupported_reason=unsupported_reason,
    )


def make_entities(**kwargs):
    e = ExtractedEntities()
    for k, v in kwargs.items():
        setattr(e, k, v)
    return e


# ---------------------------------------------------------------------------
# Guard 1: Unknown domain
# ---------------------------------------------------------------------------

def test_unknown_domain_returns_insufficient_context():
    route = make_route("unknown", "unknown", confidence=0.0)
    plan = make_plan("unsupported")
    dec = ResponseDecisionEngine.decide(route, make_entities(), plan, [], [])
    assert dec.decision_type == DECISION_INSUFFICIENT_CTX
    assert not dec.allow_answer_generation


# ---------------------------------------------------------------------------
# Guard 2: Low confidence → ask clarification
# ---------------------------------------------------------------------------

def test_low_confidence_triggers_clarification():
    route = make_route("stock_inventory", "van_stock_summary", confidence=0.4)
    plan = make_plan("unsupported")
    dec = ResponseDecisionEngine.decide(route, make_entities(), plan, [], [])
    assert dec.decision_type == DECISION_ASK_CLARIFICATION
    assert dec.clarification_question  # must not be empty
    assert not dec.allow_answer_generation


# ---------------------------------------------------------------------------
# Guard 3: Planner unsupported
# ---------------------------------------------------------------------------

def test_planner_unsupported_blocks_answer():
    route = make_route("store_performance", "some_weird_intent", confidence=0.8)
    plan = make_plan("unsupported")
    dec = ResponseDecisionEngine.decide(route, make_entities(), plan, [], [])
    assert dec.decision_type == DECISION_UNSUPPORTED_QUERY
    assert not dec.allow_answer_generation


# ---------------------------------------------------------------------------
# Guard 4: Planner clarification_needed
# ---------------------------------------------------------------------------

def test_planner_clarification_needed_proxied():
    route = make_route("stock_inventory", "product_stock_lookup", confidence=0.9)
    plan = make_plan("clarification_needed", unsupported_reason="Produk apa yang ingin Anda cek stoknya?")
    dec = ResponseDecisionEngine.decide(route, make_entities(), plan, [], [])
    assert dec.decision_type == DECISION_ASK_CLARIFICATION
    assert "Produk apa" in dec.clarification_question
    assert not dec.allow_answer_generation


# ---------------------------------------------------------------------------
# Guard 5: Execution error
# ---------------------------------------------------------------------------

def test_execution_error_blocks_answer():
    route = make_route("receivables", "overdue_list", confidence=0.9)
    plan = make_plan("ready")
    dec = ResponseDecisionEngine.decide(route, make_entities(), plan, [], [], exec_error="OperationalError: no such table")
    assert dec.decision_type == DECISION_EXECUTION_ERROR
    assert not dec.allow_answer_generation


# ---------------------------------------------------------------------------
# Guard 6: Empty result
# ---------------------------------------------------------------------------

def test_empty_result_returns_no_data():
    route = make_route("receivables", "overdue_list", confidence=0.9)
    plan = make_plan("ready")
    dec = ResponseDecisionEngine.decide(route, make_entities(), plan, [], [])
    assert dec.decision_type == DECISION_NO_DATA_FOUND
    assert not dec.allow_answer_generation
    assert dec.user_safe_message  # Must have a friendly message


def test_empty_result_with_store_name_includes_name():
    route = make_route("receivables", "store_receivable_lookup", confidence=0.9)
    plan = make_plan("ready")
    dec = ResponseDecisionEngine.decide(route, make_entities(store_name="abadi jaya"), plan, [], [])
    assert dec.decision_type == DECISION_NO_DATA_FOUND
    assert "abadi jaya" in dec.user_safe_message


# ---------------------------------------------------------------------------
# Guard 7: Entity plausibility
# ---------------------------------------------------------------------------

def test_product_name_mismatch_returns_entity_not_found():
    route = make_route("stock_inventory", "product_stock_lookup", confidence=0.9)
    plan = make_plan("ready")
    # Rows contain 'aqua' but user asked for 'indomie'
    rows = [{"nama_produk": "Aqua Mineral", "qty_karton": 10}]
    cols = ["nama_produk", "qty_karton"]
    dec = ResponseDecisionEngine.decide(route, make_entities(product_name="indomie"), plan, rows, cols)
    assert dec.decision_type == DECISION_ENTITY_NOT_FOUND
    assert not dec.allow_answer_generation


# ---------------------------------------------------------------------------
# Happy path
# ---------------------------------------------------------------------------

def test_happy_path_allows_answer():
    route = make_route("stock_inventory", "product_stock_lookup", confidence=0.9)
    plan = make_plan("ready")
    rows = [{"nama_produk": "Indomie Goreng", "qty_karton": 10}]
    cols = ["nama_produk", "qty_karton"]
    dec = ResponseDecisionEngine.decide(route, make_entities(product_name="indomie"), plan, rows, cols)
    assert dec.decision_type == DECISION_ANSWER_DIRECTLY
    assert dec.allow_answer_generation


def test_happy_path_no_entity_filter():
    route = make_route("stock_inventory", "van_stock_summary", confidence=0.9)
    plan = make_plan("ready")
    rows = [{"nama_produk": "Aqua", "qty_karton": 5}]
    cols = ["nama_produk", "qty_karton"]
    dec = ResponseDecisionEngine.decide(route, make_entities(), plan, rows, cols)
    assert dec.decision_type == DECISION_ANSWER_DIRECTLY
    assert dec.allow_answer_generation


if __name__ == "__main__":
    import pytest
    pytest.main([__file__, "-v"])
