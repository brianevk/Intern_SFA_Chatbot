"""
Streamlit Frontend - Sales Force Automation (SFA) Dashboard

Main entry point aplikasi Streamlit untuk Chatbot SFA.
"""

import streamlit as st
from streamlit_option_menu import option_menu

# ============================================================================
# PAGE CONFIGURATION
# ============================================================================

st.set_page_config(
    page_title="SFA Dashboard - Chatbot",
    page_icon="📦",
    layout="wide",
    initial_sidebar_state="expanded",
    menu_items={
        "About": "Sales Force Automation Dashboard v2.0 (Chatbot Only)"
    }
)


# ============================================================================
# CUSTOM CSS
# ============================================================================

st.markdown("""
<style>
    /* Main theme colors */
    :root {
        --primary-color: #1f77b4;
    }
    
    /* Sidebar styling */
    [data-testid="stSidebar"] {
        background-color: #f8f9fa;
        border-right: 1px solid #e0e0e0;
    }
    
    /* Header styling */
    header {
        background-color: white;
        border-bottom: 2px solid #1f77b4;
    }
    
    /* Metric cards */
    [data-testid="metric-container"] {
        background-color: white;
        border-left: 4px solid #1f77b4;
        border-radius: 8px;
        padding: 20px;
        box-shadow: 0 2px 4px rgba(0,0,0,0.05);
    }
</style>
""", unsafe_allow_html=True)


# ============================================================================
# SESSION STATE INITIALIZATION
# ============================================================================

def init_session_state():
    """Initialize session state untuk persistent data across interactions."""
    import uuid as _uuid
    if "chatbot_region" not in st.session_state:
        st.session_state.chatbot_region = "Bandung"
    if "chatbot_session_id" not in st.session_state:
        st.session_state.chatbot_session_id = str(_uuid.uuid4())
    if "chatbot_messages" not in st.session_state:
        st.session_state.chatbot_messages = []
    if "show_sql" not in st.session_state:
        st.session_state.show_sql = False

init_session_state()


# ============================================================================
# NAVIGATION SIDEBAR
# ============================================================================

with st.sidebar:
    # Logo/Header
    st.markdown("""
    <div style="text-align: center; margin-bottom: 30px;">
        <h1>📦 SFA Dashboard</h1>
        <p style="color: #666; font-size: 0.9em;">Sales Force Automation</p>
    </div>
    """, unsafe_allow_html=True)
    
    # Navigation menu
    selected = option_menu(
        menu_title=None,
        options=["🏠 Home", "💬 SFA Chatbot"],
        icons=["house", "chat-dots"],
        menu_icon="cast",
        default_index=0,
        styles={
            "container": {"padding": "0!important", "background-color": "#f8f9fa"},
            "icon": {"color": "#1f77b4", "font-size": "25px"},
            "nav-link": {
                "font-size": "16px",
                "text-align": "left",
                "margin": "0px",
                "--hover-color": "#e8f4f8",
                "padding": "12px 20px"
            },
            "nav-link-selected": {
                "background-color": "#1f77b4",
                "color": "white",
                "font-weight": "bold"
            }
        }
    )
    

# ============================================================================
# PAGE ROUTING
# ============================================================================

if selected == "🏠 Home":
    # HOME PAGE
    st.title("📦 Sales Force Automation Dashboard")
    
    st.markdown("""
    ## Selamat datang di SFA Chatbot Dashboard!
    
    Dashboard interaktif untuk mendapatkan wawasan penjualan dan stok menggunakan AI NLP assistant.
    """)
    
    # Overview Cards
    col1, col2 = st.columns(2)
    
    with col1:
        st.metric(
            label="💬 SFA Chatbot",
            value="AI NLP",
            delta="Conversational"
        )
    
    with col2:
        st.metric(
            label="🌐 Database",
            value="SQLite",
            delta="Local"
        )
    
    st.divider()
    
    # Features Overview
    st.markdown("""
    ### 💬 SFA Chatbot
    
    **Asisten Virtual untuk Sales Team**
    
    Chatbot berbasis NLP yang membantu sales assistant:
    - ❓ **Tanya jawab** tentang data toko dan penjualan
    - 📍 **Informasi** stok van dan jadwal kunjungan
    - 📈 **Wawasan otomatis** dari database SFA
    
    **Fitur:**
    - Conversi dialog natural (bahasa Indonesia)
    - Session history tersimpan
    - Real-time response menggunakan data SQL
    """)
    
    st.divider()
    
    # Quick Start
    st.markdown("## 🚀 Quick Start")
    
    with st.expander("▶️ Bagaimana cara menggunakan?", expanded=False):
        st.markdown("""
        ### SFA Chatbot
        1. Buka menu **"💬 SFA Chatbot"** di sidebar
        2. Pilih region Anda
        3. Ketik pertanyaan Anda di chat box
        4. Bot akan merespons dengan tabel data dan penjelasan
        """)

elif selected == "💬 SFA Chatbot":
    # Import halaman Chatbot
    from chatbot_page import render_chatbot_page
    render_chatbot_page()


# ============================================================================
# FOOTER
# ============================================================================

st.divider()
st.markdown("""
<div style="text-align: center; color: #999; padding: 20px;">
    <small>
        SFA Chatbot Dashboard v2.0
    </small>
</div>
""", unsafe_allow_html=True)
