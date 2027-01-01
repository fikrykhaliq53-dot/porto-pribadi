import os
from datetime import datetime, timedelta
import pandas as pd
import numpy as np
import plotly.express as px
import plotly.graph_objects as go
import yfinance as yf
import streamlit as st
from dotenv import load_dotenv

from scripts.sheets_client import (
    get_spreadsheet,
    ensure_tabs_exist,
    read_tab_df,
    append_rows,
)
from scripts.ai_vision import parse_ajaib_portfolio_image, parse_broker_summary_image

load_dotenv()

st.set_page_config(
    page_title="Portofolio & Analisis Saham + Kripto",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="auto",
)

# ========================
# SISTEM MULTI-TEMA (CSS)
# ========================
THEMES = {
    "Clean Light": {
        "bg": "#F8FAFC", "card": "#FFFFFF", "text": "#0F172A", "muted": "#64748B",
        "accent": "#059669", "border": "#E2E8F0", "compact": False,
    },
    "Terminal Dark": {
        "bg": "#0E1117", "card": "#161B22", "text": "#F0F6FC", "muted": "#8B949E",
        "accent": "#2F81F7", "border": "#30363D", "compact": False,
    },
    "Soft Minimal / Warm": {
        "bg": "#FAF7F2", "card": "#FFFFFF", "text": "#2D2926", "muted": "#78716C",
        "accent": "#B45309", "border": "#E7E0D5", "compact": False,
    },
    "Compact High-Density": {
        "bg": "#0F172A", "card": "#1E293B", "text": "#F8FAFC", "muted": "#94A3B8",
        "accent": "#10B981", "border": "#334155", "compact": True,
    },
}

with st.sidebar:
    st.title("⚙️ Pengaturan")
    selected_theme = st.selectbox("Pilih Tema Tampilan", list(THEMES.keys()), index=0)
    privacy_mode = st.toggle("🔒 Mode Privasi (Sensor Saldo)", value=False)
    st.divider()
    menu = st.radio(
        "Navigasi Menu",
        [
            "🌐 Gabungan (Net Worth)",
            "📈 Saham (Ajaib)",
            "🪙 Kripto",
            "📸 Upload Foto Ajaib",
            "💸 Arus Kas Bulanan",
            "🎯 Prediksi & Evaluasi",
        ],
    )
    st.divider()
    if st.button("🔄 Update Harga Pasar Sekarang", use_container_width=True, type="primary"):
        with st.spinner("Menarik harga terbaru dari BEI/Kripto & update Google Sheets..."):
            try:
                from scripts.market_sync import main as run_market_sync
                run_market_sync()
                st.cache_resource.clear()
                st.success("✅ Harga pasar berhasil diperbarui!")
                st.rerun()
            except Exception as e:
                st.error(f"Gagal update harga: {e}")

