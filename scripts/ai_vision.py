import os
import json
from PIL import Image
from google import genai
from google.genai import types


def _get_client():
    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        raise ValueError("GEMINI_API_KEY belum diset.")
    return genai.Client(api_key=api_key)


def parse_ajaib_portfolio_image(image_file) -> list[dict]:
    """
    Membaca screenshot portofolio Ajaib menggunakan Gemini Vision
    dan mengembalikan list dict siap edit sebelum disimpan ke Google Sheets.
    """
    client = _get_client()
    img = Image.open(image_file)

    prompt = """
    Anda adalah asisten ekstraksi data keuangan.
    Baca screenshot halaman Portofolio atau Riwayat Transaksi dari aplikasi Ajaib ini.
    Keluarkan HANYA array JSON valid (tanpa markdown codeblock, tanpa penjelasan tambahan).
    Setiap objek dalam array harus memiliki format persis seperti ini:
    {
      "Tanggal": "YYYY-MM-DD",
      "Kode": "BBCA",
      "Tipe": "BELI",
      "Lot": 10,
      "Harga": 9800,
      "Fee": 0,
      "Catatan": "Hasil scan screenshot Ajaib",
      "Strategi": "Swing"
    }
    Jika tanggal tidak terlihat pada gambar, kosongkan string Tanggal menjadi "".
    Pastikan Kode adalah ticker BEI 4 huruf kapital (misal BBCA, TLKM, BBRI).
    Pastikan Lot dan Harga berupa angka murni tanpa titik/koma pemisah ribuan.
    """

    response = client.models.generate_content(
        model="gemini-3.5-flash-lite",
        contents=[prompt, img],
        config=types.GenerateContentConfig(temperature=0.1),
    )
    raw = response.text.strip().removeprefix("```json").removeprefix("```").removesuffix("```").strip()
    return json.loads(raw)


def parse_broker_summary_image(image_file) -> dict:
    """Membaca screenshot Broker Summary Ajaib menjadi JSON terstruktur."""
    client = _get_client()
    img = Image.open(image_file)

    prompt = """
    Baca screenshot halaman Broker Summary dari aplikasi Ajaib ini.
    Keluarkan HANYA objek JSON valid tanpa markdown codeblock:
    {
      "Tanggal": "YYYY-MM-DD",
      "Kode": "BBCA",
      "Top_Buyers": "AK, BK, ZP",
      "Top_Sellers": "YP, PD, CC",
      "Avg_Buy": 9750,
      "Avg_Sell": 9780,
      "Catatan_AI": "Ringkasan 1 kalimat apakah cenderung akumulasi atau distribusi."
    }
    """
    response = client.models.generate_content(
        model="gemini-3.5-flash-lite",
        contents=[prompt, img],
        config=types.GenerateContentConfig(temperature=0.1),
    )
    raw = response.text.strip().removeprefix("```json").removeprefix("```").removesuffix("```").strip()
    return json.loads(raw)


def summarize_news_and_market(kode: str, mom_pct: float, yoy_pct: float, headlines: list[str]) -> str:
    """Merangkum sentimen berita terbaru + performa MoM/YoY dalam 1-2 kalimat bahasa Indonesia."""
    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key or not headlines:
        return f"MoM: {mom_pct:+.2f}%, YoY: {yoy_pct:+.2f}%."

    client = _get_client()
    joined_news = "\n".join([f"- {h}" for h in headlines[:5]])
    prompt = f"""
    Aset: {kode}
    Performa Bulan-ke-Bulan (MoM): {mom_pct:+.2f}%
    Performa Tahun-ke-Tahun (YoY): {yoy_pct:+.2f}%
    Berita terbaru:
    {joined_news}

    Buat ringkasan analisis singkat maksimal 2 kalimat dalam Bahasa Indonesia mengenai sentimen dan momentum aset ini.
    """
    try:
        resp = client.models.generate_content(
            model="gemini-3.5-flash-lite",
            contents=prompt,
            config=types.GenerateContentConfig(temperature=0.3),
        )
        return resp.text.strip().replace("\n", " ")
    except Exception:
        return f"MoM: {mom_pct:+.2f}%, YoY: {yoy_pct:+.2f}% (analisis AI dilewati)."
