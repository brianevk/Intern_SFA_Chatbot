# Sprint 0B — AI Response Contract & Prompt Specification
## Project: SFA Sales Co-Pilot (Flutter UI/UX + AI Backend)

**Dokumen ini mendefinisikan Sprint 0B**, yaitu standar **response AI**, **JSON contract**, dan **prompt sistem** untuk aplikasi **SFA Sales Co-Pilot**.

Tujuan utamanya adalah memastikan bahwa backend chatbot **tidak hanya mengembalikan teks bebas**, tetapi mengembalikan **respons terstruktur** yang bisa langsung dirender menjadi UI Flutter seperti:
- text bubble
- summary card
- table preview
- map card
- alert card
- recommendation card
- detail table / bottom sheet content

Dokumen ini adalah jembatan antara:
- **backend AI / FastAPI / logic.py**
- **frontend Flutter**
- **desain UI hasil Sprint 0A**

---

# 1. Tujuan Sprint 0B
Sprint 0B bertujuan untuk:

1. Mendefinisikan **jenis response AI** yang valid untuk MVP v1
2. Menentukan **format JSON** yang konsisten untuk komunikasi backend → frontend
3. Menentukan **kapan tiap response type digunakan**
4. Menentukan **prompt sistem** agar AI menghasilkan output yang seragam, singkat, dan siap dirender
5. Menentukan **audio summary** untuk fitur text-to-speech
6. Mengurangi kebutuhan frontend untuk “menebak” isi respons AI

---

# 2. Prinsip Desain Response AI
Response AI untuk SFA Sales Co-Pilot **bukan** sekadar chat text biasa.  
Response harus dirancang untuk **mobile UI** dan **operasional salesman lapangan**.

Karena itu, response AI harus mengikuti prinsip berikut.

---

# 2.1 AI harus mengembalikan JSON terstruktur
Frontend Flutter akan merender berbagai tipe komponen UI.  
Karena itu backend **tidak boleh hanya mengirim paragraf bebas**.

AI harus mengembalikan:
- root metadata respons
- intent utama
- daftar block UI
- audio summary singkat

---

# 2.2 Satu respons bisa terdiri dari beberapa block
Satu jawaban AI bisa berisi lebih dari satu komponen.

Contoh:
- **daily briefing** bisa berisi `summary_card` + `alert_card` + `recommendation_card`
- **cek stok** bisa berisi `summary_card` + `table_preview`
- **cari toko** bisa berisi `text` + `map_card`

Karena itu format respons menggunakan **`blocks[]`**, bukan hanya satu objek tunggal.

---

# 2.3 AI harus tetap ringkas dan operasional
Walaupun output berupa JSON, isi text di dalamnya harus:
- singkat
- mudah dibaca
- tidak teknis
- relevan untuk salesman

Hindari bahasa seperti:
- “berdasarkan hasil query database”
- “ditemukan entitas”
- “hasil agregasi tabel”

Gunakan bahasa seperti:
- “Hari ini ada 4 toko di jadwal Anda.”
- “Toko Barokah sebaiknya dikunjungi lebih awal.”
- “Stok Indomie Goreng di van Anda masih aman.”

---

# 2.4 Data panjang jangan dibuang ke chat sebagai teks
Jika data berbentuk daftar/tabel:
- tampilkan **ringkasan** dalam `summary_card`
- tampilkan **preview** dalam `table_preview`
- data lengkap ditampilkan via `detail_table` / bottom sheet

---

# 2.5 Respons harus siap untuk audio summary
Setiap respons utama sebaiknya memiliki **audio_summary** singkat agar bisa dibacakan lewat fitur text-to-speech.

Audio summary:
- maksimal 1–2 kalimat
- tidak membacakan seluruh tabel
- fokus pada insight operasional utama

---

# 3. Hubungan Sprint 0A dan Sprint 0B
Sprint 0A menetapkan **6 core intents MVP v1**:

1. Daily Briefing
2. Cek Stok Van
3. Daftar Piutang
4. Cari Toko / Lokasi
5. Toko Prioritas
6. Histori Order / Rekomendasi Produk

Sprint 0B mendefinisikan **bagaimana AI harus merespons keenam intent tersebut** dalam format JSON terstruktur.

---

# 4. Struktur Root Response JSON
Setiap respons AI harus mengikuti struktur root berikut.

```json
{
  "message_id": "msg_001",
  "intent": "daily_briefing",
  "blocks": [
    {
      "type": "summary_card",
      "title": "Briefing Hari Ini",
      "subtitle": "Bandung Timur • 4 toko dijadwalkan",
      "highlights": [
        "2 toko prioritas Pareto A/A+",
        "1 toko memiliki tagihan Rp1,5 juta"
      ]
    }
  ],
  "audio_summary": "Hari ini ada empat toko di jadwal Anda dan satu toko perlu ditagih."
}
```