t = THEMES[selected_theme]
pad = "0.6rem" if t["compact"] else "1rem"
st.markdown(
    f"""
    <style>
        .stApp {{
            background-color: {t["bg"]};
            color: {t["text"]};
        }}
        .block-container {{
            padding-top: 1.5rem;
            padding-bottom: 2rem;
            padding-left: 1rem;
            padding-right: 1rem;
        }}
        .kpi-card {{
            background-color: {t["card"]};
            border: 1px solid {t["border"]};
            border-radius: 14px;
            padding: {pad};
            margin-bottom: 0.75rem;
            box-shadow: 0 2px 6px rgba(0, 0, 0, 0.04);
        }}
        .kpi-label {{
            color: {t["muted"]};
            font-size: 0.8rem;
            font-weight: 500;
            margin-bottom: 0.25rem;
        }}
        .kpi-value {{
            color: {t["text"]};
            font-size: 1.35rem;
            font-weight: 700;
            line-height: 1.2;
        }}
        .kpi-sub {{
            font-size: 0.82rem;
            font-weight: 600;
            margin-top: 0.3rem;
        }}
        .badge-green {{
            color: #10B981;
            background: rgba(16, 185, 129, 0.12);
            padding: 2px 8px;
            border-radius: 6px;
            display: inline-block;
        }}
        .badge-red {{
            color: #EF4444;
            background: rgba(239, 68, 68, 0.12);
            padding: 2px 8px;
            border-radius: 6px;
            display: inline-block;
        }}
        .badge-gray {{
            color: {t["muted"]};
            background: rgba(148, 163, 184, 0.15);
            padding: 2px 8px;
            border-radius: 6px;
            display: inline-block;
        }}
        .ai-box {{
            background-color: {t["card"]};
            border-left: 4px solid {t["accent"]};
            border-top: 1px solid {t["border"]};
            border-right: 1px solid {t["border"]};
            border-bottom: 1px solid {t["border"]};
            border-radius: 8px;
            padding: 0.85rem 1rem;
            margin-top: 0.5rem;
            margin-bottom: 1rem;
        }}
        .last-update-bar {{
            font-size: 0.8rem;
            color: {t["muted"]};
            margin-bottom: 0.8rem;
        }}
        /* Optimasi Layar HP */
        @media (max-width: 768px) {{
            .block-container {{
                padding-top: 1rem;
                padding-left: 0.75rem;
                padding-right: 0.75rem;
            }}
            .kpi-value {{
                font-size: 1.15rem;
            }}
            .kpi-card {{
                padding: 0.75rem;
                border-radius: 12px;
            }}
            h1, h2 {{
                font-size: 1.35rem !important;
            }}
            h3 {{
                font-size: 1.1rem !important;
            }}
        }}
    </style>
    """,
    unsafe_allow_html=True,
)


def fmt_rp(val: float) -> str:
    if privacy_mode:
        return "Rp ••••••"
    sign = "-" if val < 0 else ""
    return f"{sign}Rp {abs(val):,.0f}".replace(",", ".")


def fmt_pl_badge(pl_rp: float, pl_pct: float = None) -> str:
    if privacy_mode:
        return '<span class="badge-gray">•••</span>'
    if pl_rp > 0:
        cls, arrow = "badge-green", "▲"
    elif pl_rp < 0:
        cls, arrow = "badge-red", "▼"
    else:
        cls, arrow = "badge-gray", "•"
    pct_str = f" ({pl_pct:+.2f}%)" if pl_pct is not None else ""
    return f'<span class="{cls}">{arrow} {fmt_rp(pl_rp)}{pct_str}</span>'


def style_pl_table(df: pd.DataFrame) -> "pd.io.formats.style.Styler":
    def color_pl(val):
        try:
            v = float(val)
            if v > 0:
                return "color: #10B981; font-weight: 600;"
            elif v < 0:
                return "color: #EF4444; font-weight: 600;"
        except Exception:
            pass
        return ""

    def color_status(val):
        s = str(val).lower()
        if "accumulation" in s or "akumulasi" in s or "benar" in s:
            return "color: #10B981; font-weight: 600;"
        elif "distribution" in s or "distribusi" in s or "meleset" in s:
            return "color: #EF4444; font-weight: 600;"
        elif "netral" in s or "sideways" in s:
            return "color: #F59E0B; font-weight: 600;"
        return ""

    styler = df.style
    for col in ["Floating_PL_Rp", "Floating_PL_Pct", "Perubahan_Hari_Pct", "MoM_Pct", "YoY_Pct"]:
        if col in df.columns:
            styler = styler.map(color_pl, subset=[col])
    for col in ["Status_Akumulasi", "Status_Arah"]:
        if col in df.columns:
            styler = styler.map(color_status, subset=[col])
    return styler


@st.cache_resource(ttl=300)
def connect_sheet():
    sh = get_spreadsheet()
    ensure_tabs_exist(sh)
    return sh


@st.cache_data(ttl=600)
def fetch_price_history(ticker_symbol: str, period: str = "3mo") -> pd.DataFrame:
    try:
        tk = yf.Ticker(ticker_symbol)
        hist = tk.history(period=period)
        if hist.empty:
            return pd.DataFrame()
        hist = hist.reset_index()
        return hist
    except Exception:
        return pd.DataFrame()


