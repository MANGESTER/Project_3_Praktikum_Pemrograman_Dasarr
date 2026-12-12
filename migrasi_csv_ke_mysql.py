"""Memindahkan data dari file CSV (Proyek 2, folder data/) ke database MySQL (Proyek 3).

Jalankan sekali saja bila Anda sudah punya data di folder data/ dan ingin memakainya di database:
    python migrasi_csv_ke_mysql.py

PERHATIAN: isi database akan DITIMPA oleh data dari file CSV.
"""
import os
import sys

from config import KONFIGURASI_DB
from models.exceptions import PenyimpananError
from services.alat_service import AlatService
from services.log_service import LogService
from services.mahasiswa_service import MahasiswaService
from services.penyimpanan_csv_service import PenyimpananCsv
from services.penyimpanan_mysql_service import PenyimpananMysql
from services.transaksi_service import TransaksiService

FOLDER_DATA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data")


def main():
    log = LogService()
    mahasiswa = MahasiswaService(log)
    alat = AlatService(log)
    transaksi = TransaksiService(mahasiswa, alat, log)

    # 1. baca file CSV
    try:
        PenyimpananCsv(FOLDER_DATA, log, mahasiswa, alat, transaksi).muat()
    except PenyimpananError as e:
        print(f"[!] File CSV tidak dapat dibaca: {e}")
        sys.exit(1)
    print(f"Dibaca dari '{FOLDER_DATA}': {len(mahasiswa.semua())} mahasiswa, "
          f"{len(alat.semua())} alat, {len(transaksi.semua())} transaksi.")

    # 2. minta konfirmasi, lalu tulis ke MySQL
    mysql_db = PenyimpananMysql(KONFIGURASI_DB, log, mahasiswa, alat, transaksi)
    print(f"Isi database '{mysql_db.nama_database}' ({mysql_db.alamat}) akan DITIMPA oleh data di atas.")
    jawaban = input("Lanjutkan? (y/n): ").strip().lower()
    if jawaban != "y":
        print("Dibatalkan. Tidak ada yang diubah.")
        return
    try:
        mysql_db.simpan()
    except PenyimpananError as e:
        print(f"[!] Gagal menyimpan ke database: {e}")
        sys.exit(1)
    print("Selesai. Data berhasil dipindahkan ke MySQL.")


if __name__ == "__main__":
    main()
