from __future__ import annotations

import itertools
import os
from datetime import date, datetime, timedelta
from typing import Any

import streamlit as st

from storage.data_manager import DataManager

try:
    from logic.optimizer import MealOptimizer

    USING_FALLBACK_OPTIMIZER = False
except ImportError:
    MealOptimizer = None  # type: ignore[assignment]
    USING_FALLBACK_OPTIMIZER = True

try:
    from ui import components as ui_components

    USING_FALLBACK_UI = False
except ImportError:
    ui_components = None  # type: ignore[assignment]
    USING_FALLBACK_UI = True


class _FallbackMealOptimizer:
    """Fallback internal optimizer jika modul logic/optimizer.py belum tersedia."""

    @staticmethod
    def filter_dan_sort_menu(
        menus: list[dict],
        lokasi: str = "Semua",
        kategori_list: list[str] | None = None,
        mode_favorit: str = "Semua",
    ) -> list[dict]:
        """Menyaring kandidat menu berdasarkan lokasi, kategori, serta mode favorit dan mengurutkannya."""
        kandidat: list[dict] = []
        kategori_set = {k for k in (kategori_list or []) if k}

        for menu in menus:
            if not isinstance(menu, dict):
                continue
            if lokasi and lokasi != "Semua" and menu.get("lokasi") != lokasi:
                continue
            if kategori_set and menu.get("kategori") not in kategori_set:
                continue
            if mode_favorit in ("Favorit Saja", "Favorit") and not bool(menu.get("favorit", False)):
                continue
            kandidat.append(menu)

        if mode_favorit == "Prioritas Favorit":
            kandidat.sort(
                key=lambda item: (
                    not bool(item.get("favorit", False)),
                    int(item.get("harga_dasar", 0)),
                )
            )
        else:
            kandidat.sort(key=lambda item: int(item.get("harga_dasar", 0)))

        return kandidat

    @staticmethod
    def rekomendasi_paket(
        menus: list[dict],
        limit_harian: int,
        jumlah_item: int = 2,
        lokasi: str = "Semua",
        kategori_list: list[str] | None = None,
        mode_favorit: str = "Semua",
    ) -> list[dict]:
        """Mencari maksimal 3 kombinasi paket terbaik yang total harganya <= limit_harian."""
        if limit_harian <= 0 or jumlah_item <= 0 or not menus:
            return []

        kandidat = _FallbackMealOptimizer.filter_dan_sort_menu(
            menus=menus,
            lokasi=lokasi,
            kategori_list=kategori_list,
            mode_favorit=mode_favorit,
        )
        if len(kandidat) < jumlah_item:
            return []

        kandidat_paket: list[tuple[tuple[int, int, int], dict[str, Any]]] = []
        for combo in itertools.combinations(kandidat, jumlah_item):
            total_harga = sum(int(item.get("harga_dasar", 0)) for item in combo)
            if total_harga > limit_harian:
                continue

            jumlah_favorit = sum(1 for item in combo if bool(item.get("favorit", False)))
            jumlah_kategori_unik = len({item.get("kategori", "") for item in combo if item.get("kategori")})
            skor = (total_harga, jumlah_favorit, jumlah_kategori_unik)
            kandidat_paket.append((skor, {"items": list(combo), "total_harga": total_harga}))

        kandidat_paket.sort(key=lambda entry: entry[0], reverse=True)
        return [paket for _, paket in kandidat_paket[:3]]


def format_rupiah(nominal: int | float) -> str:
    """Memformat nominal angka menjadi string mata uang Rupiah (mis. Rp50.000)."""
    nilai = int(round(nominal))
    prefix = "-" if nilai < 0 else ""
    return f"{prefix}Rp{abs(nilai):,}".replace(",", ".")


def get_data_manager() -> DataManager:
    """Membuat instance DataManager dengan membaca path direktori dari environment jika diset."""
    data_dir = os.environ.get("MEAL_BUDGET_DATA_DIR", "data")
    return DataManager(data_dir=data_dir)


def get_optimizer() -> Any:
    """Mengembalikan instance MealOptimizer atau fallback internal jika belum tersedia."""
    if MealOptimizer is not None:
        return MealOptimizer()
    return _FallbackMealOptimizer()


def _parse_expense_date(raw_tanggal: object) -> date | None:
    """Mengonversi field tanggal expense ke objek date; mengembalikan None jika tidak valid."""
    if isinstance(raw_tanggal, datetime):
        return raw_tanggal.date()
    if isinstance(raw_tanggal, date):
        return raw_tanggal
    if isinstance(raw_tanggal, str):
        cleaned = raw_tanggal.strip()
        if not cleaned:
            return None
        try:
            return date.fromisoformat(cleaned[:10])
        except ValueError:
            return None
    return None


def _extract_expense_amount(expense: dict) -> int:
    """Mengambil nominal pengeluaran dari field total_harga, harga, atau nominal."""
    for field in ("total_harga", "harga", "nominal"):
        value = expense.get(field)
        if type(value) in (int, float) and value >= 0:
            return int(round(value))
    return 0


