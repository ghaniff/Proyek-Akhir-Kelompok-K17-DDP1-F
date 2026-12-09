from datetime import date, timedelta
import streamlit as st


def _format_rupiah(nominal: float | int) -> str:
    """Format angka menjadi format Rupiah sederhana, contoh: Rp 150.000."""
    try:
        nilai = int(round(float(nominal)))
    except (TypeError, ValueError):
        nilai = 0
    return f"Rp {nilai:,}".replace(",", ".")


def render_budget_panel(
    budget_data: dict,
    info_limit: dict,
    show_form: bool = True,
) -> dict | None:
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

    if not show_form:
        return None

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

def render_selected_meal_panel(
    selected_items: list[dict],
    info_limit: dict | None = None,
) -> dict | None:
    """
    Menampilkan daftar pilihan menu & add-ons yang sudah ditambahkan,
    total biaya pilihan, perbandingan terhadap limit/sisa budget,
    serta aksi hapus item atau simpan sebagai pengeluaran harian.
    """
    st.subheader("Daftar Pilihan Makan & Catat Pengeluaran")

    items = selected_items or []
    limit_info = info_limit or {}

    if not items:
        st.info("Belum ada menu yang ditambahkan ke daftar pilihan.")
        return None

    total_pilihan = 0.0
    for idx, entry in enumerate(items):
        menu = entry.get("menu", {}) if isinstance(entry.get("menu"), dict) else entry
        addons = entry.get("addons", []) if isinstance(entry.get("addons"), list) else []

        nama_menu = str(menu.get("nama", f"Item {idx + 1}"))
        lokasi_menu = str(menu.get("lokasi", "-"))
        try:
            harga_dasar = float(menu.get("harga", 0))
        except (TypeError, ValueError):
            harga_dasar = 0.0

        total_addon_item = 0.0
        nama_addons = []
        for ad in addons:
            nama_addons.append(str(ad.get("nama", "Add-on")))
            try:
                total_addon_item += float(ad.get("harga", 0))
            except (TypeError, ValueError):
                pass

        try:
            subtotal_item = (
                float(entry["total_harga"])
                if "total_harga" in entry and entry["total_harga"] is not None
                else harga_dasar + total_addon_item
            )
        except (TypeError, ValueError):
            subtotal_item = harga_dasar + total_addon_item

        total_pilihan += subtotal_item

        col_info, col_harga, col_aksi = st.columns([5, 2.5, 1.5])
        with col_info:
            addon_teks = f" + {', '.join(nama_addons)}" if nama_addons else ""
            st.markdown(f"**{idx + 1}. {nama_menu}**{addon_teks}  \n`{lokasi_menu}`")
        with col_harga:
            st.markdown(f"**{_format_rupiah(subtotal_item)}**")
        with col_aksi:
            if st.button("Hapus", key=f"btn_hapus_pilihan_{idx}"):
                return {
                    "action": "remove",
                    "index": idx,
                    "item": entry,
                }

    st.divider()

    # Bandingkan total pilihan dengan limit harian / sisa budget jika tersedia
    try:
        limit_hari_ini = float(limit_info.get("limit_hari_ini", 0))
    except (TypeError, ValueError):
        limit_hari_ini = 0.0

    try:
        sisa_budget = float(limit_info.get("sisa_budget", 0))
    except (TypeError, ValueError):
        sisa_budget = 0.0

    col_tot1, col_tot2 = st.columns(2)
    with col_tot1:
        st.metric("Total Pilihan Saat Ini", _format_rupiah(total_pilihan))
    with col_tot2:
        if limit_hari_ini > 0:
            sisa_setelah_makan = limit_hari_ini - total_pilihan
            st.metric(
                "Estimasi Sisa Limit Hari Ini",
                _format_rupiah(sisa_setelah_makan),
                delta=_format_rupiah(-total_pilihan),
            )
        elif sisa_budget > 0:
            st.metric("Sisa Budget Tersedia", _format_rupiah(sisa_budget))

    if limit_hari_ini > 0 and total_pilihan > limit_hari_ini:
        st.warning(
            f"Total pilihan ({_format_rupiah(total_pilihan)}) melebihi limit harian ({_format_rupiah(limit_hari_ini)})."
        )

    col_btn1, col_btn2 = st.columns([2, 1])
    with col_btn1:
        if st.button("Simpan ke Pengeluaran", type="primary", key="btn_simpan_pengeluaran"):
            return {
                "action": "save_expenses",
                "items": items,
                "total_pengeluaran": total_pilihan,
            }
    with col_btn2:
        if st.button("Kosongkan Daftar", key="btn_clear_pilihan"):
            return {
                "action": "clear",
            }

    return None

