"""
logic/optimizer.py
Core logic untuk Canteen Budget & Meal Optimizer (Member 1)

Format data (sesuai prompt kelompok):

menu (satu item di data/menus.json):
    {"id": 1, "nama": "Nasi Ayam", "tempat": "Warung A",
     "lokasi": "Kantin Fasilkom", "kategori": "Makanan Berat",
     "harga_dasar": 15000,
     "addons": [{"nama": "Telur", "harga": 4000}],
     "favorit": True}

pengeluaran (expense):
    {"tanggal": "2026-12-08", "total_harga": 19000, ...}
    tanggal memakai format "TAHUN-BULAN-TANGGAL"
"""

import random
from datetime import date, datetime
from itertools import combinations


class MealOptimizer:

    # ---------------------------------------------------------
    # A. Hitung harga menu + add-ons yang dipilih
    # ---------------------------------------------------------
    def hitung_harga_item(self, menu, selected_addons=None):
        """
        menu            : dictionary menu
        selected_addons : list NAMA add-on yang dipilih, contoh ["Telur"]
                          kalau kosong (None), harga = harga dasar saja
        return          : total harga (int)
        """
        total = menu["harga_dasar"]

        if selected_addons is None:
            return total

        daftar_addons = menu.get("addons", [])
        for nama_pilihan in selected_addons:
            for addon in daftar_addons:
                if addon["nama"] == nama_pilihan:
                    total = total + addon["harga"]

        return total

    # ---------------------------------------------------------
    # B. Hitung limit budget harian
    # ---------------------------------------------------------
    def hitung_limit_harian(self, total_budget, total_terpakai,
                            tgl_mulai, tgl_selesai, tgl_sekarang=None):
        """
        total_budget   : total uang makan
        total_terpakai : uang yang sudah dipakai
        tgl_mulai      : "YYYY-MM-DD" (belum dipakai di hitungan,
                         karena prompt menghitung dari hari ini)
        tgl_selesai    : "YYYY-MM-DD"
        tgl_sekarang   : "YYYY-MM-DD", kosong = pakai tanggal hari ini
                         (dipakai supaya gampang dites)
        return         : dictionary hasil hitungan
        """
        sisa_budget = total_budget - total_terpakai

        # ubah teks tanggal menjadi tanggal asli
        selesai = datetime.strptime(tgl_selesai, "%Y-%m-%d").date()
        if tgl_sekarang is None:
            hari_ini = date.today()
        else:
            hari_ini = datetime.strptime(tgl_sekarang, "%Y-%m-%d").date()

        # +1 supaya hari ini ikut dihitung, minimal 1 hari
        sisa_hari = (selesai - hari_ini).days + 1
        if sisa_hari < 1:
            sisa_hari = 1

        # limit per hari (kalau budget habis, limit = 0)
        if sisa_budget > 0:
            limit_harian = sisa_budget // sisa_hari
        else:
            limit_harian = 0

        # status budget
        if total_budget > 0 and sisa_budget >= 0.5 * total_budget:
            status = "Aman"
        elif total_budget > 0 and sisa_budget >= 0.2 * total_budget:
            status = "Mendekati Limit"
        else:
            status = "Overbudget"

        hasil = {
            "total_budget": total_budget,
            "total_terpakai": total_terpakai,
            "sisa_budget": sisa_budget,
            "sisa_hari": sisa_hari,
            "limit_harian": limit_harian,
            "status": status,
        }
        return hasil

    # ---------------------------------------------------------
    # C. Filter dan sort menu
    # ---------------------------------------------------------
    def filter_dan_sort_menu(self, menus, lokasi="Semua", kategori="Semua",
                             mode_favorit="Semua", sort_by="harga_asc",
                             kategori_list=None):
        """
        lokasi        : "Semua", "Kantin Fasilkom", atau lokasi spesifik
        kategori      : "Semua", "Makanan Berat", "Makanan Ringan", "Minuman"
        kategori_list : list kategori (opsional, diprioritaskan jika diisi)
        mode_favorit  : "Semua", "Favorit", "Favorit Saja", "Prioritas Favorit", atau "Non-Favorit"
        sort_by       : "harga_asc", "harga_desc", atau "nama_asc"
        return        : list menu yang sudah difilter dan diurutkan
        """
        if not menus:
            return []

        kategori_set = {k for k in (kategori_list or []) if k}

        hasil = []
        for menu in menus:
            if not isinstance(menu, dict):
                continue
            if lokasi and lokasi != "Semua" and menu.get("lokasi") != lokasi:
                continue
            if kategori_set:
                if menu.get("kategori") not in kategori_set:
                    continue
            elif kategori and kategori != "Semua" and menu.get("kategori") != kategori:
                continue

            is_fav = bool(menu.get("favorit", False))
            if mode_favorit in ("Favorit", "Favorit Saja") and not is_fav:
                continue
            if mode_favorit == "Non-Favorit" and is_fav:
                continue
            hasil.append(menu)

        if sort_by == "harga_desc":
            hasil.sort(key=lambda m: int(m.get("harga_dasar", 0)), reverse=True)
        elif sort_by == "nama_asc":
            hasil.sort(key=lambda m: str(m.get("nama", "")).lower())
        else:
            hasil.sort(key=lambda m: int(m.get("harga_dasar", 0)))

        if mode_favorit == "Prioritas Favorit":
            hasil.sort(key=lambda m: not bool(m.get("favorit", False)))

        return hasil

    # ---------------------------------------------------------
    # D. Rekomendasi paket makan
    # ---------------------------------------------------------
    def rekomendasi_paket(self, menus, limit_harian, jumlah_item=2,
                          lokasi="Semua", kategori_list=None,
                          mode_favorit="Semua", acak_variasi=False,
                          seed=None, utamakan_belum_dicoba=False,
                          menu_sudah_dicoba=None):
        """
        Mencari kombinasi menu (jumlahnya = jumlah_item) yang total
        harga_dasar-nya tidak lebih dari limit_harian.

        kategori_list         : list kategori yang boleh dipakai, contoh
                                ["Makanan Berat", "Minuman"]. Kosong = semua kategori.
        acak_variasi          : jika True, ambil 3 paket acak dari top-pool terbaik.
        seed                  : seed integer untuk menjaga hasil acak tetap stabil.
        utamakan_belum_dicoba : jika True, prioritaskan paket berisi menu yang belum ada
                                di menu_sudah_dicoba.
        menu_sudah_dicoba     : iterable/set ID menu yang sudah pernah dibeli.
        return                : maksimal 3 paket.
                                Contoh: [{"items": [menu1, menu2], "total_harga": 20000}]
        """
        # kasus khusus: tidak ada yang bisa direkomendasikan
        if not menus or limit_harian <= 0:
            return []

        # 1. saring kandidat dengan lokasi dan favorit
        kandidat = self.filter_dan_sort_menu(
            menus, lokasi=lokasi, mode_favorit=mode_favorit
        )

        # 2. saring lagi berdasarkan daftar kategori
        if kategori_list:
            kandidat_baru = []
            for menu in kandidat:
                if menu["kategori"] in kategori_list:
                    kandidat_baru.append(menu)
            kandidat = kandidat_baru

        # menu kurang dari jumlah_item, tidak bisa membuat paket
        if jumlah_item < 1 or len(kandidat) < jumlah_item:
            return []

        tried_ids = {str(mid) for mid in (menu_sudah_dicoba or []) if mid}

        # 3. coba semua kombinasi, simpan yang tidak melebihi limit
        semua_paket = []
        for kombinasi in combinations(kandidat, jumlah_item):
            total = sum(int(menu.get("harga_dasar", 0)) for menu in kombinasi)
            if total <= limit_harian:
                belum_dicoba_count = (
                    sum(1 for menu in kombinasi if str(menu.get("id", "")) not in tried_ids)
                    if utamakan_belum_dicoba and tried_ids
                    else 0
                )
                paket = {
                    "items": list(kombinasi),
                    "total_harga": total,
                    "_skor": (belum_dicoba_count, total),
                }
                semua_paket.append(paket)

        if not semua_paket:
            return []

        # 4. urutkan berdasarkan (jumlah menu belum dicoba, total_harga paling dekat limit)
        semua_paket.sort(key=lambda p: p["_skor"], reverse=True)
        for paket in semua_paket:
            paket.pop("_skor", None)

        if acak_variasi and len(semua_paket) > 1:
            pool = semua_paket[: min(len(semua_paket), 15)]
            rng = random.Random(seed)
            return rng.sample(pool, min(3, len(pool)))

        return semua_paket[:3]

    # ---------------------------------------------------------
    # E. Rekap pengeluaran harian
    # ---------------------------------------------------------
    def rekap_pengeluaran_harian(self, expenses):
        """
        Menjumlahkan total_harga untuk tanggal yang sama.

        expenses : list, contoh [{"tanggal": "2026-12-08", "total_harga": 19000}]
        return   : dictionary urut dari tanggal terlama,
                   contoh {"2026-12-08": 34000, "2026-12-09": 13000}
        """
        if not expenses:
            return {}

        rekap = {}
        for e in expenses:
            tanggal = e["tanggal"]
            if tanggal in rekap:
                rekap[tanggal] = rekap[tanggal] + e["total_harga"]
            else:
                rekap[tanggal] = e["total_harga"]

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

    menus = [
        {"id": 1, "nama": "Nasi Ayam", "tempat": "Warung A",
         "lokasi": "Kantin Fasilkom", "kategori": "Makanan Berat",
         "harga_dasar": 15000, "favorit": True,
         "addons": [{"nama": "Telur", "harga": 4000}]},
        {"id": 2, "nama": "Es Teh", "tempat": "Warung B",
         "lokasi": "Kantin Fasilkom", "kategori": "Minuman",
         "harga_dasar": 5000, "favorit": True, "addons": []},
        {"id": 3, "nama": "Roti Bakar", "tempat": "Warung C",
         "lokasi": "Luar Fasilkom", "kategori": "Makanan Ringan",
         "harga_dasar": 10000, "favorit": False, "addons": []},
    ]

    print("1. Harga Nasi Ayam + Telur:")
    print(opt.hitung_harga_item(menus[0], ["Telur"]))

    print("\n2. Limit harian:")
    print(opt.hitung_limit_harian(300000, 60000, "2026-12-01",
                                  "2026-12-31", "2026-12-08"))

    print("\n3. Menu favorit termahal dulu:")
    for m in opt.filter_dan_sort_menu(menus, mode_favorit="Favorit",
                                      sort_by="harga_desc"):
        print(m["nama"], m["harga_dasar"])

    print("\n4. Rekomendasi paket limit 25000:")
    for p in opt.rekomendasi_paket(menus, 25000):
        nama_nama = [m["nama"] for m in p["items"]]
        print(nama_nama, p["total_harga"])

    print("\n5. Rekap harian:")
    expenses = [
        {"tanggal": "2026-12-08", "total_harga": 19000},
        {"tanggal": "2026-12-08", "total_harga": 15000},
        {"tanggal": "2026-12-09", "total_harga": 13000},
    ]
    print(opt.rekap_pengeluaran_harian(expenses))
