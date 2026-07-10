# -*- coding: utf-8 -*-
"""
core/query_normalizer.py
Sprint 9 — Indonesian Query Normalization Layer

Transforms raw informal user queries into canonical business phrasing
before intent routing / SQL generation.

Flow:
  User raw query
  ↓
  QueryNormalizer.normalize(raw)   ← THIS MODULE
  ↓
  NormalizationResult (normalized_query + metadata)
  ↓
  Guardrails.normalize_intent()  → SQL planner
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import List, Optional


# ---------------------------------------------------------------------------
# OUTPUT MODEL
# ---------------------------------------------------------------------------

@dataclass
class NormalizationResult:
    original_query: str
    normalized_query: str
    applied_rules: List[str] = field(default_factory=list)
    context_hint: Optional[str] = None   # hint for downstream router
    normalization_notes: Optional[str] = None


# ---------------------------------------------------------------------------
# NORMALIZATION RULES
# ---------------------------------------------------------------------------

class QueryNormalizer:
    """
    Domain-aware Indonesian query normalizer for the SFA chatbot.

    Covers 6 business contexts:
      1. Store / Outlet Performance
      2. Product / SKU Performance
      3. Stock / Inventory / Van Stock
      4. Receivables / Piutang
      5. Visit Planning / Recommendation
      6. Daily Briefing / Operational Summary
    """

    # --- Pronoun normalization ---
    _PRONOUN_MAP = [
        # informal 1st-person pronouns → saya
        (r"\bgue\b", "saya", "pronoun.gue_to_saya"),
        (r"\bgw\b",  "saya", "pronoun.gw_to_saya"),
        (r"\baku\b", "saya", "pronoun.aku_to_saya"),
        (r"\bw\b",   "saya", "pronoun.w_to_saya"),
        # informal 2nd-person → anda (unlikely in self-query, but normalize anyway)
        (r"\blu\b",  "anda", "pronoun.lu_to_anda"),
        (r"\blo\b",  "anda", "pronoun.lo_to_anda"),
    ]

    # --- Temporal normalization ---
    _TEMPORAL_MAP = [
        (r"\bhr\s+ini\b",       "hari ini",   "temporal.hr_ini"),
        (r"\bhari\s+ini\b",     "hari ini",   "temporal.hari_ini_norm"),
        (r"\btoday\b",          "hari ini",   "temporal.today_id"),
        (r"\bminggu\s+ini\b",   "minggu ini", "temporal.minggu_ini_norm"),
        (r"\bthis\s+week\b",    "minggu ini", "temporal.this_week_id"),
        (r"\bbulan\s+ini\b",    "bulan ini",  "temporal.bulan_ini_norm"),
        (r"\bskrg\b",           "sekarang",   "temporal.skrg"),
        (r"\bskrng\b",          "sekarang",   "temporal.skrng"),
    ]

    # --- Filler / softener removal ---
    _FILLER_PATTERNS = [
        (r"\bdong\b",     "", "filler.dong"),
        (r"\bdonk\b",     "", "filler.donk"),
        (r"\bbanget\b",   "", "filler.banget"),
        (r"\bsih\b",      "", "filler.sih"),
        (r"\bnih\b",      "", "filler.nih"),
        (r"\byah\b",      "", "filler.yah"),
        (r"\bya\b",       "", "filler.ya"),
        (r"\bdeh\b",      "", "filler.deh"),
        (r"\bkan\b",      "", "filler.kan"),
        (r"\bkok\b",      "", "filler.kok"),
        (r"\benak(nya)?\b", "", "filler.enaknya"),
        (r"\bcoba\b",     "", "filler.coba"),
        (r"\btolong\b",   "", "filler.tolong"),
        (r"\bkasih\b",    "", "filler.kasih"),
        (r"\bliatin\b",   "tampilkan", "filler.liatin"),
        (r"\blihat\b",    "tampilkan", "filler.lihat"),
        (r"\bkasih\s+lihat\b", "tampilkan", "filler.kasih_lihat"),
    ]

    # --- Shorthand / abbreviation normalization ---
    _SHORTHAND_MAP = [
        (r"\byg\b",      "yang",     "abbrev.yg"),
        (r"\bvs\b",      "versus",   "abbrev.vs"),
        (r"\bny\b",      "nya",      "abbrev.ny"),
        (r"\bk\b",       "ke",       "abbrev.k"),
        (r"\bkrn\b",     "karena",   "abbrev.krn"),
        (r"\bkrna\b",    "karena",   "abbrev.krna"),
        (r"\bklo\b",     "kalau",    "abbrev.klo"),
        (r"\bkl\b",      "kalau",    "abbrev.kl"),
        (r"\bsmua\b",    "semua",    "abbrev.smua"),
        (r"\bsmw\b",     "semua",    "abbrev.smw"),
        (r"\bbs\b",      "bisa",     "abbrev.bs"),
        (r"\bbln\b",     "bulan",    "abbrev.bln"),
        (r"\bmgg\b",     "minggu",   "abbrev.mgg"),
        (r"\bjd\b",      "jadi",     "abbrev.jd"),
        (r"\bap(a)?\b",  "apa",      "abbrev.apa"),
    ]

    # ---------------------------------------------------------------------------
    # CONTEXT 3 — STOCK / INVENTORY / VAN STOCK
    # ---------------------------------------------------------------------------
    _STOCK_PATTERNS = [
        # "stok gue" / "stok saya berapa" → cek stok van saya
        (r"stok\s+(gue|gw|aku|saya)\b",
         "cek stok van saya",
         "stock.stok_gue_to_cek_stok_van"),

        # "barang di van" / "barang di mobil"
        (r"barang\s+(?:di\s+)?(?:van|mobil|truck|truk)\b",
         "cek stok van saya",
         "stock.barang_van"),

        # "sisa stok" / "sisa barang"
        (r"sisa\s+(?:stok|barang|produk)\b",
         "cek stok van saya",
         "stock.sisa_stok"),

        # "stok habis" / "stok menipis"
        (r"stok\s+(?:habis|menipis|tipis|kosong)\b",
         "tampilkan produk stok habis atau menipis di van saya",
         "stock.stok_habis"),

        # "ada apa aja di van" / "isinya apa"
        (r"(?:ada\s+apa\s+(?:aja|saja)\s+di\s+(?:van|mobil)|isinya\s+apa)\b",
         "tampilkan stok van saya saat ini",
         "stock.ada_apa_di_van"),

        # "van saya ada apa" / "isi van apa"
        (r"(?:van\s+saya|isi\s+van)\s+(?:ada\s+)?apa\b",
         "tampilkan stok van saya saat ini",
         "stock.van_saya_apa"),
    ]

    # ---------------------------------------------------------------------------
    # CONTEXT 4 — RECEIVABLES / PIUTANG
    # ---------------------------------------------------------------------------
    _RECEIVABLE_PATTERNS = [
        # "utang" alone when in receivables context
        (r"\butang\s+(?:yang|yg)?\s*(?:telat|nunggak|overdue|jatuh\s+tempo|belum\s+bayar)\b",
         "tampilkan daftar piutang overdue outlet",
         "receivable.utang_overdue"),

        # "invoice nunggak" / "invoice overdue" / "faktur yang belum lunas"
        (r"(?:invoice|faktur)\s+(?:yang|yg)?\s*(?:nunggak|overdue|belum\s+(?:lunas|dibayar|bayar))\b",
         "tampilkan daftar piutang overdue outlet",
         "receivable.invoice_nunggak"),

        # "invoice apa aja" / "faktur apa aja"
        (r"(?:invoice|faktur)\s+(?:apa\s+)?(?:aja|saja)\b",
         "tampilkan daftar invoice transaksi terbaru",
         "receivable.invoice_list"),

        # "piutang telat" / "piutang overdue" / "piutang yang nunggak"
        (r"piutang\s+(?:yang|yg)?\s*(?:telat|overdue|nunggak|jatuh\s+tempo)\b",
         "tampilkan daftar piutang overdue outlet",
         "receivable.piutang_overdue"),

        # "toko mana yang nunggak" / "toko mana yang belum bayar"
        (r"toko\s+mana\s+(?:yang|yg)?\s*(?:nunggak|belum\s+bayar|belum\s+lunas|telat\s+bayar|telat)\b",
         "tampilkan daftar piutang overdue outlet",
         "receivable.toko_belum_bayar"),

        # "tagihan overdue" / "tagihan belum lunas"
        (r"tagihan\s+(?:yang|yg)?\s*(?:overdue|belum\s+(?:lunas|bayar)|jatuh\s+tempo)\b",
         "tampilkan daftar piutang overdue outlet",
         "receivable.tagihan_overdue"),

        # "cicilan" / "angsuran"
        (r"\b(?:cicilan|angsuran)\s+(?:toko|outlet)\b",
         "tampilkan daftar piutang outlet",
         "receivable.cicilan_outlet"),

        # "utang toko" / "utang outlet" → piutang outlet (generic fallback)
        (r"\butang\s+(?:toko|outlet|pelanggan)\b",
         "tampilkan daftar piutang outlet",
         "receivable.utang_to_piutang"),
    ]

    # ---------------------------------------------------------------------------
    # CONTEXT 6 — DAILY BRIEFING / OPERATIONAL SUMMARY
    # ---------------------------------------------------------------------------
    _BRIEFING_PATTERNS = [
        # "briefing saya" / "briefing gue" / "brifing"
        (r"bri(?:ef|f)ing\s+(?:gue|gw|aku|saya|ku|harian|pagi\s+ini|hari\s+ini)?\b",
         "buat daily briefing saya hari ini",
         "briefing.briefing_saya"),

        # "briefing dong" / "kasih briefing"
        (r"(?:kasih|berikan|buat|bikin)\s+(?:gue|gw|saya|aku)?\s*bri(?:ef|f)ing\b",
         "buat daily briefing saya hari ini",
         "briefing.kasih_briefing"),

        # "summary hari ini" / "ringkasan hari ini" / "summary gue"
        (r"(?:summary|ringkasan|rekap|rekapitulasi)\s+(?:gue|gw|aku|saya|ku)?\s*(?:hari\s+ini)?\b",
         "buat ringkasan operasional saya hari ini",
         "briefing.summary_hari_ini"),

        # "laporan harian" / "laporan hari ini"
        (r"laporan\s+(?:harian|hari\s+ini)\b",
         "buat ringkasan operasional saya hari ini",
         "briefing.laporan_harian"),

        # "apa yang harus saya lakukan hari ini" / "agenda hari ini"
        (r"(?:apa\s+(?:yang\s+harus|yg\s+harus)\s+(?:saya|gue|aku)\s+(?:lakukan|lakuin)|agenda\s+(?:saya|gue|hari\s+ini))\b",
         "buat daily briefing saya hari ini",
         "briefing.agenda_hari_ini"),
    ]

    # ---------------------------------------------------------------------------
    # CONTEXT 5 — VISIT PLANNING / RECOMMENDATION
    # ---------------------------------------------------------------------------
    _VISIT_PATTERNS = [
        # "enaknya visit toko mana" / "harus visit toko mana"
        (r"(?:enaknya|sebaiknya|harusnya|harus)\s+(?:gue|gw|saya|aku)?\s*(?:visit|kunjungi|ke\s+toko)\s+(?:mana|toko\s+mana)\b",
         "tampilkan prioritas kunjungan saya hari ini",
         "visit.enaknya_visit"),

        # "hari ini harus ke toko mana" / "mau ke toko mana hari ini"
        (r"(?:hari\s+ini\s+(?:harus|mau|enaknya|sebaiknya)|(?:harus|mau|enaknya)\s+hari\s+ini)\s+(?:ke\s+toko\s+mana|visit\s+mana|kunjungi\s+mana)\b",
         "tampilkan prioritas kunjungan saya hari ini",
         "visit.hari_ini_ke_mana"),

        # "toko mana yang harus dikunjungi duluan" / "toko prioritas"
        (r"toko\s+(?:mana|prioritas)\s+(?:yang|yg)?\s*(?:harus\s+dikunjungi|dikunjungi\s+(?:duluan|pertama|dulu)|prioritas)\b",
         "tampilkan prioritas kunjungan saya hari ini",
         "visit.toko_prioritas"),

        # "prioritas kunjungan" / "kunjungan prioritas"
        (r"(?:prioritas\s+kunjungan|kunjungan\s+prioritas)\b",
         "tampilkan prioritas kunjungan saya hari ini",
         "visit.prioritas_kunjungan"),

        # "route hari ini" / "rute saya hari ini"
        (r"(?:route|rute)\s+(?:gue|gw|saya|aku)?\s*(?:hari\s+ini)?\b",
         "tampilkan jadwal kunjungan saya hari ini",
         "visit.route_hari_ini"),

        # "jadwal saya" / "schedule saya"
        (r"(?:jadwal|schedule)\s+(?:gue|gw|saya|aku|kunjungan)?\b",
         "tampilkan jadwal kunjungan saya hari ini",
         "visit.jadwal_saya"),
    ]

    # ---------------------------------------------------------------------------
    # CONTEXT 1 — STORE / OUTLET PERFORMANCE
    # ---------------------------------------------------------------------------
    _STORE_PATTERNS = [
        # "toko mana yang paling rame" / "toko laris" → omzet tertinggi
        (r"toko\s+(?:mana\s+)?(?:yang|yg)?\s*(?:paling\s+)?(?:rame|ramai|gacor|laris|terlaris|terbaik|top)\b",
         "tampilkan toko dengan omzet tertinggi",
         "store.toko_terlaris"),

        # "toko mana yang sepi" / "toko paling boncos"
        (r"toko\s+(?:mana\s+)?(?:yang|yg)?\s*(?:paling\s+)?(?:sepi|lesu|boncos|zonk|mati|buruk|terendah)\b",
         "tampilkan toko dengan omzet terendah",
         "store.toko_terendah"),

        # "performa toko" / "kinerja outlet"
        (r"(?:performa|kinerja|performance)\s+(?:toko|outlet)\b",
         "tampilkan performa toko beserta total omzet",
         "store.performa_toko"),

        # "omzet toko" / "penjualan toko"
        (r"(?:omzet|penjualan|revenue)\s+(?:per\s+)?toko\b",
         "tampilkan daftar toko beserta total omzet",
         "store.omzet_toko"),

        # "outlet mana yang belum order" / "toko belum transaksi"
        (r"(?:toko|outlet)\s+(?:mana\s+)?(?:yang|yg)?\s*(?:belum\s+(?:order|pesan|transaksi|beli)|tidak\s+(?:beli|pesan|transaksi))\b",
         "tampilkan toko yang belum ada transaksi",
         "store.toko_belum_order"),
    ]

    # ---------------------------------------------------------------------------
    # CONTEXT 2 — PRODUCT / SKU PERFORMANCE
    # ---------------------------------------------------------------------------
    _PRODUCT_PATTERNS = [
        # "produk paling gacor" / "barang laris" / "sku terlaris"
        (r"(?:produk|barang|sku|item)\s+(?:yang|yg)?\s*(?:paling\s+)?(?:gacor|laris|terlaris|terjual|terbaik|top)\b",
         "tampilkan produk terlaris",
         "product.produk_terlaris"),

        # "produk paling sepi" / "barang tidak laku"
        (r"(?:produk|barang|sku|item)\s+(?:yang|yg)?\s*(?:paling\s+)?(?:sepi|lesu|boncos|tidak\s+laku|jarang\s+terjual)\b",
         "tampilkan produk dengan penjualan terendah",
         "product.produk_terendah"),

        # "produk apa yang dijual" / "daftar produk" / "apa aja produknya"
        (r"(?:produk|barang|item)\s+(?:apa\s+(?:aja|saja)\s+)?(?:yang\s+)?(?:ada|dijual|tersedia|kita\s+jual|saya\s+jual)\b",
         "tampilkan daftar produk yang tersedia",
         "product.daftar_produk"),

        # "harga produk" / "price list"
        (r"(?:harga|price)\s+(?:produk|barang|item|all|semua)?\b",
         "tampilkan daftar produk beserta harga",
         "product.harga_produk"),
    ]

    # ---------------------------------------------------------------------------
    # QUESTION WORD NORMALIZATION
    # ---------------------------------------------------------------------------
    _QUESTION_NORM = [
        # "ada berapa" / "berapa banyak" → normalization of count questions
        (r"\bada\s+berapa\s+(?:toko|outlet|produk|item)\b",
         "berapa jumlah toko",
         "question.ada_berapa_toko"),

        (r"\bberapa\s+banyak\s+(?:toko|outlet)\b",
         "berapa jumlah toko",
         "question.berapa_banyak_toko"),
    ]

    # ---------------------------------------------------------------------------
    # PUBLIC API
    # ---------------------------------------------------------------------------

    @classmethod
    def normalize(cls, raw_query: str) -> NormalizationResult:
        """
        Normalize a raw Indonesian user query into canonical business phrasing.

        Args:
            raw_query: The raw user input string.

        Returns:
            NormalizationResult with normalized_query, applied_rules, and hints.
        """
        if not raw_query or not raw_query.strip():
            return NormalizationResult(
                original_query=raw_query or "",
                normalized_query=raw_query or "",
            )

        original = raw_query.strip()
        text = original.lower()
        applied: List[str] = []
        context_hint: Optional[str] = None

        # ---- STEP 1: check high-priority full-phrase patterns first ----
        # (ordered: most-specific domains before generic token replacement)

        for pattern, replacement, rule_id in cls._BRIEFING_PATTERNS:
            if re.search(pattern, text, re.IGNORECASE):
                return NormalizationResult(
                    original_query=original,
                    normalized_query=replacement,
                    applied_rules=[rule_id],
                    context_hint="briefing",
                )

        for pattern, replacement, rule_id in cls._VISIT_PATTERNS:
            if re.search(pattern, text, re.IGNORECASE):
                return NormalizationResult(
                    original_query=original,
                    normalized_query=replacement,
                    applied_rules=[rule_id],
                    context_hint="visit",
                )

        for pattern, replacement, rule_id in cls._RECEIVABLE_PATTERNS:
            if re.search(pattern, text, re.IGNORECASE):
                return NormalizationResult(
                    original_query=original,
                    normalized_query=replacement,
                    applied_rules=[rule_id],
                    context_hint="receivable",
                )

        for pattern, replacement, rule_id in cls._STOCK_PATTERNS:
            if re.search(pattern, text, re.IGNORECASE):
                return NormalizationResult(
                    original_query=original,
                    normalized_query=replacement,
                    applied_rules=[rule_id],
                    context_hint="stock",
                )

        for pattern, replacement, rule_id in cls._STORE_PATTERNS:
            if re.search(pattern, text, re.IGNORECASE):
                return NormalizationResult(
                    original_query=original,
                    normalized_query=replacement,
                    applied_rules=[rule_id],
                    context_hint="store",
                )

        for pattern, replacement, rule_id in cls._PRODUCT_PATTERNS:
            if re.search(pattern, text, re.IGNORECASE):
                return NormalizationResult(
                    original_query=original,
                    normalized_query=replacement,
                    applied_rules=[rule_id],
                    context_hint="product",
                )

        # ---- STEP 2: token-level normalization (no full-phrase match above) ----
        normalized = text  # work on lowercase copy

        for pattern, replacement, rule_id in cls._FILLER_PATTERNS:
            new = re.sub(pattern, replacement, normalized, flags=re.IGNORECASE)
            if new != normalized:
                applied.append(rule_id)
                normalized = new

        for pattern, replacement, rule_id in cls._SHORTHAND_MAP:
            new = re.sub(pattern, replacement, normalized, flags=re.IGNORECASE)
            if new != normalized:
                applied.append(rule_id)
                normalized = new

        for pattern, replacement, rule_id in cls._PRONOUN_MAP:
            new = re.sub(pattern, replacement, normalized, flags=re.IGNORECASE)
            if new != normalized:
                applied.append(rule_id)
                normalized = new

        for pattern, replacement, rule_id in cls._TEMPORAL_MAP:
            new = re.sub(pattern, replacement, normalized, flags=re.IGNORECASE)
            if new != normalized:
                applied.append(rule_id)
                normalized = new

        for pattern, replacement, rule_id in cls._QUESTION_NORM:
            new = re.sub(pattern, replacement, normalized, flags=re.IGNORECASE)
            if new != normalized:
                applied.append(rule_id)
                normalized = new

        # Clean up extra whitespace
        normalized = re.sub(r"\s{2,}", " ", normalized).strip()

        # If nothing changed meaningfully, preserve original casing
        if not applied:
            normalized = original

        return NormalizationResult(
            original_query=original,
            normalized_query=normalized,
            applied_rules=applied,
            context_hint=context_hint,
        )