def hitung_ringkasan_budget(
    budget_data: dict,
    expenses: list[dict],
    optimizer: Any | None = None,
) -> dict[str, Any]:
    """Menghitung metrik pengeluaran harian, mingguan, bulanan, dan sisa limit efektif."""
    required_keys = {
        "periode_aktif",
        "budget_periode",
        "terpakai_periode",
        "sisa_periode",
        "budget_harian",
        "pengeluaran_hari_ini",
        "sisa_harian",
        "limit_harian_efektif",
        "persentase_terpakai",
    }
    if optimizer is not None and callable(getattr(optimizer, "hitung_status_budget", None)):
        hasil_optimizer = optimizer.hitung_status_budget(budget_data, expenses)
        if isinstance(hasil_optimizer, dict) and required_keys.issubset(hasil_optimizer.keys()):
            return hasil_optimizer

    today = date.today()
    start_of_week = today - timedelta(days=today.weekday())

    pengeluaran_hari_ini = 0
    pengeluaran_minggu_ini = 0
    pengeluaran_bulan_ini = 0

    for expense in expenses:
        if not isinstance(expense, dict):
            continue
        tgl = _parse_expense_date(expense.get("tanggal"))
        if tgl is None:
            continue
        nominal = _extract_expense_amount(expense)
        if tgl == today:
            pengeluaran_hari_ini += nominal
        if start_of_week <= tgl <= today:
            pengeluaran_minggu_ini += nominal
        if tgl.year == today.year and tgl.month == today.month:
            pengeluaran_bulan_ini += nominal

    periode_aktif = str(budget_data.get("periode_aktif", "harian")).lower()
    if periode_aktif not in ("harian", "mingguan", "bulanan"):
        periode_aktif = "harian"

    budget_harian = int(round(float(budget_data.get("budget_harian", 50000))))
    budget_mingguan = int(round(float(budget_data.get("budget_mingguan", 300000))))
    budget_bulanan = int(round(float(budget_data.get("budget_bulanan", 1200000))))

    mapping_periode = {
        "harian": (budget_harian, pengeluaran_hari_ini),
        "mingguan": (budget_mingguan, pengeluaran_minggu_ini),
        "bulanan": (budget_bulanan, pengeluaran_bulan_ini),
    }
    budget_periode, terpakai_periode = mapping_periode[periode_aktif]
    sisa_periode = budget_periode - terpakai_periode
    sisa_harian = budget_harian - pengeluaran_hari_ini

    if periode_aktif == "harian":
        limit_harian_efektif = max(0, sisa_harian)
    else:
        limit_harian_efektif = max(0, min(sisa_harian, sisa_periode))

    persentase_terpakai = (terpakai_periode / budget_periode) if budget_periode > 0 else 0.0

    return {
        "periode_aktif": periode_aktif,
        "budget_periode": budget_periode,
        "terpakai_periode": terpakai_periode,
        "sisa_periode": sisa_periode,
        "budget_harian": budget_harian,
        "budget_mingguan": budget_mingguan,
        "budget_bulanan": budget_bulanan,
        "pengeluaran_hari_ini": pengeluaran_hari_ini,
        "pengeluaran_minggu_ini": pengeluaran_minggu_ini,
        "pengeluaran_bulan_ini": pengeluaran_bulan_ini,
        "sisa_harian": sisa_harian,
        "limit_harian_efektif": limit_harian_efektif,
        "persentase_terpakai": persentase_terpakai,
    }


def set_flash_message(kind: str, message: str, icon: str | None = None) -> None:
    """Menyimpan pesan notifikasi sementara di session_state agar bertahan setelah st.rerun()."""
    st.session_state["_flash_message"] = {
        "kind": kind,
        "message": message,
        "icon": icon,
    }


def render_flash_message() -> None:
    """Menampilkan notifikasi toast dan banner status sementara setelah st.rerun()."""
    flash = st.session_state.pop("_flash_message", None)
    if not isinstance(flash, dict):
        return
    kind = flash.get("kind", "info")
    message = str(flash.get("message", ""))
    if not message:
        return

    custom_icon = flash.get("icon")
    default_icons = {
        "success": "✅",
        "error": "❌",
        "warning": "⚠️",
        "info": "ℹ️",
    }
    toast_icon = custom_icon or default_icons.get(kind, "ℹ️")
    st.toast(message, icon=toast_icon)

    if kind == "success":
        st.success(message, icon=toast_icon)
    elif kind == "error":
        st.error(message, icon=toast_icon)
    elif kind == "warning":
        st.warning(message, icon=toast_icon)
    else:
        st.info(message, icon=toast_icon)


def _render_budget_summary_section(ringkasan: dict[str, Any]) -> None:
    """Merender ringkasan metrik budget aktif dan progress pemakaian."""
    if ui_components is not None and callable(getattr(ui_components, "render_budget_summary", None)):
        ui_components.render_budget_summary(ringkasan)
        return

    periode_label = ringkasan["periode_aktif"].capitalize()
    col1, col2, col3, col4 = st.columns(4)

    with col1:
        st.metric(
            label=f"Budget {periode_label}",
            value=format_rupiah(ringkasan["budget_periode"]),
        )
    with col2:
        delta_hari = (
            f"Hari ini: {format_rupiah(ringkasan['pengeluaran_hari_ini'])}"
            if ringkasan["periode_aktif"] != "harian"
            else None
        )
        st.metric(
            label=f"Terpakai ({periode_label})",
            value=format_rupiah(ringkasan["terpakai_periode"]),
            delta=delta_hari,
            delta_color="off",
        )
    with col3:
        st.metric(
            label=f"Sisa Budget {periode_label}",
            value=format_rupiah(ringkasan["sisa_periode"]),
        )
    with col4:
        st.metric(
            label="Sisa Limit Harian",
            value=format_rupiah(ringkasan["limit_harian_efektif"]),
        )

    rasio = min(max(float(ringkasan["persentase_terpakai"]), 0.0), 1.0)
    persen = int(round(float(ringkasan["persentase_terpakai"]) * 100))
    st.progress(rasio, text=f"Pemakaian budget {ringkasan['periode_aktif']}: {persen}%")

    if ringkasan["sisa_periode"] < 0 or ringkasan["sisa_harian"] < 0:
        st.warning(
            "Pengeluaran Anda saat ini melebihi batas budget yang ditetapkan. "
            "Pertimbangkan menyesuaikan budget atau memilih menu yang lebih hemat."
        )


