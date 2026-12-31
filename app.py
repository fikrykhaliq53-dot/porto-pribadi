import os
from datetime import datetime, timedelta
import pandas as pd
import numpy as np
import plotly.express as px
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
    initial_sidebar_state="expanded",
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
    selected_theme = st.selectbox("Pilih Tema Tampilan", list(THEMES.keys()), index=1)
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

t = THEMES[selected_theme]
pad = "0.5rem" if t["compact"] else "1rem"
st.markdown(
    f"""
    <style>
        .stApp {{
            background-color: {t["bg"]};
            color: {t["text"]};
        }}
        .kpi-card {{
            background-color: {t["card"]};
            border: 1px solid {t["border"]};
            border-radius: 12px;
            padding: {pad};
            margin-bottom: 0.75rem;
        }}
        .kpi-label {{
            color: {t["muted"]};
            font-size: 0.85rem;
            margin-bottom: 0.25rem;
        }}
        .kpi-value {{
            color: {t["text"]};
            font-size: 1.4rem;
            font-weight: 700;
        }}
        @media (max-width: 768px) {{
            .kpi-value {{ font-size: 1.15rem; }}
        }}
    </style>
    """,
    unsafe_allow_html=True,
)


def fmt_rp(val: float) -> str:
    if privacy_mode:
        return "Rp ••••••"
    return f"Rp {val:,.0f}".replace(",", ".")


@st.cache_resource(ttl=300)
def connect_sheet():
    sh = get_spreadsheet()
    ensure_tabs_exist(sh)
    return sh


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
                {"Kode": "BBCA", "Aset": "Saham", "Harga_Terkini": 9950, "Perubahan_Hari_Pct": 1.2, "MoM_Pct": 3.4, "YoY_Pct": 11.5, "Status_Akumulasi": "Big Accumulation", "Sentimen_AI": "Asing cenderung akumulasi menjelang pembagian dividen."},
                {"Kode": "TLKM", "Aset": "Saham", "Harga_Terkini": 3020, "Perubahan_Hari_Pct": -0.5, "MoM_Pct": -2.1, "YoY_Pct": -8.0, "Status_Akumulasi": "Distribution", "Sentimen_AI": "Tekanan jual masih ada di area support."},
                {"Kode": "BTC", "Aset": "Kripto", "Harga_Terkini": 1580000000, "Perubahan_Hari_Pct": 2.1, "MoM_Pct": 7.8, "YoY_Pct": 42.3, "Status_Akumulasi": "Big Accumulation", "Sentimen_AI": "Arus masuk institusi global mendukung momentum naik."},
            ]),
            "prediksi": pd.DataFrame([
                {"Tgl_Analisis": "2026-11-01", "Kode_Aset": "BBCA", "Tipe_Aset": "Saham", "Harga_Awal": 9600, "Arah_Prediksi": "NAIK", "Target_Naik_TP": 10200, "Target_Turun_SL": 9300, "Batas_Evaluasi": "2026-12-01", "Harga_Aktual": 9950, "Status_Arah": "BENAR (Hit)", "Selisih_Error_Pct": -2.45},
            ]),
            "connected": False,
        }


def compute_holdings(tx_df: pd.DataFrame, market_df: pd.DataFrame, is_stock: bool = True) -> pd.DataFrame:
    if tx_df.empty:
        return pd.DataFrame()

    code_col = "Kode" if is_stock else "Koin"
    qty_col = "Lot" if is_stock else "Unit"
    price_col = "Harga" if is_stock else "Harga_IDR"
    mult = 100 if is_stock else 1

    price_map = dict(zip(market_df["Kode"].astype(str), pd.to_numeric(market_df["Harga_Terkini"], errors="coerce")))
    akum_map = dict(zip(market_df["Kode"].astype(str), market_df["Status_Akumulasi"].astype(str)))

    rows = []
    for code, grp in tx_df.groupby(code_col):
        buys = grp[grp["Tipe"].str.upper() == "BELI"]
        sells = grp[grp["Tipe"].str.upper() == "JUAL"]

        qty_buy = pd.to_numeric(buys[qty_col], errors="coerce").sum()
        qty_sell = pd.to_numeric(sells[qty_col], errors="coerce").sum()
        net_qty = qty_buy - qty_sell
        if net_qty <= 0:
            continue

        total_cost_buy = (pd.to_numeric(buys[qty_col], errors="coerce") * pd.to_numeric(buys[price_col], errors="coerce") * mult).sum()
        avg_price = total_cost_buy / (qty_buy * mult) if qty_buy > 0 else 0
        modal = net_qty * avg_price * mult
        harga_kini = price_map.get(str(code), avg_price)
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
            "Status_Akumulasi": akum_map.get(str(code), "-"),
        })

    df = pd.DataFrame(rows)
    if not df.empty:
        total_mv = df["Nilai_Pasar"].sum()
        df["Bobot_Pct"] = (df["Nilai_Pasar"] / total_mv * 100).round(2) if total_mv else 0
    return df


def kpi_card(label: str, value: str):
    st.markdown(f'<div class="kpi-card"><div class="kpi-label">{label}</div><div class="kpi-value">{value}</div></div>', unsafe_allow_html=True)


data = load_data()
hold_saham = compute_holdings(data["tx_saham"], data["pasar"], is_stock=True)
hold_kripto = compute_holdings(data["tx_kripto"], data["pasar"], is_stock=False)

