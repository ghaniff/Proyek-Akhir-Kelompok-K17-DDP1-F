def minta_angka_non_negatif(pesan):
    while True:
        teks = input(pesan).strip()
        try:
            nilai = int(teks)
            if nilai < 0:
                print("Angka tidak boleh negatif. Coba lagi.")
                continue
            return nilai
        except ValueError:
            print("Input harus berupa angka bulat. Coba lagi.")

def main ():
    print("=== Pencatat Budget Makan ===")
    sisa_budget = minta_angka_non_negatif("Masukkan budget makan hari ini(Rp): ")
    riwayat_menu = []

    while sisa_budget > 0:
        print(f"\nSisa budget kamu saat ini: Rp{sisa_budget}")
        nama_menu = input("Masukkan nama menu (atau ketik 'selesai' untuk berhenti): ").strip()

        if nama_menu.lower() == "selesai":
            break

        if not nama_menu:
            print("Nama menu tidak boleh kosong.")
            continue 

        harga_menu = minta_angka_non_negatif("Masukkan harga menu (Rp): ")

        if harga_menu <= sisa_budget:
            sisa_budget -= harga_menu 
            riwayat_menu.append({"menu": nama_menu, "harga": harga_menu})
            print(f"Menu '{nama_menu}' tercatat! Sisa budget sekarang: Rp{sisa_budget}")
        else:
            print(f"Budget tidak cukup untuk '{nama_menu}' (harga Rp{harga_menu}, sisa Rp{sisa_budget}).")

    total_pengeluaran = sum(item["harga"] for item in riwayat_menu)
    print("\n=== Ringkasan Makan Hari Ini ===")
    if riwayat_menu:
        for idx, item in enumerate(riwayat_menu, start=1):
            print(f"{idx}. {item['menu']} - Rp{item['harga']}")

    else:
        print("Belum ada menu yang tercatat.")

    print(f"Total pengeluaran: Rp{total_pengeluaran}")
    print(f"Sisa budget akhir: Rp{sisa_budget}")

if __name__ == "__main__":
    main()