def render_form_tambah_menu() -> dict | None:
    """
    Menampilkan form untuk menambah menu baru (Kantin Fasilkom atau Luar Fasilkom)
    beserta parsing teks add-ons dinamis menjadi list[dict].
    """
    st.subheader("Tambah Menu Baru")

    with st.form("form_tambah_menu", clear_on_submit=True):
        nama = st.text_input("Nama Menu", placeholder="Contoh: Nasi Goreng Spesial")
        tempat = st.text_input("Nama Stan / Warung (dan Nama Kantin jika di Luar Kantin Fasilkom)", placeholder="Contoh: Warung Bu Ani")

        col_lok, col_kat = st.columns(2)
        with col_lok:
            lokasi = st.selectbox(
                "Lokasi",
                ["Kantin Fasilkom", "Luar Fasilkom"],
                key="tambah_menu_lokasi",
            )
        with col_kat:
            kategori = st.selectbox(
                "Kategori",
                ["Makanan Berat", "Makanan Ringan", "Minuman"],
                key="tambah_menu_kategori",
            )

        harga_dasar = st.number_input(
            "Harga Dasar (Rp)",
            min_value=0,
            step=1000,
            value=10000,
            key="tambah_menu_harga_dasar",
        )

        addons_teks = st.text_input(
            "Opsi Add-ons (opsional)",
            placeholder="Contoh: Tambah Telur: 4000, Ekstra Nasi: 3000",
            key="tambah_menu_addons_teks",
        )

        submitted = st.form_submit_button("Simpan Menu Baru", type="primary")

    if not submitted:
        return None

    nama_bersih = nama.strip()
    tempat_bersih = tempat.strip()
    if not nama_bersih or not tempat_bersih:
        st.warning("Nama menu dan nama stan/warung wajib diisi.")
        return None

    addons_list: list[dict] = []
    if addons_teks.strip():
        for potongan in addons_teks.split(","):
            bagian = potongan.strip()
            if not bagian or ":" not in bagian:
                continue
            nama_addon, harga_teks = bagian.split(":", 1)
            nama_addon_bersih = nama_addon.strip()
            harga_angka = "".join(ch for ch in harga_teks if ch.isdigit())
            if nama_addon_bersih and harga_angka:
                addons_list.append(
                    {
                        "nama": nama_addon_bersih,
                        "harga": int(harga_angka),
                    }
                )

    return {
        "nama": nama_bersih,
        "tempat": tempat_bersih,
        "lokasi": lokasi,
        "kategori": kategori,
        "harga_dasar": int(harga_dasar),
        "add-ons": addons_list,
        "favorit": False,
    }

def render_rekomendasi_panel(limit_harian: int) -> dict:
    """
    Menampilkan kontrol filter rekomendasi paket makan berdasarkan sisa limit harian
    dan mengembalikan dictionary parameter filter yang dipilih pengguna.
    """
    st.subheader("Rekomendasi Paket Makan")
    st.caption(f"Sisa limit harian saat ini: **{_format_rupiah(limit_harian)}**")

    col1, col2, col3, col4 = st.columns([1.5, 2, 1.5, 1.5])
    with col1:
        lokasi = st.selectbox(
            "Lokasi",
            options=["Semua", "Kantin Fasilkom", "Luar Fasilkom"],
            key="rekom_lokasi",
        )
    with col2:
        kategori_list = st.multiselect(
            "Kategori Menu",
            options=["Makanan Berat", "Makanan Ringan", "Minuman"],
            default=[],
            key="rekom_kategori",
        )
    with col3:
        mode_favorit = st.selectbox(
            "Mode Favorit",
            options=["Semua", "Favorit", "Non-Favorit"],
            key="rekom_favorit",
        )
    with col4:
        jumlah_item = st.slider(
            "Jumlah Item",
            min_value=1,
            max_value=3,
            value=2,
            key="rekom_jumlah_item",
        )

    return {
        "limit_harian": int(limit_harian),
        "lokasi": lokasi,
        "kategori_list": kategori_list,
        "mode_favorit": mode_favorit,
        "jumlah_item": int(jumlah_item),
    }


