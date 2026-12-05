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