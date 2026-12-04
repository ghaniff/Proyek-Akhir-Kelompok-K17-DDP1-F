from __future__ import annotations

import json
import logging
import os
import re
from pathlib import Path

logger = logging.getLogger(__name__)

_ID_PATTERN = re.compile(r"^M(\d+)$")
_REQUIRED_TEXT_FIELDS = ("nama", "tempat", "lokasi", "kategori")


class DataManager:
    """Mengelola penyimpanan data menu berbasis file JSON lokal."""

    def __init__(
        self,
        data_dir: str | Path = "data",
        menus_filename: str = "menus.json",
    ) -> None:
        """Inisialisasi path file menu dan pastikan folder penyimpanan tersedia."""
        self.data_dir = Path(data_dir)
        self.menus_file = self.data_dir / menus_filename
        self._ensure_data_dir()

    def _ensure_data_dir(self) -> None:
        """Membuat folder data/ secara otomatis jika belum ada."""
        self.data_dir.mkdir(parents=True, exist_ok=True)

    def _write_json_atomic(self, file_path: Path, payload: list[dict]) -> None:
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

    def load_menus(self) -> list[dict]:
        """Memuat daftar menu dari file JSON; mengembalikan [] jika belum ada atau rusak."""
        self._ensure_data_dir()
        try:
            with self.menus_file.open("r", encoding="utf-8") as file:
                data = json.load(file)
        except FileNotFoundError:
            logger.warning("File %s belum ditemukan; membuat file kosong [].", self.menus_file)
            try:
                self._write_json_atomic(self.menus_file, [])
            except OSError as err:
                logger.error("Gagal menginisialisasi %s: %s", self.menus_file, err)
            return []
        except json.JSONDecodeError as err:
            logger.error("Format JSON pada %s tidak valid atau kosong: %s", self.menus_file, err)
            return []
        except OSError as err:
            logger.error("Gagal membaca %s: %s", self.menus_file, err)
            return []

        if not isinstance(data, list) or any(not isinstance(item, dict) for item in data):
            logger.error("Struktur %s harus berupa list of dict.", self.menus_file)
            return []

        return data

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