def render_hasil_rekomendasi(paket_list: list[dict]) -> dict | None:
    """
    Menampilkan maksimal 3 kolom kartu paket rekomendasi lengkap dengan rincian menu,
    total harga, dan tombol 'Pilih & Catat Paket Ini'.
    """
    if not paket_list:
        st.info("Belum ada kombinasi paket yang sesuai dengan filter dan sisa limit harian.")
        return None

    tampil_paket = paket_list[:3]
    cols = st.columns(len(tampil_paket))

    for idx, (col, paket) in enumerate(zip(cols, tampil_paket), start=1):
        items = paket.get("items", []) if isinstance(paket.get("items"), list) else []
        try:
            total_harga = int(round(float(paket.get("total_harga", 0))))
        except (TypeError, ValueError):
            total_harga = 0

        with col:
            with st.container(border=True):
                judul = f"Paket #{idx}" + (" ★ Optimal" if idx == 1 else "")
                st.markdown(f"#### {judul}")
                st.metric("Total Harga Paket", _format_rupiah(total_harga))
                st.divider()

                for item in items:
                    nama_item = str(item.get("nama", "Menu"))
                    tempat_item = str(item.get("tempat", "-"))
                    lokasi_item = str(item.get("lokasi", "-"))
                    kategori_item = str(item.get("kategori", "-"))
                    harga_item = item.get("harga_dasar", item.get("harga", 0))
                    fav_mark = "★ " if bool(item.get("favorit", item.get("is_favorite", False))) else ""

                    st.markdown(f"**{fav_mark}{nama_item}**")
                    st.caption(
                        f"{tempat_item} • {lokasi_item} ({kategori_item}) — {_format_rupiah(harga_item)}"
                    )

                if st.button(
                    "Pilih & Catat Paket Ini",
                    key=f"btn_pilih_paket_{idx}",
                    type="primary" if idx == 1 else "secondary",
                    use_container_width=True,
                ):
                    return {
                        "action": "select_package",
                        "package_index": idx - 1,
                        "paket": paket,
                        "items": items,
                        "total_harga": total_harga,
                    }

    return None

import pandas as pd