def load_data():
    try:
        sh = connect_sheet()
        return {
            "sh": sh,
            "tx_saham": read_tab_df(sh, "1_Tx_Saham"),
            "tx_kripto": read_tab_df(sh, "2_Tx_Kripto"),
            "arus_kas": read_tab_df(sh, "3_Arus_Kas"),
            "pasar": read_tab_df(sh, "4_Data_Pasar"),
            "prediksi": read_tab_df(sh, "9_Log_Prediksi"),
            "connected": True,
        }
    except Exception as e:
        st.warning(f"Mode Demo Aktif (belum terhubung ke Google Sheets): {e}")
        return {
            "sh": None,
            "tx_saham": pd.DataFrame([
                {"Tanggal": "2026-10-01", "Kode": "BBCA", "Tipe": "BELI", "Lot": 10, "Harga": 9500, "Fee": 15000, "Catatan": "Dividen", "Strategi": "Long-Term"},
                {"Tanggal": "2026-11-10", "Kode": "TLKM", "Tipe": "BELI", "Lot": 20, "Harga": 3100, "Fee": 9500, "Catatan": "Support", "Strategi": "Swing"},
            ]),
            "tx_kripto": pd.DataFrame([
                {"Tanggal": "2026-09-15", "Koin": "BTC", "Tipe": "BELI", "Unit": 0.015, "Harga_IDR": 1450000000, "Fee_IDR": 25000, "Exchange": "Ajaib Kripto", "Catatan": "DCA"},
            ]),
            "arus_kas": pd.DataFrame([
                {"Tanggal": "2026-12-01", "Kategori": "Gaji", "Tipe": "MASUK", "Nominal": 12000000, "Kantong": "Bank", "Keterangan": "Gaji Bulanan"},
                {"Tanggal": "2026-12-05", "Kategori": "Operasional", "Tipe": "KELUAR", "Nominal": 5500000, "Kantong": "Bank", "Keterangan": "Kebutuhan Rumah"},
            ]),
            "pasar": pd.DataFrame([
                {"Kode": "BBCA", "Aset": "Saham", "Harga_Terkini": 9950, "Perubahan_Hari_Pct": 1.2, "MoM_Pct": 3.4, "YoY_Pct": 11.5, "Status_Akumulasi": "Big Accumulation", "Sentimen_AI": "Asing cenderung akumulasi menjelang pembagian dividen.", "Last_Updated": "2027-01-01 13:50"},
                {"Kode": "TLKM", "Aset": "Saham", "Harga_Terkini": 3020, "Perubahan_Hari_Pct": -0.5, "MoM_Pct": -2.1, "YoY_Pct": -8.0, "Status_Akumulasi": "Distribution", "Sentimen_AI": "Tekanan jual masih ada di area support.", "Last_Updated": "2027-01-01 13:50"},
                {"Kode": "BTC", "Aset": "Kripto", "Harga_Terkini": 1580000000, "Perubahan_Hari_Pct": 2.1, "MoM_Pct": 7.8, "YoY_Pct": 42.3, "Status_Akumulasi": "Big Accumulation", "Sentimen_AI": "Arus masuk institusi global mendukung momentum naik.", "Last_Updated": "2027-01-01 13:50"},
            ]),
            "prediksi": pd.DataFrame([
                {"Tgl_Analisis": "2026-11-01", "Kode_Aset": "BBCA", "Tipe_Aset": "Saham", "Harga_Awal": 9600, "Arah_Prediksi": "NAIK", "Target_Naik_TP": 10200, "Target_Turun_SL": 9300, "Batas_Evaluasi": "2026-12-01", "Harga_Aktual": 9950, "Status_Arah": "BENAR (Hit)", "Selisih_Error_Pct": -2.45},
            ]),
            "connected": False,
        }


