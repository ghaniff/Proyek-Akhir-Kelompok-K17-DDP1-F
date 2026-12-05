from datetime import date
import streamlit as st


def _format_rupiah(nominal: float | int) -> str:
    """Format angka menjadi format Rupiah sederhana, contoh: Rp 150.000."""
    try:
        nilai = int(round(float(nominal)))
    except (TypeError, ValueError):
        nilai = 0
    return f"Rp {nilai:,}".replace(",", ".")


def render_budget_panel(budget_data: dict, info_limit: dict) -> dict | None:
    """
    Menampilkan panel ringkasan budget (4 metrik + status limit) dan form pengaturan budget.
    Mengembalikan dict berisi pengaturan baru jika form disimpan, atau None jika tidak disubmit.
    """
    budget_data = budget_data or {}
    info_limit = info_limit or {}

    total_budget = budget_data.get("total_budget", 0)
    sisa_budget = info_limit.get("sisa_budget", total_budget)
    sisa_hari = info_limit.get("sisa_hari", 0)
    limit_hari_ini = info_limit.get("limit_hari_ini", 0)
    status_limit = info_limit.get("status", "Aman")

    st.subheader("Ringkasan Budget & Limit Harian")

    # 4 kartu metrik berdampingan
    col1, col2, col3, col4 = st.columns(4)
    with col1:
        st.metric(label="Total Budget", value=_format_rupiah(total_budget))
    with col2:
        st.metric(label="Sisa Budget", value=_format_rupiah(sisa_budget))
    with col3:
        st.metric(label="Sisa Hari", value=f"{sisa_hari} hari")
    with col4:
        st.metric(label="Limit Hari Ini", value=_format_rupiah(limit_hari_ini))

    # Indikator status limit
    status_lower = str(status_limit).strip().lower()
    if "over" in status_lower:
        st.error(f"Status Budget: {status_limit}")
    elif "mendekati" in status_lower or "warning" in status_lower:
        st.warning(f"Status Budget: {status_limit}")
    else:
        st.success(f"Status Budget: {status_limit}")

    # Form expander untuk mengubah pengaturan budget & rentang tanggal
    tgl_mulai_awal = budget_data.get("tgl_mulai", date.today())
    tgl_selesai_awal = budget_data.get("tgl_selesai", date.today())

    with st.expander("Atur Ulang Budget & Periode Tanggal"):
        with st.form(key="form_pengaturan_budget"):
            input_total_budget = st.number_input(
                "Total Budget (Rp)",
                min_value=0,
                step=5000,
                value=int(total_budget) if str(total_budget).isdigit() or isinstance(total_budget, (int, float)) else 0,
            )
            col_tgl1, col_tgl2 = st.columns(2)
            with col_tgl1:
                input_tgl_mulai = st.date_input("Tanggal Mulai", value=tgl_mulai_awal)
            with col_tgl2:
                input_tgl_selesai = st.date_input("Tanggal Selesai", value=tgl_selesai_awal)

            submitted = st.form_submit_button("Simpan Pengaturan Budget")
            if submitted:
                return {
                    "total_budget": input_total_budget,
                    "tgl_mulai": input_tgl_mulai,
                    "tgl_selesai": input_tgl_selesai,
                }

    return None

