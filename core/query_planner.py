# -*- coding: utf-8 -*-
"""
core/query_planner.py
Sprint 12 — Query Planner & Execution Mapping Layer

Transforms routing results and extracted entities into an executable plan.
"""

from __future__ import annotations
from dataclasses import dataclass, field
from typing import Dict, Any, Optional

from core.intent_router import RoutingResult
from core.entity_extractor import ExtractedEntities


@dataclass
class ExecutionPlan:
    domain: str
    intent: str
    entities: dict
    plan_status: str  # "ready", "clarification_needed", "unsupported"
    execution_target: str
    operation_name: str
    operation_params: Dict[str, Any] = field(default_factory=dict)
    unsupported_reason: Optional[str] = None


class QueryPlanner:
    """
    Determines how to execute a routed query using static business operations.
    """

    @classmethod
    def plan(cls, route: RoutingResult, entities: ExtractedEntities) -> ExecutionPlan:
        # Default fallback
        plan = ExecutionPlan(
            domain=route.domain,
            intent=route.intent,
            entities=entities.to_dict(),
            plan_status="unsupported",
            execution_target="none",
            operation_name="unknown"
        )
        
        # If router is not confident, let LLM handle it or ask for clarification
        if route.needs_clarification or route.domain == "unknown":
            plan.plan_status = "unsupported"
            return plan

        # --- 1. STOCK INVENTORY ---
        if route.domain == "stock_inventory":
            plan.execution_target = "stock_repository"
            
            if route.intent == "van_stock_summary":
                plan.operation_name = "get_van_stock_summary"
                plan.plan_status = "ready"
                
            elif route.intent == "low_stock_check":
                plan.operation_name = "get_low_stock"
                plan.plan_status = "ready"
                
            elif route.intent == "product_stock_lookup":
                if not entities.product_name:
                    plan.plan_status = "clarification_needed"
                    plan.unsupported_reason = "Produk apa yang ingin Anda cek stoknya?"
                else:
                    plan.operation_name = "get_product_stock"
                    plan.operation_params = {"product_name": entities.product_name}
                    plan.plan_status = "ready"

        # --- 2. RECEIVABLES ---
        elif route.domain == "receivables":
            plan.execution_target = "receivables_repository"
            
            if route.intent == "overdue_list":
                plan.operation_name = "get_overdue_receivables"
                plan.plan_status = "ready"
                
            elif route.intent == "receivable_list":
                plan.operation_name = "get_receivable_list"
                if entities.store_name:
                    plan.operation_params = {"store_name": entities.store_name}
                plan.plan_status = "ready"
                
            elif route.intent == "store_receivable_lookup":
                if not entities.store_name:
                    plan.plan_status = "clarification_needed"
                    plan.unsupported_reason = "Toko mana yang ingin Anda cek piutangnya?"
                else:
                    plan.operation_name = "get_store_receivables"
                    plan.operation_params = {"store_name": entities.store_name}
                    plan.plan_status = "ready"

        # --- 3. STORE PERFORMANCE ---
        elif route.domain == "store_performance":
            plan.execution_target = "store_repository"
            
            if route.intent in ["top_store", "bottom_store"]:
                plan.operation_name = "get_store_ranking"
                plan.operation_params = {"ranking_metric": "top" if route.intent == "top_store" else "bottom"}
                plan.plan_status = "ready"
                
            elif route.intent == "store_no_order":
                plan.operation_name = "get_stores_no_order"
                plan.plan_status = "ready"
                
            elif route.intent == "store_performance_lookup":
                if not entities.store_name:
                    plan.plan_status = "clarification_needed"
                    plan.unsupported_reason = "Performa toko mana yang ingin Anda cek?"
                else:
                    plan.operation_name = "get_store_performance"
                    plan.operation_params = {"store_name": entities.store_name}
                    plan.plan_status = "ready"
                    
            elif route.intent == "store_list":
                plan.operation_name = "get_store_list"
                plan.plan_status = "ready"

        # --- 4. PRODUCT PERFORMANCE ---
        elif route.domain == "product_performance":
            plan.execution_target = "product_repository"
            
            if route.intent in ["top_product", "bottom_product"]:
                plan.operation_name = "get_product_ranking"
                plan.operation_params = {"ranking_metric": "top" if route.intent == "top_product" else "bottom"}
                plan.plan_status = "ready"
                
            elif route.intent == "product_price":
                if not entities.product_name:
                    plan.plan_status = "clarification_needed"
                    plan.unsupported_reason = "Harga produk apa yang ingin Anda cek?"
                else:
                    plan.operation_name = "get_product_price"
                    plan.operation_params = {"product_name": entities.product_name}
                    plan.plan_status = "ready"
                    
            elif route.intent == "product_list":
                plan.operation_name = "get_product_list"
                plan.plan_status = "ready"

        # --- 5. VISIT PLANNING ---
        elif route.domain == "visit_planning":
            plan.execution_target = "visit_repository"
            
            if route.intent == "priority_visit":
                plan.operation_name = "get_priority_visits"
                plan.plan_status = "ready"
                
            elif route.intent == "route_today":
                plan.operation_name = "get_todays_route"
                plan.plan_status = "ready"

            elif route.intent == "visit_list":
                plan.operation_name = "get_todays_route"
                plan.plan_status = "ready"

        # --- 6. DAILY BRIEFING ---
        elif route.domain == "daily_briefing":
            plan.execution_target = "briefing_repository"
            
            if route.intent in ["briefing_summary", "agenda_lookup"]:
                plan.operation_name = "get_daily_briefing"
                plan.plan_status = "ready"

        return plan