def _render_budget_form_section(dm: DataManager, budget_data: dict) -> None:
    """Merender form pengaturan budget dan menyimpan perubahannya ke JSON."""
    st.subheader("Pengaturan Budget")

    submitted_data: dict | None = None
    if ui_components is not None and callable(getattr(ui_components, "render_budget_form", None)):
        submitted_data = ui_components.render_budget_form(budget_data)
    else:
        opsi_periode = ["harian", "mingguan", "bulanan"]
        periode_sekarang = str(budget_data.get("periode_aktif", "harian")).lower()
        idx_periode = opsi_periode.index(periode_sekarang) if periode_sekarang in opsi_periode else 0

        default_harian = max(0, int(round(float(budget_data.get("budget_harian", 50000)))))
        default_mingguan = max(0, int(round(float(budget_data.get("budget_mingguan", 300000)))))
        default_bulanan = max(0, int(round(float(budget_data.get("budget_bulanan", 1200000)))))

        with st.form("form_pengaturan_budget"):
            col_a, col_b = st.columns(2)
            with col_a:
                periode_aktif = st.selectbox(
                    "Periode Aktif",
                    options=opsi_periode,
                    index=idx_periode,
                    format_func=lambda item: item.capitalize(),
                )
                budget_harian = st.number_input(
                    "Budget Harian (Rp)",
                    min_value=0,
                    step=5000,
                    value=default_harian,
                )
            with col_b:
                budget_mingguan = st.number_input(
                    "Budget Mingguan (Rp)",
                    min_value=0,
                    step=10000,
                    value=default_mingguan,
                )
                budget_bulanan = st.number_input(
                    "Budget Bulanan (Rp)",
                    min_value=0,
                    step=50000,
                    value=default_bulanan,
                )

            disubmit = st.form_submit_button("Simpan Perubahan Budget", use_container_width=True)
            if disubmit:
                submitted_data = {
                    "budget_harian": int(budget_harian),
                    "budget_mingguan": int(budget_mingguan),
                    "budget_bulanan": int(budget_bulanan),
                    "periode_aktif": periode_aktif,
                    "updated_at": date.today().isoformat(),
                }

    if submitted_data is not None:
        try:
            dm.save_budget(submitted_data)
            set_flash_message(
                "success",
                "Pengaturan budget berhasil disimpan dan tampilan diperbarui.",
                icon="💰",
            )
            st.rerun()
        except (ValueError, OSError) as err:
            st.error(f"Gagal menyimpan pengaturan budget: {err}")


def _build_paket_expense_payload(items: list[dict], total_harga: int) -> dict[str, Any]:
    """Menyusun payload catatan pengeluaran untuk paket rekomendasi yang dipilih."""
    nama_gabungan = " + ".join(str(item.get("nama", "Menu")) for item in items)
    lokasi_unik = sorted({str(item.get("lokasi", "")) for item in items if item.get("lokasi")})
    kategori_unik = sorted({str(item.get("kategori", "")) for item in items if item.get("kategori")})

    return {
        "tanggal": date.today().isoformat(),
        "tipe": "paket_rekomendasi",
        "nama": f"Paket Rekomendasi: {nama_gabungan}",
        "items": [
            {
                "id": item.get("id", ""),
                "nama": item.get("nama", ""),
                "tempat": item.get("tempat", ""),
                "lokasi": item.get("lokasi", ""),
                "kategori": item.get("kategori", ""),
                "harga_dasar": int(item.get("harga_dasar", 0)),
            }
            for item in items
        ],
        "lokasi": ", ".join(lokasi_unik),
        "kategori": ", ".join(kategori_unik),
        "total_harga": int(total_harga),
    }