def render_menu_catalog(
    menu_items: list[dict],
    addons: list[dict] | None = None,
) -> dict | None:
    """
    Menampilkan katalog menu dengan filter lokasi, kategori, favorit,
    urutan sortir, serta opsi add-ons dan tombol tambah ke pilihan.
    Mengembalikan dict berisi item terpilih dan add-ons saat tombol diklik, atau None.
    """
    items = menu_items or []
    addon_list = addons or []

    st.subheader("Katalog Menu Kantin")

    if not items:
        st.info("Belum ada data menu yang tersedia untuk ditampilkan.")
        return None

    lokasi_opsi = ["Semua"] + sorted(
        {str(item.get("lokasi", "")).strip() for item in items if item.get("lokasi")}
    )
    kategori_opsi = ["Semua"] + sorted(
        {str(item.get("kategori", "")).strip() for item in items if item.get("kategori")}
    )

    col_f1, col_f2, col_f3, col_sort = st.columns([2, 2, 1.5, 2])
    with col_f1:
        selected_lokasi = st.selectbox("Lokasi Kantin", options=lokasi_opsi, key="filter_lokasi")
    with col_f2:
        selected_kategori = st.selectbox("Kategori Menu", options=kategori_opsi, key="filter_kategori")
    with col_f3:
        st.write("")
        st.write("")
        hanya_favorit = st.checkbox("Hanya Favorit", value=False, key="filter_favorit")
    with col_sort:
        sort_by = st.selectbox(
            "Urutkan Berdasarkan",
            options=[
                "Default",
                "Harga: Termurah ke Termahal",
                "Harga: Termahal ke Termurah",
                "Nama (A-Z)",
            ],
            key="sort_menu",
        )

    filtered = []
    for item in items:
        lokasi_item = str(item.get("lokasi", "")).strip()
        kategori_item = str(item.get("kategori", "")).strip()
        is_fav = bool(item.get("is_favorite", item.get("favorit", False)))

        if selected_lokasi != "Semua" and lokasi_item != selected_lokasi:
            continue
        if selected_kategori != "Semua" and kategori_item != selected_kategori:
            continue
        if hanya_favorit and not is_fav:
            continue
        filtered.append(item)

    def _harga_aman(m: dict) -> float:
        try:
            return float(m.get("harga", 0))
        except (TypeError, ValueError):
            return 0.0

    if sort_by == "Harga: Termurah ke Termahal":
        filtered.sort(key=_harga_aman)
    elif sort_by == "Harga: Termahal ke Termurah":
        filtered.sort(key=_harga_aman, reverse=True)
    elif sort_by == "Nama (A-Z)":
        filtered.sort(key=lambda m: str(m.get("nama", "")).lower())

    if not filtered:
        st.warning("Tidak ada menu yang cocok dengan filter yang dipilih.")
        return None

    opsi_menu_labels = []
    label_to_item = {}
    for idx, item in enumerate(filtered):
        nama = str(item.get("nama", "Menu Tanpa Nama"))
        lokasi = str(item.get("lokasi", "-"))
        kategori = str(item.get("kategori", "-"))
        harga = _harga_aman(item)
        fav_tag = " ★" if bool(item.get("is_favorite", item.get("favorit", False))) else ""
        label = f"{nama}{fav_tag} — {_format_rupiah(harga)} ({lokasi} | {kategori}) [#{idx + 1}]"
        opsi_menu_labels.append(label)
        label_to_item[label] = item

    pilihan_label = st.selectbox("Pilih Menu", options=opsi_menu_labels, key="pilih_menu_katalog")
    menu_terpilih = label_to_item[pilihan_label]

    addons_terpilih = []
    total_addons = 0.0
    if addon_list:
        st.markdown("**Tambahan (Add-ons):**")
        addon_cols = st.columns(min(3, len(addon_list)))
        for i, addon in enumerate(addon_list):
            nama_addon = str(addon.get("nama", f"Add-on {i + 1}"))
            harga_addon = 0.0
            try:
                harga_addon = float(addon.get("harga", 0))
            except (TypeError, ValueError):
                harga_addon = 0.0

            with addon_cols[i % len(addon_cols)]:
                dicentang = st.checkbox(
                    f"{nama_addon} (+{_format_rupiah(harga_addon)})",
                    value=False,
                    key=f"addon_{i}_{nama_addon}",
                )
                if dicentang:
                    addons_terpilih.append(addon)
                    total_addons += harga_addon

    total_estimasi = _harga_aman(menu_terpilih) + total_addons
    st.caption(f"Estimasi total item ini: **{_format_rupiah(total_estimasi)}**")

    if st.button("Tambah ke Pilihan", type="primary", key="btn_tambah_menu"):
        return {
            "menu": menu_terpilih,
            "addons": addons_terpilih,
            "total_harga": total_estimasi,
        }

    return None