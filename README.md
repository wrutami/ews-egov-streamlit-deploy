# Early Warning Dashboard — Ulasan Layanan Publik Digital (Prototipe Streamlit)

**Aplikasi aktif:** <https://ews-egov-id.streamlit.app>

Prototipe interaktif untuk riset *Release-Aware Dynamic Topic Modeling* pada ulasan Google Play tiga aplikasi
e-Government Indonesia (Access by KAI, Mobile JKN, M-Paspor), periode 2023–2026.

Aplikasi ini **ringan dan mandiri**: tidak memerlukan GPU, PyTorch, atau sentence-transformers. Seluruh angka
dibaca dari tabel ringkas hasil eksperimen (Google Colab NVIDIA L4) yang disalin ke folder `data/` (sekitar 0,2 MB; total repositori sekitar 0,4 MB).
Data mentah dan teks ulasan pengguna tidak disertakan (lihat *Data Availability & Ethics*).

## Isi halaman

Urutan menu dan kunci URL (`?page=`) berbeda karena kunci 1–6 dipertahankan sesuai rujukan makalah.

| Menu | Kunci URL | Halaman | Isi |
| :-: | :-: | :-- | :-- |
| 1 | `?page=1` | Ringkasan Eksekutif & KPI | Kartu KPI (termasuk ringkasan uji objektif seluruh pasangan versi berurutan), denyut volume bulanan dengan titik anomali skor z retrospektif 48 bulan, rating rata-rata, proksi ketidakpuasan eksplisit (score ≤ 2), audit missingness `app_version` |
| 2 | `?page=7` | Monitor Early Warning (Replay) | Pemutaran ulang 48 bulan dengan tombol Putar/Jeda/Ulang, kecepatan, dan slider bulan. Status WASPADA memakai skor z kausal ≥ 1,5 (expanding window, warm-up 6 bulan). Data historis diputar ulang, bukan data waktu nyata, dan bukan uji lead time terhadap log insiden internal |
| 3 | `?page=2` | Evaluasi Model & Ablasi | LDA vs NMF vs BERTopic (koherensi Cv, Cnpmi, keragaman topik, waktu proses), ablasi praproses P0/P1/P2, ablasi outlier, stabilitas 3-seed (termasuk Mobile JKN korpus penuh), catatan M-Paspor `eom` vs `leaf`, protokol reproduksibilitas |
| 4 | `?page=3` | Release-Impact Explorer | Ringkasan uji objektif seluruh pasangan versi berurutan, lalu 8 transisi studi kasus: rating, Cliff's δ, p-adj (FDR), pergeseran proporsi topik dengan CI 95% Wilson dan Cohen's h |
| 5 | `?page=4` | Evolusi Topik & Anomali | Deret waktu bulanan 2023–2026, bulan anomali skor z retrospektif 48 bulan, animasi komposisi topik |
| 6 | `?page=5` | Isu Sistemik Lintas Sektor | Pasangan topik lintas aplikasi (kemiripan kosinus), filter pasangan/tahun/ambang, catatan kalibrasi ambang terhadap taksonomi |
| 7 | `?page=6` | Taksonomi, Audit & Demo | Penjelajah 102 topik (label, kategori, jumlah ulasan, rating rata-rata, % score ≤ 2, kata kunci c-TF-IDF), ringkasan kuantitatif audit keluhan kritis outlier (O0/O1/O2) serta hasil agregat audit dua penilai atas 60 sampel, simulasi peringatan dini (ambang kosinus bawaan 0,90), demo triase ulasan berbasis TF-IDF kata kunci dan label topik |

Contoh tautan langsung: `?page=7&month=2024-12&autoplay=0` (Monitor pada Desember 2024, dijeda) atau
`?page=6&section=triage&example=jkn`. Catatan metodologi dan rujukan APA 7th lengkap tampil di Halaman 1 dan 3;
halaman lain menampilkan satu baris keterangan.

## Struktur berkas

