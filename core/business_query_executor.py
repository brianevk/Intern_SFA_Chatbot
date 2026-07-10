# -*- coding: utf-8 -*-
"""
core/business_query_executor.py
Sprint 12 — Execution Layer

Executes static mapped queries based on the ExecutionPlan.
"""

from typing import Tuple, List, Dict, Any, Optional
from sqlalchemy.engine import Engine
from sqlalchemy.sql import text

from core.query_planner import ExecutionPlan

class BusinessQueryExecutor:
    def __init__(self, engine: Engine):
        self.engine = engine

    def execute(self, plan: ExecutionPlan, user_region: str) -> Tuple[List[Dict[str, Any]], List[str], str]:
        """
        Executes the plan and returns (rows, column_names, sql_executed).
        """
        if plan.plan_status != "ready":
            return [], [], ""

        op = plan.operation_name
        p = plan.operation_params
        
        sql = ""
        params = {"reg": f"%{user_region}%"}
        
        # --- 1. STOCK INVENTORY ---
        if op == "get_van_stock_summary":
            sql = "SELECT p.nama_produk, v.gudang_lokasi, v.qty_karton, v.qty_pcs FROM stok_van v JOIN produk p ON v.id_produk = p.id_produk WHERE v.gudang_lokasi LIKE '%Van%' AND (v.qty_karton > 0 OR v.qty_pcs > 0) ORDER BY v.qty_karton DESC LIMIT 15"
        elif op == "get_low_stock":
            sql = "SELECT p.nama_produk, v.gudang_lokasi, v.qty_karton, v.qty_pcs FROM stok_van v JOIN produk p ON v.id_produk = p.id_produk WHERE v.gudang_lokasi LIKE '%Van%' AND v.qty_karton = 0 AND v.qty_pcs = 0 LIMIT 10"
        elif op == "get_product_stock":
            sql = "SELECT p.nama_produk, v.gudang_lokasi, v.qty_karton, v.qty_pcs FROM stok_van v JOIN produk p ON v.id_produk = p.id_produk WHERE p.nama_produk LIKE :prod"
            params["prod"] = f"%{p.get('product_name', '')}%"
            
        # --- 2. RECEIVABLES ---
        elif op == "get_overdue_receivables":
            sql = "SELECT t.nama_toko, h.no_faktur, h.sisa_tagihan, h.jatuh_tempo FROM transaksi_header h JOIN toko t ON h.id_toko = t.id_toko WHERE h.status_bayar IN ('Jatuh Tempo', 'Pending') AND h.sisa_tagihan > 0 AND t.region LIKE :reg ORDER BY h.jatuh_tempo ASC LIMIT 10"
        elif op == "get_receivable_list":
            sql = "SELECT t.nama_toko, SUM(h.sisa_tagihan) as total_piutang FROM transaksi_header h JOIN toko t ON h.id_toko = t.id_toko WHERE h.sisa_tagihan > 0 AND t.region LIKE :reg GROUP BY t.nama_toko ORDER BY total_piutang DESC LIMIT 10"
        elif op == "get_store_receivables":
            sql = "SELECT h.no_faktur, h.sisa_tagihan, h.status_bayar, h.jatuh_tempo FROM transaksi_header h JOIN toko t ON h.id_toko = t.id_toko WHERE t.nama_toko LIKE :toko AND h.sisa_tagihan > 0"
            params["toko"] = f"%{p.get('store_name', '')}%"
            
        # --- 3. STORE PERFORMANCE ---
        elif op == "get_store_ranking":
            direction = "DESC" if p.get("ranking_metric") == "top" else "ASC"
            sql = f"SELECT t.nama_toko, SUM(h.total_nilai) as omzet FROM transaksi_header h JOIN toko t ON h.id_toko = t.id_toko WHERE t.region LIKE :reg GROUP BY t.nama_toko ORDER BY omzet {direction} LIMIT 5"
        elif op == "get_stores_no_order":
            sql = "SELECT t.nama_toko, MAX(h.tanggal) as last_order FROM toko t LEFT JOIN transaksi_header h ON t.id_toko = h.id_toko WHERE t.region LIKE :reg GROUP BY t.nama_toko HAVING last_order IS NULL OR last_order < date('now', '-30 days') LIMIT 10"
        elif op == "get_store_performance":
            sql = "SELECT t.nama_toko, SUM(h.total_nilai) as total_omzet, COUNT(h.no_faktur) as total_transaksi FROM transaksi_header h JOIN toko t ON h.id_toko = t.id_toko WHERE t.nama_toko LIKE :toko GROUP BY t.nama_toko"
            params["toko"] = f"%{p.get('store_name', '')}%"
        elif op == "get_store_list":
            sql = "SELECT nama_toko, kelas_pareto, alamat FROM toko WHERE region LIKE :reg LIMIT 10"
            
        # --- 4. PRODUCT PERFORMANCE ---
        elif op == "get_product_ranking":
            direction = "DESC" if p.get("ranking_metric") == "top" else "ASC"
            sql = f"SELECT p.nama_produk, SUM(d.subtotal) as total_penjualan FROM transaksi_detail d JOIN produk p ON d.id_produk = p.id_produk JOIN transaksi_header h ON d.no_faktur = h.no_faktur JOIN toko t ON h.id_toko = t.id_toko WHERE t.region LIKE :reg GROUP BY p.nama_produk ORDER BY total_penjualan {direction} LIMIT 5"
        elif op == "get_product_price":
            sql = "SELECT nama_produk, harga_jual_karton, harga_jual_pcs FROM produk WHERE nama_produk LIKE :prod"
            params["prod"] = f"%{p.get('product_name', '')}%"
        elif op == "get_product_list":
            sql = "SELECT nama_produk, kategori, harga_jual_karton FROM produk LIMIT 10"
            
        # --- 5. VISIT PLANNING ---
        elif op == "get_priority_visits":
            sql = "SELECT nama_toko, kelas_pareto, alamat FROM toko WHERE kelas_pareto = 'A' AND region LIKE :reg LIMIT 5"
        elif op == "get_todays_route":
            sql = "SELECT t.nama_toko, j.status, j.jam_check_in FROM jadwal_kunjungan j JOIN toko t ON j.id_toko = t.id_toko WHERE j.tanggal = date('now')"
            
        # --- 6. DAILY BRIEFING ---
        elif op == "get_daily_briefing":
            sql = "SELECT (SELECT COUNT(*) FROM jadwal_kunjungan WHERE tanggal = date('now') AND status = 'Visited') as visit_selesai, (SELECT SUM(total_nilai) FROM transaksi_header WHERE tanggal = date('now')) as omzet_hari_ini, (SELECT COUNT(*) FROM jadwal_kunjungan WHERE tanggal = date('now') AND status = 'Planned') as sisa_visit"

        if not sql:
            return [], [], ""

        # Execute
        try:
            with self.engine.connect() as conn:
                result = conn.execute(text(sql), params)
                columns = list(result.keys())
                rows = [dict(zip(columns, row)) for row in result.fetchall()]
                # Format SQL for return/logging replacing params
                exec_sql = sql
                for k, v in params.items():
                    exec_sql = exec_sql.replace(f":{k}", f"'{v}'")
                return rows, columns, exec_sql
        except Exception as e:
            print(f"[QueryExecutor Error] {e}")
            return [], [], sql
