# -*- coding: utf-8 -*-
"""
logic.py
Optimasi latensi & Streaming setup.
"""

from __future__ import annotations

import os
import json
import re
import difflib
from dataclasses import dataclass

from typing import Any, Dict, Generator, List, Optional, Sequence, Tuple

from sqlalchemy import text, inspect

from langchain_ollama import ChatOllama
from langchain_community.utilities import SQLDatabase
from langchain_core.messages import AIMessage, HumanMessage, BaseMessage
from langchain_core.output_parsers import StrOutputParser
from langchain_core.prompts import ChatPromptTemplate
from core.query_normalizer import QueryNormalizer
from core.intent_router import IntentRouter
from core.entity_extractor import EntityExtractor
from core.query_planner import QueryPlanner
from core.business_query_executor import BusinessQueryExecutor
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
from core.final_answer_composer import FinalAnswerComposer
from core.presentation_humanizer import PresentationHumanizer, ErrorHumanizer
import dataclasses


# --- WARNA TERMINAL UNTUK DEBUGGING ---
class Color:
    HEADER = "\033[95m"
    BLUE = "\033[94m"
    CYAN = "\033[96m"
    GREEN = "\033[92m"
    YELLOW = "\033[93m"
    FAIL = "\033[91m"
    MAGENTA = "\033[35m"
    ENDC = "\033[0m"

def _truncate(text_: Any, max_len: int = 280) -> str:
    s = "" if text_ is None else str(text_)
    s = s.replace("\n", "\\n")
    if len(s) <= max_len:
        return s
    return s[: max_len - 3] + "..."

class Logger:
    def __init__(self) -> None:
        self.enabled = os.getenv("DEBUG_LOGIC", "0").strip() == "1"

    def info(self, msg: str, color: str = "") -> None:
        if not self.enabled:
            return
        if color:
            print(f"{color}{msg}{Color.ENDC}")
        else:
            print(msg)

    def chain(self, idx: int, title: str, detail: Any = "", color: str = Color.CYAN) -> None:
        if not self.enabled:
            return
        prefix = f"[CHAIN-{idx:02d}] {title}"
        if detail is None or detail == "":
            self.info(prefix, color)
            return
        if isinstance(detail, (dict, list)):
            try:
                d = json.dumps(detail, ensure_ascii=False)
            except Exception:
                d = str(detail)
            self.info(f"{prefix} :: { _truncate(d, 1200) }", color)
        else:
            self.info(f"{prefix} :: { _truncate(detail, 1200) }", color)

    def divider(self, title: str = "", color: str = Color.GREEN) -> None:
        if not self.enabled:
            return
        if title:
            self.info(f"========== {title} ==========", color)
        else:
            self.info("========================================", color)

log = Logger()

