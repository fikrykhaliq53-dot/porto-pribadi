import os
import json
import pandas as pd
import gspread
from google.oauth2.service_account import Credentials

SCOPES = [
    "https://www.googleapis.com/auth/spreadsheets",
    "https://www.googleapis.com/auth/drive",
]

TAB_HEADERS = {
    "1_Tx_Saham": ["Tanggal", "Kode", "Tipe", "Lot", "Harga", "Fee", "Catatan", "Strategi"],
    "2_Tx_Kripto": ["Tanggal", "Koin", "Tipe", "Unit", "Harga_IDR", "Fee_IDR", "Exchange", "Catatan"],
    "3_Arus_Kas": ["Tanggal", "Kategori", "Tipe", "Nominal", "Kantong", "Keterangan"],
    "4_Data_Pasar": [
        "Kode", "Aset", "Harga_Terkini", "Perubahan_Hari_Pct",
        "MoM_Pct", "YoY_Pct", "Net_Foreign_1D", "Net_Foreign_1M",
        "OBV_Trend", "MFI_14", "Status_Akumulasi", "Sentimen_AI", "Last_Updated"
    ],
    "5_View_Saham": [
        "Kode", "Total_Lot", "Avg_Price", "Total_Modal", "Nilai_Pasar",
        "Floating_PL_Rp", "Floating_PL_Pct", "Bobot_Pct", "Status_Akumulasi"
    ],
    "6_View_Kripto": [
        "Koin", "Total_Unit", "Avg_Price_IDR", "Total_Modal_IDR", "Nilai_Pasar_IDR",
        "Floating_PL_Rp", "Floating_PL_Pct", "Bobot_Pct"
    ],
    "7_Rekap_Bulanan": [
        "Bulan", "Pemasukan", "Pengeluaran", "Surplus_Kas",
        "Nilai_Saham", "Nilai_Kripto", "Total_Net_Worth"
    ],
    "8_Broker_Summary": [
        "Tanggal", "Kode", "Top_Buyers", "Top_Sellers", "Avg_Buy", "Avg_Sell", "Catatan_AI"
    ],
    "9_Log_Prediksi": [
        "Tgl_Analisis", "Kode_Aset", "Tipe_Aset", "Harga_Awal", "Arah_Prediksi",
        "Target_Naik_TP", "Target_Turun_SL", "Batas_Evaluasi", "Harga_Aktual",
        "Status_Arah", "Selisih_Error_Pct", "Catatan_Evaluasi"
    ],
}


def get_gspread_client():
    """Autentikasi ke Google Sheets dari env var JSON (GitHub Secrets) atau file lokal."""
    creds_json = os.getenv("GOOGLE_CREDENTIALS_JSON")
    if creds_json:
        info = json.loads(creds_json)
        creds = Credentials.from_service_account_info(info, scopes=SCOPES)
        return gspread.authorize(creds)

    creds_file = os.getenv("GOOGLE_CREDENTIALS_FILE", "credentials.json")
    if os.path.exists(creds_file):
        creds = Credentials.from_service_account_file(creds_file, scopes=SCOPES)
        return gspread.authorize(creds)

    raise FileNotFoundError(
        "Kredensial Google tidak ditemukan. Set GOOGLE_CREDENTIALS_JSON atau siapkan credentials.json."
    )


def get_spreadsheet():
    spreadsheet_id = os.getenv("SPREADSHEET_ID")
    if not spreadsheet_id:
        raise ValueError("SPREADSHEET_ID belum diset di environment variable atau file .env.")
    client = get_gspread_client()
    return client.open_by_key(spreadsheet_id)


def ensure_tabs_exist(sh):
    """Memastikan seluruh 9 tab standar sudah ada beserta header kolomnya."""
    existing = {ws.title for ws in sh.worksheets()}
    for tab_name, headers in TAB_HEADERS.items():
        if tab_name not in existing:
            ws = sh.add_worksheet(title=tab_name, rows=500, cols=len(headers) + 2)
            ws.append_row(headers)


def read_tab_df(sh, tab_name: str) -> pd.DataFrame:
    ws = sh.worksheet(tab_name)
    records = ws.get_all_records()
    if not records:
        return pd.DataFrame(columns=TAB_HEADERS.get(tab_name, []))
    return pd.DataFrame(records)


def write_tab_df(sh, tab_name: str, df: pd.DataFrame):
    ws = sh.worksheet(tab_name)
    ws.clear()
    rows = [df.columns.tolist()] + df.fillna("").astype(str).values.tolist()
    ws.update(range_name="A1", values=rows)


def append_rows(sh, tab_name: str, rows: list[list]):
    ws = sh.worksheet(tab_name)
    if rows:
        ws.append_rows(rows, value_input_option="USER_ENTERED")
