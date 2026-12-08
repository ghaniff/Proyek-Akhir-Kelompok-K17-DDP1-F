"""
logic/optimizer.py
Core logic untuk Canteen Budget & Meal Optimizer (Member 1)

Format data yang dipakai:
- menu = list of dictionary, contoh:
  {"nama": "Nasi Ayam", "harga": 15000, "lokasi": "Kantin Fasilkom",
   "kategori": "Makanan", "favorit": True}
- transaksi = list of dictionary, contoh:
  {"tanggal": "2026-12-08", "jumlah": 19000}
  (tanggal ditulis dengan format "TAHUN-BULAN-TANGGAL")
"""

from datetime import datetime
from itertools import combinations


class MealOptimizer:

    # ---------------------------------------------------------
    # A. Hitung harga makanan + add-on
    # ---------------------------------------------------------
    def hitung_harga_item(self, item, add_ons=None):
        """
        item    : dictionary menu, contoh {"nama": "Nasi Ayam", "harga": 15000}
        add_ons : list add-on yang DIPILIH, contoh [{"nama": "Telur", "harga": 4000}]
                  boleh kosong (None) kalau tidak ada add-on
        return  : total harga (int)
        """
        total = item["harga"]

        if add_ons is not None:
            for add_on in add_ons:
                total = total + add_on["harga"]

        return total

    # ---------------------------------------------------------
    # B. Hitung limit budget harian
    # ---------------------------------------------------------
    def hitung_limit_harian(self, total_budget, total_pengeluaran,
                            tanggal_selesai, tanggal_sekarang=None):
        """
        total_budget      : uang makan total (contoh 300000)
        total_pengeluaran : uang yang sudah terpakai
        tanggal_selesai   : batas tanggal budget harus cukup, "2026-12-31"
        tanggal_sekarang  : kalau kosong, otomatis pakai tanggal hari ini
        return            : dictionary berisi hasil perhitungan
        """
        sisa_budget = total_budget - total_pengeluaran

        # ubah teks tanggal menjadi tanggal asli
        selesai = datetime.strptime(tanggal_selesai, "%Y-%m-%d").date()
        if tanggal_sekarang is None:
            sekarang = datetime.now().date()
        else:
            sekarang = datetime.strptime(tanggal_sekarang, "%Y-%m-%d").date()

        # +1 supaya hari ini ikut dihitung
        sisa_hari = (selesai - sekarang).days + 1
        if sisa_hari < 0:
            sisa_hari = 0

        # limit per hari
        if sisa_hari > 0 and sisa_budget > 0:
            limit_harian = sisa_budget // sisa_hari
        else:
            limit_harian = 0

        # status budget (batas 80% belum dikonfirmasi ke kelompok)
        if total_pengeluaran > total_budget:
            status = "Overbudget"
        elif total_pengeluaran >= 0.8 * total_budget:
            status = "Mendekati Limit"
        else:
            status = "Aman"

        hasil = {
            "total_budget": total_budget,
            "total_pengeluaran": total_pengeluaran,
            "sisa_budget": sisa_budget,
            "sisa_hari": sisa_hari,
            "limit_harian": limit_harian,
            "status": status,
        }
        return hasil

    # ---------------------------------------------------------
    # C. Filter dan sort menu
    # ---------------------------------------------------------
    def filter_dan_sort_menu(self, menu, lokasi=None, kategori=None,
                             favorit_saja=False, urutan="termurah"):
        """
        lokasi       : nama kantin, kalau None berarti semua kantin
        kategori     : kategori makanan, kalau None berarti semua kategori
        favorit_saja : True kalau hanya mau menu favorit
        urutan       : "termurah" atau "termahal"
        return       : list menu yang sudah difilter dan diurutkan
        """
        hasil = []

        for item in menu:
            if lokasi is not None and item["lokasi"] != lokasi:
                continue
            if kategori is not None and item["kategori"] != kategori:
                continue
            if favorit_saja and not item["favorit"]:
                continue
            hasil.append(item)

        # urutkan berdasarkan harga
        if urutan == "termahal":
            hasil.sort(key=lambda x: x["harga"], reverse=True)
        else:
            hasil.sort(key=lambda x: x["harga"])

        return hasil

    # ---------------------------------------------------------
    # D. Rekomendasi paket makan
    # ---------------------------------------------------------
    def rekomendasi_paket(self, menu, budget, maks_item=3, jumlah_hasil=3):
        """
        Mencari kombinasi menu yang totalnya tidak melebihi budget.
        Satu menu hanya boleh dipakai sekali dalam satu paket.

        menu         : list menu
        budget       : batas uang untuk satu paket
        maks_item    : paling banyak berapa menu dalam satu paket
        jumlah_hasil : berapa paket yang dikembalikan
        return       : list paket, contoh
            [{"nama_menu": ["Nasi Ayam", "Es Teh"], "total_harga": 20000}]
        """
        semua_paket = []

        # coba paket isi 1 menu, 2 menu, 3 menu, dst.
        for jumlah in range(1, maks_item + 1):
            for kombinasi in combinations(menu, jumlah):
                total = 0
                nama_nama = []
                for item in kombinasi:
                    total = total + item["harga"]
                    nama_nama.append(item["nama"])

                if total <= budget:
                    paket = {"nama_menu": nama_nama, "total_harga": total}
                    semua_paket.append(paket)

        # paket yang paling dekat dengan budget ditaruh paling atas
        semua_paket.sort(key=lambda p: p["total_harga"], reverse=True)

        return semua_paket[:jumlah_hasil]

    # ---------------------------------------------------------
    # E. Rekap pengeluaran harian
    # ---------------------------------------------------------
    def rekap_pengeluaran_harian(self, transaksi):
        """
        Menjumlahkan pengeluaran yang tanggalnya sama.

        transaksi : list, contoh [{"tanggal": "2026-12-08", "jumlah": 19000}]
        return    : dictionary, contoh {"2026-12-08": 34000, "2026-12-09": 15000}
        """
        rekap = {}

        for t in transaksi:
            tanggal = t["tanggal"]
            if tanggal in rekap:
                rekap[tanggal] = rekap[tanggal] + t["jumlah"]
            else:
                rekap[tanggal] = t["jumlah"]

        # urutkan berdasarkan tanggal
        rekap_urut = {}
        for tanggal in sorted(rekap):
            rekap_urut[tanggal] = rekap[tanggal]

        return rekap_urut