| Berkas | Isi |
| :-- | :-- |
| `streamlit_app.py` | Aplikasi utama: navigasi, perhitungan angka dari CSV, dan isi ketujuh halaman |
| `ui.py` | Tema CSS, header halaman, kartu KPI, judul seksi, ikon garis SVG (gaya Lucide, ISC) |
| `live_v3.py` | Komponen pemutaran ulang Halaman 2 yang berjalan di browser (JavaScript dan SVG, tanpa pustaka eksternal) |
| `assets/` | Logo sidebar `logo_ews_on_dark.png` dan favicon `favicon_ews_v3.png` |
| `data/` | Tabel angka agregat hasil eksperimen (CSV), kata kunci dan label topik (`topic_info_*.csv`, `topic_labels.json`), statistik per topik (`topic_stats.csv`), ringkasan protokol audit (`audit_o1_protocol_summary.csv`), hasil agregat audit dua penilai (`audit_o1_2rater_summary.csv`), dan rujukan (`references_apa.json`) |
| `LICENSE` | Lisensi: MIT untuk kode sumber, CC BY 4.0 untuk tabel agregat di `data/` |
| `.streamlit/config.toml` | Tema dan font Plus Jakarta Sans (tanpa internet jatuh ke font sans-serif sistem) |

Seluruh tabel di `data/` adalah ringkasan hasil eksperimen. Data Halaman 2 (`monthly_summary.csv`,
`release_events.csv`) sudah memuat skor z retrospektif dan skor z kausal. Bulan rilis = bulan pertama versi baru muncul
di ulasan bersih.

## Menjalankan secara lokal

Disarankan Python 3.12 dalam environment terpisah:

```bash
python3.12 -m venv .venv            # atau: uv venv --python 3.12 .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/streamlit run streamlit_app.py
```

Lalu buka <http://localhost:8501>.

## Deploy ke Streamlit Community Cloud

1. Push repositori ini ke GitHub (berkas `streamlit_app.py` berada di akar repositori).
2. Masuk ke <https://share.streamlit.io> dengan akun GitHub, lalu pilih **Create app** dan deploy dari repositori GitHub.
3. Isi **Repository**, **Branch** = `main`, dan **Main file path** = `streamlit_app.py`.
4. Pada **Advanced settings**, pilih Python 3.12. Tidak ada *secrets* yang diperlukan.
5. Klik **Deploy**. Streamlit Cloud memasang paket dari `requirements.txt` secara otomatis.

## Data Availability & Ethics

- Repositori ini hanya memuat **kode aplikasi, statistik teragregasi, dan kata kunci topik**. Teks ulasan Google Play
  hasil pengumpulan data, identitas pengguna, dan ID ulasan **tidak didistribusikan ulang**.
- Kata kunci topik adalah keluaran c-TF-IDF BERTopic (kata atau frasa pendek), bukan kutipan ulasan. Label topik
  disusun peneliti.
- Statistik per topik dan per bulan (jumlah ulasan, rating rata-rata, % score ≤ 2, skor z, uji statistik) dihitung dari
  korpus bersih dan hanya disajikan dalam bentuk agregat.
- Sampel audit manual (60 ulasan) beserta teksnya disimpan secara internal oleh peneliti untuk pemeriksaan kualitas
  dan tidak dipublikasikan; dasbor hanya menampilkan ukuran sampel, jumlah kandidat, dan hasil
  agregat audit dua penilai.
- Kalimat pada tombol contoh demo triase adalah ilustrasi sintetis, bukan ulasan pengguna.

## Catatan metodologi & kejujuran klaim

- `score ≤ 2` disebut **proksi ketidakpuasan eksplisit**, bukan sentimen absolut.
- Release-Impact dilaporkan sebagai **asosiasi statistik** (Mann–Whitney U / two-proportion z-test, koreksi FDR
  Benjamini–Hochberg, Cliff's δ, Cohen's h), bukan klaim kausal.
- Lonjakan volume dibedakan menjadi skor z retrospektif 48 bulan (profil historis, Halaman 1, 5, dan 7) dan skor z
  kausal berbasis expanding window (peringatan dini, Halaman 2).
- Label topik (`data/topic_labels.json`) disusun peneliti dari kata kunci c-TF-IDF dan ulasan representatif saat analisis; masih
  perlu validasi pakar domain.
- Demo triase adalah simulasi TF-IDF ringan atas kata kunci c-TF-IDF dan label topik, **bukan** inferensi ulang
  model neural embedding BERTopic.
- Rujukan pada footer mengikuti APA 7th (`data/references_apa.json`).

## Lisensi

- **Kode sumber** (`streamlit_app.py`, `ui.py`, `live_v3.py`, `.streamlit/config.toml`, dan `assets/`): MIT License.
- **Data agregat dan tabel** di folder `data/`: Creative Commons Attribution 4.0 International (CC BY 4.0).

Rincian lengkap ada di berkas [`LICENSE`](LICENSE).