def render_riwayat_dan_grafik(
    expenses: list[dict],
    rekap_harian: dict,
    limit_harian: int,
) -> dict | None:
    """
    Menampilkan:
    1) Form cepat catat pengeluaran manual
    2) Grafik batang pengeluaran harian (pandas.DataFrame + st.bar_chart)
    3) Daftar riwayat transaksi lengkap dengan tombol hapus per transaksi
    """
    st.subheader("Catat Pengeluaran Manual")
    with st.form("form_pengeluaran_manual_cepat", clear_on_submit=True):
        col1, col2 = st.columns(2)
        with col1:
            nama_manual = st.text_input(
                "Nama Pengeluaran",
                placeholder="Contoh: Es Kopi Susu / Jajan Sore",
                key="riwayat_manual_nama",
            )
            lokasi_manual = st.selectbox(
                "Lokasi",
                options=["Kantin Fasilkom", "Luar Fasilkom"],
                key="riwayat_manual_lokasi",
            )
        with col2:
            kategori_manual = st.selectbox(
                "Kategori",
                options=["Makanan Berat", "Makanan Ringan", "Minuman"],
                key="riwayat_manual_kategori",
            )
            harga_manual = st.number_input(
                "Harga (Rp)",
                min_value=0,
                step=1000,
                value=10000,
                key="riwayat_manual_harga",
            )

        submit_manual = st.form_submit_button("Simpan Pengeluaran", type="primary")

    if submit_manual:
        nama_bersih = nama_manual.strip()
        if not nama_bersih:
            st.warning("Nama pengeluaran wajib diisi.")
        else:
            return {
                "action": "add_manual_expense",
                "nama": nama_bersih,
                "lokasi": lokasi_manual,
                "kategori": kategori_manual,
                "total_harga": int(harga_manual),
            }

    st.divider()
    st.subheader("Grafik Pengeluaran Harian")
    st.info(f"Batas aman pengeluaran harian saat ini: **{_format_rupiah(limit_harian)}**")

    if rekap_harian:
        df_harian = pd.DataFrame(
            [
                {"Tanggal": str(tgl), "Total Pengeluaran (Rp)": int(total)}
                for tgl, total in sorted(rekap_harian.items())
            ]
        ).set_index("Tanggal")
        st.bar_chart(df_harian)
    else:
        st.caption("Belum ada data pengeluaran harian untuk ditampilkan pada grafik.")

    st.divider()
    st.subheader("Riwayat Transaksi")

    if not expenses:
        st.info("Belum ada riwayat transaksi yang tercatat.")
        return None

    for idx, exp in enumerate(reversed(expenses)):
        exp_id = str(exp.get("id") or f"exp_{idx}")
        nama_exp = str(exp.get("nama", "Pengeluaran"))
        tanggal_exp = str(exp.get("tanggal", "-"))
        lokasi_exp = str(exp.get("lokasi", "-"))
        kategori_exp = str(exp.get("kategori", "-"))
        nominal_exp = exp.get("total_harga", exp.get("harga", 0))

        with st.container(border=True):
            col_info, col_nominal, col_hapus = st.columns([4, 1.5, 1])
            with col_info:
                st.markdown(f"**{nama_exp}**")
                st.caption(f"{tanggal_exp} • {lokasi_exp} • {kategori_exp}")
            with col_nominal:
                st.metric("Total", _format_rupiah(nominal_exp))
            with col_hapus:
                if st.button(
                    "Hapus",
                    key=f"btn_del_exp_{exp_id}_{idx}",
                    use_container_width=True,
                ):
                    return {
                        "action": "delete_expense",
                        "expense_id": exp_id,
                    }

    return None

# ==============================================================================
# ADAPTER KOMPATIBILITAS DENGAN app.py (MEMBER 3)
# ==============================================================================

def render_header(budget_data: dict) -> None:
    """Merender header aplikasi yang dipanggil oleh app.py."""
    st.title("🍽️ MAKAPANI?")
    data = budget_data or {}
    tgl_mulai = data.get("tgl_mulai")
    tgl_selesai = data.get("tgl_selesai")
    if tgl_mulai and tgl_selesai:
        st.caption(
            f"Makan Apa Hari Ini? Asisten pengatur budget makan dan rekomendasi menu Kantin Fasilkom • "
            f"Periode: **{tgl_mulai} s.d. {tgl_selesai}**"
        )
    else:
        st.caption("Asisten pengatur budget makan dan rekomendasi menu Kantin Fasilkom")


def render_budget_summary(ringkasan: dict) -> None:
    """Menjembatani struktur ringkasan budget app.py ke tampilan 4 metrik UI."""
    budget_data = {
        "total_budget": ringkasan.get("budget_periode", 0),
    }
    persen = float(ringkasan.get("persentase_terpakai", 0.0))
    status = ringkasan.get("status")
    if not status:
        if ringkasan.get("sisa_periode", 0) < 0 or persen >= 0.8:
            status = "Overbudget" if ringkasan.get("sisa_periode", 0) < 0 else "Mendekati Limit"
        elif persen >= 0.5:
            status = "Mendekati Limit"
        else:
            status = "Aman"

    info_limit = {
        "sisa_budget": ringkasan.get("sisa_periode", 0),
        "sisa_hari": ringkasan.get("sisa_hari", 1),
        "limit_hari_ini": ringkasan.get("limit_harian_efektif", 0),
        "status": status,
    }
    render_budget_panel(budget_data=budget_data, info_limit=info_limit, show_form=False)

    if ringkasan.get("custom_aktif"):
        target_hari_ini = int(ringkasan.get("target_hari_ini", 0))
        pengeluaran_hari_ini = int(ringkasan.get("pengeluaran_hari_ini", 0))
        sisa_hari = int(ringkasan.get("sisa_hari", 1))
        limit_berikutnya = int(ringkasan.get("limit_hari_berikutnya", 0))
        if sisa_hari > 1:
            st.info(
                f"🎯 Budget custom hari ini: **{_format_rupiah(target_hari_ini)}** "
                f"(terpakai hari ini: {_format_rupiah(pengeluaran_hari_ini)}). "
                f"Estimasi limit untuk **{sisa_hari - 1} hari berikutnya**: "
                f"**{_format_rupiah(limit_berikutnya)}/hari**."
            )
        else:
            st.info(
                f"🎯 Budget custom hari ini: **{_format_rupiah(target_hari_ini)}** "
                f"(terpakai hari ini: {_format_rupiah(pengeluaran_hari_ini)})."
            )