def get_last_updated_text(pasar_df: pd.DataFrame) -> str:
    if pasar_df.empty or "Last_Updated" not in pasar_df.columns:
        return "Belum pernah disinkronkan"
    vals = pasar_df["Last_Updated"].dropna().astype(str).str.strip()
    vals = vals[vals != ""]
    if vals.empty:
        return "Belum pernah disinkronkan"
    return vals.max()


def compute_holdings(tx_df: pd.DataFrame, market_df: pd.DataFrame, is_stock: bool = True) -> pd.DataFrame:
    if tx_df.empty:
        return pd.DataFrame()

    code_col = "Kode" if is_stock else "Koin"
    qty_col = "Lot" if is_stock else "Unit"
    price_col = "Harga" if is_stock else "Harga_IDR"
    mult = 100 if is_stock else 1

    price_map = {}
    akum_map = {}
    sentimen_map = {}
    if not market_df.empty:
        for _, r in market_df.iterrows():
            k = str(r.get("Kode", "")).strip().upper()
            p = pd.to_numeric(r.get("Harga_Terkini", 0), errors="coerce")
            if pd.notna(p) and p > 0:
                price_map[k] = float(p)
            akum_map[k] = str(r.get("Status_Akumulasi", "-"))
            sentimen_map[k] = str(r.get("Sentimen_AI", ""))

    rows = []
    for code, grp in tx_df.groupby(tx_df[code_col].astype(str).str.strip().str.upper()):
        buys = grp[grp["Tipe"].astype(str).str.upper() == "BELI"]
        sells = grp[grp["Tipe"].astype(str).str.upper() == "JUAL"]

        qty_buy = pd.to_numeric(buys[qty_col], errors="coerce").sum()
        qty_sell = pd.to_numeric(sells[qty_col], errors="coerce").sum()
        net_qty = qty_buy - qty_sell
        if net_qty <= 0:
            continue

        total_cost_buy = (pd.to_numeric(buys[qty_col], errors="coerce") * pd.to_numeric(buys[price_col], errors="coerce") * mult).sum()
        avg_price = total_cost_buy / (qty_buy * mult) if qty_buy > 0 else 0
        modal = net_qty * avg_price * mult
        harga_kini = price_map.get(code, avg_price)
        nilai_pasar = net_qty * harga_kini * mult
        pl_rp = nilai_pasar - modal
        pl_pct = (pl_rp / modal * 100) if modal else 0

        rows.append({
            "Kode": code,
            "Qty": round(net_qty, 6) if not is_stock else int(net_qty),
            "Avg_Price": round(avg_price, 0),
            "Harga_Terkini": round(harga_kini, 0),
            "Total_Modal": round(modal, 0),
            "Nilai_Pasar": round(nilai_pasar, 0),
            "Floating_PL_Rp": round(pl_rp, 0),
            "Floating_PL_Pct": round(pl_pct, 2),
            "Status_Akumulasi": akum_map.get(code, "Belum Sync"),
            "Sentimen_AI": sentimen_map.get(code, ""),
        })

    df = pd.DataFrame(rows)
    if not df.empty:
        total_mv = df["Nilai_Pasar"].sum()
        df["Bobot_Pct"] = (df["Nilai_Pasar"] / total_mv * 100).round(2) if total_mv else 0
    return df


def kpi_card(label: str, value: str, sub_html: str = ""):
    st.markdown(
        f'<div class="kpi-card">'
        f'<div class="kpi-label">{label}</div>'
        f'<div class="kpi-value">{value}</div>'
        f'{f"<div class=kpi-sub>{sub_html}</div>" if sub_html else ""}'
        f'</div>',
        unsafe_allow_html=True,
    )


data = load_data()
last_updated = get_last_updated_text(data["pasar"])
hold_saham = compute_holdings(data["tx_saham"], data["pasar"], is_stock=True)
hold_kripto = compute_holdings(data["tx_kripto"], data["pasar"], is_stock=False)

