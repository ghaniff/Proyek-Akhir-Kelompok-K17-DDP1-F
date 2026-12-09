# 🍽️ MAKAPANI? (Kelompok K17 — DDP1 F)

Aplikasi web berbasis **Python + Streamlit** untuk membantu mahasiswa mengelola anggaran makan dalam satu periode dan menemukan rekomendasi menu kantin yang sesuai dengan sisa limit harian.

---

## Latar Belakang & Deskripsi Masalah

Di lingkungan Fakultas Ilmu Komputer Universitas Indonesia (Fasilkom UI) dan area sekitarnya, mahasiswa memiliki beragam pilihan menu makanan dan minuman dengan harga yang bervariasi serta opsi tambahan (*add-ons*). Dalam keseharian kuliah, mahasiswa sering menghadapi beberapa kendala:

1. **Kesulitan mengontrol budget makan per periode**: Uang makan yang disiapkan untuk beberapa hari, satu minggu, atau satu bulan kerap habis lebih cepat karena pengeluaran harian tidak terpantau.
2. **Bingung menentukan batas belanja harian yang adaptif**: Saat pengeluaran di suatu hari lebih besar atau lebih kecil dari rencana, menghitung ulang jatah makan untuk sisa hari berikutnya secara manual terasa merepotkan.
3. **Bingung memilih menu yang pas dengan sisa anggaran & tidak membosankan**: Mahasiswa membutuhkan rekomendasi menu yang aman terhadap sisa limit harian, mendukung filter favorit/lokasi/kategori, sekaligus memberi variasi agar tidak terus-menerus memilih menu yang sama.

**MAKAPANI?** hadir sebagai asisten pencatat pengeluaran dan perekomendasi menu kantin dengan penyimpanan berbasis JSON.

---

## Fitur Utama

### 1. Dashboard Budget & Pengaturan Periode
- **Pengaturan Budget 1 Periode**: Tentukan total anggaran (`Budget untuk 1 Periode`) serta rentang tanggal (`Tanggal Mulai` dan `Tanggal Selesai`).
- **Ringkasan Real-Time**: Menampilkan 4 metrik utama (**Total Budget**, **Sisa Budget**, **Sisa Hari**, **Limit Hari Ini**), indikator status (*Aman*, *Mendekati Limit*, *Overbudget*), serta *progress bar* pemakaian periode.
- **Budget Custom Hari Ini**: Opsi menetapkan target budget khusus untuk hari ini; sistem otomatis menyesuaikan **estimasi limit/hari** untuk sisa hari berikutnya dan kembali ke perhitungan normal saat berganti hari.

### 2. Rekomendasi Menu Adaptif
- **Sesuai Sisa Limit Harian**: Hanya merekomendasikan menu dengan harga di bawah atau sama dengan sisa limit harian efektif.
- **Gaya Rekomendasi**:
  - **Acak Variasi (Default)**: Mengambil variasi menu dari kandidat terbaik dengan tombol **🎲 Acak Variasi Lain** untuk eksplorasi pilihan baru.
  - **Optimal (Mendekati Limit)**: Menampilkan menu yang paling mendekati batas limit harian.
- **Opsi Eksplorasi**: Checkbox **Utamakan menu yang belum dicoba** yang membaca riwayat `expenses.json` untuk memprioritaskan menu yang belum pernah dibeli.
- **Filter Lengkap**: Filter berdasarkan **Lokasi Kantin**, **Kategori Menu**, dan **Mode Favorit** (*Semua* / *Favorit Saja*).

### 3. Katalog & Tambah Menu
- Pencarian menu/warung/lokasi, filter kategori/lokasi/favorit, serta pengurutan harga dan nama.
- Perhitungan harga menu beserta **add-ons** yang dipilih dan pencatatan langsung ke pengeluaran.
- Fitur **Favorit** persisten yang tersimpan ke `data/menus.json`.
- Form **Tambah Menu Baru** dengan validasi input dan *auto-generate* ID menu.

### 4. Riwayat & Pencatatan Pengeluaran Manual
- Mencatat transaksi dari rekomendasi menu, katalog, maupun **pengeluaran manual** (dengan tanggal, kategori, lokasi, dan nominal custom).
- Menampilkan riwayat pengeluaran, rekap pengeluaran harian, serta fitur **hapus transaksi**.

---

## Arsitektur Folder

```text
Proyek-Akhir-Kelompok-K17-DDP1-F/
├── app.py                      # Entry point Streamlit & integrasi utama antar-modul
├── requirements.txt            # Daftar dependensi Python (streamlit, pandas)
├── README.md                   # Dokumentasi proyek
├── data/
│   ├── menus.json              # Dataset katalog menu kantin beserta add-ons & status favorit
│   ├── budget.json             # Konfigurasi budget 1 periode & custom budget hari ini
│   └── expenses.json           # Riwayat seluruh pengeluaran (katalog & manual)
├── logic/
│   ├── optimizer.py            # Class MealOptimizer (perhitungan limit, filter, rekomendasi, rekap)
│   └── tests/
│       └── test_optimizer.py   # Unit test untuk modul optimizer
├── storage/
│   └── data_manager.py         # Class DataManager (CRUD JSON lokal, atomic write, error handling)
└── ui/
    └── components.py           # Komponen UI modular Streamlit (kartu, form, katalog, riwayat)
```

---

## Cara Instalasi & Menjalankan Aplikasi

### Prasyarat
- Python **3.10** atau lebih baru
- `pip`

### Langkah Instalasi

1. **Clone repositori**
   ```bash
   git clone <url-repositori-anda>
   cd Proyek-Akhir-Kelompok-K17-DDP1-F
   ```

2. **Install dependensi**
   ```bash
   pip install -r requirements.txt
   ```

4. **Jalankan aplikasi Streamlit**
   ```bash
   streamlit run app.py
   ```
   ATAU
   ```bash
   python -m streamlit run app.py
   ```
   Aplikasi akan terbuka di browser pada alamat default `http://localhost:8501`.

### Menjalankan Pengujian (Opsional)
```bash
python -m unittest discover -s logic/tests
```

---

## Pembagian Peran Tim (3 Anggota)

| Peran | Branch | Cakupan File | Tanggung Jawab Utama |
| :--- | :--- | :--- | :--- |
| **Zaliko Aiko Khairunnisa — Core Logic & Optimization** | `feat/logic` | `logic/optimizer.py`, `logic/tests/test_optimizer.py` | Perhitungan harga item & add-ons, kalkulasi limit harian, filter & sorting menu, algoritma rekomendasi menu (optimal, variasi acak, menu belum dicoba), serta rekap pengeluaran harian. |
| **Lulu Hulwah Kamilah — UI Components** | `feat/ui` | `ui/components.py` | Perancangan komponen antarmuka Streamlit: panel ringkasan budget, form pengaturan budget & periode, kartu rekomendasi, katalog menu, form tambah menu, form pengeluaran manual, dan tampilan riwayat/grafik. |
| **Ghanif Priyasdhika Endes — Data Storage & Main Integration** | `feat/data-app` | `storage/data_manager.py`, `data/*.json`, `app.py`, `requirements.txt` | Pengelolaan penyimpanan JSON lokal (inisialisasi folder `data/`, *atomic write*, validasi & penanganan error), desain skema data, serta integrasi penuh alur aplikasi Streamlit di `app.py`. |