def _parse_date_or_default(raw_val: object, fallback: date) -> date:
    """Mengonversi nilai tanggal dari dict ke objek date dengan aman."""
    if isinstance(raw_val, date):
        return raw_val
    if isinstance(raw_val, str) and raw_val.strip():
        try:
            return date.fromisoformat(raw_val.strip()[:10])
        except ValueError:
            return fallback
    return fallback


def render_budget_form(budget_data: dict) -> dict | None:
    """Menyediakan form pengaturan budget 1 periode dan rentang tanggal mulai/selesai."""
    data = budget_data or {}
    hari_ini = date.today()
    default_total = max(
        0,
        int(round(float(data.get("total_budget", data.get("budget_mingguan", 300000))))),
    )
    default_mulai = _parse_date_or_default(data.get("tgl_mulai"), hari_ini)
    default_selesai = _parse_date_or_default(
        data.get("tgl_selesai"),
        max(default_mulai, hari_ini + timedelta(days=6)),
    )
    custom_tgl = _parse_date_or_default(data.get("custom_tanggal"), date.min)
    is_custom_today = data.get("custom_hari_ini") is not None and custom_tgl == hari_ini
    default_custom = (
        max(0, int(round(float(data.get("custom_hari_ini", 0)))))
        if is_custom_today
        else max(0, default_total // max(1, (default_selesai - default_mulai).days + 1))
    )

    with st.form("ui_form_pengaturan_budget"):
        total_budget = st.number_input(
            "Budget untuk 1 Periode (Rp)",
            min_value=0,
            step=10000,
            value=default_total,
        )
        col1, col2 = st.columns(2)
        with col1:
            tgl_mulai = st.date_input("Tanggal Mulai", value=default_mulai, key="budget_tgl_mulai")
        with col2:
            tgl_selesai = st.date_input("Tanggal Selesai", value=default_selesai, key="budget_tgl_selesai")

        st.divider()
        col_c1, col_c2 = st.columns(2)
        with col_c1:
            aktifkan_custom = st.checkbox(
                "Atur budget custom khusus hari ini",
                value=is_custom_today,
            )
            st.caption("Jika dicentang, jatah hari-hari berikutnya otomatis menyesuaikan sisa budget.")
        with col_c2:
            custom_hari_ini = st.number_input(
                "Budget Custom Hari Ini (Rp)",
                min_value=0,
                step=5000,
                value=default_custom,
            )

        if st.form_submit_button("Simpan Budget & Periode", type="primary", use_container_width=True):
            return {
                "total_budget": int(total_budget),
                "tgl_mulai": tgl_mulai.isoformat(),
                "tgl_selesai": tgl_selesai.isoformat(),
                "custom_hari_ini": int(custom_hari_ini) if aktifkan_custom else None,
                "custom_tanggal": hari_ini.isoformat() if aktifkan_custom else None,
                "updated_at": hari_ini.isoformat(),
            }
    return None


def render_paket_card(paket: dict, rank: int, limit_harian: int) -> bool:
    """Merender 1 kartu rekomendasi menu/paket untuk loop kolom di app.py."""
    items = paket.get("items", []) if isinstance(paket.get("items"), list) else []
    total_harga = int(round(float(paket.get("total_harga", 0))))
    sisa = int(limit_harian) - total_harga
    is_single_menu = len(items) == 1

    with st.container(border=True):
        if is_single_menu:
            judul = f"Rekomendasi #{rank}"
            metric_label = "Harga Menu"
            button_label = "Pilih & Catat Menu Ini"
        else:
            judul = f"Paket #{rank}" + (" ★ Optimal" if rank == 1 else "")
            metric_label = "Total Harga Paket"
            button_label = "Pilih & Catat Paket Ini"

        st.markdown(f"#### {judul}")
        st.metric(metric_label, _format_rupiah(total_harga))
        st.caption(f"Sisa limit setelah pilih: {_format_rupiah(sisa)}")
        st.divider()

        for item in items:
            fav_mark = "★ " if bool(item.get("favorit", False)) else ""
            st.markdown(f"**{fav_mark}{item.get('nama', 'Menu')}**")
            st.caption(
                f"{item.get('tempat', '-')} • {item.get('lokasi', '-')} "
                f"({item.get('kategori', '-')}) — {_format_rupiah(item.get('harga_dasar', 0))}"
            )

        return st.button(
            button_label,
            key=f"ui_pilih_paket_{rank}",
            type="primary" if rank == 1 else "secondary",
            use_container_width=True,
        )


def render_tambah_menu_form(menus: list[dict]) -> dict | None:
    """Wrapper render_form_tambah_menu agar cocok dengan pemanggilan di app.py."""
    return render_form_tambah_menu()


def render_manual_expense_form() -> dict | None:
    """Form input pengeluaran manual yang kompatibel dengan DataManager.tambah_expense."""
    with st.form("ui_form_pengeluaran_manual", clear_on_submit=True):
        col1, col2 = st.columns(2)
        with col1:
            nama = st.text_input("Nama / Keterangan Pengeluaran*", placeholder="Contoh: Es Kopi Susu")
            tanggal = st.date_input("Tanggal", value=date.today())
            kategori = st.selectbox("Kategori", ["Makanan Berat", "Makanan Ringan", "Minuman", "Lainnya"])
        with col2:
            total_harga = st.number_input("Nominal (Rp)*", min_value=0, step=1000, value=10000)
            lokasi = st.selectbox("Lokasi", ["Kantin Fasilkom", "Luar Fasilkom"])
            catatan = st.text_input("Catatan (opsional)")

        if st.form_submit_button("Simpan Pengeluaran Manual", type="primary", use_container_width=True):
            if not nama.strip():
                st.warning("Nama pengeluaran wajib diisi.")
                return None
            payload = {
                "tanggal": tanggal.isoformat(),
                "tipe": "manual",
                "nama": nama.strip(),
                "kategori": kategori,
                "lokasi": lokasi,
                "total_harga": int(total_harga),
            }
            if catatan.strip():
                payload["catatan"] = catatan.strip()
            return payload
    return None


def render_expense_history(expenses: list[dict]) -> str | None:
    """Merender grafik harian + daftar transaksi yang mengembalikan ID transaksi saat tombol hapus diklik."""
    rekap: dict[str, int] = {}
    for exp in expenses:
        tgl = str(exp.get("tanggal", "")).strip()
        if tgl:
            rekap[tgl] = rekap.get(tgl, 0) + int(round(float(exp.get("total_harga", exp.get("harga", 0)))))

    if rekap:
        st.markdown("**Grafik Pengeluaran Harian**")
        df_harian = pd.DataFrame(
            [{"Tanggal": tgl, "Total Pengeluaran (Rp)": total} for tgl, total in sorted(rekap.items())]
        ).set_index("Tanggal")
        st.bar_chart(df_harian)
        st.divider()

    if not expenses:
        st.info("Belum ada riwayat transaksi pengeluaran.")
        return None

    for idx, exp in enumerate(reversed(expenses)):
        exp_id = str(exp.get("id") or f"exp_{idx}")
        nominal = exp.get("total_harga", exp.get("harga", 0))
        with st.container(border=True):
            col_info, col_nom, col_del = st.columns([4, 1.5, 1])
            with col_info:
                st.markdown(f"**{exp.get('nama', 'Pengeluaran')}**")
                st.caption(
                    f"`{exp_id}` • {exp.get('tanggal', '-')} • {exp.get('kategori', '-')} • {exp.get('lokasi', '-')}"
                )
            with col_nom:
                st.metric("Total", _format_rupiah(nominal))
            with col_del:
                if st.button("🗑️ Hapus", key=f"ui_del_exp_{exp_id}_{idx}", use_container_width=True):
                    return exp_id
    return None