nilai_saham = hold_saham["Nilai_Pasar"].sum() if not hold_saham.empty else 0
modal_saham = hold_saham["Total_Modal"].sum() if not hold_saham.empty else 0
nilai_kripto = hold_kripto["Nilai_Pasar"].sum() if not hold_kripto.empty else 0
modal_kripto = hold_kripto["Total_Modal"].sum() if not hold_kripto.empty else 0
total_net_worth = nilai_saham + nilai_kripto
total_modal = modal_saham + modal_kripto
total_pl = total_net_worth - total_modal
total_pl_pct = (total_pl / total_modal * 100) if total_modal else 0

# ========================
# MENU 1: GABUNGAN
# ========================
if menu == "🌐 Gabungan (Net Worth)":
    st.header("🌐 Ringkasan Portofolio Gabungan")
    st.markdown(
        f'<div class="last-update-bar">🕒 Terakhir update data pasar: <b>{last_updated}</b> &nbsp;•&nbsp; Gunakan tombol <b>🔄 Update Harga</b> di menu kiri untuk tarik harga terbaru.</div>',
        unsafe_allow_html=True,
    )

    c1, c2 = st.columns(2)
    with c1:
        kpi_card("Total Net Worth (Investasi)", fmt_rp(total_net_worth))
    with c2:
        kpi_card("Total Floating P/L", fmt_rp(total_pl), fmt_pl_badge(total_pl, total_pl_pct))

    c3, c4 = st.columns(2)
    with c3:
        pl_s = nilai_saham - modal_saham
        pct_s = (pl_s / modal_saham * 100) if modal_saham else 0
        kpi_card("Aset Saham (BEI)", fmt_rp(nilai_saham), fmt_pl_badge(pl_s, pct_s))
    with c4:
        pl_k = nilai_kripto - modal_kripto
        pct_k = (pl_k / modal_kripto * 100) if modal_kripto else 0
        kpi_card("Aset Kripto", fmt_rp(nilai_kripto), fmt_pl_badge(pl_k, pct_k))

    col_left, col_right = st.columns([1, 1.4])
    with col_left:
        st.subheader("Alokasi Aset")
        if total_net_worth > 0:
            alloc_df = pd.DataFrame({
                "Kategori": ["Saham (BEI)", "Kripto"],
                "Nilai": [nilai_saham, nilai_kripto],
            })
            fig = px.pie(
                alloc_df, names="Kategori", values="Nilai", hole=0.55,
                color_discrete_sequence=["#059669", "#F59E0B"],
            )
            fig.update_layout(margin=dict(t=10, b=10, l=10, r=10), height=280)
            st.plotly_chart(fig, use_container_width=True)
    with col_right:
        st.subheader("Pergerakan Pasar (MoM vs YoY)")
        if not data["pasar"].empty:
            cols_show = [c for c in ["Kode", "Aset", "Harga_Terkini", "MoM_Pct", "YoY_Pct", "Status_Akumulasi"] if c in data["pasar"].columns]
            st.dataframe(
                style_pl_table(data["pasar"][cols_show]),
                use_container_width=True,
                hide_index=True,
            )

