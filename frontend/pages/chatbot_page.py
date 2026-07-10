# -*- coding: utf-8 -*-
"""
SFA Chatbot Page - Terintegrasi langsung dengan SfaChatbot (logic.py)
Database: chatbot_intern/sfa.db (SQLite, read-only query)
LLM    : Ollama local (gemma2:9b)
"""

import os
import sys
import uuid
import pandas as pd
import streamlit as st

# ============================================================================
# PATH SETUP — agar utils.chatbot_logic bisa import langchain, dll
# ============================================================================

# Tambahkan root proyek ke sys.path supaya chatbot_logic bisa di-import
_STREAMLIT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_PROJECT_ROOT  = os.path.dirname(_STREAMLIT_DIR)
if _PROJECT_ROOT not in sys.path:
    sys.path.insert(0, _PROJECT_ROOT)
if _STREAMLIT_DIR not in sys.path:
    sys.path.insert(0, _STREAMLIT_DIR)

# Path ke sfa.db (pakai chatbot_intern punya — tidak di-copy, langsung referensi)
_DATA_BASE_DIR = os.path.join(_PROJECT_ROOT, "chatbot_intern")
_SFA_DB_PATH = os.path.join(_DATA_BASE_DIR, "sfa.db")

# ============================================================================
# IMPORT SfaChatbot (lazy, dengan error handling)
# ============================================================================

@st.cache_resource(show_spinner=False)
def _load_chatbot(region: str):
    """Cache chatbot instance per region agar tidak re-init setiap rerun."""
    try:
        from utils.chatbot_logic import SfaChatbot
        bot = SfaChatbot(user_region=region, db_path=_SFA_DB_PATH)
        return bot, None
    except Exception as e:
        return None, str(e)


# ============================================================================
# HELPER: render satu pesan chat (user atau assistant)
# ============================================================================

def _render_message(msg: dict):
    """Render bubble chat + optional tabel data jika ada query result."""
    role = msg.get("role", "assistant")
    content = msg.get("content", "")
    data = msg.get("data", [])
    columns = msg.get("columns", [])
    sql = msg.get("sql", "")

    with st.chat_message(role):
        st.markdown(content)

        # Tampilkan tabel hasil query jika ada
        if data and columns:
            df = pd.DataFrame(data, columns=columns)
            st.dataframe(
                df,
                use_container_width=True,
                hide_index=True,
            )

        # Tampilkan SQL yang dipakai (opsional, dev mode)
        if sql and sql not in ("NO_SQL", "NO SQL") and st.session_state.get("show_sql", False):
            with st.expander("🔍 SQL yang digunakan", expanded=False):
                st.code(sql, language="sql")


# ============================================================================
# MAIN PAGE RENDERER
# ============================================================================

