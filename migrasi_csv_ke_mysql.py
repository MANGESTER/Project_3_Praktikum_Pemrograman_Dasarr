"""Memindahkan data dari file CSV (Proyek 2, folder data/) ke database MySQL (Proyek 3).

Jalankan sekali saja bila Anda sudah punya data di folder data/ dan ingin memakainya di database:
    python migrasi_csv_ke_mysql.py

PERHATIAN: isi database akan DITIMPA oleh data dari file CSV.
"""  # Dokumentasi program untuk menjelaskan fungsi migrasi dan peringatannya

import os  # Menggunakan modul os untuk mengelola folder dan lokasi file
import sys  # Menggunakan modul sys untuk menghentikan program jika terjadi kesalahan

from config import KONFIGURASI_DB  # Mengambil konfigurasi koneksi database MySQL
from models.exceptions import PenyimpananError  # Mengambil exception untuk menangani kesalahan penyimpanan
from services.alat_service import AlatService  # Mengimpor layanan untuk mengelola data alat
from services.log_service import LogService  # Mengimpor layanan untuk mencatat aktivitas sistem
from services.mahasiswa_service import MahasiswaService  # Mengimpor layanan untuk mengelola data mahasiswa
from services.penyimpanan_csv_service import PenyimpananCsv  # Mengimpor layanan untuk membaca data dari CSV
from services.penyimpanan_mysql_service import PenyimpananMysql  # Mengimpor layanan untuk menyimpan data ke MySQL
from services.transaksi_service import TransaksiService  # Mengimpor layanan untuk mengelola data transaksi

FOLDER_DATA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data")  # Menentukan lokasi folder data yang berisi file CSV berdasarkan lokasi file program


def main():  # Membuat fungsi utama untuk menjalankan proses migrasi data
    log = LogService()  # Membuat objek LogService untuk mencatat aktivitas program
    mahasiswa = MahasiswaService(log)  # Membuat objek layanan mahasiswa dengan menggunakan log
    alat = AlatService(log)  # Membuat objek layanan alat dengan menggunakan log
    transaksi = TransaksiService(mahasiswa, alat, log)  # Membuat objek layanan transaksi dengan data mahasiswa, alat, dan log

    # 1. baca file CSV  # Memberikan keterangan bahwa tahap pertama adalah membaca data CSV
    try:  # Memulai blok percobaan untuk menjalankan proses pembacaan CSV
        PenyimpananCsv(FOLDER_DATA, log, mahasiswa, alat, transaksi).muat()  # Membuat objek PenyimpananCsv dan memanggil muat() untuk membaca data CSV
    except PenyimpananError as e:  # Menangkap kesalahan penyimpanan jika file CSV gagal dibaca
        print(f"[!] File CSV tidak dapat dibaca: {e}")  # Menampilkan pesan kesalahan beserta penyebabnya
        sys.exit(1)  # Menghentikan program dengan kode 1 karena terjadi kesalahan
    print(f"Dibaca dari '{FOLDER_DATA}': {len(mahasiswa.semua())} mahasiswa, "  # Menampilkan lokasi folder dan jumlah data mahasiswa yang berhasil dibaca
          f"{len(alat.semua())} alat, {len(transaksi.semua())} transaksi.")  # Menampilkan jumlah data alat dan transaksi yang berhasil dibaca

    # 2. minta konfirmasi, lalu tulis ke MySQL  # Memberikan keterangan bahwa tahap kedua adalah meminta konfirmasi sebelum menyimpan data
    mysql_db = PenyimpananMysql(KONFIGURASI_DB, log, mahasiswa, alat, transaksi)  # Membuat objek PenyimpananMysql untuk menghubungkan data dengan database MySQL
    print(f"Isi database '{mysql_db.nama_database}' ({mysql_db.alamat}) akan DITIMPA oleh data di atas.")  # Menampilkan nama database dan alamat server serta memberi peringatan bahwa isinya akan ditimpa
    jawaban = input("Lanjutkan? (y/n): ").strip().lower()  # Meminta konfirmasi pengguna, menghapus spasi berlebih, dan mengubah jawaban menjadi huruf kecil
    if jawaban != "y":  # Memeriksa apakah jawaban pengguna bukan huruf y
        print("Dibatalkan. Tidak ada yang diubah.")  # Menampilkan pesan bahwa proses migrasi dibatalkan
        return  # Menghentikan fungsi main() sehingga data tidak disimpan ke MySQL
    try:  # Memulai blok percobaan untuk menyimpan data ke database MySQL
        mysql_db.simpan()  # Memanggil metode simpan() untuk memindahkan data CSV ke database MySQL
    except PenyimpananError as e:  # Menangkap kesalahan jika proses penyimpanan ke MySQL gagal
        print(f"[!] Gagal menyimpan ke database: {e}")  # Menampilkan pesan kesalahan beserta penyebabnya
        sys.exit(1)  # Menghentikan program dengan kode 1 karena penyimpanan gagal
    print("Selesai. Data berhasil dipindahkan ke MySQL.")  # Menampilkan pesan bahwa proses migrasi berhasil diselesaikan


if __name__ == "__main__":  # Memeriksa apakah file ini dijalankan secara langsung, bukan diimpor dari file lain
    main()  # Memanggil fungsi main() untuk memulai proses migrasi CSV ke MySQL