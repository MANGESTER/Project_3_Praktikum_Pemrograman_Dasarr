"""Mengecek koneksi Python ke MySQL (Laragon) sebelum menjalankan aplikasi.

Jalankan:  python cek_koneksi.py
"""  # docstring: keterangan file; program kecil ini hanya mengetes apakah Python bisa terhubung ke MySQL, dijalankan terpisah dari aplikasi utama
import sys  # mengimpor modul sys untuk sys.exit(), yaitu menghentikan program

from config import KONFIGURASI_DB  # mengimpor dictionary pengaturan koneksi (host, port, user, password, database) dari config.py

try:  # coba impor library MySQL
    import mysql.connector  # library penghubung ke MySQL
except ImportError:  # dijalankan bila library belum terpasang
    print("[X] Library mysql-connector-python belum terpasang.")  # tampilkan tanda gagal [X]
    print("    Jalankan: pip install mysql-connector-python")  # tampilkan cara memasangnya
    sys.exit(1)  # hentikan program; angka 1 artinya berakhir karena ada masalah (0 artinya normal)

print("Mencoba terhubung ke MySQL...")  # pesan awal agar pengguna tahu program sedang bekerja
print(f"    host     : {KONFIGURASI_DB['host']}")  # tampilkan alamat server dari config.py; f-string menyisipkan nilai ke dalam teks
print(f"    port     : {KONFIGURASI_DB['port']}")  # tampilkan nomor port (biasanya 3306)
print(f"    user     : {KONFIGURASI_DB['user']}")  # tampilkan nama pengguna MySQL (biasanya root); password sengaja tidak ditampilkan
print(f"    database : {KONFIGURASI_DB['database']}")  # tampilkan nama database yang dipakai aplikasi

try:  # coba membuka koneksi
    koneksi = mysql.connector.connect(host=KONFIGURASI_DB["host"], port=KONFIGURASI_DB["port"],  # connect(...) membuka koneksi ke server MySQL dengan host dan port dari config
                                      user=KONFIGURASI_DB["user"], password=KONFIGURASI_DB["password"],  # user dan password dari config
                                      connection_timeout=5)  # menyerah setelah 5 detik; database tidak dipilih di sini, jadi tes ini tetap bisa jalan walau database belum dibuat
except mysql.connector.Error as e:  # tangkap semua error dari library MySQL; as e = simpan di variabel e
    print(f"[X] Gagal terhubung: {e}")  # tampilkan penyebab asli dari MySQL (ini yang perlu dibaca bila gagal)
    print("    Pastikan Laragon sudah dijalankan (Start All) dan MySQL berstatus running.")  # saran 1: nyalakan MySQL
    print("    Periksa juga DB_HOST, DB_PORT, DB_USER, dan DB_PASSWORD di config.py.")  # saran 2: periksa pengaturan di config.py
    sys.exit(1)  # hentikan program karena koneksi gagal

kursor = koneksi.cursor()  # cursor() membuat kursor, alat untuk menjalankan perintah SQL
kursor.execute("SELECT VERSION()")  # execute(...) menjalankan SQL; VERSION() meminta versi server MySQL
versi = kursor.fetchone()[0]  # fetchone() mengambil satu baris hasil; [0] mengambil kolom pertamanya, yaitu teks versi
if isinstance(versi, (bytes, bytearray)):  # isinstance(x, tipe) memeriksa apakah versi bertipe bytes/bytearray (data mentah)
    versi = versi.decode("utf-8")  # decode("utf-8") mengubah data mentah menjadi teks biasa
kursor.execute("SHOW DATABASES")  # meminta daftar semua database di server
daftar_database = []  # list kosong untuk menampung nama-nama database
for baris in kursor.fetchall():  # fetchall() mengambil semua baris hasil; for memeriksanya satu per satu
    nama = baris[0]  # nama database ada di kolom pertama tiap baris
    if isinstance(nama, (bytes, bytearray)):  # sebagian versi library mengembalikan bytes
        nama = nama.decode("utf-8")  # ubah menjadi teks biasa
    daftar_database.append(nama)  # append() menambahkan nama ke akhir list
kursor.close()  # menutup kursor
koneksi.close()  # menutup koneksi agar tidak menggantung

print(f"[OK] Terhubung. Versi server: {versi}")  # tanda berhasil [OK] beserta versi server MySQL
if KONFIGURASI_DB["database"] in daftar_database:  # memeriksa apakah nama database aplikasi ada di daftar database server
    print(f"[OK] Database '{KONFIGURASI_DB['database']}' sudah ada.")  # bila ada: beri tahu bahwa database sudah ada
else:  # bila tidak ada
    print(f"[i] Database '{KONFIGURASI_DB['database']}' belum ada. Tidak masalah: dibuat otomatis saat main.py dijalankan.")  # bukan error; PenyimpananMysql membuatnya otomatis saat main.py jalan
print("Selanjutnya jalankan: python main.py")  # petunjuk langkah berikutnya