# ========================
# MENU 2: SAHAM (AJAIB)
# ========================
elif menu == "📈 Saham (Ajaib)":
    st.header("📈 Portofolio & Analisis Saham (BEI)")
    st.markdown(f'<div class="last-update-bar">🕒 Terakhir update data pasar: <b>{last_updated}</b></div>', unsafe_allow_html=True)

    if not hold_saham.empty:
        pl_saham = hold_saham["Floating_PL_Rp"].sum()
        pct_saham = (pl_saham / modal_saham * 100) if modal_saham else 0
        c1, c2, c3 = st.columns(3)
        with c1:
            kpi_card("Modal Tertahan Saham", fmt_rp(modal_saham))
        with c2:
            kpi_card("Nilai Pasar Saham", fmt_rp(nilai_saham))
        with c3:
            kpi_card("Floating P/L Saham", fmt_rp(pl_saham), fmt_pl_badge(pl_saham, pct_saham))

        # Tabel Saham Berwarna
        display_cols = ["Kode", "Qty", "Avg_Price", "Harga_Terkini", "Total_Modal", "Nilai_Pasar", "Floating_PL_Rp", "Floating_PL_Pct", "Status_Akumulasi", "Bobot_Pct"]
        st.dataframe(
            style_pl_table(hold_saham[display_cols]),
            use_container_width=True,
            hide_index=True,
        )

        # Grafik Perbandingan Modal vs Nilai Pasar
        st.subheader("📊 Perbandingan Modal vs Nilai Pasar")
        bar_df = hold_saham[["Kode", "Total_Modal", "Nilai_Pasar"]].melt(id_vars="Kode", var_name="Jenis", value_name="Rupiah")
        fig_bar = px.bar(
            bar_df, x="Kode", y="Rupiah", color="Jenis", barmode="group",
            color_discrete_map={"Total_Modal": "#64748B", "Nilai_Pasar": "#10B981"},
        )
        fig_bar.update_layout(margin=dict(t=10, b=10, l=10, r=10), height=280, legend_title="")
        st.plotly_chart(fig_bar, use_container_width=True)

        # Grafik Pergerakan Harga & Sentimen AI per Saham
        st.subheader("📉 Grafik Harga & Analisis AI per Saham")
        col_sel1, col_sel2 = st.columns([2, 1])
        with col_sel1:
            selected_code = st.selectbox("Pilih Saham", hold_saham["Kode"].tolist())
        with col_sel2:
            selected_period = st.selectbox("Rentang Waktu", ["1mo", "3mo", "6mo", "1y"], index=1)

        hist = fetch_price_history(f"{selected_code}.JK", selected_period)
        if not hist.empty:
            line_color = "#10B981" if hist["Close"].iloc[-1] >= hist["Close"].iloc[0] else "#EF4444"
            fig_line = go.Figure()
            fig_line.add_trace(go.Scatter(
                x=hist["Date"], y=hist["Close"], mode="lines",
                line=dict(color=line_color, width=2.5),
                fill="tozeroy",
                fillcolor="rgba(16, 185, 129, 0.1)" if line_color == "#10B981" else "rgba(239, 68, 68, 0.1)",
                name=selected_code,
            ))
            fig_line.update_layout(
                margin=dict(t=10, b=10, l=10, r=10),
                height=300,
                xaxis_title="",
                yaxis_title="Harga (Rp)",
                hovermode="x unified",
            )
            st.plotly_chart(fig_line, use_container_width=True)
        else:
            st.info(f"Data grafik untuk **{selected_code}.JK** belum tersedia di Yahoo Finance.")

        row_info = hold_saham[hold_saham["Kode"] == selected_code].iloc[0]
        sentimen_text = row_info.get("Sentimen_AI", "")
        if not sentimen_text or sentimen_text == "nan":
            sentimen_text = "Belum ada ringkasan AI terbaru. Klik tombol **🔄 Update Harga Pasar Sekarang** di sidebar untuk menarik berita & sentimen AI terbaru."
        st.markdown(
            f'<div class="ai-box">'
            f'<b>🤖 Ringkasan Pasar & Sentimen AI — {selected_code}</b><br>'
            f'<span style="font-size:0.9rem;">{sentimen_text}</span><br>'
            f'<small style="color:{t["muted"]};">Status Akumulasi: <b>{row_info["Status_Akumulasi"]}</b></small>'
            f'</div>',
            unsafe_allow_html=True,
        )
    else:
        st.info("Belum ada data saham di tab 1_Tx_Saham.")

    with st.expander("📋 Lihat Riwayat Transaksi Saham"):
        st.dataframe(data["tx_saham"], use_container_width=True, hide_index=True)