# ============================================================
# 0. GUARDRAILS (INTENT + SQL SAFETY)
# ============================================================
class Guardrails:
    _BLOCKLIST = re.compile(
        r"\b(INSERT|UPDATE|DELETE|DROP|ALTER|CREATE|ATTACH|DETACH|PRAGMA|VACUUM|REINDEX|TRUNCATE)\b",
        re.IGNORECASE,
    )
    _DANGEROUS = re.compile(
        r"\b(UNION|INTERSECT|EXCEPT)\b|\bor\s+1\s*=\s*1\b",
        re.IGNORECASE,
    )
    _DISALLOWED_TABLES = re.compile(r"\b(chat_history|sqlite_master)\b", re.IGNORECASE)

    _sanitize_cache: Dict[Tuple[str, str, str], str] = {}

    @staticmethod
    def _sql_lower(sql: str) -> str:
        return (sql or "").lower()

    @staticmethod
    def detect_tables(sql: str) -> set:
        s = Guardrails._sql_lower(sql)
        tables = set()
        for t in ["penjualan", "toko", "produk", "stok_van", "jadwal_kunjungan", "kunjungan", "transaksi_header", "transaksi_detail"]:
            if re.search(rf"\bfrom\s+{t}\b|\bjoin\s+{t}\b", s, flags=re.IGNORECASE):
                tables.add(t)
        return tables

    @staticmethod
    def infer_region_clause(sql: str, region: str) -> str:
        tables = Guardrails.detect_tables(sql)
        region_cond = f"region LIKE '%{region}%'"

        if tables == {"produk"}: return ""
        if "stok_van" in tables: return f"(gudang_lokasi LIKE '%{region}%' OR gudang_lokasi = 'Gudang Pusat')"
        if "transaksi_detail" in tables and "transaksi_header" not in tables and "toko" not in tables:
            return "no_faktur IN (SELECT th.no_faktur FROM transaksi_header th JOIN toko t ON t.id_toko = th.id_toko WHERE t.region LIKE '%{region}%')"
        if "jadwal_kunjungan" in tables or "transaksi_header" in tables:
            return f"id_toko IN (SELECT id_toko FROM toko WHERE region LIKE '%{region}%')"

        return region_cond

    @staticmethod
    def has_region_constraint(sql: str, region: str) -> bool:
        s = Guardrails._sql_lower(sql)
        tables = Guardrails.detect_tables(sql)

        if tables == {"produk"}: return True
        if "stok_van" in tables: return ("gudang_lokasi" in s and "like" in s) or ("gudang_pusat" in s)
        if "jadwal_kunjungan" in tables or "transaksi_header" in tables: return ("id_toko" in s and "select" in s and "from toko" in s and "region" in s)
        if "transaksi_detail" in tables and "transaksi_header" not in tables and "toko" not in tables: return ("no_faktur" in s and "from transaksi_header" in s and "join toko" in s and "region" in s)

        return "region" in s

    @staticmethod
    def strip_sql_comments(sql: str) -> str:
        if not sql: return ""
        s = re.sub(r"/\*.*?\*/", " ", sql, flags=re.DOTALL)
        return re.sub(r"--[^\n]*", " ", s)

    @staticmethod
    def looks_like_table_or_analysis(text_: str) -> bool:
        t = (text_ or "").strip()
        if not t: return False
        if "|" in t and "\n" in t: return True
        if t.lower().startswith("tabel ") or "tabel berikut" in t.lower(): return True
        return len(t) > 250

    @staticmethod
    def extract_store_keyword(user_input: str) -> str:
        ui = (user_input or "").strip()
        if not ui: return ""
        m = re.search(r"['\"]([^'\"]{1,60})['\"]", ui)
        if m: return m.group(1).strip()

        low = ui.lower()
        m = re.search(r"\b(?:cari|search|temukan)\s+toko\s+(.+)$", low)
        if not m: m = re.search(r"\bomzet\s+toko\s+(.+)$", low)
        if not m: m = re.search(r"\btoko\s+(.+)$", low)
        if not m: return ""

        kw = m.group(1).strip()
        kw = re.sub(r"\b(di|dari|yang|paling|tertinggi|terendah|besar|kecil|top|rank|ranking)\b", " ", kw)
        kw = re.sub(r"[^a-zA-Z0-9\s]", " ", kw)
        return re.sub(r"\s+", " ", kw).strip()[:60].strip()

    @staticmethod
    def normalize_intent(standalone_question: str, user_input: str, region: str) -> str:
        ui = (user_input or "").strip()
        sq = (standalone_question or "").strip()
        low_ui = ui.lower()

        if ("toko" in low_ui) and ("ada berapa" in low_ui or re.search(r"\bberapa\s+(jumlah|total)\b", low_ui) or re.search(r"\bjumlah\b", low_ui) or ("berapa" in low_ui and "toko" in low_ui)):
            return sq if sq else f"Ada berapa toko di {region}?"
        if "spill" in low_ui or "spil" in low_ui: return f"Tampilkan daftar toko beserta total omzet di {region}"
        if re.search(r"\boleh[-\s]?oleh\b", low_ui): return f"Tampilkan data toko yang namanya mengandung 'oleh-oleh' di {region}"

        if re.search(r"\b(harga|price)\b", low_ui) and re.search(r"\b(produk|sku|barang)\b", low_ui) is None:
            m = re.search(r"\bharga\s+(.+)$", low_ui)
            if m:
                kw = re.sub(r"\s+", " ", re.sub(r"[^a-zA-Z0-9\s\-]", " ", m.group(1).strip())).strip()
                if kw: return f"Tampilkan harga produk yang namanya mengandung '{kw}'"
            return "Tampilkan daftar produk beserta harga jual karton"

        if re.search(r"\b(sku|kode\s*sku)\b", low_ui):
            m = re.search(r"\b(?:sku|kode\s*sku)\s*([a-z0-9\-]+)\b", low_ui)
            if m: return f"Tampilkan detail produk dengan kode SKU '{m.group(1).upper()}'"
            return "Tampilkan daftar produk beserta kode SKU"

        if re.search(r"\bbrand\b", low_ui) or re.search(r"\bmerek\b", low_ui):
            m = re.search(r"\b(?:brand|merek)\s+(.+)$", low_ui)
            if m:
                kw = re.sub(r"\s+", " ", re.sub(r"[^a-zA-Z0-9\s\-]", " ", m.group(1).strip())).strip()
                if kw: return f"Tampilkan daftar produk dengan brand mengandung '{kw}'"
            return "Tampilkan daftar produk per brand"

        if ("stok" in low_ui or "stock" in low_ui) and ("van" in low_ui or "gudang" in low_ui):
            m = re.search(r"\bvan\s+([a-z]+)\s*(\d{1,2})\b", low_ui)
            if m: return f"Tampilkan stok produk pada Van {m.group(1).capitalize()} {int(m.group(2)):02d}"
            m2 = re.search(r"\bvan\s+(bandung|jakarta|surabaya)\b", low_ui)
            if m2: return f"Tampilkan stok produk pada van di {m2.group(1).capitalize()}"
            return f"Tampilkan stok produk pada van di {region}"

        if re.search(r"\b(kunjungan|visit|jadwal)\b", low_ui):
            if re.search(r"\bhar(i)?\s+ini\b", low_ui) or re.search(r"\btoday\b", low_ui): return f"Tampilkan jadwal kunjungan hari ini di {region}"
            if re.search(r"\bminggu\s+ini\b", low_ui): return f"Tampilkan jadwal kunjungan minggu ini di {region}"
            return f"Tampilkan daftar kunjungan (Visited/No_Order/Planned) di {region}"

        if re.search(r"\b(faktur|invoice|no_faktur|transaksi)\b", low_ui):
            if re.search(r"\bterbaru\b", low_ui) or re.search(r"\blast\b", low_ui): return f"Tampilkan transaksi terbaru di {region}"
            return f"Tampilkan daftar transaksi di {region}"

        slang_low = ["boncos", "zonk", "sepi", "lesu", "ampas", "turun"]
        slang_high = ["gacor", "laku", "rame", "ngebut", "gaspol", "king"]
        if any(w in low_ui for w in slang_low): return f"Siapa toko dengan total omzet terendah di {region}?"
        if any(w in low_ui for w in slang_high): return f"Siapa toko dengan total omzet tertinggi di {region}?"

        if re.search(r"\btoko\s+di\s+\w+", low_ui) and not re.search(r"\b(cari|search|temukan)\b", low_ui):
            return f"Tampilkan daftar nama toko di {region}"

        stop_tokens = {"di", "ke", "yg", "yang", "dengan", "paling", "ter", "ini", "itu", "ada", "berapa", "jumlah", "total"}
        m = re.search(r"\b(cari|search|temukan)\s+toko\s+([A-Za-z0-9]{1,2})\b", low_ui)
        if not m: m = re.search(r"\btoko\s+(?!di\b)([A-Za-z0-9]{1,2})\b", low_ui)
        if m:
            token = m.group(m.lastindex).strip()
            if token.lower() not in stop_tokens:
                token_norm = token.upper() if token.isalpha() else token
                return f"Tampilkan data toko dengan nama persis atau mengandung 'Toko {token_norm}' di {region}"

        if Guardrails.looks_like_table_or_analysis(sq): return f"Tampilkan daftar toko beserta total omzet di {region}"
        return sq if sq else ui

    @staticmethod
    def schema_has_stock(table_info: str) -> bool:
        ti = (table_info or "").lower()
        return ("stok" in ti) or ("stock" in ti) or ("inventory" in ti)

    @staticmethod
    def is_stock_question(text_: str) -> bool:
        t = (text_ or "").lower()
        return any(k in t for k in ["stok", "stock", "persediaan", "inventory", "menipis", "habis", "van", "gudang"])

    @staticmethod
    def clamp_limit(sql: str, max_limit: int = 100) -> str:
        def _repl(m: re.Match) -> str:
            try:
                n = int(m.group(1))
                return f"LIMIT {max(0, min(n, max_limit))}"
            except Exception:
                return m.group(0)
        return re.sub(r"\bLIMIT\s+(\d+)\b", _repl, sql, flags=re.IGNORECASE)

    @staticmethod
    def enforce_region_parentheses_on_or(sql: str, region_cond: str) -> str:
        try:
            s = sql or ""
            m = re.search(r"(\bwhere\b\s*)(" + re.escape(region_cond) + r")\s+and\s+(.+)", s, re.IGNORECASE | re.DOTALL)
            if not m: return s
            rest = (m.group(3) or "").strip()
            mt = re.search(r"\b(group\s+by|order\s+by|limit)\b", rest, flags=re.IGNORECASE)
            cond = rest[: mt.start()].strip() if mt else rest
            tail = " " + rest[mt.start():].strip() if mt else ""
            if " or " in cond.lower() and not cond.lstrip().startswith("("):
                return s[: m.start(3)] + f"({cond}){tail}" + s[m.end(3):]
            return s
        except Exception:
            return sql or ""

    @staticmethod
    def sanitize_sql(sql: str, region: str, standalone_question: str, user_input: str) -> str:
        if not sql: return "NO_SQL"
        cache_key = (sql, region, (user_input or "").lower())
        if cache_key in Guardrails._sanitize_cache: return Guardrails._sanitize_cache[cache_key]

        s = Guardrails.strip_sql_comments(sql.replace("```sql", "").replace("```", "").strip())
        if "SELECT" in s.upper():
            s = s[s.upper().find("SELECT"):]
        else:
            Guardrails._sanitize_cache[cache_key] = "NO_SQL"
            return "NO_SQL"

        if ";" in s: s = s.split(";", 1)[0].strip()
        if Guardrails._BLOCKLIST.search(s) or Guardrails._DANGEROUS.search(s) or Guardrails._DISALLOWED_TABLES.search(s):
            Guardrails._sanitize_cache[cache_key] = "NO_SQL"
            return "NO_SQL"

        region_clause = Guardrails.infer_region_clause(s, region)
        if region_clause and "region LIKE" in region_clause:
            s = re.sub(r"\bregion\s*(?:!=|=|like|not\s+like)\s*'[^']*'", region_clause, s, flags=re.IGNORECASE)
            s = re.sub(r"\bregion\s*(?:not\s+)?in\s*\([^)]+\)", region_clause, s, flags=re.IGNORECASE)
        if region_clause and "gudang_lokasi" in region_clause:
            s = re.sub(r"\bgudang_lokasi\s*(?:!=|=|like|not\s+like)\s*'[^']*'", region_clause, s, flags=re.IGNORECASE)

        if region_clause:
            has_where = re.search(r"\bwhere\b", s, re.IGNORECASE) is not None
            already_has = Guardrails.has_region_constraint(s, region)
            if has_where and not already_has:
                s = re.sub(r"\bwhere\b", f"WHERE {region_clause} AND", s, flags=re.IGNORECASE, count=1)
            elif (not has_where) and (not already_has):
                m = re.search(r"\b(order\s+by|group\s+by|limit)\b", s, re.IGNORECASE)
                if m:
                    s = s[:m.start()] + f" WHERE {region_clause} " + s[m.start():]
                else:
                    s = s + f" WHERE {region_clause}"
            s = Guardrails.enforce_region_parentheses_on_or(s, region_clause)

        ui = (user_input or "").lower()
        if re.search(r"\boleh[-\s]?oleh\b", ui):
            s = re.sub(r"nama_toko\s+like\s+'%[^']*%'", "nama_toko LIKE '%oleh%oleh%'", s, flags=re.IGNORECASE)

        m = re.search(r"\btoko\s+([A-Za-z0-9]{1,2})\b", ui)
        if m and m.group(1).strip().lower() not in {"di", "ke", "yg", "yang", "dengan", "paling", "ter", "ini", "itu", "ada", "berapa", "jumlah", "total"}:
            token = m.group(1).strip()
            target = f"Toko {token.upper() if token.isalpha() else token}"
            s = re.sub(r"nama_toko\s+like\s+'%" + re.escape(token) + r"%'", f"nama_toko LIKE '%{target}%'", s, flags=re.IGNORECASE)

        mvan = re.search(r"\bvan\s+(bandung|jakarta|surabaya)\s*(\d{1,2})\b", ui)
        if mvan and re.search(r"\bstok_van\b", s, flags=re.IGNORECASE):
            s = re.sub(r"gudang_lokasi\s+like\s+'%[^']*%'", f"gudang_lokasi LIKE '%Van {mvan.group(1).capitalize()} {int(mvan.group(2)):02d}%'", s, flags=re.IGNORECASE)

        s = Guardrails.clamp_limit(s, max_limit=100)
        if not s.strip().lower().startswith("select"):
            Guardrails._sanitize_cache[cache_key] = "NO_SQL"
            return "NO_SQL"

        s = s.strip()
        Guardrails._sanitize_cache[cache_key] = s
        return s

    @staticmethod
    def _parentheses_levels(sql: str) -> List[int]:
        lvl = 0
        levels = [0] * (len(sql) + 1)
        for i, ch in enumerate(sql):
            if ch == "(": lvl += 1
            elif ch == ")": lvl = max(0, lvl - 1)
            levels[i] = lvl
        levels[len(sql)] = lvl
        return levels

    @staticmethod
    def _enforce_filter_in_from_table(sql: str, table_name: str, filter_clause: str, must_contain_regex: str = "") -> str:
        s = sql or ""
        pos = 0
        must_re = re.compile(must_contain_regex, re.IGNORECASE) if must_contain_regex else None
        while True:
            m = re.search(rf"\bfrom\s+{table_name}\b", s[pos:], flags=re.IGNORECASE)
            if not m: break
            from_idx = pos + m.start()
            levels = Guardrails._parentheses_levels(s)
            lvl = levels[from_idx]
            end = len(s)
            for j in range(from_idx, len(s)):
                if levels[j] < lvl:
                    end = j
                    break
            block = s[from_idx:end]
            next_clause = re.search(r"\b(where|group\s+by|order\s+by|limit)\b", block, flags=re.IGNORECASE)
            if not next_clause:
                s = s[:end] + f" WHERE {filter_clause} " + s[end:]
                pos = from_idx + len(f"from {table_name}")
                continue
            clause_type = next_clause.group(1).lower()
            if clause_type != "where":
                insert_pos = from_idx + next_clause.start()
                s = s[:insert_pos] + f" WHERE {filter_clause} " + s[insert_pos:]
                pos = insert_pos + len(f" WHERE {filter_clause} ")
                continue
            where_kw_start = from_idx + next_clause.start()
            where_kw_end = where_kw_start + 5
            after_where = s[where_kw_end:end]
            m_end = re.search(r"\b(group\s+by|order\s+by|limit)\b", after_where, flags=re.IGNORECASE)
            where_section_end = where_kw_end + (m_end.start() if m_end else len(after_where))
            where_section = s[where_kw_start:where_section_end]
            already_ok = must_re.search(where_section) is not None if must_re else filter_clause.lower().split()[0] in where_section.lower()
            if not already_ok:
                s = s[:where_kw_end] + f" {filter_clause} AND" + s[where_kw_end:]
                pos = where_kw_end + len(f" {filter_clause} AND")
            else:
                pos = where_kw_end
        return s

    @staticmethod
    def enforce_region_in_penjualan_selects(sql: str) -> str: return Guardrails._enforce_filter_in_from_table(sql, "penjualan", "region LIKE :reg", r"\bregion\b")
    @staticmethod
    def enforce_region_in_toko_selects(sql: str) -> str: return Guardrails._enforce_filter_in_from_table(sql, "toko", "region LIKE :reg", r"\bregion\b")
    @staticmethod
    def enforce_region_in_stok_van_selects(sql: str) -> str: return Guardrails._enforce_filter_in_from_table(sql, "stok_van", "(gudang_lokasi LIKE :reg OR gudang_lokasi = 'Gudang Pusat')", r"\bgudang_lokasi\b")
    @staticmethod
    def enforce_region_in_jadwal_selects(sql: str) -> str: return Guardrails._enforce_filter_in_from_table(sql, "jadwal_kunjungan", "id_toko IN (SELECT id_toko FROM toko WHERE region LIKE :reg)", r"\bid_toko\b.*\bfrom\s+toko\b.*\bregion\b")
    @staticmethod
    def enforce_region_in_th_selects(sql: str) -> str: return Guardrails._enforce_filter_in_from_table(sql, "transaksi_header", "id_toko IN (SELECT id_toko FROM toko WHERE region LIKE :reg)", r"\bid_toko\b.*\bfrom\s+toko\b.*\bregion\b")
    @staticmethod
    def enforce_region_in_td_selects(sql: str) -> str: return Guardrails._enforce_filter_in_from_table(sql, "transaksi_detail", "no_faktur IN (SELECT th.no_faktur FROM transaksi_header th JOIN toko t ON t.id_toko = th.id_toko WHERE t.region LIKE :reg)", r"\bno_faktur\b.*\bfrom\s+transaksi_header\b.*\bjoin\s+toko\b.*\bregion\b")

    @staticmethod
    def prepare_exec_sql(sql_for_ui: str, region: str) -> Tuple[str, Dict[str, Any]]:
        if not sql_for_ui or "NO_SQL" in (sql_for_ui or ""): return "NO_SQL", {}
        s = Guardrails.strip_sql_comments(sql_for_ui).strip()
        if ";" in s: s = s.split(";", 1)[0].strip()
        if Guardrails._BLOCKLIST.search(s) or Guardrails._DANGEROUS.search(s) or Guardrails._DISALLOWED_TABLES.search(s): return "NO_SQL", {}
        s = re.sub(r"\bregion\s*(?:!=|=|like|not\s+like)\s*'[^']*'", "region LIKE :reg", s, flags=re.IGNORECASE)
        s = re.sub(r"\bregion\s*(?:not\s+)?in\s*\([^)]+\)", "region LIKE :reg", s, flags=re.IGNORECASE)
        s = re.sub(r"\bgudang_lokasi\s*(?:!=|=|like|not\s+like)\s*'[^']*'", "gudang_lokasi LIKE :reg", s, flags=re.IGNORECASE)
        s = Guardrails.enforce_region_in_penjualan_selects(s)
        s = Guardrails.enforce_region_in_toko_selects(s)
        s = Guardrails.enforce_region_in_stok_van_selects(s)
        s = Guardrails.enforce_region_in_jadwal_selects(s)
        s = Guardrails.enforce_region_in_th_selects(s)
        s = Guardrails.enforce_region_in_td_selects(s)
        s = Guardrails.clamp_limit(s, max_limit=100)
        if not s.lower().lstrip().startswith("select"): return "NO_SQL", {}
        return s, {"reg": f"%{region}%"}