def _render_rekomendasi_section(
    dm: DataManager,
    optimizer: Any,
    menus: list[dict],
    limit_harian_efektif: int,
) -> None:
    """Merender filter rekomendasi paket menu serta tombol pemilihan paket."""
    st.subheader("Rekomendasi Paket Menu")
    st.caption(f"Batas pencarian paket berdasarkan sisa limit harian efektif: {format_rupiah(limit_harian_efektif)}")

    lokasi_opsi = ["Semua"] + sorted({str(m.get("lokasi", "")) for m in menus if m.get("lokasi")})
    kategori_opsi = sorted({str(m.get("kategori", "")) for m in menus if m.get("kategori")})

    col_f1, col_f2, col_f3, col_f4 = st.columns(4)
    with col_f1:
        jumlah_item = st.selectbox("Jumlah Item per Paket", options=[1, 2, 3, 4], index=1)
    with col_f2:
        lokasi = st.selectbox("Lokasi Kantin", options=lokasi_opsi)
    with col_f3:
        kategori_list = st.multiselect("Kategori Menu", options=kategori_opsi, default=[])
    with col_f4:
        mode_favorit = st.selectbox(
            "Mode Favorit",
            options=["Semua", "Favorit Saja", "Prioritas Favorit"],
        )

    if limit_harian_efektif <= 0:
        st.warning(
            "Sisa limit harian Anda saat ini Rp0. Naikkan budget terlebih dahulu "
            "untuk mendapatkan rekomendasi paket."
        )
        return

    paket_rekomendasi = optimizer.rekomendasi_paket(
        menus=menus,
        limit_harian=limit_harian_efektif,
        jumlah_item=jumlah_item,
        lokasi=lokasi,
        kategori_list=kategori_list if kategori_list else None,
        mode_favorit=mode_favorit,
    )

    if not paket_rekomendasi:
        st.info(
            "Tidak ada kombinasi paket yang sesuai dengan filter dan sisa limit harian saat ini "
            f"({format_rupiah(limit_harian_efektif)})."
        )
        return

    cols = st.columns(len(paket_rekomendasi))
    for idx, (col, paket) in enumerate(zip(cols, paket_rekomendasi), start=1):
        items = paket.get("items", [])
        total_harga = int(paket.get("total_harga", 0))
        sisa_setelah_beli = limit_harian_efektif - total_harga

        with col:
            dipilih = False
            if ui_components is not None and callable(getattr(ui_components, "render_paket_card", None)):
                dipilih = bool(
                    ui_components.render_paket_card(
                        paket=paket,
                        rank=idx,
                        limit_harian=limit_harian_efektif,
                    )
                )
            else:
                with st.container(border=True):
                    judul = f"Paket #{idx}" + (" ⭐ Paling Optimal" if idx == 1 else "")
                    st.markdown(f"#### {judul}")
                    st.metric("Total Harga", format_rupiah(total_harga))
                    st.caption(f"Sisa limit setelah pilih: {format_rupiah(sisa_setelah_beli)}")
                    st.divider()

                    for item in items:
                        fav_mark = "⭐ " if item.get("favorit") else ""
                        st.markdown(f"**{fav_mark}{item.get('nama', 'Menu')}**")
                        st.caption(
                            f"{item.get('tempat', '-')} • {item.get('lokasi', '-')} • "
                            f"{item.get('kategori', '-')} — {format_rupiah(int(item.get('harga_dasar', 0)))}"
                        )

                    dipilih = st.button(
                        "Pilih Paket Ini",
                        key=f"pilih_paket_{idx}",
                        use_container_width=True,
                        type="primary" if idx == 1 else "secondary",
                    )

            if dipilih:
                try:
                    payload = _build_paket_expense_payload(items=items, total_harga=total_harga)
                    saved = dm.tambah_expense(payload)
                    set_flash_message(
                        "success",
                        f"Paket berhasil dicatat ({saved['id']}) sebesar {format_rupiah(total_harga)}!",
                        icon="🍽️",
                    )
                    st.rerun()
                except (ValueError, OSError) as err:
                    st.error(f"Gagal mencatat pengeluaran paket: {err}")


def render_tab_dashboard(
    dm: DataManager,
    optimizer: Any,
    menus: list[dict],
    budget_data: dict,
    expenses: list[dict],
) -> None:
    """Merender Tab 1 (Dashboard & Rekomendasi) secara penuh."""
    ringkasan = hitung_ringkasan_budget(budget_data=budget_data, expenses=expenses, optimizer=optimizer)
    _render_budget_summary_section(ringkasan)
    st.divider()
    _render_budget_form_section(dm=dm, budget_data=budget_data)
    st.divider()
    _render_rekomendasi_section(
        dm=dm,
        optimizer=optimizer,
        menus=menus,
        limit_harian_efektif=int(ringkasan["limit_harian_efektif"]),
    )


def _parse_addons_text(raw_text: str) -> list[dict[str, Any]]:
    """Mem-parsing teks multiline add-ons berformat 'Nama Add-on:Harga' per baris."""
    addons: list[dict[str, Any]] = []
    for line_num, raw_line in enumerate(raw_text.splitlines(), start=1):
        line = raw_line.strip()
        if not line:
            continue
        if ":" not in line:
            raise ValueError(f"Baris add-on ke-{line_num} harus berformat 'Nama:Harga'.")
        nama_part, harga_part = line.split(":", 1)
        nama_addon = nama_part.strip()
        if not nama_addon:
            raise ValueError(f"Nama add-on pada baris ke-{line_num} tidak boleh kosong.")
        try:
            harga_addon = int(harga_part.strip())
        except ValueError as err:
            raise ValueError(f"Harga add-on pada baris ke-{line_num} harus berupa angka bulat.") from err
        if harga_addon < 0:
            raise ValueError(f"Harga add-on pada baris ke-{line_num} tidak boleh negatif.")
        addons.append({"nama": nama_addon, "harga": harga_addon})
    return addons


