# -*- coding: utf-8 -*-
"""
presentation_humanizer.py
Sprint 15: User-Facing Label Humanization & Friendly Error / Failure UX
"""

import re
from typing import Any, Dict, List, Optional

class LabelHumanizer:
    # Centralized registry for human-readable labels
    FIELD_MAP = {
        "nama_toko": "Nama Toko",
        "outlet_name": "Nama Toko",
        "store_name": "Nama Toko",
        "id_toko": "ID Toko",
        "nama_produk": "Nama Produk",
        "product_name": "Nama Produk",
        "sku_name": "Nama Produk",
        "id_produk": "Kode Produk",
        "brand_name": "Brand",
        "merek": "Brand",
        "qty": "Qty",
        "qty_stock": "Stok",
        "qty_stok": "Stok",
        "stock_qty": "Stok",
        "qty_karton": "Stok (Karton)",
        "qty_pcs": "Stok (Pcs)",
        "uom": "Satuan",
        "revenue": "Omzet",
        "total_omzet": "Total Omzet",
        "growth_pct": "Growth",
        "overdue_amount": "Piutang Overdue",
        "outstanding_amount": "Total Piutang",
        "invoice_due_date": "Jatuh Tempo",
        "due_date": "Jatuh Tempo",
        "tgl_jatuh_tempo": "Jatuh Tempo",
        "visit_priority_score": "Prioritas Kunjungan",
        "region_name": "Area",
        "region": "Area",
        "salesman_name": "Salesman",
        "transaction_date": "Tanggal",
        "tanggal": "Tanggal",
        "last_visit_date": "Kunjungan Terakhir",
        "no_faktur": "No Faktur",
        "harga": "Harga",
        "harga_jual_karton": "Harga Karton",
        "konversi": "Konversi",
        "gudang_lokasi": "Lokasi Gudang",
        "overdue_count": "Outlet Overdue",
        "low_stock_count": "Produk Stok Tipis",
        "declining_outlet_count": "Outlet Performa Turun"
    }

    @staticmethod
    def humanize(key: str) -> str:
        """Convert a raw DB key or technical name into a user-facing label."""
        if not key:
            return ""
        
        # 1. Exact match from map
        key_lower = key.lower()
        if key_lower in LabelHumanizer.FIELD_MAP:
            return LabelHumanizer.FIELD_MAP[key_lower]
        
        # 2. Fallback logic: replace underscores and Title Case
        parts = key.split('_')
        humanized = ' '.join(part.capitalize() for part in parts)
        return humanized


class ErrorHumanizer:
    # Error categories mapped to friendly Indonesian messages
    ERROR_MAP = {
        "offline": "Saat ini kamu sedang offline, jadi saya belum bisa ambil jawaban terbaru. Begitu jaringan kembali, coba kirim lagi ya.",
        "network": "Koneksi kamu lagi kurang stabil, jadi permintaan ini belum berhasil dikirim. Coba lagi saat sinyal membaik ya.",
        "server": "Maaf, sistem lagi belum bisa memproses permintaanmu sekarang. Coba lagi sebentar ya.",
        "timeout": "Permintaanmu butuh waktu lebih lama dari biasanya dan belum berhasil selesai. Coba ulangi lagi ya.",
        "incomplete": "Maaf, jawaban belum berhasil disiapkan dengan lengkap. Coba tap \"Coba Lagi\" ya.",
        "no_data": "Saya tidak menemukan data yang cocok untuk permintaan ini.",
        "unsupported": "Untuk saat ini saya belum bisa bantu permintaan seperti itu di chatbot ini.",
        "general": "Maaf, ada kendala saat memproses permintaanmu. Coba lagi sebentar ya."
    }

    @staticmethod
    def humanize(error_type: str, fallback_message: Optional[str] = None) -> str:
        """Get friendly error message based on error type."""
        return ErrorHumanizer.ERROR_MAP.get(error_type, fallback_message or ErrorHumanizer.ERROR_MAP["general"])
    
    @staticmethod
    def infer_and_humanize(raw_error_text: str) -> str:
        """Infer error category from technical exception string."""
        if not raw_error_text:
            return ErrorHumanizer.ERROR_MAP["general"]
        
        lower_err = raw_error_text.lower()
        
        if "offline" in lower_err:
            return ErrorHumanizer.humanize("offline")
        if any(term in lower_err for term in ["network", "socket", "connection refused", "koneksi"]):
            return ErrorHumanizer.humanize("network")
        if any(term in lower_err for term in ["500", "502", "503", "504", "server error"]):
            return ErrorHumanizer.humanize("server")
        if any(term in lower_err for term in ["timeout", "took too long", "threshold exceeded"]):
            return ErrorHumanizer.humanize("timeout")
        if any(term in lower_err for term in ["gagal memproses query", "sql error", "no such table", "exception", "failed to parse", "gagal"]):
            return ErrorHumanizer.humanize("general")
            
        # Default if it looks technical but doesn't match above
        return ErrorHumanizer.ERROR_MAP["general"]


class PresentationHumanizer:
    """
    Facade class that processes structured payloads to replace technical keys
    with human-readable labels and technical errors with friendly messages.
    """
    
    @staticmethod
    def humanize_payload(payload: Dict[str, Any]) -> Dict[str, Any]:
        """
        Takes the final payload dict (e.g. from FinalAnswerComposer) and injects
        human-readable labels while keeping the original keys.
        """
        if not payload:
            return payload

        # Humanize columns
        if "columns" in payload and isinstance(payload["columns"], list):
            humanized_columns = []
            for col in payload["columns"]:
                if isinstance(col, str):
                    humanized_columns.append({
                        "key": col,
                        "label": LabelHumanizer.humanize(col)
                    })
                elif isinstance(col, dict) and "key" in col:
                    # Keep existing structure, add/update label
                    col_copy = dict(col)
                    col_copy["label"] = LabelHumanizer.humanize(col_copy["key"])
                    humanized_columns.append(col_copy)
                else:
                    humanized_columns.append(col)
            payload["columns"] = humanized_columns

        # Prevent raw exceptions in 'answer' from leaking
        ans = payload.get("answer", "")
        if payload.get("status") == "error" and ans:
            if any(technical in ans.lower() for technical in ['exception', 'timeout', 'traceback', 'gagal']):
                payload["answer"] = ErrorHumanizer.infer_and_humanize(ans)
        
        return payload
