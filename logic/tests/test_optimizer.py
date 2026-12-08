
import unittest
from logic.optimizer import MealOptimizer


class TestMealOptimizer(unittest.TestCase):

    def setUp(self):
        self.optimizer = MealOptimizer()

        self.menus = [
            {
                "id": 1,
                "nama": "Nasi Ayam",
                "lokasi": "Kantin Fasilkom",
                "kategori": "Makanan Berat",
                "harga_dasar": 15000,
                "favorit": True,
                "addons": [{"nama": "Telur", "harga": 4000}]
            },
            {
                "id": 2,
                "nama": "Es Teh",
                "lokasi": "Kantin Fasilkom",
                "kategori": "Minuman",
                "harga_dasar": 5000,
                "favorit": True,
                "addons": []
            },
            {
                "id": 3,
                "nama": "Roti Bakar",
                "lokasi": "Luar Fasilkom",
                "kategori": "Makanan Ringan",
                "harga_dasar": 10000,
                "favorit": False,
                "addons": []
            }
        ]

    def test_hitung_harga_item(self):
        hasil = self.optimizer.hitung_harga_item(
            self.menus[0], ["Telur"]
        )
        self.assertEqual(hasil, 19000)

    def test_hitung_limit_harian(self):
        hasil = self.optimizer.hitung_limit_harian(
            300000, 60000,
            "2026-12-01", "2026-12-31",
            "2026-12-08"
        )
        self.assertEqual(hasil["sisa_budget"], 240000)
        self.assertEqual(hasil["sisa_hari"], 24)
        self.assertEqual(hasil["limit_harian"], 10000)

    def test_filter_lokasi(self):
        hasil = self.optimizer.filter_dan_sort_menu(
            self.menus, lokasi="Kantin Fasilkom"
        )
        self.assertEqual(len(hasil), 2)

    def test_filter_favorit(self):
        hasil = self.optimizer.filter_dan_sort_menu(
            self.menus, mode_favorit="Favorit"
        )
        self.assertEqual(len(hasil), 2)

    def test_rekomendasi_paket(self):
        hasil = self.optimizer.rekomendasi_paket(
            self.menus, 20000, jumlah_item=2
        )
        self.assertEqual(len(hasil), 2)
        self.assertLessEqual(hasil[0]["total_harga"], 20000)

    def test_rekap_pengeluaran_harian(self):
        expenses = [
            {"tanggal": "2026-12-08", "total_harga": 19000},
            {"tanggal": "2026-12-08", "total_harga": 15000},
            {"tanggal": "2026-12-09", "total_harga": 13000}
        ]

        hasil = self.optimizer.rekap_pengeluaran_harian(expenses)

        self.assertEqual(hasil["2026-12-08"], 34000)
        self.assertEqual(hasil["2026-12-09"], 13000)

    def test_menu_kosong(self):
        hasil = self.optimizer.filter_dan_sort_menu([])
        self.assertEqual(hasil, [])


if __name__ == "__main__":
    unittest.main()