def _hitung_total_menu_dengan_addons(
    menu: dict,
    selected_addons: list[dict],
    optimizer: Any | None = None,
) -> int:
    """Menghitung total harga menu beserta add-ons yang dipilih."""
    if optimizer is not None and callable(getattr(optimizer, "hitung_total_harga", None)):
        hasil = optimizer.hitung_total_harga(menu, selected_addons)
        if type(hasil) in (int, float) and hasil >= 0:
            return int(round(hasil))

    harga_dasar = int(menu.get("harga_dasar", 0))
    total_addons = sum(int(addon.get("harga", 0)) for addon in selected_addons)
    return harga_dasar + total_addons


def _build_menu_expense_payload(
    menu: dict,
    selected_addons: list[dict],
    total_harga: int,
) -> dict[str, Any]:
    """Menyusun payload catatan pengeluaran untuk pembelian menu dari katalog."""
    nama_menu = str(menu.get("nama", "Menu"))
    if selected_addons:
        addon_names = ", ".join(str(a.get("nama", "")) for a in selected_addons if a.get("nama"))
        nama_lengkap = f"{nama_menu} (+ {addon_names})" if addon_names else nama_menu
    else:
        nama_lengkap = nama_menu

    return {
        "tanggal": date.today().isoformat(),
        "tipe": "katalog_menu",
        "menu_id": str(menu.get("id", "")),
        "nama": nama_lengkap,
        "tempat": str(menu.get("tempat", "")),
        "lokasi": str(menu.get("lokasi", "")),
        "kategori": str(menu.get("kategori", "")),
        "harga_dasar": int(menu.get("harga_dasar", 0)),
        "add_ons": [
            {"nama": str(a.get("nama", "")), "harga": int(a.get("harga", 0))}
            for a in selected_addons
        ],
        "total_harga": int(total_harga),
    }


def _sort_katalog_menus(menus: list[dict], urutan: str) -> list[dict]:
    """Mengurutkan daftar menu katalog sesuai preferensi urutan tampilan."""
    hasil = list(menus)
    if urutan == "Termahal":
        hasil.sort(key=lambda m: int(m.get("harga_dasar", 0)), reverse=True)
    elif urutan == "Nama A-Z":
        hasil.sort(key=lambda m: str(m.get("nama", "")).lower())
    elif urutan == "Favorit Dulu":
        hasil.sort(key=lambda m: (not bool(m.get("favorit", False)), int(m.get("harga_dasar", 0))))
    else:
        hasil.sort(key=lambda m: int(m.get("harga_dasar", 0)))
    return hasil


def _render_katalog_filter_section(optimizer: Any, menus: list[dict]) -> list[dict]:
    """Merender kontrol filter katalog dan menyaring menu melalui MealOptimizer."""
    lokasi_opsi = ["Semua"] + sorted({str(m.get("lokasi", "")) for m in menus if m.get("lokasi")})
    kategori_opsi = sorted({str(m.get("kategori", "")) for m in menus if m.get("kategori")})

    col_s1, col_s2, col_s3 = st.columns([2, 1.5, 1.5])
    with col_s1:
        kata_kunci = st.text_input(
            "Cari Menu / Warung",
            placeholder="Ketik nama menu, warung, atau lokasi...",
            key="katalog_search",
        )
    with col_s2:
        lokasi = st.selectbox("Filter Lokasi", options=lokasi_opsi, key="katalog_lokasi")
    with col_s3:
        mode_favorit = st.selectbox(
            "Filter Favorit",
            options=["Semua", "Favorit Saja", "Prioritas Favorit"],
            key="katalog_favorit",
        )

    col_s4, col_s5 = st.columns([2, 1])
    with col_s4:
        kategori_list = st.multiselect(
            "Filter Kategori",
            options=kategori_opsi,
            default=[],
            key="katalog_kategori",
        )
    with col_s5:
        urutan = st.selectbox(
            "Urutkan Berdasarkan",
            options=["Termurah", "Termahal", "Nama A-Z", "Favorit Dulu"],
            key="katalog_urutan",
        )

    kandidat = optimizer.filter_dan_sort_menu(
        menus=menus,
        lokasi=lokasi,
        kategori_list=kategori_list if kategori_list else None,
        mode_favorit=mode_favorit,
    )

    query = kata_kunci.strip().lower()
    if query:
        kandidat = [
            menu
            for menu in kandidat
            if query in str(menu.get("nama", "")).lower()
            or query in str(menu.get("tempat", "")).lower()
            or query in str(menu.get("lokasi", "")).lower()
            or query in str(menu.get("kategori", "")).lower()
        ]

    return _sort_katalog_menus(kandidat, urutan=urutan)