# -------------------------------------------------------------
# Contoh pemakaian (hanya jalan kalau file ini dijalankan langsung)
# -------------------------------------------------------------
if __name__ == "__main__":
    opt = MealOptimizer()

    menu = [
        {"nama": "Nasi Ayam", "harga": 15000, "lokasi": "Kantin Fasilkom",
         "kategori": "Makanan", "favorit": True},
        {"nama": "Mie Ayam", "harga": 13000, "lokasi": "Kantin Fasilkom",
         "kategori": "Makanan", "favorit": False},
        {"nama": "Es Teh", "harga": 5000, "lokasi": "Kantin Fasilkom",
         "kategori": "Minuman", "favorit": True},
        {"nama": "Roti Bakar", "harga": 10000, "lokasi": "Kantin Teknik",
         "kategori": "Makanan", "favorit": False},
    ]

    print("1. Harga item:")
    telur = {"nama": "Telur", "harga": 4000}
    print(opt.hitung_harga_item(menu[0], [telur]))

    print("\n2. Limit harian:")
    print(opt.hitung_limit_harian(300000, 60000, "2026-12-31", "2026-12-08"))

    print("\n3. Filter menu favorit, termahal dulu:")
    for m in opt.filter_dan_sort_menu(menu, favorit_saja=True, urutan="termahal"):
        print(m["nama"], m["harga"])

    print("\n4. Rekomendasi paket budget 25000:")
    for p in opt.rekomendasi_paket(menu, 25000):
        print(p["nama_menu"], p["total_harga"])

    print("\n5. Rekap harian:")
    transaksi = [
        {"tanggal": "2026-12-08", "jumlah": 19000},
        {"tanggal": "2026-12-08", "jumlah": 15000},
        {"tanggal": "2026-12-09", "jumlah": 13000},
    ]
    print(opt.rekap_pengeluaran_harian(transaksi))