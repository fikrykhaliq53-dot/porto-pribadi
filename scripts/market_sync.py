import os
from datetime import datetime, timedelta
import pandas as pd
import numpy as np
import yfinance as yf
import feedparser
import requests
from dotenv import load_dotenv

from scripts.sheets_client import (
    get_spreadsheet,
    ensure_tabs_exist,
    read_tab_df,
    write_tab_df,
    TAB_HEADERS,
)
from scripts.ai_vision import summarize_news_and_market

load_dotenv()


def get_usd_idr_rate() -> float:
    try:
        t = yf.Ticker("USDIDR=X")
        hist = t.history(period="5d")
        if not hist.empty:
            return float(hist["Close"].iloc[-1])
    except Exception:
        pass
    return 16200.0


def fetch_google_news(query: str, max_items: int = 5) -> list[str]:
    url = f"https://news.google.com/rss/search?q={requests.utils.quote(query)}&hl=id&gl=ID&ceid=ID:id"
    feed = feedparser.parse(url)
    return [entry.title for entry in feed.entries[:max_items]]


def calculate_obv_and_mfi(hist: pd.DataFrame) -> tuple[str, float, str]:
    """Menghitung OBV trend & MFI(14) sebagai proxy akumulasi/distribusi."""
    if hist is None or len(hist) < 20:
        return "Netral", 50.0, "Data Kurang"

    close = hist["Close"]
    high = hist["High"]
    low = hist["Low"]
    volume = hist["Volume"]

    # OBV
    direction = np.sign(close.diff()).fillna(0)
    obv = (direction * volume).cumsum()
    obv_sma10 = obv.rolling(10).mean()
    obv_trend = "Akumulasi" if obv.iloc[-1] > obv_sma10.iloc[-1] else "Distribusi"

    # MFI 14
    tp = (high + low + close) / 3
    mf = tp * volume
    pos_mf = mf.where(tp > tp.shift(1), 0.0).rolling(14).sum()
    neg_mf = mf.where(tp < tp.shift(1), 0.0).rolling(14).sum()
    mfi_series = 100 - (100 / (1 + (pos_mf / neg_mf.replace(0, np.nan))))
    mfi_val = float(mfi_series.iloc[-1]) if not np.isnan(mfi_series.iloc[-1]) else 50.0

    if obv_trend == "Akumulasi" and mfi_val >= 55:
        status = "Big Accumulation"
    elif obv_trend == "Distribusi" and mfi_val <= 45:
        status = "Distribution"
    else:
        status = "Netral / Sideways"

    return obv_trend, round(mfi_val, 2), status


def fetch_idx_foreign_flow(kode: str) -> tuple[float, float]:
    """
    Placeholder aman untuk mengambil Foreign Buy/Sell harian.
    Anda dapat menyambungkan endpoint IDX / scraper publik resmi di sini.
    Mengembalikan (Net_Foreign_1D, Net_Foreign_1M) dalam Rupiah.
    """
    return 0.0, 0.0


def analyze_asset(kode: str, aset_type: str, usd_idr: float) -> dict:
    ticker_symbol = f"{kode}.JK" if aset_type == "Saham" else f"{kode}-USD"
    ticker = yf.Ticker(ticker_symbol)
    hist = ticker.history(period="1y")

    if hist.empty:
        return {
            "Kode": kode,
            "Aset": aset_type,
            "Harga_Terkini": 0,
            "Perubahan_Hari_Pct": 0,
            "MoM_Pct": 0,
            "YoY_Pct": 0,
            "Net_Foreign_1D": 0,
            "Net_Foreign_1M": 0,
            "OBV_Trend": "Netral",
            "MFI_14": 50.0,
            "Status_Akumulasi": "Tidak Ada Data",
            "Sentimen_AI": "",
            "Last_Updated": datetime.now().strftime("%Y-%m-%d %H:%M"),
        }

    mult = 1.0 if aset_type == "Saham" else usd_idr
    price_now = float(hist["Close"].iloc[-1]) * mult
    price_prev = float(hist["Close"].iloc[-2]) * mult if len(hist) >= 2 else price_now
    price_1m = float(hist["Close"].iloc[-21]) * mult if len(hist) >= 22 else float(hist["Close"].iloc[0]) * mult
    price_1y = float(hist["Close"].iloc[0]) * mult

    chg_day = ((price_now - price_prev) / price_prev * 100) if price_prev else 0.0
    mom_pct = ((price_now - price_1m) / price_1m * 100) if price_1m else 0.0
    yoy_pct = ((price_now - price_1y) / price_1y * 100) if price_1y else 0.0

    obv_trend, mfi_val, status_akum = calculate_obv_and_mfi(hist)
    nf_1d, nf_1m = fetch_idx_foreign_flow(kode) if aset_type == "Saham" else (0.0, 0.0)

    news_query = f"saham {kode} BEI" if aset_type == "Saham" else f"{kode} crypto news"
    headlines = fetch_google_news(news_query, max_items=4)
    sentimen = summarize_news_and_market(kode, mom_pct, yoy_pct, headlines)

    return {
        "Kode": kode,
        "Aset": aset_type,
        "Harga_Terkini": round(price_now, 2),
        "Perubahan_Hari_Pct": round(chg_day, 2),
        "MoM_Pct": round(mom_pct, 2),
        "YoY_Pct": round(yoy_pct, 2),
        "Net_Foreign_1D": round(nf_1d, 0),
        "Net_Foreign_1M": round(nf_1m, 0),
        "OBV_Trend": obv_trend,
        "MFI_14": mfi_val,
        "Status_Akumulasi": status_akum,
        "Sentimen_AI": sentimen,
        "Last_Updated": datetime.now().strftime("%Y-%m-%d %H:%M"),
    }