def _render_katalog_cards(dm: DataManager, optimizer: Any, kandidat: list[dict]) -> None:
    """Merender kartu menu katalog lengkap dengan aksi toggle favorit dan catat pengeluaran."""
    if not kandidat:
        st.info("Tidak ada menu yang cocok dengan filter katalog saat ini.")
        return

    cols = st.columns(2)
    for idx, menu in enumerate(kandidat):
        menu_id = str(menu.get("id") or f"idx_{idx}")
        is_fav = bool(menu.get("favorit", False))
        addons = menu.get("add-ons", [])
        if not isinstance(addons, list):
            addons = []

        with cols[idx % 2]:
            if ui_components is not None and callable(getattr(ui_components, "render_menu_card", None)):
                ui_components.render_menu_card(menu=menu, optimizer=optimizer)
                continue

            with st.container(border=True):
                fav_prefix = "⭐ " if is_fav else ""
                st.markdown(f"#### {fav_prefix}{menu.get('nama', 'Menu')}")
                st.caption(
                    f"`{menu_id}` • {menu.get('tempat', '-')} • "
                    f"{menu.get('lokasi', '-')} • {menu.get('kategori', '-')}"
                )

                selected_addons: list[dict] = []
                if addons:
                    selected_indices = st.multiselect(
                        "Add-ons (opsional)",
                        options=list(range(len(addons))),
                        default=[],
                        format_func=lambda i, items=addons: (
                            f"{items[i].get('nama', '-')} (+{format_rupiah(int(items[i].get('harga', 0)))})"
                        ),
                        key=f"katalog_addons_{menu_id}",
                    )
                    selected_addons = [addons[i] for i in selected_indices]

                total_harga = _hitung_total_menu_dengan_addons(
                    menu=menu,
                    selected_addons=selected_addons,
                    optimizer=optimizer,
                )
                st.metric(
                    label="Harga Dasar" if not selected_addons else "Total (termasuk Add-ons)",
                    value=format_rupiah(total_harga),
                )

                btn_col1, btn_col2 = st.columns(2)
                with btn_col1:
                    fav_label = "💔 Hapus Favorit" if is_fav else "⭐ Jadikan Favorit"
                    if st.button(fav_label, key=f"toggle_fav_{menu_id}", use_container_width=True):
                        status_baru = dm.toggle_favorit(menu_id)
                        if status_baru is None:
                            st.error(f"Menu '{menu_id}' tidak ditemukan.")
                        else:
                            ket = "ditambahkan ke" if status_baru else "dihapus dari"
                            set_flash_message(
                                "success",
                                f"Menu '{menu.get('nama', menu_id)}' {ket} daftar favorit.",
                                icon="⭐" if status_baru else "💔",
                            )
                            st.rerun()

                with btn_col2:
                    if st.button(
                        "🛒 Catat Pengeluaran",
                        key=f"catat_menu_{menu_id}",
                        use_container_width=True,
                        type="primary",
                    ):
                        try:
                            payload = _build_menu_expense_payload(
                                menu=menu,
                                selected_addons=selected_addons,
                                total_harga=total_harga,
                            )
                            saved = dm.tambah_expense(payload)
                            set_flash_message(
                                "success",
                                f"Pengeluaran '{saved['nama']}' ({saved['id']}) sebesar "
                                f"{format_rupiah(total_harga)} berhasil dicatat!",
                                icon="🛒",
                            )
                            st.rerun()
                        except (ValueError, OSError) as err:
                            st.error(f"Gagal mencatat pengeluaran menu: {err}")


def _render_tambah_menu_section(dm: DataManager, menus: list[dict]) -> None:
    """Merender form tambah menu baru dan menyimpannya ke menus.json."""
    st.subheader("Tambah Menu Baru")

    submitted_menu: dict[str, Any] | None = None
    parse_error: str | None = None

    if ui_components is not None and callable(getattr(ui_components, "render_tambah_menu_form", None)):
        submitted_menu = ui_components.render_tambah_menu_form(menus)
    else:
        with st.form("form_tambah_menu"):
            col1, col2 = st.columns(2)
            with col1:
                nama = st.text_input("Nama Menu*", key="tambah_menu_nama")
                tempat = st.text_input("Nama Warung / Kedai*", key="tambah_menu_tempat")
                lokasi = st.text_input(
                    "Lokasi Kantin*",
                    placeholder="Contoh: Kantin Fasilkom (Balgebun)",
                    key="tambah_menu_lokasi",
                )
            with col2:
                kategori = st.selectbox(
                    "Kategori*",
                    options=["Makanan Berat", "Makanan Ringan", "Minuman"],
                    key="tambah_menu_kategori",
                )
                harga_dasar = st.number_input(
                    "Harga Dasar (Rp)*",
                    min_value=0,
                    step=1000,
                    value=15000,
                    key="tambah_menu_harga",
                )
                favorit = st.checkbox("Tandai sebagai Favorit", value=False, key="tambah_menu_favorit")

            addons_text = st.text_area(
                "Add-ons Opsional (1 per baris, format: Nama Add-on:Harga)",
                placeholder="Telur Dadar:4000\nEkstra Nasi:3000",
                key="tambah_menu_addons",
            )
            disubmit = st.form_submit_button("Tambah Menu", use_container_width=True)

            if disubmit:
                try:
                    parsed_addons = _parse_addons_text(addons_text)
                    submitted_menu = {
                        "nama": nama,
                        "tempat": tempat,
                        "lokasi": lokasi,
                        "kategori": kategori,
                        "harga_dasar": int(harga_dasar),
                        "add-ons": parsed_addons,
                        "favorit": bool(favorit),
                    }
                except ValueError as err:
                    parse_error = str(err)

    if parse_error:
        st.error(parse_error)
        return

    if submitted_menu is not None:
        try:
            created = dm.tambah_menu(submitted_menu)
            set_flash_message(
                "success",
                f"Menu baru '{created['nama']}' berhasil ditambahkan dengan ID {created['id']}!",
                icon="➕",
            )
            st.rerun()
        except (ValueError, OSError) as err:
            st.error(f"Gagal menambahkan menu baru: {err}")