class SchemaCache:
    def __init__(self, engine) -> None:
        self.engine = engine
        self._tables: Optional[List[str]] = None
        self._columns_by_table: Dict[str, List[str]] = {}

    def table_names(self) -> List[str]:
        if self._tables is None:
            insp = inspect(self.engine)
            self._tables = sorted([t for t in insp.get_table_names() if isinstance(t, str)])
        return self._tables

    def columns(self, table: str) -> List[str]:
        if table in self._columns_by_table: return self._columns_by_table[table]
        insp = inspect(self.engine)
        cols = [c.get("name") for c in insp.get_columns(table) if isinstance(c.get("name"), str)]
        self._columns_by_table[table] = cols
        return cols

    def schema_summary(self, allowlist: Optional[List[str]] = None, max_chars: int = 2200) -> str:
        tables = [t for t in self.table_names() if not allowlist or t.lower() in {a.lower() for a in allowlist}]
        parts = [f"- {t}({', '.join(self.columns(t)[:40])}{'...' if len(self.columns(t)) > 40 else ''})" for t in tables if self.columns(t)]
        summary = "TABLES & COLUMNS:\n" + "\n".join(parts)
        return summary if len(summary) <= max_chars else summary[:max_chars] + "\n... (truncated)"

class ContextResolver:
    _DEIXIS = ["itu", "tadi", "yang itu", "yang tadi", "nya", "tersebut", "yang mana"]

    @staticmethod
    def is_smalltalk(user_input: str) -> bool:
        t = (user_input or "").strip().lower()
        if not t: return True
        if re.fullmatch(r"(halo|hai|hi|pagi|siang|sore|malam|ass?alam(ualaikum)?|test|tes)", t): return True
        return any(k in t for k in ["apa kabar", "siapa kamu", "kamu siapa", "bisa bantu apa", "help"])

    @staticmethod
    def needs_context(user_input: str, history: Sequence[BaseMessage]) -> bool:
        if not history: return False
        t = (user_input or "").lower()
        return any(k in t for k in ContextResolver._DEIXIS)

    @staticmethod
    def _last_user_question(history: Sequence[BaseMessage]) -> str:
        for msg in reversed(history):
            if isinstance(msg, HumanMessage):
                txt = (msg.content or "").strip()
                if txt and not ContextResolver.is_smalltalk(txt): return txt
        return ""

    @staticmethod
    def standalone_question(user_input: str, history: Sequence[BaseMessage]) -> str:
        ui = (user_input or "").strip()
        if not ui or not history or not ContextResolver.needs_context(ui, history): return ui
        last_q = ContextResolver._last_user_question(history)
        if not last_q: return ui
        low = ui.lower().strip()
        if low in {"itu", "tadi", "yang itu", "yang tadi", "nya", "tersebut"}: return last_q
        cleaned = low
        for k in sorted(ContextResolver._DEIXIS, key=len, reverse=True): cleaned = cleaned.replace(k, " ")
        cleaned = re.sub(r"\s+", " ", cleaned).strip()
        return f"{last_q}; {cleaned}" if cleaned else last_q
    
    # ============================================================