def render_chatbot_page():
    """Entry point yang dipanggil dari app.py."""

    # ─── CSS tambahan ─────────────────────────────────────────────────────
    st.markdown("""
    <style>
    /* Chat container scroll */
    section.main > div { padding-top: 0.5rem; }

    /* Styling pesan assistant */
    [data-testid="stChatMessage"] {
        border-radius: 12px;
        margin-bottom: 6px;
    }

    /* Status badge */
    .status-pill {
        display: inline-block;
        padding: 2px 10px;
        border-radius: 999px;
        font-size: 0.78em;
        font-weight: 600;
        background: #e8f4f8;
        color: #1f77b4;
        margin-left: 8px;
    }

    /* Region badge */
    .region-badge {
        background: linear-gradient(135deg, #1f77b4, #0d4f8c);
        color: white;
        padding: 4px 14px;
        border-radius: 999px;
        font-size: 0.82em;
        font-weight: 700;
        letter-spacing: 0.03em;
    }

    /* Quick prompt buttons */
    div[data-testid="column"] .stButton > button {
        border-radius: 20px;
        font-size: 0.82em;
        padding: 4px 12px;
        background-color: #f0f4ff;
        border: 1px solid #c8d8f0;
        color: #1a4a8a;
        transition: all 0.2s ease;
    }
    div[data-testid="column"] .stButton > button:hover {
        background-color: #1f77b4;
        color: white;
        border-color: #1f77b4;
    }
    </style>
    """, unsafe_allow_html=True)

    # ─── Header ───────────────────────────────────────────────────────────
    header_col, badge_col = st.columns([6, 1])
    with header_col:
        st.title("💬 SFA Chatbot")
        st.caption("Asisten berbasis AI yang menjawab pertanyaan dari database penjualan, kunjungan, stok, & transaksi.")
    with badge_col:
        st.markdown("<br>", unsafe_allow_html=True)
        region_display = st.session_state.get("chatbot_region", "Bandung")
        st.markdown(f'<span class="region-badge">📍 {region_display}</span>', unsafe_allow_html=True)

    # ─── Sidebar Settings ─────────────────────────────────────────────────
    with st.sidebar:
        st.markdown("---")
        st.markdown("### 🤖 Chatbot Settings")

        # Region selector
        region = st.selectbox(
            "📍 Region / Wilayah",
            options=["Bandung", "Jakarta", "Surabaya"],
            index=["Bandung", "Jakarta", "Surabaya"].index(
                st.session_state.get("chatbot_region", "Bandung")
            ),
            help="Filter data sesuai region sales kamu",
            key="chatbot_region_select"
        )

        # Sinkronkan ke session state
        if region != st.session_state.get("chatbot_region"):
            st.session_state.chatbot_region = region
            # Reset chat ketika region berubah
            st.session_state.chatbot_messages = []
            st.session_state.chatbot_session_id = str(uuid.uuid4())
            st.rerun()

        st.markdown("---")

        # Dev Tools
        st.markdown("### ⚙️ Dev Tools")
        st.session_state["show_sql"] = st.toggle(
            "Tampilkan SQL Query",
            value=st.session_state.get("show_sql", False),
            help="Tampilkan query SQL yang dibuat LLM di bawah setiap jawaban"
        )

        st.markdown("---")

        # Clear history
        if st.button("🗑️ Reset Chat", use_container_width=True, key="chatbot_clear"):
            st.session_state.chatbot_messages = []
            st.session_state.chatbot_session_id = str(uuid.uuid4())
            st.success("Chat direset!")
            st.rerun()

        # Export
        msgs = st.session_state.get("chatbot_messages", [])
        if msgs:
            lines = []
            for m in msgs:
                prefix = "USER" if m["role"] == "user" else "BOT"
                lines.append(f"[{prefix}] {m['content']}")
                if m.get("data") and m.get("columns"):
                    df_exp = pd.DataFrame(m["data"], columns=m["columns"])
                    lines.append(df_exp.to_string(index=False))
                lines.append("")
            st.download_button(
                label="📥 Export Chat",
                data="\n".join(lines),
                file_name=f"sfa_chat_{region.lower()}.txt",
                mime="text/plain",
                use_container_width=True,
                key="chatbot_export"
            )

        st.markdown("---")
        # DB info
        db_ok = os.path.exists(_SFA_DB_PATH)
        if db_ok:
            db_size_mb = os.path.getsize(_SFA_DB_PATH) / (1024 * 1024)
            st.success(f"✅ Database OK ({db_size_mb:.1f} MB)")
        else:
            st.error(f"❌ sfa.db tidak ditemukan:\n`{_SFA_DB_PATH}`")

    # ─── Session State Init ────────────────────────────────────────────────
    if "chatbot_region" not in st.session_state:
        st.session_state.chatbot_region = "Bandung"
    if "chatbot_session_id" not in st.session_state:
        st.session_state.chatbot_session_id = str(uuid.uuid4())
    if "chatbot_messages" not in st.session_state:
        st.session_state.chatbot_messages = []

    current_region = st.session_state.chatbot_region
    session_id = st.session_state.chatbot_session_id

    # ─── Load chatbot ─────────────────────────────────────────────────────
    with st.spinner("⚙️ Memuat SFA Chatbot..."):
        chatbot, load_error = _load_chatbot(current_region)

    if load_error:
        st.error(f"""
        **❌ Gagal memuat SFA Chatbot**

        Error: `{load_error}`

        **Kemungkinan penyebab:**
        - Ollama belum berjalan → jalankan `ollama serve` di terminal
        - Model belum di-pull → `ollama pull gemma2:9b`
        - Library belum terinstall → `pip install langchain-ollama langchain-community sqlalchemy`
        """)
        return

    # ─── Riwayat Chat ─────────────────────────────────────────────────────
    messages = st.session_state.chatbot_messages

    # Welcome message jika baru mulai
    if not messages:
        st.info(f"""
        **👋 Halo! Saya SFA Chatbot untuk region {current_region}.**

        Saya hanya menjawab dari database internal (read-only). Contoh pertanyaan:

        - *"Toko mana yang omzetnya paling tinggi?"*
        - *"Ada berapa toko di {current_region}?"*
        - *"Tampilkan stok van yang hampir habis"*
        - *"Transaksi terbaru di {current_region}"*
        - *"Kunjungan yang status No Order minggu ini"*
        """)

    # Render semua pesan yang sudah ada
    for msg in messages:
        _render_message(msg)

    # ─── Quick Prompts ────────────────────────────────────────────────────
    st.markdown("#### ⚡ Quick Questions")
    qcols = st.columns(4)
    quick_prompts = [
        ("📊 Top Toko", f"Siapa toko dengan omzet tertinggi di {current_region}?"),
        ("📦 Stok Van", f"Tampilkan stok van di {current_region}"),
        ("📅 Kunjungan", f"Kunjungan hari ini di {current_region}"),
        ("🧾 Transaksi", f"Transaksi terbaru di {current_region}"),
    ]
    triggered_prompt = None
    for i, (label, prompt) in enumerate(quick_prompts):
        with qcols[i]:
            if st.button(label, key=f"qprompt_{i}", use_container_width=True):
                triggered_prompt = prompt

    st.markdown("---")

    # ─── Chat Input ───────────────────────────────────────────────────────
    user_input = st.chat_input(
        f"Tanya sesuatu tentang data {current_region}...",
        key="chatbot_chat_input"
    )

    # Prioritaskan quick prompt jika ditekan
    final_input = triggered_prompt or user_input

    if final_input:
        # Tampilkan pesan user
        user_msg = {"role": "user", "content": final_input}
        st.session_state.chatbot_messages.append(user_msg)
        with st.chat_message("user"):
            st.markdown(final_input)

        # Proses & tampilkan jawaban bot
        with st.chat_message("assistant"):
            with st.spinner("🤔 Sedang query database..."):
                try:
                    result = chatbot.chat(
                        user_input=final_input,
                        session_id=session_id
                    )

                    answer  = result.get("answer", "Maaf, tidak ada jawaban.")
                    sql_q   = result.get("sql", "NO_SQL")
                    data    = result.get("data", [])
                    cols    = result.get("columns", [])

                    # Render jawaban teks
                    st.markdown(answer)

                    # Render tabel jika ada data
                    if data and cols:
                        df = pd.DataFrame(data, columns=cols)
                        st.dataframe(df, use_container_width=True, hide_index=True)

                    # SQL debug (opsional)
                    if sql_q and sql_q not in ("NO_SQL", "") and st.session_state.get("show_sql", False):
                        with st.expander("🔍 SQL yang digunakan", expanded=False):
                            st.code(sql_q, language="sql")

                    # Simpan ke session state
                    st.session_state.chatbot_messages.append({
                        "role": "assistant",
                        "content": answer,
                        "sql": sql_q,
                        "data": data,
                        "columns": cols,
                    })

                except Exception as ex:
                    err_msg = f"❌ Error: {str(ex)}"
                    st.error(err_msg)
                    st.session_state.chatbot_messages.append({
                        "role": "assistant",
                        "content": err_msg,
                        "sql": "",
                        "data": [],
                        "columns": [],
                    })

        st.rerun()