def render_tab_katalog(dm: DataManager, optimizer: Any, menus: list[dict]) -> None:
    """Merender Tab 2 (Katalog & Tambah Menu) terhubung penuh ke DataManager dan MealOptimizer."""
    if ui_components is not None and callable(getattr(ui_components, "render_katalog_tab", None)):
        ui_components.render_katalog_tab(dm, optimizer, menus)
        return

    st.subheader("Katalog Menu Kantin")
    kandidat = _render_katalog_filter_section(optimizer=optimizer, menus=menus)
    st.caption(f"Menampilkan {len(kandidat)} dari {len(menus)} menu tersedia.")
    _render_katalog_cards(dm=dm, optimizer=optimizer, kandidat=kandidat)
    st.divider()
    _render_tambah_menu_section(dm=dm, menus=menus)


def _render_manual_expense_section(dm: DataManager) -> None:
    """Merender form pencatatan pengeluaran manual dan menyimpannya ke expenses.json."""
    st.subheader("Catat Pengeluaran Manual")

    submitted_expense: dict[str, Any] | None = None
    validation_error: str | None = None

    if ui_components is not None and callable(getattr(ui_components, "render_manual_expense_form", None)):
        submitted_expense = ui_components.render_manual_expense_form()
    else:
        with st.form("form_pengeluaran_manual"):
            col1, col2 = st.columns(2)
            with col1:
                nama = st.text_input(
                    "Keterangan / Nama Pengeluaran*",
                    placeholder="Contoh: Jajan Sore / Kopi",
                    key="manual_exp_nama",
                )
                tanggal = st.date_input("Tanggal", value=date.today(), key="manual_exp_tanggal")
                kategori = st.selectbox(
                    "Kategori",
                    options=["Makanan Berat", "Makanan Ringan", "Minuman", "Lainnya"],
                    key="manual_exp_kategori",
                )
            with col2:
                total_harga = st.number_input(
                    "Nominal (Rp)*",
                    min_value=0,
                    step=1000,
                    value=10000,
                    key="manual_exp_harga",
                )
                lokasi = st.text_input(
                    "Lokasi (opsional)",
                    placeholder="Contoh: Kantin FISIP (Takor)",
                    key="manual_exp_lokasi",
                )
                catatan = st.text_input("Catatan Tambahan (opsional)", key="manual_exp_catatan")

            disubmit = st.form_submit_button("Simpan Pengeluaran Manual", use_container_width=True)
            if disubmit:
                nama_bersih = nama.strip()
                if not nama_bersih:
                    validation_error = "Keterangan / nama pengeluaran wajib diisi."
                else:
                    submitted_expense = {
                        "tanggal": tanggal.isoformat() if isinstance(tanggal, date) else str(tanggal),
                        "tipe": "manual",
                        "nama": nama_bersih,
                        "kategori": kategori,
                        "total_harga": int(total_harga),
                    }
                    if lokasi.strip():
                        submitted_expense["lokasi"] = lokasi.strip()
                    if catatan.strip():
                        submitted_expense["catatan"] = catatan.strip()

    if validation_error:
        st.error(validation_error)
        return

    if submitted_expense is not None:
        try:
            saved = dm.tambah_expense(submitted_expense)
            set_flash_message(
                "success",
                f"Pengeluaran manual '{saved.get('nama', saved['id'])}' ({saved['id']}) "
                f"sebesar {format_rupiah(_extract_expense_amount(saved))} berhasil dicatat!",
                icon="🧾",
            )
            st.rerun()
        except (ValueError, OSError) as err:
            st.error(f"Gagal menyimpan pengeluaran manual: {err}")