# PYTHON SQL REPAIRER (tanpa LLM)
# ============================================================
class SQLRepairer:
    """
    Repair best-effort untuk error SQL yang umum:
    - no such column
    - no such table
    - ambiguous column name
    - syntax error -> fallback query aman
    """

    _NO_SUCH_COL = re.compile(r"no such column:\s*([A-Za-z_][A-Za-z0-9_\.]*)", re.IGNORECASE)
    _NO_SUCH_TABLE = re.compile(r"no such table:\s*([A-Za-z_][A-Za-z0-9_]*)", re.IGNORECASE)
    _AMBIG_COL = re.compile(r"ambiguous column name:\s*([A-Za-z_][A-Za-z0-9_]*)", re.IGNORECASE)
    _SYNTAX_ERR = re.compile(r"syntax error", re.IGNORECASE)

    # map nama table salah -> benar (opsional)
    TABLE_SYNONYMS = {
        "sales": "penjualan",
        "store": "toko",
        "stores": "toko",
        "product": "produk",
        "products": "produk",
        "stock_van": "stok_van",
        "visit_schedule": "jadwal_kunjungan",
        "transaction_header": "transaksi_header",
        "transaction_detail": "transaksi_detail",
    }

    def __init__(self, schema: SchemaCache, region: str) -> None:
        self.schema = schema
        self.region = region

    @staticmethod
    def _parse_from_join_tables(sql: str) -> List[Tuple[str, str]]:
        s = Guardrails.strip_sql_comments(sql or "")
        s = s.replace("\n", " ")
        res: List[Tuple[str, str]] = []
        for m in re.finditer(
            r"\b(from|join)\s+([A-Za-z_][A-Za-z0-9_]*)\s*(?:as\s+)?([A-Za-z_][A-Za-z0-9_]*)?",
            s,
            flags=re.IGNORECASE,
        ):
            table = m.group(2)
            alias = m.group(3) or table
            if table.lower() == "select":
                continue
            res.append((table, alias))
        return res

    @staticmethod
    def _split_top_level(expr: str, sep: str) -> List[str]:
        if not expr: return []
        s = expr.strip()
        out: List[str] = []
        buf: List[str] = []
        lvl = 0
        i = 0
        sep_upper = sep.upper()

        def flush():
            t = "".join(buf).strip()
            if t: out.append(t)
            buf.clear()

        while i < len(s):
            ch = s[i]
            if ch == "(":
                lvl += 1
                buf.append(ch)
                i += 1
                continue
            if ch == ")":
                lvl = max(0, lvl - 1)
                buf.append(ch)
                i += 1
                continue

            if lvl == 0:
                if sep == "," and ch == ",":
                    flush()
                    i += 1
                    continue
                if sep_upper in {"AND", "OR"}:
                    if s[i:].upper().startswith(sep_upper) and (i == 0 or not s[i - 1].isalnum()) and (
                        i + len(sep_upper) >= len(s) or not s[i + len(sep_upper)].isalnum()
                    ):
                        flush()
                        i += len(sep_upper)
                        continue
            buf.append(ch)
            i += 1
        flush()
        return out

    @staticmethod
    def _extract_select_from(sql: str) -> Tuple[str, str, str]:
        s = sql.strip()
        up = s.upper()
        if "SELECT" not in up or "FROM" not in up:
            return "", "", s
        i_sel = up.find("SELECT")
        i_from = up.find("FROM")
        select_part = s[i_sel + len("SELECT") : i_from].strip()
        rest = s[i_from:].strip()
        return select_part, rest, ""

    def _known_columns_involved(self, sql: str) -> Tuple[List[str], Dict[str, List[str]]]:
        pairs = self._parse_from_join_tables(sql)
        alias_to_cols: Dict[str, List[str]] = {}
        for table, alias in pairs:
            t_norm = self.TABLE_SYNONYMS.get(table.lower(), table)
            cols = self.schema.columns(t_norm)
            if cols:
                alias_to_cols[alias] = cols
        all_cols = sorted({c for cols in alias_to_cols.values() for c in cols})
        return all_cols, alias_to_cols

    @staticmethod
    def _replace_identifier(sql: str, old: str, new: str) -> str:
        if not old or not new or old == new: return sql
        return re.sub(rf"\b{re.escape(old)}\b", new, sql)

    def _remove_bad_column_from_select(self, sql: str, bad: str) -> str:
        select_part, rest, _tail = self._extract_select_from(sql)
        if not select_part: return sql
        items = self._split_top_level(select_part, ",")
        if not items: return sql

        def contains_bad(item: str) -> bool:
            return re.search(rf"(?<![A-Za-z0-9_\.]){re.escape(bad.split('.')[-1])}(?![A-Za-z0-9_])", item.strip()) is not None

        kept = [it for it in items if not contains_bad(it)]
        new_select = "*" if not kept else ", ".join(kept)
        return f"SELECT {new_select} {rest}".strip()

    def _remove_bad_from_order_group_where(self, sql: str, bad: str) -> str:
        s = sql
        bad_token = bad.split(".")[-1]

        # ORDER BY
        m = re.search(r"\border\s+by\b", s, flags=re.IGNORECASE)
        if m:
            start = m.start()
            after = s[m.end() :]
            ml = re.search(r"\blimit\b", after, flags=re.IGNORECASE)
            order_body = after[: ml.start()].strip() if ml else after.strip()
            tail = after[ml.start() :] if ml else ""
            items = self._split_top_level(order_body, ",")
            items2 = [x for x in items if not re.search(rf"\b{re.escape(bad_token)}\b", x, flags=re.IGNORECASE)]
            s = s[:start] + (" ORDER BY " + ", ".join(items2).strip() if items2 else "") + " " + tail.strip()

        # GROUP BY
        m = re.search(r"\bgroup\s+by\b", s, flags=re.IGNORECASE)
        if m:
            start = m.start()
            after = s[m.end() :]
            mend = re.search(r"\b(order\s+by|limit)\b", after, flags=re.IGNORECASE)
            group_body = after[: mend.start()].strip() if mend else after.strip()
            tail = after[mend.start() :] if mend else ""
            items = self._split_top_level(group_body, ",")
            items2 = [x for x in items if not re.search(rf"\b{re.escape(bad_token)}\b", x, flags=re.IGNORECASE)]
            s = s[:start] + (" GROUP BY " + ", ".join(items2).strip() if items2 else "") + " " + tail.strip()

        # WHERE
        m = re.search(r"\bwhere\b", s, flags=re.IGNORECASE)
        if m:
            start = m.start()
            after = s[m.end() :]
            mend = re.search(r"\b(group\s+by|order\s+by|limit)\b", after, flags=re.IGNORECASE)
            where_body = after[: mend.start()].strip() if mend else after.strip()
            tail = after[mend.start() :] if mend else ""
            preds = self._split_top_level(where_body, "AND")
            kept = [p for p in preds if ("region" in p.lower() and "like" in p.lower()) or not re.search(rf"\b{re.escape(bad_token)}\b", p, flags=re.IGNORECASE)]
            s = s[:start] + (" WHERE " + " AND ".join(kept).strip() if kept else "") + " " + tail.strip()

        return re.sub(r"\s+", " ", s).strip()

    def _fallback_safe_query(self, sql: str) -> str:
        tables = Guardrails.detect_tables(sql)
        reg = self.region
        if "stok_van" in tables: return f"SELECT gudang_lokasi, id_produk, qty_karton, qty_pcs FROM stok_van WHERE (gudang_lokasi LIKE '%{reg}%' OR gudang_lokasi = 'Gudang Pusat') LIMIT 20"
        if "penjualan" in tables: return f"SELECT nama_toko, total_omzet FROM penjualan WHERE region LIKE '%{reg}%' ORDER BY total_omzet DESC LIMIT 20"
        if "toko" in tables: return f"SELECT id_toko, nama_toko, region FROM toko WHERE region LIKE '%{reg}%' LIMIT 20"
        if "transaksi_header" in tables: return f"SELECT no_faktur, tanggal, id_toko FROM transaksi_header WHERE id_toko IN (SELECT id_toko FROM toko WHERE region LIKE '%{reg}%') ORDER BY tanggal DESC LIMIT 20"
        if "transaksi_detail" in tables: return f"SELECT no_faktur, id_produk, qty, harga FROM transaksi_detail WHERE no_faktur IN (SELECT th.no_faktur FROM transaksi_header th JOIN toko t ON t.id_toko = th.id_toko WHERE t.region LIKE '%{reg}%') LIMIT 20"
        if "produk" in tables: return "SELECT id_produk, nama_produk, harga_jual_karton, konversi FROM produk LIMIT 20"
        return "NO_SQL"

    def repair(self, failed_sql: str, error_msg: str) -> str:
        if not failed_sql or not error_msg: return "NO_SQL"
        s = failed_sql.strip()
        err = str(error_msg)

        m = self._NO_SUCH_TABLE.search(err)
        if m:
            bad_table = m.group(1)
            repl = self.TABLE_SYNONYMS.get(bad_table.lower())
            if repl and repl in self.schema.table_names(): return re.sub(rf"\b{re.escape(bad_table)}\b", repl, s, flags=re.IGNORECASE)
            return self._fallback_safe_query(s)

        m = self._AMBIG_COL.search(err)
        if m:
            col = m.group(1)
            _all_cols, alias_to_cols = self._known_columns_involved(s)
            candidates = [alias for alias, cols in alias_to_cols.items() if col in cols]
            if len(candidates) == 1: return re.sub(rf"(?<![\w\.]){re.escape(col)}(?![\w])", f"{candidates[0]}.{col}", s)
            return self._fallback_safe_query(s)

        m = self._NO_SUCH_COL.search(err)
        if m:
            bad = m.group(1)
            bad_token = bad.split(".")[-1]
            all_cols, _alias_to_cols = self._known_columns_involved(s)
            matches = difflib.get_close_matches(bad_token, all_cols, n=1, cutoff=0.84)
            if matches:
                new_col = matches[0]
                if "." in bad:
                    return self._replace_identifier(s, bad, f"{bad.split('.')[0]}.{new_col}")
                return self._replace_identifier(s, bad_token, new_col)

            s2 = self._remove_bad_from_order_group_where(self._remove_bad_column_from_select(s, bad), bad)
            return s2 if s2.lower().startswith("select") else self._fallback_safe_query(s)

        return self._fallback_safe_query(s)