# ========================
# MENU 3: KRIPTO
# ========================
elif menu == "🪙 Kripto":
    st.header("🪙 Portofolio Kripto")
    st.markdown(f'<div class="last-update-bar">🕒 Terakhir update data pasar: <b>{last_updated}</b></div>', unsafe_allow_html=True)

    if not hold_kripto.empty:
        pl_kripto = hold_kripto["Floating_PL_Rp"].sum()
        pct_kripto = (pl_kripto / modal_kripto * 100) if modal_kripto else 0
        c1, c2, c3 = st.columns(3)
        with c1:
            kpi_card("Modal Tertahan Kripto", fmt_rp(modal_kripto))
        with c2:
            kpi_card("Nilai Pasar Kripto", fmt_rp(nilai_kripto))
        with c3:
            kpi_card("Floating P/L Kripto", fmt_rp(pl_kripto), fmt_pl_badge(pl_kripto, pct_kripto))

        display_cols = ["Kode", "Qty", "Avg_Price", "Harga_Terkini", "Total_Modal", "Nilai_Pasar", "Floating_PL_Rp", "Floating_PL_Pct", "Bobot_Pct"]
        st.dataframe(style_pl_table(hold_kripto[display_cols]), use_container_width=True, hide_index=True)
    else:
        st.info("Belum ada data kripto di tab 2_Tx_Kripto.")

# ========================
# MENU 4: UPLOAD FOTO AJAIB
# ========================
elif menu == "📸 Upload Foto Ajaib":
    st.header("📸 Scan Screenshot Ajaib (AI Vision)")
    scan_type = st.radio("Jenis Screenshot", ["Portofolio / Transaksi Saham", "Broker Summary"], horizontal=True)
    uploaded = st.file_uploader("Unggah screenshot Ajaib (PNG/JPG)", type=["png", "jpg", "jpeg"])

    if uploaded and st.button("🔍 Ekstrak Data dengan AI Vision"):
        with st.spinner("AI sedang membaca gambar..."):
            try:
                if scan_type == "Portofolio / Transaksi Saham":
                    parsed = parse_ajaib_portfolio_image(uploaded)
                    st.session_state["draft_saham"] = pd.DataFrame(parsed)
                else:
                    parsed_bs = parse_broker_summary_image(uploaded)
                    st.session_state["draft_bs"] = pd.DataFrame([parsed_bs])
                st.success("Berhasil dibaca! Silakan periksa dan edit tabel di bawah sebelum menyimpan.")
            except Exception as e:
                st.error(f"Gagal membaca gambar: {e}")

    if scan_type == "Portofolio / Transaksi Saham" and "draft_saham" in st.session_state:
        edited = st.data_editor(st.session_state["draft_saham"], num_rows="dynamic", use_container_width=True)
        if st.button("💾 Simpan ke Google Sheets (1_Tx_Saham)"):
            if data["sh"]:
                rows = edited.fillna("").astype(str).values.tolist()
                append_rows(data["sh"], "1_Tx_Saham", rows)
                st.success("Data berhasil disimpan ke Google Sheets!")
                del st.session_state["draft_saham"]
            else:
                st.warning("Mode Demo: hubungkan SPREADSHEET_ID & kredensial terlebih dahulu.")

    if scan_type == "Broker Summary" and "draft_bs" in st.session_state:
        edited_bs = st.data_editor(st.session_state["draft_bs"], num_rows="dynamic", use_container_width=True)
        if st.button("💾 Simpan ke Google Sheets (8_Broker_Summary)"):
            if data["sh"]:
                rows = edited_bs.fillna("").astype(str).values.tolist()
                append_rows(data["sh"], "8_Broker_Summary", rows)
                st.success("Broker Summary berhasil disimpan!")
                del st.session_state["draft_bs"]
            else:
                st.warning("Mode Demo: hubungkan SPREADSHEET_ID & kredensial terlebih dahulu.")

