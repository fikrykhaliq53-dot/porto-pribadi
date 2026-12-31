# Aplikasi Pencatatan & Analisis Portofolio (Saham Ajaib + Kripto + Arus Kas)

Aplikasi dashboard responsif (HP, Laptop, Monitor Lebar) berbasis **Streamlit + Google Sheets + GitHub Actions + AI Vision (Gemini)**.

## Fitur Utama
- **Menu Terpisah & Gabungan:** Pantau **Saham (Ajaib)**, **Kripto**, **Arus Kas**, dan **Total Net Worth Gabungan**.
- **Scan Screenshot Ajaib (AI Vision):** Unggah foto layar Portofolio atau Broker Summary Ajaib, edit tabel hasil baca, lalu simpan ke Google Sheets.
- **Otomatisasi Harian via GitHub Actions:** Tarik harga terbaru, hitung **MoM / YoY**, indikator akumulasi (**OBV & MFI**), rangkuman berita **AI**, serta evaluasi otomatis **Log Prediksi (Win Rate & MAE)**.
- **Multi-Tema & Mode Privasi:** 4 tema (`Clean Light`, `Terminal Dark`, `Soft Minimal / Warm`, `Compact High-Density`) + tombol sensor saldo.

## Cara Menjalankan di Lokal
1. Instal dependensi:
   ```bash
   pip install -r requirements.txt
   ```
2. Salin `.env.example` menjadi `.env` lalu isi `SPREADSHEET_ID` dan `GEMINI_API_KEY`.
3. Simpan file kredensial Google Service Account sebagai `credentials.json` (pastikan email Service Account sudah diberi akses **Editor** pada Google Sheets Anda).
4. Jalankan dashboard:
   ```bash
   streamlit run app.py
   ```
5. Jalankan sinkronisasi pasar secara manual (opsional):
   ```bash
   python -m scripts.market_sync
   ```

## Cara Menghubungkan ke GitHub Actions (Otomatis Harian)
1. Upload folder ini ke repository **Private** di GitHub.
2. Buka **Settings > Secrets and variables > Actions** lalu tambahkan secrets berikut:
   - `SPREADSHEET_ID`
   - `GOOGLE_CREDENTIALS_JSON` (isi teks lengkap dari file `credentials.json`)
   - `GEMINI_API_KEY`
   - `TELEGRAM_BOT_TOKEN` *(opsional)*
   - `TELEGRAM_CHAT_ID` *(opsional)*
3. Buka tab **Actions** di GitHub untuk menjalankan uji coba pertama kali (`workflow_dispatch`).
