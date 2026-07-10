# -*- coding: utf-8 -*-
"""
core/final_answer_composer.py
Sprint 14 — Final Answer Composer & Conversational Business Response Rendering

Transforms structured pipeline outputs (Sprint 9-13) into polished,
business-friendly chatbot response payloads for SFA field salesmen.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

from core.intent_router import RoutingResult
from core.entity_extractor import ExtractedEntities
from core.query_planner import ExecutionPlan
from core.response_decision_engine import (
    ResponseDecision,
    DECISION_ANSWER_DIRECTLY,
    DECISION_ASK_CLARIFICATION,
    DECISION_NO_DATA_FOUND,
    DECISION_ENTITY_NOT_FOUND,
    DECISION_UNSUPPORTED_QUERY,
    DECISION_EXECUTION_ERROR,
    DECISION_INSUFFICIENT_CTX,
)


# ---------------------------------------------------------------------------
# Response Payload Models
# ---------------------------------------------------------------------------

@dataclass
class CardPayload:
    card_type: str          # "metric", "list_item", "alert", "info"
    title: str
    value: str = ""
    subtitle: str = ""
    badge: str = ""         # e.g. "Overdue", "Kelas A"
    badge_color: str = ""   # "red", "green", "yellow"

@dataclass
class ChatbotResponse:
    response_type: str                              # One of: direct_answer, ranking_summary,
                                                    # briefing_summary, clarification,
                                                    # entity_not_found, no_data, unsupported, error
    main_text: str                                  # Primary conversational text shown in chat
    tts_text: str = ""                              # Shorter TTS-friendly version
    cards: List[CardPayload] = field(default_factory=list)
    table_payload: Optional[Dict[str, Any]] = None  # {columns, rows} for UI table
    followup_suggestions: List[str] = field(default_factory=list)
    context_metadata: Dict[str, Any] = field(default_factory=dict)


# ---------------------------------------------------------------------------
# Follow-up suggestions per domain
# ---------------------------------------------------------------------------

_FOLLOWUPS: Dict[str, Dict[str, List[str]]] = {
    "stock_inventory": {
        "van_stock_summary": [
            "Produk mana yang stoknya paling tipis?",
            "Cek stok produk tertentu",
        ],
        "product_stock_lookup": [
            "Lihat semua stok van saya",
            "Produk lain yang stoknya hampir habis",
        ],
        "low_stock_check": [
            "Lihat semua stok van saya",
            "Rekomendasikan produk untuk restock",
        ],
        "_default": ["Lihat semua stok van saya"],
    },
    "receivables": {
        "overdue_list": [
            "Berapa total piutang overdue saya?",
            "Toko mana yang outstanding-nya paling besar?",
        ],
        "receivable_list": [
            "Tampilkan piutang yang sudah overdue",
            "Prioritas toko untuk ditagih",
        ],
        "store_receivable_lookup": [
            "Lihat semua piutang overdue",
            "Toko lain yang belum bayar",
        ],
        "_default": ["Tampilkan piutang overdue", "Daftar semua piutang"],
    },
    "store_performance": {
        "top_store": [
            "Tampilkan omzet 5 toko terbawah",
            "Toko mana yang belum order minggu ini?",
        ],
        "bottom_store": [
            "Tampilkan 5 toko terbaik",
            "Alasan toko tersebut menurun?",
        ],
        "store_no_order": [
            "Tampilkan ranking omzet toko",
            "Jadwalkan kunjungan ke toko tersebut",
        ],
        "_default": ["Ranking omzet toko terbaik", "Toko yang belum order"],
    },
    "product_performance": {
        "top_product": [
            "Produk mana yang paling sepi?",
            "Stok produk terlaris di van saya",
        ],
        "bottom_product": [
            "Produk mana yang terlaris?",
            "Strategi dorong produk slow moving",
        ],
        "product_price": [
            "Produk lain dan harganya",
            "Stok produk ini di van saya",
        ],
        "_default": ["Produk terlaris minggu ini", "Lihat daftar produk"],
    },
    "visit_planning": {
        "priority_visit": [
            "Tampilkan rute lengkap hari ini",
            "Toko mana yang sudah lama tidak dikunjungi?",
        ],
        "route_today": [
            "Toko prioritas kelas A yang harus dikunjungi",
            "Toko yang belum order bulan ini",
        ],
        "_default": ["Prioritas kunjungan hari ini", "Toko yang belum order"],
    },
    "daily_briefing": {
        "_default": [
            "Tampilkan piutang overdue hari ini",
            "Stok van saya sekarang",
            "Rute kunjungan hari ini",
        ],
    },
}


def _get_followups(domain: str, intent: str) -> List[str]:
    d = _FOLLOWUPS.get(domain, {})
    return d.get(intent) or d.get("_default") or []


# ---------------------------------------------------------------------------
# Formatting helpers
# ---------------------------------------------------------------------------

def _fmt_rp(value: Any) -> str:
    """Format numeric value as Indonesian Rupiah string."""
    try:
        if isinstance(value, (int, float)):
            v = float(value)
        else:
            # Only do string replacement if it's a string
            v = float(str(value).replace(",", ""))
        
        if v >= 1_000_000_000:
            return f"Rp {v/1_000_000_000:.1f} M".replace(".", ",")
        if v >= 1_000_000:
            return f"Rp {v/1_000_000:.1f} jt".replace(".", ",")
        if v >= 1_000:
            return f"Rp {v:,.0f}".replace(",", ".")
        return f"Rp {int(v)}"
    except Exception:
        return str(value)


def _is_currency_col(col: str) -> bool:
    kws = {"nilai", "omzet", "tagihan", "piutang", "total", "subtotal", "bayar", "harga"}
    return any(k in col.lower() for k in kws)


def _fmt_val(col: str, value: Any) -> str:
    if value is None:
        return "-"
    if _is_currency_col(col):
        return _fmt_rp(value)
    return str(value)


def _name_col(cols: List[str], *candidates: str) -> Optional[str]:
    """Find first column name that matches one of the candidate substrings."""
    cl = [c.lower() for c in cols]
    for cand in candidates:
        for i, c in enumerate(cl):
            if cand in c:
                return cols[i]
    return None


# ---------------------------------------------------------------------------
# Domain-specific composers
# ---------------------------------------------------------------------------

class _StockComposer:
    @staticmethod
    def compose(
        rows: List[Dict], cols: List[str],
        entities: ExtractedEntities, intent: str,
    ) -> ChatbotResponse:
        n = len(rows)
        name_col = _name_col(cols, "nama_produk", "produk")
        loc_col  = _name_col(cols, "gudang", "lokasi", "van")
        qty_k    = _name_col(cols, "qty_karton", "karton")
        qty_p    = _name_col(cols, "qty_pcs", "pcs")

        cards: List[CardPayload] = []
        for r in rows[:5]:
            nm  = r.get(name_col or "", "-") if name_col else "-"
            loc = r.get(loc_col or "", "")   if loc_col  else ""
            qk  = r.get(qty_k or "", 0)      if qty_k    else 0
            qp  = r.get(qty_p or "", 0)      if qty_p    else 0
            val = f"{qk} karton, {qp} pcs"
            badge_clr = "red" if (int(qk or 0) == 0 and int(qp or 0) == 0) else "green"
            badge     = "Habis" if badge_clr == "red" else ""
            cards.append(CardPayload("metric", nm, val, loc or "Van", badge=badge, badge_color=badge_clr))

        if intent == "product_stock_lookup" and entities.product_name:
            if n == 0:
                main = f"Stok **{entities.product_name}** tidak ditemukan di data van kamu."
            elif n == 1:
                r = rows[0]
                qk = r.get(qty_k or "", 0) if qty_k else 0
                qp = r.get(qty_p or "", 0) if qty_p else 0
                loc = r.get(loc_col or "", "van kamu") if loc_col else "van kamu"
                if int(qk or 0) == 0 and int(qp or 0) == 0:
                    main = f"Stok **{entities.product_name}** di {loc} sudah **habis**. Pertimbangkan untuk restock segera."
                else:
                    main = f"Stok **{entities.product_name}** di {loc}: **{qk} karton, {qp} pcs**."
            else:
                main = f"Ditemukan {n} lokasi dengan stok **{entities.product_name}**."
        elif intent == "low_stock_check":
            main = f"Ada **{n} produk** yang stoknya habis di van kamu." if n else "Semua stok di van kamu masih aman."
        else:
            main = f"Berikut ringkasan stok van kamu — ditemukan **{n} item**."

        tts = main.replace("**", "")
        return ChatbotResponse(
            response_type="direct_answer",
            main_text=main,
            tts_text=tts,
            cards=cards,
            table_payload={"columns": cols, "rows": rows},
            followup_suggestions=_get_followups("stock_inventory", intent),
            context_metadata={"domain": "stock_inventory", "intent": intent, "row_count": n},
        )


class _ReceivablesComposer:
    @staticmethod
    def compose(
        rows: List[Dict], cols: List[str],
        entities: ExtractedEntities, intent: str,
    ) -> ChatbotResponse:
        n = len(rows)
        store_col   = _name_col(cols, "nama_toko", "toko")
        amount_col  = _name_col(cols, "sisa_tagihan", "total_piutang", "tagihan")
        faktur_col  = _name_col(cols, "no_faktur", "faktur")
        status_col  = _name_col(cols, "status_bayar")
        due_col     = _name_col(cols, "jatuh_tempo")

        cards: List[CardPayload] = []
        total = 0.0

        for r in rows[:5]:
            store  = r.get(store_col or "", "-")     if store_col  else "-"
            amount = r.get(amount_col or "", 0)      if amount_col else 0
            due    = r.get(due_col or "", "")        if due_col    else ""
            status = r.get(status_col or "", "")     if status_col else ""
            faktur = r.get(faktur_col or "", "")     if faktur_col else ""
            try:
                total += float(amount or 0)
            except Exception:
                pass
            badge = "Overdue" if "jatuh" in str(status).lower() or "tempo" in str(status).lower() else (status or "")
            badge_clr = "red" if badge == "Overdue" else "yellow"
            sub = f"Jatuh tempo: {due}" if due else (faktur or "")
            cards.append(CardPayload("metric", store, _fmt_rp(amount), sub, badge=badge, badge_color=badge_clr))

        if intent == "overdue_list":
            main = (
                f"Ada **{n} tagihan overdue** di area kamu, total sekitar **{_fmt_rp(total)}**."
                if n else "Tidak ada tagihan overdue saat ini. Semua pembayaran aman! ✅"
            )
        elif intent == "store_receivable_lookup" and entities.store_name:
            main = (
                f"Ditemukan **{n} faktur belum lunas** untuk toko **{entities.store_name}**, "
                f"total **{_fmt_rp(total)}**."
                if n else f"Toko **{entities.store_name}** tidak memiliki piutang yang outstanding."
            )
        else:
            main = (
                f"Ditemukan **{n} toko** dengan total piutang **{_fmt_rp(total)}**."
                if n else "Tidak ada data piutang yang ditemukan."
            )

        tts = main.replace("**", "")
        return ChatbotResponse(
            response_type="ranking_summary" if n > 1 else "direct_answer",
            main_text=main,
            tts_text=tts,
            cards=cards,
            table_payload={"columns": cols, "rows": rows},
            followup_suggestions=_get_followups("receivables", intent),
            context_metadata={"domain": "receivables", "intent": intent, "row_count": n, "total_amount": total},
        )


class _StoreComposer:
    @staticmethod
    def compose(
        rows: List[Dict], cols: List[str],
        entities: ExtractedEntities, intent: str,
    ) -> ChatbotResponse:
        n = len(rows)
        store_col  = _name_col(cols, "nama_toko", "toko")
        omzet_col  = _name_col(cols, "omzet", "total_nilai", "total_omzet", "penjualan")
        trx_col    = _name_col(cols, "total_transaksi", "transaksi")
        pareto_col = _name_col(cols, "kelas_pareto", "pareto")
        order_col  = _name_col(cols, "last_order", "terakhir")

        cards: List[CardPayload] = []
        for i, r in enumerate(rows[:5]):
            store  = r.get(store_col or "", "-")   if store_col  else f"Toko #{i+1}"
            omzet  = r.get(omzet_col or "", 0)     if omzet_col  else 0
            pareto = r.get(pareto_col or "", "")   if pareto_col else ""
            badge_clr = {"A": "green", "B": "yellow", "C": "red"}.get(str(pareto), "")
            sub = f"Kelas {pareto}" if pareto else ""
            cards.append(CardPayload("metric", store, _fmt_rp(omzet) if omzet_col else "", sub, badge=pareto, badge_color=badge_clr))

        if intent == "top_store":
            leader = rows[0].get(store_col or "", "?") if store_col and rows else "?"
            top_omzet = rows[0].get(omzet_col or "", 0) if omzet_col and rows else 0
            main = f"🏆 Toko dengan omzet tertinggi adalah **{leader}** dengan **{_fmt_rp(top_omzet)}**."
            if n > 1:
                main += f" Berikut {min(n, 5)} besar:"
        elif intent == "bottom_store":
            main = f"📉 Berikut **{min(n, 5)} toko** dengan omzet terendah yang perlu perhatian:"
        elif intent == "store_no_order":
            main = f"⚠️ Ada **{n} outlet** yang tidak/belum pernah order. Perlu tindak lanjut segera."
        elif intent == "store_performance_lookup" and entities.store_name:
            if rows:
                omzet = rows[0].get(omzet_col or "", 0) if omzet_col else 0
                main = f"Performa toko **{entities.store_name}**: total omzet **{_fmt_rp(omzet)}**."
            else:
                main = f"Tidak ditemukan data performa untuk toko **{entities.store_name}**."
        else:
            main = f"Ditemukan **{n} toko** sesuai filter kamu."

        tts = main.replace("**", "").replace("🏆 ", "").replace("📉 ", "").replace("⚠️ ", "")
        return ChatbotResponse(
            response_type="ranking_summary",
            main_text=main,
            tts_text=tts,
            cards=cards,
            table_payload={"columns": cols, "rows": rows},
            followup_suggestions=_get_followups("store_performance", intent),
            context_metadata={"domain": "store_performance", "intent": intent, "row_count": n},
        )


class _ProductComposer:
    @staticmethod
    def compose(
        rows: List[Dict], cols: List[str],
        entities: ExtractedEntities, intent: str,
    ) -> ChatbotResponse:
        n = len(rows)
        prod_col   = _name_col(cols, "nama_produk", "produk")
        sales_col  = _name_col(cols, "total_penjualan", "subtotal", "penjualan")
        harga_col  = _name_col(cols, "harga_jual_karton", "harga_karton")
        harga_p    = _name_col(cols, "harga_jual_pcs", "harga_pcs")

        cards: List[CardPayload] = []
        for r in rows[:5]:
            prod  = r.get(prod_col or "", "-")   if prod_col  else "-"
            sales = r.get(sales_col or "", 0)    if sales_col else 0
            harga = r.get(harga_col or "", 0)    if harga_col else 0
            val   = _fmt_rp(sales) if sales_col else _fmt_rp(harga)
            sub   = "Total penjualan" if sales_col else "per karton"
            cards.append(CardPayload("metric", prod, val, sub))

        if intent == "top_product" and rows:
            top = rows[0].get(prod_col or "", "?") if prod_col else "?"
            top_val = rows[0].get(sales_col or "", 0) if sales_col else 0
            main = f"🔥 Produk terlaris adalah **{top}** dengan total penjualan **{_fmt_rp(top_val)}**."
            if n > 1:
                main += f" Berikut top {min(n, 5)} produk:"
        elif intent == "bottom_product":
            main = f"📦 Ada **{min(n, 5)} produk** dengan penjualan terendah — kandidat slow moving."
        elif intent == "product_price" and entities.product_name and rows:
            r = rows[0]
            hk = r.get(harga_col or "", 0) if harga_col else 0
            hp = r.get(harga_p or "", 0)   if harga_p  else 0
            main = f"Harga **{entities.product_name}**: **{_fmt_rp(hk)}/karton**, {_fmt_rp(hp)}/pcs."
        else:
            main = f"Ditemukan **{n} produk** sesuai permintaan kamu."

        tts = main.replace("**", "").replace("🔥 ", "").replace("📦 ", "")
        return ChatbotResponse(
            response_type="ranking_summary" if n > 1 else "direct_answer",
            main_text=main,
            tts_text=tts,
            cards=cards,
            table_payload={"columns": cols, "rows": rows},
            followup_suggestions=_get_followups("product_performance", intent),
            context_metadata={"domain": "product_performance", "intent": intent, "row_count": n},
        )


class _VisitComposer:
    @staticmethod
    def compose(
        rows: List[Dict], cols: List[str],
        entities: ExtractedEntities, intent: str,
    ) -> ChatbotResponse:
        n = len(rows)
        store_col  = _name_col(cols, "nama_toko", "toko")
        status_col = _name_col(cols, "status")
        pareto_col = _name_col(cols, "kelas_pareto")

        cards: List[CardPayload] = []
        for r in rows[:5]:
            store  = r.get(store_col or "", "-")   if store_col  else "-"
            status = r.get(status_col or "", "")   if status_col else ""
            pareto = r.get(pareto_col or "", "")   if pareto_col else ""
            badge_clr = "green" if status == "Visited" else ("yellow" if status == "Planned" else "red")
            cards.append(CardPayload("list_item", store, status or pareto, badge=pareto, badge_color=badge_clr))

        if intent == "priority_visit":
            main = f"📍 Ada **{n} toko kelas A** yang jadi prioritas kunjungan hari ini."
        elif n == 0:
            main = "Tidak ada jadwal kunjungan untuk hari ini."
        else:
            done  = sum(1 for r in rows if r.get(status_col or "", "") == "Visited") if status_col else 0
            total = n
            main = f"📋 Hari ini ada **{total} kunjungan** di jadwal kamu, **{done} sudah selesai**."

        tts = main.replace("**", "").replace("📍 ", "").replace("📋 ", "")
        return ChatbotResponse(
            response_type="direct_answer",
            main_text=main,
            tts_text=tts,
            cards=cards,
            table_payload={"columns": cols, "rows": rows},
            followup_suggestions=_get_followups("visit_planning", intent),
            context_metadata={"domain": "visit_planning", "intent": intent, "row_count": n},
        )


class _BriefingComposer:
    @staticmethod
    def compose(
        rows: List[Dict], cols: List[str],
        entities: ExtractedEntities, intent: str,
    ) -> ChatbotResponse:
        cards: List[CardPayload] = []
        bullets: List[str] = []

        if rows:
            r = rows[0]
            visit_done  = r.get("visit_selesai", 0)
            omzet       = r.get("omzet_hari_ini", 0)
            sisa_visit  = r.get("sisa_visit", 0)

            cards.append(CardPayload("metric", "Kunjungan Selesai", str(visit_done or 0), "hari ini", badge="✅"))
            cards.append(CardPayload("metric", "Omzet Hari Ini", _fmt_rp(omzet or 0), "dari transaksi hari ini"))
            cards.append(CardPayload("metric", "Sisa Kunjungan", str(sisa_visit or 0), "yang masih planned"))

            if int(visit_done or 0) > 0:
                bullets.append(f"✅ **{visit_done} kunjungan** sudah selesai hari ini.")
            if omzet and float(omzet or 0) > 0:
                bullets.append(f"💰 Omzet hari ini sudah mencapai **{_fmt_rp(omzet)}**.")
            if int(sisa_visit or 0) > 0:
                bullets.append(f"📋 Masih ada **{sisa_visit} outlet** yang dijadwalkan hari ini — jangan sampai terlewat.")

        if not bullets:
            bullets = ["Belum ada aktivitas yang tercatat hari ini."]

        main = "**Briefing pagi ini untuk kamu:**\n" + "\n".join(f"- {b}" for b in bullets)
        main += "\n\nKalau mau, saya bisa breakdown lebih detail per topik."

        tts = "Briefing hari ini: " + "; ".join(b.replace("**", "") for b in bullets)
        return ChatbotResponse(
            response_type="briefing_summary",
            main_text=main,
            tts_text=tts,
            cards=cards,
            followup_suggestions=_get_followups("daily_briefing", intent),
            context_metadata={"domain": "daily_briefing", "intent": intent},
        )


# ---------------------------------------------------------------------------
# Safe Response Composers (non-answer outcomes)
# ---------------------------------------------------------------------------

class _SafeResponseComposer:
    @staticmethod
    def compose(decision: ResponseDecision) -> ChatbotResponse:
        rt_map = {
            DECISION_ASK_CLARIFICATION: "clarification",
            DECISION_NO_DATA_FOUND:     "no_data",
            DECISION_ENTITY_NOT_FOUND:  "entity_not_found",
            DECISION_UNSUPPORTED_QUERY: "unsupported",
            DECISION_EXECUTION_ERROR:   "error",
            DECISION_INSUFFICIENT_CTX:  "unsupported",
        }
        resp_type = rt_map.get(decision.decision_type, "error")
        main = decision.user_safe_message

        # Append formatted quick-reply options for clarification
        if decision.clarification_options:
            opts_md = "\n".join(f"- {o}" for o in decision.clarification_options)
            main = f"{main}\n\n{opts_md}"

        return ChatbotResponse(
            response_type=resp_type,
            main_text=main,
            tts_text=decision.user_safe_message,   # plain, no options for TTS
            followup_suggestions=decision.clarification_options[:3],
            context_metadata={
                "domain": decision.domain,
                "intent": decision.intent,
                "decision_reason": decision.decision_reason,
            },
        )


# ---------------------------------------------------------------------------
# Main Entry Point
# ---------------------------------------------------------------------------

_DOMAIN_COMPOSERS = {
    "stock_inventory":   _StockComposer.compose,
    "receivables":       _ReceivablesComposer.compose,
    "store_performance": _StoreComposer.compose,
    "product_performance": _ProductComposer.compose,
    "visit_planning":    _VisitComposer.compose,
    "daily_briefing":    _BriefingComposer.compose,
}


class FinalAnswerComposer:
    """
    Sprint 14 — converts Sprint 9-13 structured outputs into a ChatbotResponse.
    """

    @classmethod
    def compose(
        cls,
        decision: ResponseDecision,
        rows: List[Dict[str, Any]],
        cols: List[str],
        entities: ExtractedEntities,
        plan: ExecutionPlan,
    ) -> ChatbotResponse:
        # If decision does NOT allow answering, compose the appropriate safe response
        if not decision.allow_answer_generation:
            return _SafeResponseComposer.compose(decision)

        domain  = decision.domain
        intent  = decision.intent
        composer_fn = _DOMAIN_COMPOSERS.get(domain)

        if composer_fn:
            return composer_fn(rows, cols, entities, intent)

        # Fallback: generic response if domain has no dedicated composer
        n = len(rows)
        main = f"Ditemukan **{n} data** untuk permintaan kamu." if n else "Tidak ada data yang ditemukan."
        return ChatbotResponse(
            response_type="direct_answer",
            main_text=main,
            tts_text=main.replace("**", ""),
            table_payload={"columns": cols, "rows": rows} if rows else None,
            followup_suggestions=[],
            context_metadata={"domain": domain, "intent": intent},
        )