# ========================
# MENU 5: ARUS KAS
# ========================
elif menu == "💸 Arus Kas Bulanan":
    st.header("💸 Rekap & Input Arus Kas")
    df_kas = data["arus_kas"]
    if not df_kas.empty:
        masuk = pd.to_numeric(df_kas[df_kas["Tipe"].astype(str).str.upper() == "MASUK"]["Nominal"], errors="coerce").sum()
        keluar = pd.to_numeric(df_kas[df_kas["Tipe"].astype(str).str.upper() == "KELUAR"]["Nominal"], errors="coerce").sum()
        surplus = masuk - keluar
        c1, c2, c3 = st.columns(3)
        with c1:
            kpi_card("Total Pemasukan", fmt_rp(masuk))
        with c2:
            kpi_card("Total Pengeluaran", fmt_rp(keluar))
        with c3:
            kpi_card("Surplus / Sisa Kas", fmt_rp(surplus), fmt_pl_badge(surplus))
        st.dataframe(df_kas, use_container_width=True, hide_index=True)

    with st.expander("➕ Tambah Catatan Arus Kas Baru"):
        with st.form("form_kas"):
            tgl = st.date_input("Tanggal", datetime.now())
            kat = st.text_input("Kategori", "Gaji / Operasional / Deposit Saham")
            tipe = st.selectbox("Tipe", ["MASUK", "KELUAR"])
            nom = st.number_input("Nominal (Rp)", min_value=0, step=50000)
            kantong = st.selectbox("Kantong", ["Bank", "Ajaib RDN", "Exchange Kripto", "Tunai"])
            ket = st.text_input("Keterangan")
            if st.form_submit_button("Simpan"):
                if data["sh"]:
                    append_rows(data["sh"], "3_Arus_Kas", [[str(tgl), kat, tipe, nom, kantong, ket]])
                    st.success("Catatan arus kas tersimpan!")
                else:
                    st.warning("Mode Demo: hubungkan Google Sheets untuk menyimpan.")

# ========================
# MENU 6: PREDIKSI & EVALUASI
# ========================
elif menu == "🎯 Prediksi & Evaluasi":
    st.header("🎯 Rapor Akurasi & Log Prediksi Target")
    pred_df = data["prediksi"]
    if not pred_df.empty:
        done = pred_df[pred_df["Status_Arah"].isin(["BENAR (Hit)", "MELESET"])]
        if not done.empty:
            win_rate = (done["Status_Arah"] == "BENAR (Hit)").mean() * 100
            mae = pd.to_numeric(done["Selisih_Error_Pct"], errors="coerce").abs().mean()
        else:
            win_rate, mae = 0.0, 0.0
        c1, c2, c3 = st.columns(3)
        with c1:
            kpi_card("Win Rate Arah", f"{win_rate:.1f}%")
        with c2:
            kpi_card("Rata-rata Error (MAE)", f"{mae:.2f}%")
        with c3:
            kpi_card("Total Log Prediksi", str(len(pred_df)))
        st.dataframe(style_pl_table(pred_df), use_container_width=True, hide_index=True)

    with st.expander("➕ Catat Target Prediksi Baru"):
        with st.form("form_pred"):
            kode_p = st.text_input("Kode Aset", "BBCA").upper()
            tipe_p = st.selectbox("Tipe Aset", ["Saham", "Kripto"])
            h_awal = st.number_input("Harga Saat Ini", min_value=0.0)
            arah_p = st.selectbox("Arah Prediksi", ["NAIK", "TURUN", "SIDEWAYS"])
            tp = st.number_input("Target Naik (TP)", min_value=0.0)
            sl = st.number_input("Target Turun (SL)", min_value=0.0)
            batas = st.date_input("Batas Evaluasi", datetime.now() + timedelta(days=30))
            if st.form_submit_button("Kunci Prediksi"):
                if data["sh"]:
                    append_rows(
                        data["sh"],
                        "9_Log_Prediksi",
                        [[str(datetime.now().date()), kode_p, tipe_p, h_awal, arah_p, tp, sl, str(batas), "", "PENDING", "", ""]],
                    )
                    st.success("Prediksi dikunci di tab 9_Log_Prediksi!")
                else:
                    st.warning("Mode Demo: hubungkan Google Sheets untuk menyimpan.")
