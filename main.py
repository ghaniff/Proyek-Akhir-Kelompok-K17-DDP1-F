sisa_budget = int(input("Masukkan sisa budget makan hari ini (Rp): "))
harga_menu = int(input("Masukkan harga menu yang dipilih (Rp): "))

if harga_menu <= sisa_budget:
    sisa_budget -= harga_menu
    print(f"Menu tercatat! Sisa budget kamu sekarang: Rp{sisa_budget}")
else:
    print("Budget tidak cukup untuk memilih menu ini.")
