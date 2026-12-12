import sys

from config import KONFIGURASI_DB
from models.exceptions import PenyimpananError
from services.alat_service import AlatService
from services.log_service import LogService
from services.mahasiswa_service import MahasiswaService
from services.penyimpanan_mysql_service import PenyimpananMysql
from services.statistik_service import StatistikService
from services.transaksi_service import TransaksiService
from ui.menu import MenuCLI


def main():
    log = LogService()
    mahasiswa = MahasiswaService(log)
    alat = AlatService(log)
    transaksi = TransaksiService(mahasiswa, alat, log)
    statistik = StatistikService(transaksi)
    penyimpanan = PenyimpananMysql(KONFIGURASI_DB, log, mahasiswa, alat, transaksi)

    try:
        penyimpanan.muat()
    except PenyimpananError as e:
        print(f"[!] Data di database tidak dapat dimuat: {e}")
        print("    Program dihentikan agar data di database tidak tertimpa.")
        print("    Periksa: Laragon sudah Start All dan pengaturan di config.py sudah benar.")
        print("    Untuk mengecek koneksi, jalankan: python cek_koneksi.py")
        sys.exit(1)

    print(f"Terhubung ke database '{penyimpanan.nama_database}' ({penyimpanan.alamat}): "
          f"{len(mahasiswa.semua())} mahasiswa, {len(alat.semua())} alat, {len(transaksi.semua())} transaksi.")
    try:
        MenuCLI(mahasiswa, alat, transaksi, statistik, log, penyimpanan).jalan()
    except (KeyboardInterrupt, EOFError):
        print("\nProgram dihentikan. Menyimpan data...")
        try:
            penyimpanan.simpan()
        except PenyimpananError as e:
            print(f"[!] PERINGATAN: data belum tersimpan ke database. {e}")


if __name__ == "__main__":
    main()