def _render_expense_history_section(dm: DataManager, expenses: list[dict]) -> None:
    """Merender daftar riwayat pengeluaran dengan filter dan tombol hapus transaksi."""
    st.subheader("Daftar Riwayat Transaksi")

    if ui_components is not None and callable(getattr(ui_components, "render_expense_history", None)):
        id_untuk_hapus = ui_components.render_expense_history(expenses)
        if isinstance(id_untuk_hapus, str) and id_untuk_hapus.strip():
            if dm.hapus_expense(id_untuk_hapus):
                set_flash_message(
                    "success",
                    f"Transaksi '{id_untuk_hapus}' berhasil dihapus.",
                    icon="🗑️",
                )
                st.rerun()
            else:
                st.error(f"Transaksi '{id_untuk_hapus}' gagal dihapus atau tidak ditemukan.")
        return

    if not expenses:
        st.info("Belum ada transaksi pengeluaran yang tercatat.")
        return

    kategori_opsi = ["Semua"] + sorted(
        {str(exp.get("kategori", "")) for exp in expenses if exp.get("kategori")}
    )
    col_f1, col_f2 = st.columns([1, 2])
    with col_f1:
        kategori_filter = st.selectbox(
            "Filter Kategori",
            options=kategori_opsi,
            key="riwayat_filter_kategori",
        )
    with col_f2:
        kata_kunci = st.text_input(
            "Cari Transaksi",
            placeholder="Cari ID, nama transaksi, lokasi, atau catatan...",
            key="riwayat_search",
        )

    indexed_expenses = list(enumerate(expenses))
    indexed_expenses.sort(
        key=lambda pair: (str(pair[1].get("tanggal", "")), pair[0]),
        reverse=True,
    )

    query = kata_kunci.strip().lower()
    filtered: list[tuple[int, dict]] = []
    for orig_idx, exp in indexed_expenses:
        if kategori_filter != "Semua" and exp.get("kategori") != kategori_filter:
            continue
        if query:
            haystack = " ".join(
                str(exp.get(k, "")) for k in ("id", "nama", "lokasi", "kategori", "catatan", "tipe")
            ).lower()
            if query not in haystack:
                continue
        filtered.append((orig_idx, exp))

    if not filtered:
        st.info("Tidak ada transaksi yang cocok dengan filter pencarian.")
        return

    for orig_idx, exp in filtered:
        exp_id = str(exp.get("id") or f"row_{orig_idx}")
        nominal = _extract_expense_amount(exp)
        nama = str(exp.get("nama") or "Pengeluaran")
        tanggal_str = str(exp.get("tanggal") or "-")
        kategori_str = str(exp.get("kategori") or "-")
        lokasi_str = str(exp.get("lokasi") or "-")
        tipe_str = str(exp.get("tipe") or "umum")

        with st.container(border=True):
            col_info, col_nominal, col_aksi = st.columns([4, 1.5, 1])
            with col_info:
                st.markdown(f"**{nama}**")
                st.caption(
                    f"`{exp_id}` • {tanggal_str} • {kategori_str} • {lokasi_str} • tipe: `{tipe_str}`"
                )
                if exp.get("catatan"):
                    st.caption(f"Catatan: {exp['catatan']}")
                items = exp.get("items")
                if isinstance(items, list) and items:
                    rincian = ", ".join(str(item.get("nama", "-")) for item in items if isinstance(item, dict))
                    if rincian:
                        st.caption(f"Isi paket: {rincian}")
            with col_nominal:
                st.metric("Nominal", format_rupiah(nominal))
            with col_aksi:
                if st.button("🗑️ Hapus", key=f"hapus_expense_{exp_id}", use_container_width=True):
                    if dm.hapus_expense(exp_id):
                        set_flash_message(
                            "success",
                            f"Transaksi '{exp_id}' berhasil dihapus.",
                            icon="🗑️",
                        )
                        st.rerun()
                    else:
                        st.error(f"Transaksi '{exp_id}' tidak ditemukan atau gagal dihapus.")


def render_tab_riwayat(dm: DataManager, expenses: list[dict]) -> None:
    """Merender Tab 3 (Riwayat Pengeluaran) terhubung penuh ke DataManager."""
    if ui_components is not None and callable(getattr(ui_components, "render_riwayat_tab", None)):
        ui_components.render_riwayat_tab(dm, expenses)
        return

    st.subheader("Ringkasan Pengeluaran")
    total_transaksi = len(expenses)
    total_pengeluaran = sum(_extract_expense_amount(exp) for exp in expenses if isinstance(exp, dict))
    rata_rata = (total_pengeluaran / total_transaksi) if total_transaksi > 0 else 0

    col1, col2, col3 = st.columns(3)
    with col1:
        st.metric("Total Transaksi", total_transaksi)
    with col2:
        st.metric("Total Pengeluaran", format_rupiah(total_pengeluaran))
    with col3:
        st.metric("Rata-rata / Transaksi", format_rupiah(rata_rata))

    st.divider()
    _render_manual_expense_section(dm=dm)
    st.divider()
    _render_expense_history_section(dm=dm, expenses=expenses)


def main() -> None:
    """Entry point utama aplikasi Streamlit Meal Budget Optimizer."""
    st.set_page_config(
        page_title="Meal Budget Optimizer - Kantin UI",
        page_icon="🍽️",
        layout="wide",
        initial_sidebar_state="expanded",
    )

    dm = get_data_manager()
    optimizer = get_optimizer()

    menus = dm.load_menus()
    budget_data = dm.load_budget()
    expenses = dm.load_expenses()

    if ui_components is not None and callable(getattr(ui_components, "render_header", None)):
        ui_components.render_header(budget_data)
    else:
        st.title("🍽️ Meal Budget Optimizer")
        st.caption("Asisten pengatur budget makan dan rekomendasi menu kantin UI.")

    with st.sidebar:
        st.header("Status Aplikasi")
        st.write(f"**Periode Aktif:** {str(budget_data.get('periode_aktif', 'harian')).capitalize()}")
        st.write(f"**Pembaruan Budget:** {budget_data.get('updated_at', '-')}")
        if USING_FALLBACK_OPTIMIZER or USING_FALLBACK_UI:
            st.divider()
            if USING_FALLBACK_OPTIMIZER:
                st.caption("Mode kompatibilitas: menggunakan fallback internal untuk MealOptimizer.")
            if USING_FALLBACK_UI:
                st.caption("Mode kompatibilitas: menggunakan tampilan bawaan untuk komponen UI.")

    render_flash_message()

    tab_dashboard, tab_katalog, tab_riwayat = st.tabs(
        [
            "Dashboard & Rekomendasi",
            "Katalog & Tambah Menu",
            "Riwayat Pengeluaran",
        ],
        key="active_tab",
        on_change="rerun",
    )

    with tab_dashboard:
        render_tab_dashboard(
            dm=dm,
            optimizer=optimizer,
            menus=menus,
            budget_data=budget_data,
            expenses=expenses,
        )

    with tab_katalog:
        render_tab_katalog(dm=dm, optimizer=optimizer, menus=menus)

    with tab_riwayat:
        render_tab_riwayat(dm=dm, expenses=expenses)


if __name__ == "__main__":
    main()
