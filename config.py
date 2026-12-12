"""Pengaturan koneksi ke database MySQL (Proyek 3).

Nilai bawaan di bawah ini sesuai dengan Laragon:
    - MySQL berjalan di komputer sendiri (127.0.0.1), port 3306
    - user "root" dengan password KOSONG

Bila Anda mengubah password MySQL, isi DB_PASSWORD di sini. Jangan commit password asli ke GitHub.
"""

DB_HOST = "127.0.0.1"
DB_PORT = 3306
DB_USER = "root"
DB_PASSWORD = ""
DB_NAME = "lab_peminjaman"   # dibuat otomatis oleh program bila belum ada

# Dikirim ke PenyimpananMysql (lihat main.py)
KONFIGURASI_DB = {
    "host": DB_HOST,
    "port": DB_PORT,
    "user": DB_USER,
    "password": DB_PASSWORD,
    "database": DB_NAME,
}