nilai_saham = hold_saham["Nilai_Pasar"].sum() if not hold_saham.empty else 0
nilai_kripto = hold_kripto["Nilai_Pasar"].sum() if not hold_kripto.empty else 0
total_net_worth = nilai_saham + nilai_kripto

# ========================
# MENU 1: GABUNGAN
# ========================
if menu == "🌐 Gabungan (Net Worth)":
    st.header("🌐 Ringkasan Portofolio Gabungan")
    c1, c2, c3, c4 = st.columns(4)
    with c1:
        kpi_card("Total Net Worth (Investasi)", fmt_rp(total_net_worth))
    with c2:
        kpi_card("Total Aset Saham", fmt_rp(nilai_saham))
    with c3:
        kpi_card("Total Aset Kripto", fmt_rp(nilai_kripto))
    with c4:
        total_pl = (hold_saham["Floating_PL_Rp"].sum() if not hold_saham.empty else 0) + (
            hold_kripto["Floating_PL_Rp"].sum() if not hold_kripto.empty else 0
        )
        kpi_card("Total Floating P/L", fmt_rp(total_pl))

    col_left, col_right = st.columns([1, 1.4])
    with col_left:
        st.subheader("Alokasi Aset")
        if total_net_worth > 0:
            alloc_df = pd.DataFrame({
                "Kategori": ["Saham (BEI)", "Kripto"],
                "Nilai": [nilai_saham, nilai_kripto],
            })
            fig = px.pie(alloc_df, names="Kategori", values="Nilai", hole=0.5)
            st.plotly_chart(fig, use_container_width=True)
    with col_right:
        st.subheader("Pergerakan Pasar (MoM vs YoY) & Sentimen AI")
        st.dataframe(
            data["pasar"][["Kode", "Aset", "Harga_Terkini", "MoM_Pct", "YoY_Pct", "Status_Akumulasi", "Sentimen_AI"]],
            use_container_width=True,
            hide_index=True,
        )

# ========================
# MENU 2: SAHAM (AJAIB)
# ========================
elif menu == "📈 Saham (Ajaib)":
    st.header("📈 Analisis Portofolio Saham (BEI / Ajaib)")
    if not hold_saham.empty:
        c1, c2, c3 = st.columns(3)
        with c1:
            kpi_card("Modal Tertahan Saham", fmt_rp(hold_saham["Total_Modal"].sum()))
        with c2:
            kpi_card("Nilai Pasar Saham", fmt_rp(nilai_saham))
        with c3:
            kpi_card("Floating P/L Saham", fmt_rp(hold_saham["Floating_PL_Rp"].sum()))
        st.dataframe(hold_saham, use_container_width=True, hide_index=True)
    else:
        st.info("Belum ada data saham di tab 1_Tx_Saham.")

    st.subheader("Riwayat Transaksi Saham")
    st.dataframe(data["tx_saham"], use_container_width=True, hide_index=True)

# ========================
# MENU 3: KRIPTO
# ========================
elif menu == "🪙 Kripto":
    st.header("🪙 Analisis Portofolio Kripto")
    if not hold_kripto.empty:
        c1, c2, c3 = st.columns(3)
        with c1:
            kpi_card("Modal Tertahan Kripto", fmt_rp(hold_kripto["Total_Modal"].sum()))
        with c2:
            kpi_card("Nilai Pasar Kripto", fmt_rp(nilai_kripto))
        with c3:
            kpi_card("Floating P/L Kripto", fmt_rp(hold_kripto["Floating_PL_Rp"].sum()))
        st.dataframe(hold_kripto, use_container_width=True, hide_index=True)
    else:
        st.info("Belum ada data kripto di tab 2_Tx_Kripto.")

# ========================
# MENU 4: UPLOAD FOTO AJAIB
# ========================
elif menu == "📸 Upload Foto Ajaib":
    st.header("📸 Scan Screenshot Ajaib (AI Vision + Konfirmasi Edit)")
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
                st.warning("Mode Demo: hubungkan SPREADSHEET_ID & credentials.json terlebih dahulu.")

    if scan_type == "Broker Summary" and "draft_bs" in st.session_state:
        edited_bs = st.data_editor(st.session_state["draft_bs"], num_rows="dynamic", use_container_width=True)
        if st.button("💾 Simpan ke Google Sheets (8_Broker_Summary)"):
            if data["sh"]:
                rows = edited_bs.fillna("").astype(str).values.tolist()
                append_rows(data["sh"], "8_Broker_Summary", rows)
                st.success("Broker Summary berhasil disimpan!")
                del st.session_state["draft_bs"]
            else:
                st.warning("Mode Demo: hubungkan SPREADSHEET_ID & credentials.json terlebih dahulu.")

# ========================
# MENU 5: ARUS KAS
# ========================
elif menu == "💸 Arus Kas Bulanan":
    st.header("💸 Rekap & Input Arus Kas")
    df_kas = data["arus_kas"]
    if not df_kas.empty:
        masuk = pd.to_numeric(df_kas[df_kas["Tipe"].str.upper() == "MASUK"]["Nominal"], errors="coerce").sum()
        keluar = pd.to_numeric(df_kas[df_kas["Tipe"].str.upper() == "KELUAR"]["Nominal"], errors="coerce").sum()
        c1, c2, c3 = st.columns(3)
        with c1:
            kpi_card("Total Pemasukan", fmt_rp(masuk))
        with c2:
            kpi_card("Total Pengeluaran", fmt_rp(keluar))
        with c3:
            kpi_card("Surplus / Sisa Kas", fmt_rp(masuk - keluar))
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
        st.dataframe(pred_df, use_container_width=True, hide_index=True)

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