# ============================================================
# 1. DATABASE HISTORY MANAGER
# ============================================================
class HistoryManager:
    def __init__(self, db_engine):
        self.engine = db_engine

    def save_message(self, session_id: str, role: str, content: str) -> None:
        try:
            with self.engine.connect() as conn:
                conn.execute(
                    text("INSERT INTO chat_history (session_id, role, content) VALUES (:s, :r, :c)"),
                    {"s": session_id, "r": role, "c": content},
                )
                conn.commit()
        except Exception as e:
            log.info(f"[DB ERROR] Gagal simpan chat: {e}", Color.FAIL)

    def load_history(self, session_id: str, limit: int = 20) -> List[BaseMessage]:
        try:
            with self.engine.connect() as conn:
                result = conn.execute(
                    text("SELECT role, content FROM chat_history WHERE session_id = :s ORDER BY timestamp ASC LIMIT :lim"),
                    {"s": session_id, "lim": limit},
                )
                return [HumanMessage(content=c) if r == "user" else AIMessage(content=c) for r, c in result.fetchall()]
        except Exception:
            return []

    def clear_session_history(self, session_id: str) -> bool:
        try:
            with self.engine.connect() as conn:
                conn.execute(text("DELETE FROM chat_history WHERE session_id = :s"), {"s": session_id})
                conn.commit()
            return True
        except Exception:
            return False

    def get_history_raw(self, session_id: str, limit: int = 20) -> List[Dict[str, Any]]:
        try:
            with self.engine.connect() as conn:
                result = conn.execute(
                    text("SELECT role, content FROM chat_history WHERE session_id = :s ORDER BY timestamp ASC LIMIT :lim"),
                    {"s": session_id, "lim": limit},
                )
                return [{"role": r, "content": c} for (r, c) in result.fetchall()]
        except Exception:
            return []

# ============================================================
# 2. CORE CHATBOT LOGIC
# ============================================================
@dataclass
class LLMSettings:
    main_model: str = os.getenv("LLM_MAIN_MODEL", "qwen2.5:3b")
    temperature: float = float(os.getenv("LLM_TEMPERATURE", "0"))
    request_timeout: Optional[float] = float(os.getenv("LLM_TIMEOUT", "0")) or None

