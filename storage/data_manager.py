from __future__ import annotations

import json
import logging
import os
import re
import uuid
from datetime import date, datetime, timedelta
from pathlib import Path

logger = logging.getLogger(__name__)

_ID_PATTERN = re.compile(r"^M(\d+)$")
_REQUIRED_TEXT_FIELDS = ("nama", "tempat", "lokasi", "kategori")
_BUDGET_NUMERIC_FIELDS = ("total_budget", "budget_harian", "budget_mingguan", "budget_bulanan")
_EXPENSE_NUMERIC_FIELDS = ("total_harga", "harga", "nominal")


class DataManager:
    """Mengelola penyimpanan data menu, budget, dan pengeluaran berbasis file JSON lokal."""

    def __init__(
        self,
        data_dir: str | Path = "data",
        menus_filename: str = "menus.json",
        budget_filename: str = "budget.json",
        expenses_filename: str = "expenses.json",
    ) -> None:
        """Inisialisasi path penyimpanan dan pastikan folder data/ tersedia."""
        self.data_dir = Path(data_dir)
        self.menus_file = self.data_dir / menus_filename
        self.budget_file = self.data_dir / budget_filename
        self.expenses_file = self.data_dir / expenses_filename
        self._ensure_data_dir()

    def _ensure_data_dir(self) -> None:
        """Membuat folder data/ secara otomatis jika belum ada."""
        self.data_dir.mkdir(parents=True, exist_ok=True)

    @staticmethod
    def _is_non_negative_number(value: object) -> bool:
        """Memeriksa apakah nilai berupa int/float non-negatif (bukan bool)."""
        return type(value) in (int, float) and value >= 0

    @staticmethod
    def _serialize_json_value(value: object) -> object:
        """Mengonversi objek date/datetime (termasuk bersarang) agar JSON-serializable."""
        if isinstance(value, datetime):
            return value.isoformat()
        if isinstance(value, date):
            return value.isoformat()
        if isinstance(value, dict):
            return {k: DataManager._serialize_json_value(v) for k, v in value.items()}
        if isinstance(value, list):
            return [DataManager._serialize_json_value(item) for item in value]
        return value

    def _write_json_atomic(self, file_path: Path, payload: dict | list) -> None:
        """Menulis data JSON ke file sementara lalu mengganti file target secara atomik."""
        self._ensure_data_dir()
        temp_file = file_path.with_suffix(".json.tmp")
        try:
            with temp_file.open("w", encoding="utf-8") as file:
                json.dump(payload, file, indent=2, ensure_ascii=False)
            os.replace(temp_file, file_path)
        except (TypeError, ValueError, OSError) as err:
            if temp_file.exists():
                try:
                    temp_file.unlink()
                except OSError:
                    pass
            logger.error("Gagal menyimpan %s: %s", file_path, err)
            raise

    def _load_json_list(self, file_path: Path) -> list[dict]:
        """Memuat file JSON berbentuk list of dict; mengembalikan [] jika belum ada/rusak."""
        self._ensure_data_dir()
        try:
            with file_path.open("r", encoding="utf-8") as file:
                data = json.load(file)
        except FileNotFoundError:
            logger.warning("File %s belum ditemukan; membuat file kosong [].", file_path)
            try:
                self._write_json_atomic(file_path, [])
            except OSError as err:
                logger.error("Gagal menginisialisasi %s: %s", file_path, err)
            return []
        except json.JSONDecodeError as err:
            logger.error("Format JSON pada %s tidak valid atau kosong: %s", file_path, err)
            return []
        except OSError as err:
            logger.error("Gagal membaca %s: %s", file_path, err)
            return []

        if not isinstance(data, list) or any(not isinstance(item, dict) for item in data):
            logger.error("Struktur %s harus berupa list of dict.", file_path)
            return []

        return data

    def _generate_next_menu_id(self, menus: list[dict]) -> str:
        """Menghasilkan ID menu berikutnya berdasarkan angka terbesar (mis. M16)."""
        max_num = 0
        for menu in menus:
            menu_id = menu.get("id")
            if isinstance(menu_id, str):
                match = _ID_PATTERN.match(menu_id.strip())
                if match:
                    max_num = max(max_num, int(match.group(1)))
        return f"M{max_num + 1}"

    def _validate_menu_input(self, menu_baru: dict) -> dict:
        """Memvalidasi dan menormalkan struktur input menu baru."""
        if not isinstance(menu_baru, dict):
            raise ValueError("menu_baru harus berupa dict.")

        for field in _REQUIRED_TEXT_FIELDS:
            value = menu_baru.get(field)
            if not isinstance(value, str) or not value.strip():
                raise ValueError(f"Field '{field}' wajib berupa string yang tidak kosong.")

        harga_dasar = menu_baru.get("harga_dasar")
        if type(harga_dasar) is not int or harga_dasar < 0:
            raise ValueError("Field 'harga_dasar' wajib berupa integer >= 0.")

        raw_addons = menu_baru.get("add-ons", [])
        if not isinstance(raw_addons, list):
            raise ValueError("Field 'add-ons' harus berupa list.")

        validated_addons: list[dict] = []
        for idx, addon in enumerate(raw_addons):
            if not isinstance(addon, dict):
                raise ValueError(f"Add-on pada indeks {idx} harus berupa dict.")
            addon_nama = addon.get("nama")
            addon_harga = addon.get("harga")
            if not isinstance(addon_nama, str) or not addon_nama.strip():
                raise ValueError(f"Nama add-on pada indeks {idx} wajib berupa string tidak kosong.")
            if type(addon_harga) is not int or addon_harga < 0:
                raise ValueError(f"Harga add-on pada indeks {idx} wajib berupa integer >= 0.")
            validated_addons.append(
                {
                    "nama": addon_nama.strip(),
                    "harga": addon_harga,
                }
            )

        favorit = menu_baru.get("favorit", False)
        if type(favorit) is not bool:
            raise ValueError("Field 'favorit' harus berupa boolean.")

        return {
            "nama": menu_baru["nama"].strip(),
            "tempat": menu_baru["tempat"].strip(),
            "lokasi": menu_baru["lokasi"].strip(),
            "kategori": menu_baru["kategori"].strip(),
            "harga_dasar": harga_dasar,
            "add-ons": validated_addons,
            "favorit": favorit,
        }

    @staticmethod
    def _default_budget() -> dict:
        """Mengembalikan struktur nilai default untuk data/budget.json."""
        hari_ini = date.today()
        return {
            "total_budget": 300000,
            "tgl_mulai": hari_ini.isoformat(),
            "tgl_selesai": (hari_ini + timedelta(days=6)).isoformat(),
            "custom_hari_ini": None,
            "custom_tanggal": None,
            "budget_harian": 50000,
            "budget_mingguan": 300000,
            "budget_bulanan": 1200000,
            "periode_aktif": "harian",
            "updated_at": hari_ini.isoformat(),
        }

    @staticmethod
    def _generate_expense_id(existing_ids: set[str]) -> str:
        """Menghasilkan ID pengeluaran unik dengan format EXP-XXXXXXXX."""
        while True:
            candidate = f"EXP-{uuid.uuid4().hex[:8].upper()}"
            if candidate not in existing_ids:
                return candidate

    @staticmethod
    def _normalize_tanggal(raw_tanggal: object) -> str:
        """Menormalkan tanggal ke format ISO YYYY-MM-DD (default tanggal hari ini)."""
        if raw_tanggal is None:
            return date.today().isoformat()
        if isinstance(raw_tanggal, datetime):
            return raw_tanggal.date().isoformat()
        if isinstance(raw_tanggal, date):
            return raw_tanggal.isoformat()
        if isinstance(raw_tanggal, str):
            cleaned = raw_tanggal.strip()
            if not cleaned:
                return date.today().isoformat()
            try:
                return date.fromisoformat(cleaned).isoformat()
            except ValueError as err:
                raise ValueError("Format tanggal harus YYYY-MM-DD.") from err
        raise ValueError("Field 'tanggal' harus berupa string YYYY-MM-DD, date, atau None.")

    def load_menus(self) -> list[dict]:
        """Memuat daftar menu dari file JSON; mengembalikan [] jika belum ada atau rusak."""
        return self._load_json_list(self.menus_file)

    def save_menus(self, menus: list[dict]) -> None:
        """Menyimpan daftar menu ke file JSON secara atomik."""
        if not isinstance(menus, list) or any(not isinstance(item, dict) for item in menus):
            raise ValueError("Data menus harus berupa list of dict.")
        self._write_json_atomic(self.menus_file, menus)

    def tambah_menu(self, menu_baru: dict) -> dict:
        """Memvalidasi menu baru, membuat ID otomatis (mis. M16), dan menyimpannya."""
        normalized = self._validate_menu_input(menu_baru)
        menus = self.load_menus()
        new_id = self._generate_next_menu_id(menus)

        menu_lengkap = {
            "id": new_id,
            "nama": normalized["nama"],
            "tempat": normalized["tempat"],
            "lokasi": normalized["lokasi"],
            "kategori": normalized["kategori"],
            "harga_dasar": normalized["harga_dasar"],
            "add-ons": normalized["add-ons"],
            "favorit": normalized["favorit"],
        }
        menus.append(menu_lengkap)
        self.save_menus(menus)
        return menu_lengkap

    def toggle_favorit(self, menu_id: str) -> bool | None:
        """Membalik status favorit suatu menu berdasarkan ID dan menyimpannya."""
        if not isinstance(menu_id, str) or not menu_id.strip():
            logger.warning("ID menu tidak valid: %r", menu_id)
            return None

        menus = self.load_menus()
        for menu in menus:
            if menu.get("id") == menu_id:
                status_baru = not bool(menu.get("favorit", False))
                menu["favorit"] = status_baru
                self.save_menus(menus)
                return status_baru

        logger.warning("Menu dengan ID '%s' tidak ditemukan.", menu_id)
        return None

    def load_budget(self) -> dict:
        """Memuat konfigurasi budget dari JSON; membuat/mengembalikan default jika belum ada atau rusak."""
        self._ensure_data_dir()
        default_budget = self._default_budget()
        try:
            with self.budget_file.open("r", encoding="utf-8") as file:
                data = json.load(file)
        except FileNotFoundError:
            logger.warning("File %s belum ditemukan; membuat budget default.", self.budget_file)
            try:
                self._write_json_atomic(self.budget_file, default_budget)
            except OSError as err:
                logger.error("Gagal menginisialisasi %s: %s", self.budget_file, err)
            return default_budget
        except json.JSONDecodeError as err:
            logger.error("Format JSON pada %s tidak valid atau kosong: %s", self.budget_file, err)
            return default_budget
        except OSError as err:
            logger.error("Gagal membaca %s: %s", self.budget_file, err)
            return default_budget

        if not isinstance(data, dict):
            logger.error("Struktur %s harus berupa dict.", self.budget_file)
            return default_budget

        merged = {**default_budget, **data}
        hari_ini = date.today()
        raw_selesai = merged.get("tgl_selesai")
        if isinstance(raw_selesai, str) and raw_selesai.strip():
            try:
                tgl_selesai = date.fromisoformat(raw_selesai.strip()[:10])
                if hari_ini > tgl_selesai:
                    logger.info(
                        "Periode budget (%s) telah berakhir; mengubah tgl_mulai dan tgl_selesai menjadi %s.",
                        tgl_selesai.isoformat(),
                        hari_ini.isoformat(),
                    )
                    merged["tgl_mulai"] = hari_ini.isoformat()
                    merged["tgl_selesai"] = hari_ini.isoformat()
                    merged["custom_hari_ini"] = None
                    merged["custom_tanggal"] = None
                    try:
                        self._write_json_atomic(self.budget_file, self._serialize_json_value(merged))
                    except OSError as err:
                        logger.error("Gagal memperbarui periode kedaluwarsa di %s: %s", self.budget_file, err)
            except ValueError:
                pass

        return merged

    def save_budget(self, budget_data: dict) -> None:
        """Memvalidasi dan menyimpan data budget ke file JSON secara atomik."""
        if not isinstance(budget_data, dict):
            raise ValueError("budget_data harus berupa dict.")

        data_to_save = dict(budget_data)
        for field in _BUDGET_NUMERIC_FIELDS:
            if field in data_to_save and not self._is_non_negative_number(data_to_save[field]):
                raise ValueError(f"Field '{field}' wajib berupa angka >= 0.")

        if "tgl_mulai" in data_to_save:
            data_to_save["tgl_mulai"] = self._normalize_tanggal(data_to_save["tgl_mulai"])
        if "tgl_selesai" in data_to_save:
            data_to_save["tgl_selesai"] = self._normalize_tanggal(data_to_save["tgl_selesai"])
        if "tgl_mulai" in data_to_save and "tgl_selesai" in data_to_save:
            tgl_mulai_dt = date.fromisoformat(data_to_save["tgl_mulai"])
            tgl_selesai_dt = date.fromisoformat(data_to_save["tgl_selesai"])
            if tgl_selesai_dt < tgl_mulai_dt:
                raise ValueError("Tanggal selesai tidak boleh lebih awal dari tanggal mulai.")
            if date.today() > tgl_selesai_dt:
                hari_ini_iso = date.today().isoformat()
                data_to_save["tgl_mulai"] = hari_ini_iso
                data_to_save["tgl_selesai"] = hari_ini_iso
                data_to_save["custom_hari_ini"] = None
                data_to_save["custom_tanggal"] = None

        if data_to_save.get("custom_hari_ini") is not None:
            if not self._is_non_negative_number(data_to_save["custom_hari_ini"]):
                raise ValueError("Field 'custom_hari_ini' wajib berupa angka >= 0.")
            data_to_save["custom_hari_ini"] = int(round(float(data_to_save["custom_hari_ini"])))
            data_to_save["custom_tanggal"] = self._normalize_tanggal(data_to_save.get("custom_tanggal"))
        elif "custom_hari_ini" in data_to_save:
            data_to_save["custom_tanggal"] = None

        updated_at = data_to_save.get("updated_at")
        if updated_at is None or (isinstance(updated_at, str) and not updated_at.strip()):
            data_to_save["updated_at"] = date.today().isoformat()
        elif isinstance(updated_at, datetime):
            data_to_save["updated_at"] = updated_at.date().isoformat()
        elif isinstance(updated_at, date):
            data_to_save["updated_at"] = updated_at.isoformat()

        serialized = self._serialize_json_value(data_to_save)
        self._write_json_atomic(self.budget_file, serialized)

    def load_expenses(self) -> list[dict]:
        """Memuat daftar riwayat pengeluaran dari file JSON."""
        return self._load_json_list(self.expenses_file)

    def save_expenses(self, expenses: list[dict]) -> None:
        """Menyimpan daftar pengeluaran ke file JSON secara atomik."""
        if not isinstance(expenses, list) or any(not isinstance(item, dict) for item in expenses):
            raise ValueError("Data expenses harus berupa list of dict.")
        self._write_json_atomic(self.expenses_file, expenses)

    def tambah_expense(self, expense_data: dict) -> dict:
        """Menambahkan catatan pengeluaran baru dengan ID unik dan tanggal otomatis jika kosong."""
        if not isinstance(expense_data, dict):
            raise ValueError("expense_data harus berupa dict.")

        for field in _EXPENSE_NUMERIC_FIELDS:
            if field in expense_data and not self._is_non_negative_number(expense_data[field]):
                raise ValueError(f"Field '{field}' wajib berupa angka >= 0.")

        expenses = self.load_expenses()
        existing_ids = {str(item.get("id")) for item in expenses if item.get("id")}

        raw_id = expense_data.get("id")
        if raw_id is None or (isinstance(raw_id, str) and not raw_id.strip()):
            expense_id = self._generate_expense_id(existing_ids)
        elif isinstance(raw_id, str):
            expense_id = raw_id.strip()
            if expense_id in existing_ids:
                raise ValueError(f"Expense dengan ID '{expense_id}' sudah ada.")
        else:
            raise ValueError("Field 'id' harus berupa string.")

        tanggal = self._normalize_tanggal(expense_data.get("tanggal"))

        expense_lengkap: dict = {
            "id": expense_id,
            "tanggal": tanggal,
        }
        for key, value in expense_data.items():
            if key in ("id", "tanggal"):
                continue
            expense_lengkap[key] = self._serialize_json_value(value)

        expenses.append(expense_lengkap)
        self.save_expenses(expenses)
        return expense_lengkap

    def hapus_expense(self, expense_id: str) -> bool:
        """Menghapus catatan pengeluaran berdasarkan ID dan menyimpan perubahannya."""
        if not isinstance(expense_id, str) or not expense_id.strip():
            logger.warning("ID expense tidak valid: %r", expense_id)
            return False

        expenses = self.load_expenses()
        expenses_baru = [item for item in expenses if item.get("id") != expense_id]
        if len(expenses_baru) == len(expenses):
            logger.warning("Expense dengan ID '%s' tidak ditemukan.", expense_id)
            return False

        self.save_expenses(expenses_baru)
        return True