def evaluate_predictions(sh, market_df: pd.DataFrame):
    """Mengevaluasi prediksi yang sudah jatuh tempo di tab 9_Log_Prediksi."""
    pred_df = read_tab_df(sh, "9_Log_Prediksi")
    if pred_df.empty:
        return

    today = datetime.now().date()
    price_map = dict(zip(market_df["Kode"].astype(str), pd.to_numeric(market_df["Harga_Terkini"], errors="coerce")))
    updated = False

    for idx, row in pred_df.iterrows():
        if str(row.get("Status_Arah", "")).strip() not in ("", "PENDING"):
            continue
        try:
            batas = datetime.strptime(str(row["Batas_Evaluasi"]), "%Y-%m-%d").date()
        except Exception:
            continue

        if today >= batas:
            kode = str(row["Kode_Aset"])
            harga_aktual = price_map.get(kode)
            if not harga_aktual or harga_aktual <= 0:
                continue

            harga_awal = float(row["Harga_Awal"])
            arah = str(row["Arah_Prediksi"]).upper()
            tp = float(row["Target_Naik_TP"])
            sl = float(row["Target_Turun_SL"])

            naik_aktual = harga_aktual > harga_awal
            if "NAIK" in arah:
                status = "BENAR (Hit)" if naik_aktual else "MELESET"
                error_pct = ((harga_aktual - tp) / tp) * 100
            elif "TURUN" in arah:
                status = "BENAR (Hit)" if not naik_aktual else "MELESET"
                error_pct = ((harga_aktual - sl) / sl) * 100
            else:
                status = "SIDEWAYS"
                error_pct = ((harga_aktual - harga_awal) / harga_awal) * 100

            pred_df.at[idx, "Harga_Aktual"] = round(harga_aktual, 2)
            pred_df.at[idx, "Status_Arah"] = status
            pred_df.at[idx, "Selisih_Error_Pct"] = round(error_pct, 2)
            pred_df.at[idx, "Catatan_Evaluasi"] = f"Dievaluasi otomatis pada {today}"
            updated = True

    if updated:
        write_tab_df(sh, "9_Log_Prediksi", pred_df)


def send_telegram_alert(message: str):
    token = os.getenv("TELEGRAM_BOT_TOKEN")
    chat_id = os.getenv("TELEGRAM_CHAT_ID")
    if not token or not chat_id:
        return
    url = f"https://api.telegram.org/bot{token}/sendMessage"
    try:
        requests.post(url, json={"chat_id": chat_id, "text": message, "parse_mode": "Markdown"}, timeout=10)
    except Exception:
        pass


def main():
    sh = get_spreadsheet()
    ensure_tabs_exist(sh)

    tx_saham = read_tab_df(sh, "1_Tx_Saham")
    tx_kripto = read_tab_df(sh, "2_Tx_Kripto")

    saham_codes = sorted(set(tx_saham["Kode"].dropna().astype(str).str.upper())) if not tx_saham.empty else ["BBCA", "TLKM", "BBRI"]
    kripto_codes = sorted(set(tx_kripto["Koin"].dropna().astype(str).str.upper())) if not tx_kripto.empty else ["BTC", "ETH"]

    usd_idr = get_usd_idr_rate()
    results = []

    for code in saham_codes:
        if code.strip():
            results.append(analyze_asset(code.strip(), "Saham", usd_idr))

    for coin in kripto_codes:
        if coin.strip():
            results.append(analyze_asset(coin.strip(), "Kripto", usd_idr))

    market_df = pd.DataFrame(results, columns=TAB_HEADERS["4_Data_Pasar"])
    write_tab_df(sh, "4_Data_Pasar", market_df)

    # Evaluasi otomatis prediksi jatuh tempo
    evaluate_predictions(sh, market_df)

    # Backup lokal CSV (akan disimpan otomatis ke repo jika diaktifkan di Actions)
    os.makedirs("backups", exist_ok=True)
    market_df.to_csv("backups/latest_market_snapshot.csv", index=False)

    send_telegram_alert(
        f"✅ *Sinkronisasi Portofolio Selesai*\n"
        f"Kurs USD/IDR: Rp{usd_idr:,.0f}\n"
        f"Total Aset Dianalisis: {len(market_df)}"
    )
    print(f"Sinkronisasi selesai: {len(market_df)} aset diperbarui.")


if __name__ == "__main__":
    main()
