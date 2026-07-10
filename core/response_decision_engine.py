# -*- coding: utf-8 -*-
"""
core/response_decision_engine.py
Sprint 13 — Clarification Engine, Anti-Hallucination Guardrails & Safe Answer Decision Layer

This module decides, BEFORE final answer generation, whether the chatbot should:
  1. answer_directly     — execution result is valid, no ambiguity
  2. ask_clarification   — query is underspecified; prompt user with actionable question
  3. unsupported_query   — no execution path exists for this intent
  4. entity_not_found    — a required entity was named but not found in data
  5. no_data_found       — query ran successfully but returned zero rows
  6. execution_error     — execution produced an error
  7. insufficient_context — router confidence too low to proceed safely
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, Any, List, Optional

from core.intent_router import RoutingResult
from core.entity_extractor import ExtractedEntities
from core.query_planner import ExecutionPlan


# ---------------------------------------------------------------------------
# Response Decision Model
# ---------------------------------------------------------------------------

DECISION_ANSWER_DIRECTLY    = "answer_directly"
DECISION_ASK_CLARIFICATION  = "ask_clarification"
DECISION_UNSUPPORTED_QUERY  = "unsupported_query"
DECISION_ENTITY_NOT_FOUND   = "entity_not_found"
DECISION_NO_DATA_FOUND      = "no_data_found"
DECISION_EXECUTION_ERROR    = "execution_error"
DECISION_INSUFFICIENT_CTX   = "insufficient_context"


@dataclass
class ResponseDecision:
    decision_type: str                          # One of the DECISION_ constants above
    domain: str
    intent: str
    original_query: str
    normalized_query: str
    entities: dict
    allow_answer_generation: bool               # True only for answer_directly
    decision_reason: str = ""
    clarification_question: str = ""
    clarification_options: List[str] = field(default_factory=list)
    user_safe_message: str = ""
    debug_notes: str = ""


# ---------------------------------------------------------------------------
# Clarification Questions per Domain + Intent
# ---------------------------------------------------------------------------

_CLARIFICATIONS: Dict[str, Dict[str, dict]] = {
    "stock_inventory": {
        "_default": {
            "q": "Mau cek stok apa dulu? Misalnya: stok van saya, stok produk tertentu, atau semua stok?",
            "opts": ["Stok van saya", "Stok produk tertentu", "Lihat semua stok"],
        },
        "product_stock_lookup": {
            "q": "Produk apa yang ingin Anda cek stoknya?",
            "opts": [],
        },
        "low_stock_check": {
            "q": "Mau cek stok yang hampir habis di van atau di gudang?",
            "opts": ["Stok hampir habis di van", "Stok habis di gudang", "Semua yang habis"],
        },
    },
    "receivables": {
        "_default": {
            "q": "Mau lihat piutang apa? Misalnya: semua piutang, piutang overdue, atau piutang toko tertentu?",
            "opts": ["Semua piutang", "Piutang overdue/telat", "Piutang toko tertentu"],
        },
        "store_receivable_lookup": {
            "q": "Piutang toko mana yang ingin Anda cek?",
            "opts": [],
        },
    },
    "store_performance": {
        "_default": {
            "q": "Mau lihat performa toko mana? Atau mau lihat ranking omzet semua toko?",
            "opts": ["Ranking toko terbaik", "Ranking toko terendah", "Toko yang belum order", "Performa toko tertentu"],
        },
        "store_performance_lookup": {
            "q": "Performa toko mana yang ingin Anda cek?",
            "opts": [],
        },
    },
    "product_performance": {
        "_default": {
            "q": "Mau lihat performa produk apa? Misalnya: produk terlaris, slow moving, atau harga produk tertentu?",
            "opts": ["Produk terlaris", "Produk paling sepi", "Harga produk tertentu"],
        },
        "product_price": {
            "q": "Harga produk apa yang ingin Anda cek?",
            "opts": [],
        },
    },
    "visit_planning": {
        "_default": {
            "q": "Mau lihat rute kunjungan hari ini atau prioritas toko yang harus dikunjungi?",
            "opts": ["Rute kunjungan hari ini", "Prioritas toko kelas A"],
        },
    },
    "daily_briefing": {
        "_default": {
            "q": "Mau lihat briefing harian Anda hari ini?",
            "opts": ["Ya, tampilkan briefing hari ini"],
        },
    },
}

# ---------------------------------------------------------------------------
# Safe Answer Decision Engine
# ---------------------------------------------------------------------------

class ResponseDecisionEngine:
    """
    Evaluates the structured pipeline outputs from Sprint 9-12 and determines
    the appropriate response strategy before answer generation occurs.
    """

    @classmethod
    def decide(
        cls,
        route: RoutingResult,
        entities: ExtractedEntities,
        plan: ExecutionPlan,
        rows: List[Dict[str, Any]],
        cols: List[str],
        exec_error: Optional[str] = None,
    ) -> ResponseDecision:
        """
        Evaluate all signals and return a ResponseDecision.

        Args:
            route       : Result from Sprint 10 (domain, intent, confidence)
            entities    : Result from Sprint 11 (extracted params)
            plan        : Result from Sprint 12 (planned operation)
            rows        : Executed query result rows (may be empty)
            cols        : Column names from execution
            exec_error  : Error string from executor, if any
        """
        base = dict(
            domain=route.domain,
            intent=route.intent,
            original_query=route.original_query,
            normalized_query=route.normalized_query,
            entities=entities.to_dict(),
        )

        # ── Guard 1: Domain completely unknown ─────────────────────────────
        if route.domain == "unknown":
            return ResponseDecision(
                **base,
                decision_type=DECISION_INSUFFICIENT_CTX,
                allow_answer_generation=False,
                decision_reason="domain_unknown",
                user_safe_message=(
                    "Maaf, saya belum bisa memahami pertanyaan tersebut dalam konteks bisnis SFA. "
                    "Silakan coba tanya tentang stok, piutang, performa toko, produk, kunjungan, atau briefing harian."
                ),
            )

        # ── Guard 2: Router confidence too low → ask clarification ─────────
        if route.needs_clarification or route.confidence < 0.55:
            clar = cls._get_clarification(route.domain, route.intent)
            return ResponseDecision(
                **base,
                decision_type=DECISION_ASK_CLARIFICATION,
                allow_answer_generation=False,
                decision_reason=f"low_router_confidence:{route.confidence:.2f}",
                clarification_question=clar["q"],
                clarification_options=clar["opts"],
                user_safe_message=clar["q"],
            )

        # ── Guard 3: Planner couldn't map intent → unsupported ─────────────
        if plan.plan_status == "unsupported":
            return ResponseDecision(
                **base,
                decision_type=DECISION_UNSUPPORTED_QUERY,
                allow_answer_generation=False,
                decision_reason="planner_unsupported_path",
                user_safe_message=(
                    f"Maaf, fitur untuk '{route.intent}' di domain '{route.domain}' "
                    "belum tersedia saat ini."
                ),
                debug_notes=f"plan.operation_name={plan.operation_name}",
            )

        # ── Guard 4: Planner needs clarification → pass through the question
        if plan.plan_status == "clarification_needed":
            clar_q = plan.unsupported_reason or cls._get_clarification(route.domain, route.intent)["q"]
            return ResponseDecision(
                **base,
                decision_type=DECISION_ASK_CLARIFICATION,
                allow_answer_generation=False,
                decision_reason="entity_missing_for_intent",
                clarification_question=clar_q,
                clarification_options=cls._get_clarification(route.domain, route.intent)["opts"],
                user_safe_message=clar_q,
            )

        # ── Guard 5: Execution error ────────────────────────────────────────
        if exec_error:
            return ResponseDecision(
                **base,
                decision_type=DECISION_EXECUTION_ERROR,
                allow_answer_generation=False,
                decision_reason=f"db_execution_error: {exec_error[:120]}",
                user_safe_message=(
                    "Maaf, terjadi kesalahan saat mengambil data. "
                    "Silakan coba lagi atau hubungi administrator."
                ),
            )

        # ── Guard 6: Empty result → no data, not a hallucination-worthy moment
        if not rows:
            return ResponseDecision(
                **base,
                decision_type=DECISION_NO_DATA_FOUND,
                allow_answer_generation=False,
                decision_reason="execution_returned_zero_rows",
                user_safe_message=cls._empty_message(route.domain, route.intent, entities),
            )

        # ── Guard 7: Named entity in query but data looks suspicious ────────
        # (e.g., product_name extracted but result columns don't mention it)
        entity_check = cls._entity_plausibility_check(entities, rows, cols)
        if not entity_check["ok"]:
            return ResponseDecision(
                **base,
                decision_type=DECISION_ENTITY_NOT_FOUND,
                allow_answer_generation=False,
                decision_reason=entity_check["reason"],
                user_safe_message=entity_check["message"],
            )

        # ── All guards passed → safe to generate answer ─────────────────────
        return ResponseDecision(
            **base,
            decision_type=DECISION_ANSWER_DIRECTLY,
            allow_answer_generation=True,
            decision_reason="all_guards_passed",
            user_safe_message="",
        )

    # ────────────────────────────────────────────────────────────────────────
    # Private helpers
    # ────────────────────────────────────────────────────────────────────────

    @classmethod
    def _get_clarification(cls, domain: str, intent: str) -> dict:
        """Return the best matching clarification Q&A for a domain+intent."""
        domain_map = _CLARIFICATIONS.get(domain, {})
        specific   = domain_map.get(intent)
        if specific:
            return specific
        default = domain_map.get("_default")
        if default:
            return default
        return {
            "q": "Bisa dijelaskan lebih spesifik pertanyaan Anda?",
            "opts": [],
        }

    @classmethod
    def _empty_message(cls, domain: str, intent: str, entities: ExtractedEntities) -> str:
        """Return a user-friendly, domain-aware empty-result message."""
        if domain == "stock_inventory":
            prod = entities.product_name
            if prod:
                return f"Tidak ditemukan data stok untuk produk '{prod}'. Pastikan nama produk sudah benar."
            return "Tidak ditemukan data stok untuk filter yang Anda berikan."
        if domain == "receivables":
            store = entities.store_name
            if store:
                return f"Tidak ada piutang yang ditemukan untuk toko '{store}'."
            return "Tidak ada data piutang yang ditemukan untuk filter yang Anda berikan."
        if domain == "store_performance":
            store = entities.store_name
            if store:
                return f"Tidak ditemukan data performa untuk toko '{store}'. Cek kembali nama toko."
            return "Tidak ada data performa toko yang ditemukan."
        if domain == "product_performance":
            prod = entities.product_name
            if prod:
                return f"Tidak ditemukan data penjualan untuk produk '{prod}'."
            return "Tidak ada data performa produk yang ditemukan."
        if domain == "visit_planning":
            return "Tidak ada jadwal kunjungan yang ditemukan untuk hari ini."
        if domain == "daily_briefing":
            return "Tidak ada data briefing yang tersedia untuk hari ini."
        return "Tidak ada data yang ditemukan untuk permintaan Anda."

    @classmethod
    def _entity_plausibility_check(
        cls,
        entities: ExtractedEntities,
        rows: List[Dict[str, Any]],
        cols: List[str],
    ) -> dict:
        """
        Lightweight sanity check: if user named a product/store but the result
        rows look empty or obviously wrong, flag it.
        This is intentionally conservative — we only fail fast on clear signals.
        """
        # If a named product was requested, verify it actually appears in results
        if entities.product_name:
            name_lower = entities.product_name.lower()
            # Check if any row contains a product column with something meaningful
            product_cols = [c for c in cols if "produk" in c.lower() or "nama" in c.lower()]
            if product_cols:
                found_any = any(
                    str(row.get(product_cols[0], "")).lower().startswith(name_lower[:3])
                    for row in rows
                )
                if not found_any:
                    return {
                        "ok": False,
                        "reason": f"product_name_mismatch:{entities.product_name}",
                        "message": (
                            f"Data untuk produk '{entities.product_name}' tidak ditemukan. "
                            "Pastikan nama produk sudah sesuai dengan data master."
                        ),
                    }

        return {"ok": True, "reason": "", "message": ""}