class SfaChatbot:
    ALLOWLIST_TABLES_FOR_PROMPT = ["penjualan", "toko", "produk", "stok_van", "jadwal_kunjungan", "transaksi_header", "transaksi_detail", "kunjungan"]

    def __init__(self, user_region: str, *, db_path: Optional[str] = None, llm_settings: Optional[LLMSettings] = None):
        self.user_region = user_region
        self.llm_settings = llm_settings or LLMSettings()

        if db_path is None:
            base_dir = os.path.dirname(os.path.abspath(__file__))
            db_path = os.path.join(os.path.dirname(base_dir), "database", "sfa.db").replace("\\", "/")
        self.db = SQLDatabase.from_uri(f"sqlite:///{db_path}")
        self.history_manager = HistoryManager(self.db._engine)
        self.schema = SchemaCache(self.db._engine)
        self.repairer = SQLRepairer(self.schema, region=self.user_region)

        llm_kwargs: Dict[str, Any] = {"temperature": self.llm_settings.temperature}
        if self.llm_settings.request_timeout: llm_kwargs["request_timeout"] = self.llm_settings.request_timeout
        self.llm_main = ChatOllama(model=self.llm_settings.main_model, **llm_kwargs)

        self._data_samples_cache: Optional[str] = None
        self._produk_samples_cache: Optional[str] = None
        self._lokasi_samples_cache: Optional[str] = None

        sql_system = """
You are a SQLite Expert. Convert the user question into a safe, read-only SQL query (SQLite).

Return ONLY valid JSON (no markdown). Output must be an object with keys:
- sql: string (SQL query or "NO_SQL")
- standalone_question: string

Example output:
{{"sql":"SELECT ...","standalone_question":"..."}}

SCHEMA (summary):
{table_info}

REAL DATA HINTS:
- If user searches for an item word (batagor/sepatu/besi), often it exists inside nama_toko -> use nama_toko LIKE.
- Example nama_toko: {data_samples}
- Example nama_produk: {produk_samples}
- Example gudang/van: {lokasi_samples}

REGION (mandatory when table has region): {region}

RULES:
1) SQL must start with SELECT. Single statement only. No semicolon.
2) Forbidden: INSERT/UPDATE/DELETE/DROP/ALTER/CREATE/ATTACH/DETACH/PRAGMA/VACUUM/REINDEX/TRUNCATE.
3) Region enforcement:
   - If using penjualan or toko -> include region LIKE '%{region}%'
   - If using stok_van -> include (gudang_lokasi LIKE '%{region}%' OR gudang_lokasi = 'Gudang Pusat')
   - If using transaksi_header or jadwal_kunjungan without joining toko -> include id_toko IN (SELECT id_toko FROM toko WHERE region LIKE '%{region}%')
   - If using transaksi_detail without joining header+toko -> include no_faktur IN (SELECT th.no_faktur FROM transaksi_header th JOIN toko t ON t.id_toko = th.id_toko WHERE t.region LIKE '%{region}%')
   - If ONLY table produk -> region filter not required.
4) If greeting/smalltalk/out-of-scope -> set sql="NO_SQL".
5) LIMIT max 100 (if user asks many, still clamp).
6) Do NOT paraphrase critical keyword from user (e.g., 'oleh-oleh' must stay).
""".strip()

        self._sql_prompt = ChatPromptTemplate.from_messages([("system", sql_system), ("human", "{question}")])
        self._sql_chain = self._sql_prompt | self.llm_main | StrOutputParser()

    def _get_schema_for_prompt(self) -> str: return self.schema.schema_summary(allowlist=self.ALLOWLIST_TABLES_FOR_PROMPT, max_chars=2200)

    def _get_db_samples(self) -> str:
        if self._data_samples_cache is not None: return self._data_samples_cache
        try:
            with self.db._engine.connect() as conn:
                samples = [row[0] for row in conn.execute(text("SELECT nama_toko FROM penjualan ORDER BY RANDOM() LIMIT 3")).fetchall()]
            self._data_samples_cache = ", ".join(samples) if samples else "Contoh: Toko A, Toko B"
        except Exception:
            self._data_samples_cache = "Contoh: Toko A, Toko B"
        return self._data_samples_cache

    def _get_db_product_samples(self) -> str:
        if self._produk_samples_cache is not None: return self._produk_samples_cache
        try:
            with self.db._engine.connect() as conn:
                samples = [row[0] for row in conn.execute(text("SELECT nama_produk FROM produk ORDER BY RANDOM() LIMIT 3")).fetchall()]
            self._produk_samples_cache = ", ".join(samples) if samples else "Contoh: Teh Kotak Original, Mi Instan Pedas"
        except Exception:
            self._produk_samples_cache = "Contoh: Teh Kotak Original, Mi Instan Pedas"
        return self._produk_samples_cache

    def _get_db_location_samples(self) -> str:
        if self._lokasi_samples_cache is not None: return self._lokasi_samples_cache
        try:
            with self.db._engine.connect() as conn:
                samples = [row[0] for row in conn.execute(text("SELECT DISTINCT gudang_lokasi FROM stok_van ORDER BY RANDOM() LIMIT 3")).fetchall()]
            self._lokasi_samples_cache = ", ".join(samples) if samples else "Contoh: Van Bandung 01, Gudang Pusat"
        except Exception:
            self._lokasi_samples_cache = "Contoh: Van Bandung 01, Gudang Pusat"
        return self._lokasi_samples_cache

    @staticmethod
    def _safe_extract_json(text_out: str) -> Optional[Dict[str, Any]]:
        if not text_out: return None
        s = text_out.strip()
        if s.startswith("{") and s.endswith("}"):
            try: return json.loads(s)
            except Exception: pass
        m = re.search(r"\{.*\}", s, flags=re.DOTALL)
        if not m: return None
        try: return json.loads(m.group(0))
        except Exception: return None

    @staticmethod
    def _extract_select_or_no_sql(text_out: str) -> str:
        if not text_out: return "NO_SQL"
        s = text_out.replace("```sql", "").replace("```", "").strip()
        if "NO_SQL" in s.upper(): return "NO_SQL"
        if "SELECT" in s.upper():
            s = s[s.upper().find("SELECT"):]
            return s.split(";", 1)[0].strip() if ";" in s else s.strip()
        return "NO_SQL"

    def run_query_safe(self, sql_query: str) -> Tuple[List[List[Any]], List[str], Optional[str]]:
        try:
            exec_sql, params = Guardrails.prepare_exec_sql(sql_query, self.user_region)
            log.chain(9, "PREPARE_EXEC_SQL", {"exec_sql": _truncate(exec_sql, 600), "params": params}, Color.YELLOW)
            if exec_sql == "NO_SQL": return [], [], "NO_SQL"
            with self.db._engine.connect() as conn:
                result = conn.execute(text(exec_sql), params)
                cols = list(result.keys())
                data = [list(row) for row in result.fetchall()]
                log.chain(10, "EXECUTE_SQL_OK", {"columns": cols, "rows_count": len(data)}, Color.GREEN)
                return data, cols, None
        except Exception as e:
            log.chain(10, "EXECUTE_SQL_ERROR", str(e), Color.FAIL)
            return [], [], str(e)

    def _pick_master_store_table(self) -> str:
        names = {n.lower(): n for n in self.schema.table_names()}
        for c in ["master_toko", "toko_master", "mst_toko", "toko", "stores", "store_master"]:
            if c in names: return names[c]
        return ""

    def _empty_result_message(self, user_input: str) -> str:
        default_msg = f"Maaf, saya tidak menemukan data yang sesuai kriteria di {self.user_region}."
        low = (user_input or "").lower()
        if not (("cari" in low) or ("search" in low) or ("temukan" in low) or ("omzet toko" in low) or re.search(r"\btoko\s+\S+", low)):
            return default_msg
        kw = Guardrails.extract_store_keyword(user_input)
        if not kw: return default_msg
        master = self._pick_master_store_table()
        if not master: return default_msg + " (Catatan: toko bisa belum ada transaksi/omzet pada data yang tersedia.)"
        try:
            with self.db._engine.connect() as conn:
                r = conn.execute(text(f"SELECT 1 FROM {master} WHERE region LIKE :reg AND nama_toko LIKE :kw LIMIT 1"), {"reg": f"%{self.user_region}%", "kw": f"%{kw}%"}).fetchone()
            return f"Toko ditemukan di master {self.user_region}, namun belum ada transaksi/omzet (Rp 0) pada data yang tersedia." if r else f"Toko tersebut tidak terdaftar di wilayah {self.user_region}."
        except Exception:
            return default_msg + " (Catatan: tidak bisa memverifikasi master toko karena skema tabel master berbeda.)"

    @staticmethod
    def _format_rupiah(value: Any) -> str:
        try:
            if isinstance(value, (int, float)) and abs(value) >= 1000:
                return f"Rp {value:,.0f}".replace(",", ".")
        except Exception: pass
        return str(value)

    def _summarize_rows(self, columns: List[str], rows: List[List[Any]], user_input: str) -> str:
        if not rows: return self._empty_result_message(user_input)
        cols_lower = [c.lower() for c in (columns or [])]
        n = len(rows)

        if {"gudang_lokasi", "nama_produk", "qty_karton", "qty_pcs"}.issubset(set(cols_lower)):
            parts = [f"{r[cols_lower.index('nama_produk')]} di {r[cols_lower.index('gudang_lokasi')]} stok {r[cols_lower.index('qty_karton')]} karton dan {r[cols_lower.index('qty_pcs')]} pcs" for r in rows[: min(5, n)]]
            return f"Ada {n} baris stok." + (" Contoh: " if n > 5 else " ") + "; ".join(parts) + "."

        if "no_faktur" in cols_lower and "tanggal" in cols_lower:
            idx_store = cols_lower.index("nama_toko") if "nama_toko" in cols_lower else -1
            parts = [f"{r[cols_lower.index('no_faktur')]} ({r[idx_store]}) tanggal {r[cols_lower.index('tanggal')]}" if idx_store >= 0 else f"{r[cols_lower.index('no_faktur')]} tanggal {r[cols_lower.index('tanggal')]}" for r in rows[: min(5, n)]]
            return f"Ditemukan {n} transaksi." + (" Contoh 5 teratas: " if n > 5 else " ") + "; ".join(parts) + "."

        show = rows[: min(5, n)]
        if not columns: return f"Ditemukan: {show[0][0]}." if n == 1 and len(show[0]) == 1 else f"Ditemukan {n} baris data."
        if len(columns) == 1:
            vals = [str(r[0]) for r in show]
            return ("Berikut datanya: " if n <= 5 else f"Ditemukan {n} data. Contoh 5 teratas: ") + ", ".join(vals) + "."

        vals = [f"{str(r[0])} ({self._format_rupiah(r[1])})" for r in show]
        return ("Berikut datanya: " if n <= 5 else f"Ditemukan {n} baris. Contoh 5 teratas: ") + ", ".join(vals) + "."

    @staticmethod
    def _audit_print_history(history: Sequence[BaseMessage], max_items: int = 6) -> None:
        if not log.enabled: return
        tail = list(history)[-max_items:]
        if not tail:
            log.chain(1, "HISTORY_TAIL", "EMPTY", Color.MAGENTA)
            return
        log.chain(1, "HISTORY_TAIL", " | ".join([f"{'U' if isinstance(msg, HumanMessage) else 'A'}: {_truncate(getattr(msg, 'content', ''), 220)}" for msg in tail]), Color.MAGENTA)

    def generate_title(self, text: str) -> str:
        prompt = f"Buatkan judul percakapan sangat singkat (maksimal 4 kata) tanpa tanda kutip dan tanda baca di akhir untuk pesan berikut: {text}"
        try:
            res = self.llm_main.invoke(prompt)
            title = str(res.content).strip().replace('"', '').replace("'", "")
            return title if title else "Percakapan Baru"
        except Exception:
            return "Percakapan Baru"

    def chat(self, user_input: str, session_id: str = "default") -> Dict[str, Any]:
        log.divider("START REQUEST", Color.GREEN)
        log.chain(0, "REQUEST_META", {"session": session_id, "region": self.user_region, "model": self.llm_settings.main_model}, Color.GREEN)
        log.chain(0, "USER_INPUT", user_input, Color.GREEN)

        history_full = self.history_manager.load_history(session_id, limit=20)
        self._audit_print_history(history_full, max_items=6)
        history = history_full[-6:]

        if ContextResolver.is_smalltalk(user_input):
            log.chain(2, "ROUTER_SMALLTALK", "YES -> NO_SQL", Color.CYAN)
            ans = "Halo! Silakan tanya data penjualan, kunjungan, transaksi, atau stok van."
            self.history_manager.save_message(session_id, "user", user_input)
            self.history_manager.save_message(session_id, "ai", ans)
            log.chain(13, "SAVE_HISTORY", "OK (smalltalk)", Color.GREEN)
            return {"status": "success", "answer": ans, "sql": "NO_SQL", "data": [], "columns": []}

        log.chain(2, "ROUTER_SMALLTALK", "NO -> lanjut", Color.CYAN)

        # ── SPRINT 9: Query Normalization Layer ────────────────────────────────
        norm_result = QueryNormalizer.normalize(user_input)
        normalized_input = norm_result.normalized_query
        log.chain(3, "QUERY_NORMALIZER",
                  {"original": norm_result.original_query,
                   "normalized": norm_result.normalized_query,
                   "rules": norm_result.applied_rules,
                   "context_hint": norm_result.context_hint},
                  Color.MAGENTA)
        # ─────────────────────────────────────────────────────────────────────

        # ── SPRINT 10: Intent Routing Layer ────────────────────────────────────
        route_result = IntentRouter.route(norm_result)
        log.chain(3, "INTENT_ROUTER",
                  {"domain": route_result.domain,
                   "intent": route_result.intent,
                   "confidence": route_result.confidence,
                   "clarification_needed": route_result.needs_clarification},
                  Color.MAGENTA)
        # ─────────────────────────────────────────────────────────────────────

        # ── SPRINT 11: Entity Extraction Layer ─────────────────────────────────
        entities = EntityExtractor.extract(route_result)
        log.chain(4, "ENTITY_EXTRACTOR", entities.to_dict(), Color.MAGENTA)
        
        # Enrich the query with extracted entities so downstream logic has context
        enriched_input = normalized_input
        if entities.to_dict():
            enriched_input += f" [ENTITIES: {json.dumps(entities.to_dict())}]"
        # ─────────────────────────────────────────────────────────────────────

        # ── SPRINT 12: Query Planning & Execution Layer ────────────────────────
        plan = QueryPlanner.plan(route_result, entities)
        rows, cols, clean_sql, exec_error = [], [], "", None
        
        if plan.plan_status == "ready":
            executor = BusinessQueryExecutor(self.db._engine)
            rows, cols, clean_sql = executor.execute(plan, self.user_region)
            log.chain(5, "STATIC_SQL_EXECUTE", clean_sql, Color.GREEN)
        # ─────────────────────────────────────────────────────────────────────

        # ── SPRINT 13: Safe Answer Decision Layer ───────────────────────────────
        decision = ResponseDecisionEngine.decide(route_result, entities, plan, rows, cols, exec_error)
        log.chain(6, "RESPONSE_DECISION",
                  {"type": decision.decision_type, "reason": decision.decision_reason},
                  Color.CYAN)

        if not decision.allow_answer_generation:
            # Safe non-answer: clarification, unsupported, no-data, error, etc.
            ans = decision.user_safe_message
            if decision.clarification_options:
                opts_str = "\n".join(f"- {opt}" for opt in decision.clarification_options)
                ans = f"{ans}\n\n{opts_str}"
            self.history_manager.save_message(session_id, "user", user_input)
            self.history_manager.save_message(session_id, "ai", ans)
            payload = {"status": "success", "answer": ans, "sql": clean_sql or "NO_SQL", "data": [], "columns": []}
            return PresentationHumanizer.humanize_payload(payload)

        # Plan was ready and decision allows answering
        if plan.plan_status == "ready":
            final_resp = FinalAnswerComposer.compose(decision, rows, cols, entities, plan)
            ans = final_resp.main_text
            log.chain(12, "FINAL_ANSWER_COMPOSER", ans, Color.CYAN)
            self.history_manager.save_message(session_id, "user", user_input)
            self.history_manager.save_message(session_id, "ai", ans)
            
            payload = dataclasses.asdict(final_resp)
            payload["status"] = "success"
            payload["answer"] = ans
            payload["sql"] = clean_sql
            payload["data"] = rows
            payload["columns"] = cols
            return PresentationHumanizer.humanize_payload(payload)
        # ─────────────────────────────────────────────────────────────────────

        # If unsupported by static planner, fallback to LLM SQL Planner
        standalone = Guardrails.normalize_intent(ContextResolver.standalone_question(enriched_input, history), enriched_input, self.user_region)
        log.chain(4, "INTENT_NORMALIZATION", standalone, Color.CYAN)

        schema_for_prompt = self._get_schema_for_prompt()
        ds, ps, ls = self._get_db_samples(), self._get_db_product_samples(), self._get_db_location_samples()
        log.chain(5, "PROMPT_INPUTS", {"schema_chars": len(schema_for_prompt)}, Color.BLUE)

        if Guardrails.is_stock_question(standalone) and not Guardrails.schema_has_stock(schema_for_prompt):
            log.chain(5, "STOCK_SCHEMA_GUARD", "schema_has_stock=FALSE -> NO_SQL", Color.YELLOW)
            ans = "Maaf, saat ini database sales belum memiliki data stok yang bisa ditanya."
            self.history_manager.save_message(session_id, "user", user_input)
            self.history_manager.save_message(session_id, "ai", ans)
            payload = {"status": "success", "answer": ans, "sql": "NO_SQL", "data": [], "columns": []}
            return PresentationHumanizer.humanize_payload(payload)

        log.chain(6, "LLM_SQL_PLANNER_INVOKE", {"question": standalone, "region": self.user_region}, Color.BLUE)
        raw_out = self._sql_chain.invoke({"table_info": schema_for_prompt, "data_samples": ds, "produk_samples": ps, "lokasi_samples": ls, "region": self.user_region, "question": standalone})
        log.chain(6, "LLM_RAW_OUTPUT", _truncate(raw_out, 900), Color.BLUE)

        payload = self._safe_extract_json(raw_out)
        sql_candidate = str(payload.get("sql") or "").strip() if payload and isinstance(payload, dict) else self._extract_select_or_no_sql(raw_out)
        log.chain(7, "SQL_CANDIDATE", sql_candidate, Color.YELLOW)

        clean_sql = Guardrails.sanitize_sql(sql_candidate, self.user_region, standalone, user_input)
        log.chain(8, "SQL_SANITIZED", clean_sql, Color.YELLOW)

        if "NO_SQL" in clean_sql or not clean_sql.lower().startswith("select"):
            ans = "Maaf, saya hanya bisa menjawab pertanyaan seputar data database sales (Read Only)."
            self.history_manager.save_message(session_id, "user", user_input)
            self.history_manager.save_message(session_id, "ai", ans)
            payload = {"status": "success", "answer": ans, "sql": "NO_SQL", "data": [], "columns": []}
            return PresentationHumanizer.humanize_payload(payload)

        rows, cols, err = self.run_query_safe(clean_sql)
        if err and err != "NO_SQL":
            log.chain(11, "SQL_ERROR", err, Color.FAIL)
            repaired = Guardrails.sanitize_sql(self.repairer.repair(clean_sql, err), self.user_region, standalone, user_input)
            log.chain(11, "SQL_REPAIRED_SANITIZED", repaired, Color.MAGENTA)
            if "NO_SQL" in repaired or not repaired.lower().startswith("select"):
                ans = ErrorHumanizer.humanize("general")
                self.history_manager.save_message(session_id, "user", user_input)
                self.history_manager.save_message(session_id, "ai", ans)
                payload = {"status": "error", "answer": ans, "sql": repaired, "data": [], "columns": []}
                return PresentationHumanizer.humanize_payload(payload)
            rows, cols, err2 = self.run_query_safe(repaired)
            if err2:
                log.chain(11, "SQL_REPAIR_EXEC_ERROR", err2, Color.FAIL)
                ans = ErrorHumanizer.humanize("general")
                self.history_manager.save_message(session_id, "user", user_input)
                self.history_manager.save_message(session_id, "ai", ans)
                payload = {"status": "error", "answer": ans, "sql": repaired, "data": [], "columns": []}
                return PresentationHumanizer.humanize_payload(payload)
            clean_sql = repaired

        ans = self._summarize_rows(cols, rows, user_input) if rows else self._empty_result_message(user_input)
        log.chain(12, "SUMMARIZE_OK", ans, Color.CYAN)
        self.history_manager.save_message(session_id, "user", user_input)
        self.history_manager.save_message(session_id, "ai", ans)
        log.chain(13, "SAVE_HISTORY", "OK", Color.GREEN)
        payload = {"status": "success", "answer": ans, "sql": clean_sql, "data": rows, "columns": cols}
        return PresentationHumanizer.humanize_payload(payload)

    def chat_stream(self, user_input: str, session_id: str = "default") -> Generator[str, None, None]:
        log.divider("START STREAM", Color.GREEN)
        log.chain(0, "REQUEST_META", {"session": session_id, "region": self.user_region, "model": self.llm_settings.main_model}, Color.GREEN)
        log.chain(0, "USER_INPUT", user_input, Color.GREEN)

        history_full = self.history_manager.load_history(session_id, limit=20)
        self._audit_print_history(history_full, max_items=6)
        history = history_full[-6:]

        if ContextResolver.is_smalltalk(user_input):
            log.chain(2, "ROUTER_SMALLTALK", "YES -> stream error", Color.CYAN)
            msg = "Halo! Silakan tanya data penjualan, kunjungan, transaksi, atau stok van."
            yield json.dumps({"type": "error", "content": msg}) + "\n"
            self.history_manager.save_message(session_id, "user", user_input)
            self.history_manager.save_message(session_id, "ai", msg)
            log.chain(13, "SAVE_HISTORY", "OK (smalltalk/stream)", Color.GREEN)
            return

        log.chain(2, "ROUTER_SMALLTALK", "NO -> lanjut", Color.CYAN)
        # ── SPRINT 9: Query Normalization Layer ────────────────────────────────
        norm_result = QueryNormalizer.normalize(user_input)
        normalized_input = norm_result.normalized_query
        log.chain(3, "QUERY_NORMALIZER",
                  {"original": norm_result.original_query,
                   "normalized": norm_result.normalized_query,
                   "rules": norm_result.applied_rules,
                   "context_hint": norm_result.context_hint},
                  Color.MAGENTA)
        # ─────────────────────────────────────────────────────────────────────

        # ── SPRINT 10: Intent Routing Layer ────────────────────────────────────
        route_result = IntentRouter.route(norm_result)
        log.chain(3, "INTENT_ROUTER",
                  {"domain": route_result.domain,
                   "intent": route_result.intent,
                   "confidence": route_result.confidence,
                   "clarification_needed": route_result.needs_clarification},
                  Color.MAGENTA)
        # ─────────────────────────────────────────────────────────────────────

        # ── SPRINT 11: Entity Extraction Layer ─────────────────────────────────
        entities = EntityExtractor.extract(route_result)
        log.chain(4, "ENTITY_EXTRACTOR", entities.to_dict(), Color.MAGENTA)
        
        # Enrich the query with extracted entities so downstream logic has context
        enriched_input = normalized_input
        if entities.to_dict():
            enriched_input += f" [ENTITIES: {json.dumps(entities.to_dict())}]"
        # ─────────────────────────────────────────────────────────────────────

        # ── SPRINT 12 + 13: Query Planning & Execution Layer (stream) ──────────
        plan = QueryPlanner.plan(route_result, entities)
        rows, cols, clean_sql, exec_error = [], [], "", None

        if plan.plan_status == "ready":
            executor = BusinessQueryExecutor(self.db._engine)
            rows, cols, clean_sql = executor.execute(plan, self.user_region)
            log.chain(5, "STATIC_SQL_EXECUTE", clean_sql, Color.GREEN)
        # ─────────────────────────────────────────────────────────────────────

        # ── SPRINT 13: Safe Answer Decision Layer (stream) ─────────────────────
        decision = ResponseDecisionEngine.decide(route_result, entities, plan, rows, cols, exec_error)
        log.chain(6, "RESPONSE_DECISION",
                  {"type": decision.decision_type, "reason": decision.decision_reason},
                  Color.CYAN)

        if not decision.allow_answer_generation:
            ans_msg = decision.user_safe_message
            if decision.clarification_options:
                opts_str = "\n".join(f"- {opt}" for opt in decision.clarification_options)
                ans_msg = f"{ans_msg}\n\n{opts_str}"
            # Use 'error' type so UI renders it as a system message, not a data table
            yield json.dumps({"type": "error", "content": ans_msg}) + "\n"
            self.history_manager.save_message(session_id, "user", user_input)
            self.history_manager.save_message(session_id, "ai", ans_msg)
            return
        
        # Plan was ready and decision allows answering
        if plan.plan_status == "ready":
            humanized_cols_payload = PresentationHumanizer.humanize_payload({"columns": cols})
            humanized_cols = humanized_cols_payload.get("columns", cols)
            yield json.dumps({"type": "data", "sql": clean_sql, "columns": humanized_cols, "data": rows}) + "\n"
            
            final_resp = FinalAnswerComposer.compose(decision, rows, cols, entities, plan)
            msg = final_resp.main_text
            
            # Send structured response metadata first
            payload = dataclasses.asdict(final_resp)
            payload = PresentationHumanizer.humanize_payload(payload)
            yield json.dumps({"type": "response_meta", "payload": payload}) + "\n"
            
            log.chain(12, "FINAL_ANSWER_STREAM", msg, Color.CYAN)
            chunk_size = 12
            for i in range(0, len(msg), chunk_size):
                yield json.dumps({"type": "token", "content": msg[i : i + chunk_size]}) + "\n"
            self.history_manager.save_message(session_id, "user", user_input)
            self.history_manager.save_message(session_id, "ai", msg)
            log.chain(13, "SAVE_HISTORY", "OK (stream static)", Color.GREEN)
            return
        # ─────────────────────────────────────────────────────────────────────

        standalone = Guardrails.normalize_intent(ContextResolver.standalone_question(enriched_input, history), enriched_input, self.user_region)
        log.chain(4, "INTENT_NORMALIZATION", standalone, Color.CYAN)

        schema_for_prompt = self._get_schema_for_prompt()
        ds, ps, ls = self._get_db_samples(), self._get_db_product_samples(), self._get_db_location_samples()
        log.chain(5, "PROMPT_INPUTS", {"schema_chars": len(schema_for_prompt)}, Color.BLUE)

        if Guardrails.is_stock_question(standalone) and not Guardrails.schema_has_stock(schema_for_prompt):
            log.chain(5, "STOCK_SCHEMA_GUARD", "schema_has_stock=FALSE -> stream error", Color.YELLOW)
            msg = "Maaf, saat ini database sales belum memiliki data stok yang bisa ditanya."
            yield json.dumps({"type": "error", "content": msg}) + "\n"
            self.history_manager.save_message(session_id, "user", user_input)
            self.history_manager.save_message(session_id, "ai", msg)
            return

        log.chain(6, "LLM_SQL_PLANNER_INVOKE", {"question": standalone, "region": self.user_region}, Color.BLUE)
        raw_out = self._sql_chain.invoke({"table_info": schema_for_prompt, "data_samples": ds, "produk_samples": ps, "lokasi_samples": ls, "region": self.user_region, "question": standalone})
        log.chain(6, "LLM_RAW_OUTPUT", _truncate(raw_out, 900), Color.BLUE)

        payload = self._safe_extract_json(raw_out)
        sql_candidate = str(payload.get("sql") or "").strip() if payload and isinstance(payload, dict) else self._extract_select_or_no_sql(raw_out)
        log.chain(7, "SQL_CANDIDATE", sql_candidate, Color.YELLOW)

        clean_sql = Guardrails.sanitize_sql(sql_candidate, self.user_region, standalone, user_input)
        log.chain(8, "SQL_SANITIZED", clean_sql, Color.YELLOW)

        if "NO_SQL" in clean_sql or not clean_sql.lower().startswith("select"):
            msg = "Maaf, pertanyaan tidak relevan dengan data sales atau hanya sapaan."
            yield json.dumps({"type": "error", "content": msg}) + "\n"
            self.history_manager.save_message(session_id, "user", user_input)
            self.history_manager.save_message(session_id, "ai", msg)
            return

        rows, cols, err = self.run_query_safe(clean_sql)
        if err and err != "NO_SQL":
            log.chain(11, "SQL_ERROR", err, Color.FAIL)
            repaired = Guardrails.sanitize_sql(self.repairer.repair(clean_sql, err), self.user_region, standalone, user_input)
            log.chain(11, "SQL_REPAIRED_SANITIZED", repaired, Color.MAGENTA)
            rows, cols, err2 = self.run_query_safe(repaired)
            if err2:
                log.chain(11, "SQL_REPAIR_EXEC_ERROR", err2, Color.FAIL)
                msg = ErrorHumanizer.humanize("general")
                yield json.dumps({"type": "error", "content": msg}) + "\n"
                self.history_manager.save_message(session_id, "user", user_input)
                self.history_manager.save_message(session_id, "ai", msg)
                return
            clean_sql = repaired

        humanized_cols_payload = PresentationHumanizer.humanize_payload({"columns": cols})
        humanized_cols = humanized_cols_payload.get("columns", cols)
        yield json.dumps({"type": "data", "sql": clean_sql, "columns": humanized_cols, "data": rows}) + "\n"

        msg = self._summarize_rows(cols, rows, user_input) if rows else self._empty_result_message(user_input)
        log.chain(12, "SUMMARIZE_STREAM", msg, Color.CYAN)

        chunk_size = 12
        for i in range(0, len(msg), chunk_size):
            yield json.dumps({"type": "token", "content": msg[i : i + chunk_size]}) + "\n"

        self.history_manager.save_message(session_id, "user", user_input)
        self.history_manager.save_message(session_id, "ai", msg)
        log.chain(13, "SAVE_HISTORY", "OK (stream)", Color.GREEN)

    def get_history_json(self, session_id: str) -> List[Dict[str, Any]]:
        return self.history_manager.get_history_raw(session_id)