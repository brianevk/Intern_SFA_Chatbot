-- Sprint 6.5 Database Patch
-- Menambahkan kolom yang kurang untuk mendukung konteks Visit Planning dan Daily Briefing.

-- 1. Tambah frekuensi kunjungan di tabel toko
ALTER TABLE toko ADD COLUMN frekuensi_kunjungan_hari INTEGER DEFAULT 7;

-- 2. Tambah target performa di tabel sales
ALTER TABLE sales ADD COLUMN target_omzet_bulanan INTEGER DEFAULT 100000000;
ALTER TABLE sales ADD COLUMN target_kunjungan_harian INTEGER DEFAULT 15;

-- 3. Update data dummy agar bervariasi (opsional)
UPDATE toko SET frekuensi_kunjungan_hari = 3 WHERE kelas_pareto = 'A';
UPDATE toko SET frekuensi_kunjungan_hari = 7 WHERE kelas_pareto = 'B';
UPDATE toko SET frekuensi_kunjungan_hari = 14 WHERE kelas_pareto = 'C';

UPDATE sales SET target_omzet_bulanan = 150000000, target_kunjungan_harian = 20 WHERE id_sales = 1;
