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


def set_flash_message(kind: str, message: str) -> None:
    """Menyimpan pesan notifikasi sementara di session_state agar bertahan setelah st.rerun()."""
    st.session_state["_flash_message"] = {"kind": kind, "message": message}


def render_flash_message() -> None:
    """Menampilkan dan menghapus pesan notifikasi sementara jika ada di session_state."""
    flash = st.session_state.pop("_flash_message", None)
    if not isinstance(flash, dict):
        return
    kind = flash.get("kind", "info")
    message = str(flash.get("message", ""))
    if not message:
        return
    if kind == "success":
        st.success(message)
    elif kind == "error":
        st.error(message)
    elif kind == "warning":
        st.warning(message)
    else:
        st.info(message)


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


def render_tab_katalog(dm: DataManager, optimizer: Any, menus: list[dict]) -> None:
    """Merender Tab 2 (Katalog & Tambah Menu) via ui_components atau placeholder terstruktur."""
    if ui_components is not None and callable(getattr(ui_components, "render_katalog_tab", None)):
        ui_components.render_katalog_tab(dm, optimizer, menus)
        return

    st.subheader("Katalog & Tambah Menu")
    st.metric("Total Menu Tersedia", len(menus))
    st.info("Integrasi penuh Tab 2 (Katalog & Tambah Menu) akan dilengkapi pada tahap berikutnya.")


def render_tab_riwayat(dm: DataManager, expenses: list[dict]) -> None:
    """Merender Tab 3 (Riwayat Pengeluaran) via ui_components atau placeholder terstruktur."""
    if ui_components is not None and callable(getattr(ui_components, "render_riwayat_tab", None)):
        ui_components.render_riwayat_tab(dm, expenses)
        return

    st.subheader("Riwayat Pengeluaran")
    st.metric("Total Transaksi Tercatat", len(expenses))
    st.info("Integrasi penuh Tab 3 (Riwayat Pengeluaran) akan dilengkapi pada tahap berikutnya.")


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
        ]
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
