"""Mengecek koneksi Python ke MySQL (Laragon) sebelum menjalankan aplikasi.

Jalankan:  python cek_koneksi.py
"""
import sys

from config import KONFIGURASI_DB

try:
    import mysql.connector
except ImportError:
    print("[X] Library mysql-connector-python belum terpasang.")
    print("    Jalankan: pip install mysql-connector-python")
    sys.exit(1)

print("Mencoba terhubung ke MySQL...")
print(f"    host     : {KONFIGURASI_DB['host']}")
print(f"    port     : {KONFIGURASI_DB['port']}")
print(f"    user     : {KONFIGURASI_DB['user']}")
print(f"    database : {KONFIGURASI_DB['database']}")

try:
    koneksi = mysql.connector.connect(host=KONFIGURASI_DB["host"], port=KONFIGURASI_DB["port"],
                                      user=KONFIGURASI_DB["user"], password=KONFIGURASI_DB["password"],
                                      connection_timeout=5)
except mysql.connector.Error as e:
    print(f"[X] Gagal terhubung: {e}")
    print("    Pastikan Laragon sudah dijalankan (Start All) dan MySQL berstatus running.")
    print("    Periksa juga DB_HOST, DB_PORT, DB_USER, dan DB_PASSWORD di config.py.")
    sys.exit(1)

kursor = koneksi.cursor()
kursor.execute("SELECT VERSION()")
versi = kursor.fetchone()[0]
if isinstance(versi, (bytes, bytearray)):
    versi = versi.decode("utf-8")
kursor.execute("SHOW DATABASES")
daftar_database = []
for baris in kursor.fetchall():
    nama = baris[0]
    if isinstance(nama, (bytes, bytearray)):  # sebagian versi library mengembalikan bytes
        nama = nama.decode("utf-8")
    daftar_database.append(nama)
kursor.close()
koneksi.close()

print(f"[OK] Terhubung. Versi server: {versi}")
if KONFIGURASI_DB["database"] in daftar_database:
    print(f"[OK] Database '{KONFIGURASI_DB['database']}' sudah ada.")
else:
    print(f"[i] Database '{KONFIGURASI_DB['database']}' belum ada. Tidak masalah: dibuat otomatis saat main.py dijalankan.")
print("Selanjutnya jalankan: python main.py")
