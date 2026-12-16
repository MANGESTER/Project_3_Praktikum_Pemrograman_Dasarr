"""Penyimpanan permanen ke database MySQL (Proyek 3).

Data aplikasi disimpan di 6 tabel (lihat database/schema.sql):

    mahasiswa          nim, nama, no_hp
    alat               kode, nama, kategori, kondisi, status
    kategori           nama
    transaksi          id, nim, tanggal_pinjam, batas_kembali, status
    detail_transaksi   id_transaksi, kode_alat, tanggal_kembali, kondisi_kembali, terlambat
    log_aktivitas      nomor, waktu, pesan

Status "aktif" mahasiswa dan alat TIDAK disimpan; dihitung ulang dari transaksi saat data dimuat,
sehingga tidak mungkin berbeda dengan isi transaksi.

Alur kerja (sama seperti versi CSV, hanya tempat penyimpanannya yang berganti):
    muat()   -> baca semua tabel, periksa isinya, lalu isi service (dipanggil saat program mulai)
    simpan() -> samakan isi database dengan data di memori (dipanggil setelah setiap aksi berhasil)

simpan() bekerja dalam SATU TRANSAKSI database: hapus isi semua tabel, tulis ulang dari memori,
lalu commit. Bila gagal di tengah jalan, rollback membatalkan semuanya sehingga database tetap
seperti sebelumnya (tidak ada data setengah tertulis).
"""
import os  # mengimpor modul os untuk bekerja dengan path (lokasi) file dan folder
from datetime import datetime  # mengimpor class datetime untuk mengubah teks waktu menjadi tipe waktu dan sebaliknya

try:  # try: mencoba menjalankan kode di bawahnya; bila gagal, pindah ke except
    import mysql.connector  # mengimpor library penghubung ke MySQL (pip install mysql-connector-python)
except ImportError:  # dijalankan bila library di atas belum terpasang
    mysql = None  # library belum dipasang; None = penanda tidak ada, supaya program tidak langsung crash dan PenyimpananMysql memberi pesan yang jelas

from models.alat import (Alat, Kondisi_Baik, Kondisi_Valid, Status_Dipinjam, Status_Pemeliharaan,  # mengimpor class Alat dan konstanta kondisi/status alat
                         Status_Rusak, Status_Tersedia, Status_Valid)  # lanjutan impor; "Valid" = daftar nilai yang sah
from models.exceptions import LabError, PenyimpananError  # LabError = induk semua error aplikasi; PenyimpananError = gagal akses database
from models.mahasiswa import Mahasiswa  # mengimpor class Mahasiswa
from models.transaksi import Transaksi, status_dipinjam, status_sebagian, status_selesai, status_valid  # class Transaksi + konstanta status transaksi

FORMAT_WAKTU = "%Y-%m-%d %H:%M"  # format waktu di LogService: tahun-bulan-tanggal jam:menit, contoh "2026-12-13 23:00"
LOKASI_SKEMA = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "database", "schema.sql")  # abspath(__file__)=path lengkap file ini; dirname dua kali=naik ke folder proyek; join=gabung jadi path database/schema.sql

# Urutan menghapus: tabel anak dulu (detail_transaksi), baru tabel induknya
TABEL_UNTUK_DIHAPUS = ("detail_transaksi", "transaksi", "alat", "kategori", "mahasiswa", "log_aktivitas")  # tuple nama tabel yang dikosongkan saat simpan(), urut anak ke induk agar foreign key tidak menolak

SQL_TAMBAH_MAHASISWA = "INSERT INTO mahasiswa (nim, nama, no_hp) VALUES (%s, %s, %s)"  # SQL memasukkan satu mahasiswa; %s = tempat nilai yang diisi aman oleh library (mencegah SQL injection)
SQL_TAMBAH_ALAT = "INSERT INTO alat (kode, nama, kategori, kondisi, status) VALUES (%s, %s, %s, %s, %s)"  # SQL memasukkan satu alat
SQL_TAMBAH_KATEGORI = "INSERT INTO kategori (nama) VALUES (%s)"  # SQL memasukkan satu kategori
SQL_TAMBAH_TRANSAKSI = ("INSERT INTO transaksi (id, nim, tanggal_pinjam, batas_kembali, status) "  # SQL memasukkan satu transaksi; dua string dalam kurung otomatis tersambung
                        "VALUES (%s, %s, %s, %s, %s)")  # sambungan SQL di atas
SQL_TAMBAH_DETAIL = ("INSERT INTO detail_transaksi (id_transaksi, kode_alat, tanggal_kembali, kondisi_kembali, terlambat) "  # SQL memasukkan satu alat dalam satu transaksi
                     "VALUES (%s, %s, %s, %s, %s)")  # sambungan SQL di atas
SQL_TAMBAH_LOG = "INSERT INTO log_aktivitas (nomor, waktu, pesan) VALUES (%s, %s, %s)"  # SQL memasukkan satu catatan log


def teks(nilai):  # fungsi pembantu: memastikan nilai dari database berupa teks biasa
    """Pastikan nilai dari database berupa str.

    Beberapa versi library mengembalikan bytes untuk kolom dengan collation _bin."""  # docstring: keterangan fungsi, tidak dijalankan
    if isinstance(nilai, (bytes, bytearray)):  # isinstance(x, tipe) memeriksa apakah x bertipe tertentu; di sini bytes/bytearray (data mentah)
        return nilai.decode("utf-8")  # decode("utf-8") mengubah data mentah menjadi teks; return mengirim hasilnya
    return nilai  # selain itu nilai sudah berupa teks, kembalikan apa adanya


class PenyimpananMysql:  # class yang membaca (muat) dan menulis (simpan) seluruh data aplikasi ke MySQL
    """Membaca (muat) dan menulis (simpan) seluruh data aplikasi ke database MySQL."""  # docstring: keterangan class

    def __init__(self, konfigurasi, log, mahasiswa_service, alat_service, transaksi_service):  # konstruktor: dijalankan sekali saat objek dibuat di main.py; self = objek itu sendiri
        # konfigurasi: dict berisi host, port, user, password, database (lihat config.py)
        self._konfigurasi = konfigurasi  # simpan pengaturan koneksi; awalan _ = hanya dipakai di dalam class ini
        self._log = log  # simpan service log
        self._mhs = mahasiswa_service  # simpan service mahasiswa
        self._alat = alat_service  # simpan service alat
        self._trx = transaksi_service  # simpan service transaksi
        self._siap = False  # sudah memastikan database dan tabel ada? False = belum dicek

    @property  # @property: method ini bisa dibaca seperti atribut biasa, tanpa tanda kurung
    def nama_database(self):  # dipakai sebagai obj.nama_database
        return self._konfigurasi["database"]  # ambil nilai "database" dari konfigurasi, mis. "lab_peminjaman"

    @property  # bisa dibaca seperti atribut: obj.alamat
    def alamat(self):  # alamat server MySQL
        return f"{self._konfigurasi['host']}:{self._konfigurasi['port']}"  # f-string menyusun teks dari host dan port, mis. "127.0.0.1:3306"

    # ------------------------------------------------------------------ KONEKSI
    def _pesan_error(self, e):  # menerjemahkan error teknis MySQL menjadi pesan yang mudah dipahami; e = objek error
        """Ubah error MySQL menjadi pesan yang mudah dipahami."""  # docstring: keterangan method
        kode = getattr(e, "errno", None)  # getattr(objek, nama, bawaan) mengambil atribut errno (nomor error MySQL); bila tidak ada, hasilnya None
        if kode == 2003 or kode == 2002:  # nomor 2003/2002 = server MySQL tidak bisa dihubungi
            return (f"Tidak dapat terhubung ke MySQL di {self.alamat}. "  # kembalikan pesan yang menyebut alamat server
                    "Pastikan Laragon sudah dijalankan (tombol Start All) dan MySQL berstatus running.")  # sambungan pesan: cara memperbaikinya
        if kode == 1045:  # nomor 1045 = username/password ditolak
            return "Username atau password MySQL salah. Periksa DB_USER dan DB_PASSWORD di config.py."  # pesan yang menunjuk ke config.py
        if kode == 1049 or kode == 1146:  # 1049 = database tidak ada; 1146 = tabel tidak ada
            return ("Database atau tabel tidak ditemukan (mungkin terhapus). "  # pesan bahwa yang dicari tidak ada
                    "Akan dibuat ulang otomatis pada penyimpanan berikutnya.")  # sambungan pesan: akan dibuat ulang otomatis
        return f"Kesalahan MySQL: {e}"  # error lain: tampilkan pesan asli dari MySQL

    def _buka_koneksi(self, dengan_database=True):  # membuka koneksi baru ke MySQL; dengan_database=False dipakai saat database belum ada
        """Buka koneksi baru ke MySQL. Koneksi dibuka saat dibutuhkan dan ditutup setelah selesai."""  # docstring: keterangan method
        if mysql is None:  # library tadi gagal diimpor (nilainya None)
            raise PenyimpananError("Library 'mysql-connector-python' belum terpasang. "  # raise = melempar error; pesannya menjelaskan masalahnya
                                   "Jalankan: pip install mysql-connector-python")  # sambungan pesan: cara memasang library
        k = self._konfigurasi  # singkatan agar penulisan berikutnya lebih pendek
        try:  # coba buka koneksi
            if dengan_database:  # bila koneksi harus langsung memilih database
                return mysql.connector.connect(host=k["host"], port=k["port"], user=k["user"],  # connect(...) membuka koneksi ke server MySQL dengan host, port, dan user
                                               password=k["password"], database=k["database"],  # password dan nama database yang dipilih
                                               charset="utf8mb4", connection_timeout=5)  # utf8mb4 = semua huruf didukung; timeout 5 = menyerah setelah 5 detik
            return mysql.connector.connect(host=k["host"], port=k["port"], user=k["user"],  # koneksi tanpa memilih database (dipakai saat database akan dibuat)
                                           password=k["password"], charset="utf8mb4", connection_timeout=5)  # password, charset, dan batas waktu 5 detik
        except mysql.connector.Error as e:  # tangkap semua error dari library MySQL; as e = simpan di variabel e
            if getattr(e, "errno", None) == 1049:  # nomor 1049 = database tidak ada
                self._siap = False  # database terhapus: dibuat ulang saat penyimpanan berikutnya
            raise PenyimpananError(self._pesan_error(e))  # ubah error teknis menjadi PenyimpananError dengan pesan yang mudah dipahami

    @staticmethod  # @staticmethod: method ini tidak memakai self, jadi bisa dipanggil tanpa objek
    def _batalkan(koneksi):  # membatalkan perubahan yang belum di-commit
        """Rollback; bila koneksi sudah putus, abaikan saja (server otomatis membatalkan)."""  # docstring: keterangan method
        try:  # coba batalkan
            koneksi.rollback()  # rollback() membatalkan semua perubahan yang belum di-commit
        except mysql.connector.Error:  # bila koneksi sudah putus sehingga rollback gagal
            pass  # pass = tidak melakukan apa pun; MySQL sudah membatalkannya sendiri

    def _baca_skema(self):  # membaca schema.sql lalu memecahnya menjadi daftar perintah SQL
        """Baca database/schema.sql, lalu pecah menjadi daftar perintah SQL."""  # docstring: keterangan method
        try:  # coba buka file
            with open(LOKASI_SKEMA, "r", encoding="utf-8") as f:  # open(..., "r") membuka file untuk dibaca; with menutupnya otomatis setelah selesai; f = file-nya
                isi = f.read()  # read() membaca seluruh isi file menjadi satu teks
        except OSError as e:  # OSError terjadi bila file tidak ada atau tidak bisa dibuka
            raise PenyimpananError(f"File skema database tidak dapat dibaca: {e}")  # lempar error aplikasi beserta penyebabnya
        baris_sql = []  # list kosong untuk baris SQL yang bukan komentar
        for baris in isi.splitlines():  # splitlines() memecah teks menjadi daftar baris; for memeriksanya satu per satu
            if not baris.strip().startswith("--"):  # strip() buang spasi pinggir; startswith("--") cek apakah diawali tanda komentar SQL; lewati baris komentar
                baris_sql.append(baris)  # append() menambahkan baris ke akhir list
        daftar_perintah = []  # list kosong untuk perintah SQL satu per satu
        for potongan in "\n".join(baris_sql).split(";"):  # "\n".join(...) menyambung semua baris jadi satu teks; split(";") memecahnya di setiap titik koma (akhir satu perintah SQL)
            if potongan.strip() != "":  # abaikan potongan yang kosong
                daftar_perintah.append(potongan.strip())  # simpan perintah yang sudah dirapikan
        return daftar_perintah  # kembalikan daftar perintah SQL (isinya CREATE TABLE)

    def _siapkan(self):  # memastikan database dan semua tabel sudah ada
        """Pastikan database dan semua tabel sudah ada; bila belum, dibuat otomatis."""  # docstring: keterangan method
        if self._siap:  # bila sudah pernah dicek
            return  # return tanpa nilai = keluar dari method, tidak perlu diulang
        nama_db = self._konfigurasi["database"]  # ambil nama database dari konfigurasi
        if not nama_db.replace("_", "").isalnum():  # replace("_", "") buang garis bawah; isalnum() cek isinya hanya huruf dan angka (nama ini dipasang langsung ke SQL, jadi harus aman)
            raise PenyimpananError("Nama database hanya boleh berisi huruf, angka, dan garis bawah (_).")  # tolak nama database yang berisi karakter berbahaya
        daftar_perintah = self._baca_skema()  # baca perintah pembuat tabel dari schema.sql

        # langkah 1: buat database (koneksi tanpa memilih database)
        koneksi = self._buka_koneksi(dengan_database=False)  # buka koneksi tanpa memilih database, karena database mungkin belum ada
        try:  # coba buat database
            kursor = koneksi.cursor()  # cursor() membuat kursor, alat untuk menjalankan perintah SQL
            kursor.execute(f"CREATE DATABASE IF NOT EXISTS `{nama_db}` "  # execute(...) menjalankan SQL; IF NOT EXISTS = hanya dibuat bila belum ada
                           "CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci")  # sambungan SQL: set huruf utf8mb4 dan aturan urutan teks
            kursor.close()  # close() menutup kursor
        except mysql.connector.Error as e:  # tangkap error dari MySQL
            raise PenyimpananError(f"Gagal membuat database '{nama_db}': {self._pesan_error(e)}")  # ubah menjadi error aplikasi dengan pesan jelas
        finally:  # finally: selalu dijalankan, baik berhasil maupun gagal
            koneksi.close()  # tutup koneksi

        # langkah 2: buat tabel (koneksi ke database tersebut)
        koneksi = self._buka_koneksi()  # buka koneksi yang langsung memilih database (sekarang pasti ada)
        try:  # coba buat tabel
            kursor = koneksi.cursor()  # buat kursor baru
            for perintah in daftar_perintah:  # ulangi untuk setiap perintah dari schema.sql
                kursor.execute(perintah)  # jalankan satu perintah (CREATE TABLE)
            kursor.close()  # tutup kursor
        except mysql.connector.Error as e:  # tangkap error dari MySQL
            raise PenyimpananError(f"Gagal membuat tabel: {self._pesan_error(e)}")  # ubah menjadi error aplikasi
        finally:  # selalu dijalankan
            koneksi.close()  # tutup koneksi
        self._siap = True  # tandai sudah siap, agar tidak dicek berulang

    # ------------------------------------------------------------------ MENULIS
    def _kumpulkan_data(self):  # mengubah data di memori menjadi baris-baris siap simpan
        """Ambil data dari semua service dan ubah menjadi baris-baris siap simpan (belum menyentuh database)."""  # docstring: keterangan method
        data = {}  # dictionary kosong untuk hasil: {nama tabel: daftar baris}

        baris = []  # list kosong untuk baris mahasiswa
        for m in self._mhs.semua():  # ambil semua mahasiswa dari service, satu per satu
            baris.append((m.nim, m.nama, m.no_hp))  # satu mahasiswa menjadi satu tuple berisi tiga nilai
        data["mahasiswa"] = baris  # simpan hasilnya dengan kunci "mahasiswa"

        baris = []  # list baru untuk baris alat
        for a in self._alat.semua():  # ambil semua alat
            baris.append((a.kode, a.nama, a.kategori, a.kondisi, a.status))  # satu alat menjadi satu tuple berisi lima nilai
        data["alat"] = baris  # simpan dengan kunci "alat"

        baris = []  # list baru untuk baris kategori
        for k in self._alat.daftar_kategori():  # ambil semua kategori
            baris.append((k,))  # (k,) = tuple berisi satu nilai; koma setelah k wajib agar dianggap tuple
        data["kategori"] = baris  # simpan dengan kunci "kategori"

        # satu transaksi bisa berisi banyak alat, jadi alatnya masuk ke tabel detail (satu alat = satu baris)
        baris_transaksi = []  # list untuk baris tabel transaksi
        baris_detail = []  # list untuk baris tabel detail_transaksi
        for t in self._trx.semua():  # ambil semua transaksi
            baris_transaksi.append((t.id, t.nim, t.tanggal_pinjam, t.batas_kembali, t.status))  # satu transaksi menjadi satu tuple; tanggal dikirim langsung sebagai tipe tanggal
            for d in t.items.values():  # items.values() = semua alat di dalam transaksi itu
                terlambat = 0  # anggap tepat waktu (0)
                if d.terlambat:  # bila alat ini terlambat dikembalikan
                    terlambat = 1  # ubah menjadi 1, karena database menyimpan True/False sebagai 1/0
                baris_detail.append((t.id, d.kode_alat, d.tanggal_kembali, d.kondisi_kembali, terlambat))  # satu alat dalam transaksi menjadi satu tuple; alat belum kembali bernilai None, tersimpan sebagai NULL
        data["transaksi"] = baris_transaksi  # simpan baris transaksi
        data["detail"] = baris_detail  # simpan baris detail transaksi

        baris = []  # list baru untuk baris log
        nomor = 1  # nomor urut log, dimulai dari 1
        for e in self._log.semua():  # ambil semua catatan log
            try:  # coba ubah teks waktu menjadi tipe waktu
                waktu = datetime.strptime(e["waktu"], FORMAT_WAKTU)  # strptime(teks, format) mengubah teks seperti "2026-12-13 23:00" menjadi objek waktu
            except ValueError:  # ValueError terjadi bila teks waktunya tidak sesuai format
                raise PenyimpananError(f"Format waktu log tidak valid: {e['waktu']}")  # hentikan penyimpanan dengan pesan yang menyebut teks waktu yang salah
            baris.append((nomor, waktu, e["pesan"]))  # satu log menjadi satu tuple: nomor, waktu, pesan
            nomor = nomor + 1  # tambah nomor urut satu
        data["log"] = baris  # simpan baris log
        return data  # kembalikan seluruh data yang siap disimpan

    def _masukkan(self, kursor, sql, daftar_baris):  # memasukkan banyak baris sekaligus ke database
        """Masukkan banyak baris sekaligus (executemany). Daftar kosong dilewati."""  # docstring: keterangan method
        if len(daftar_baris) > 0:  # len() menghitung jumlah isi list; hanya jalankan bila ada baris
            kursor.executemany(sql, daftar_baris)  # executemany(sql, daftar) menjalankan satu perintah SQL yang sama untuk semua baris (lebih cepat)

    def simpan(self):  # method utama: menyimpan seluruh data di memori ke MySQL
        """Samakan isi database dengan data di memori. Gagal -> rollback dan PenyimpananError."""  # docstring: keterangan method
        data = self._kumpulkan_data()  # kumpulkan data dari memori lebih dulu; bila ada data tidak valid, ketahuan sebelum menyentuh database
        self._siapkan()  # pastikan database dan tabel sudah ada
        koneksi = self._buka_koneksi()  # buka koneksi ke database
        try:  # coba simpan; perubahan belum permanen sampai commit()
            kursor = koneksi.cursor()  # buat kursor
            # 1. kosongkan semua tabel
            for tabel in TABEL_UNTUK_DIHAPUS:  # ulangi untuk setiap nama tabel, urut dari anak ke induk
                kursor.execute(f"DELETE FROM {tabel}")  # DELETE FROM menghapus seluruh isi tabel (belum permanen sebelum commit)
            # 2. isi ulang, tabel induk dulu
            self._masukkan(kursor, SQL_TAMBAH_MAHASISWA, data["mahasiswa"])  # masukkan semua mahasiswa; induk dulu karena tabel lain merujuk ke sini
            self._masukkan(kursor, SQL_TAMBAH_ALAT, data["alat"])  # masukkan semua alat
            self._masukkan(kursor, SQL_TAMBAH_KATEGORI, data["kategori"])  # masukkan semua kategori
            self._masukkan(kursor, SQL_TAMBAH_TRANSAKSI, data["transaksi"])  # masukkan semua transaksi
            self._masukkan(kursor, SQL_TAMBAH_DETAIL, data["detail"])  # masukkan semua detail transaksi (anak, jadi setelah transaksi)
            self._masukkan(kursor, SQL_TAMBAH_LOG, data["log"])  # masukkan semua log
            # 3. semua berhasil -> simpan permanen
            koneksi.commit()  # commit() membuat semua perubahan di atas menjadi permanen
            kursor.close()  # tutup kursor
        except mysql.connector.Error as e:  # tangkap error dari MySQL di tengah penyimpanan
            self._batalkan(koneksi)  # batalkan semua perubahan, database kembali seperti sebelum simpan()
            if getattr(e, "errno", None) == 1146:  # nomor 1146 = tabel tidak ada
                self._siap = False  # tabel terhapus: dibuat ulang saat penyimpanan berikutnya
            raise PenyimpananError(f"Gagal menyimpan ke database (perubahan dibatalkan): {self._pesan_error(e)}")  # lempar error aplikasi, jelaskan bahwa perubahan dibatalkan
        finally:  # selalu dijalankan
            koneksi.close()  # tutup koneksi

    # ------------------------------------------------------------------ MEMBACA
    @staticmethod  # @staticmethod: tidak memakai self
    def _salah(tabel, kunci, pesan):  # pembuat pesan error seragam untuk data yang rusak
        """Buat PenyimpananError yang menyebut nama tabel dan baris yang bermasalah."""  # docstring: keterangan method
        return PenyimpananError(f"Tabel {tabel}, {kunci}: {pesan}")  # membuat dan mengembalikan objek error (bukan melemparnya; pemanggil yang memakai raise)

    def muat(self):  # method utama: memuat seluruh data dari MySQL ke service
        """Isi semua service dari database.

        Bila isi database tidak konsisten, PenyimpananError dilempar dan program dihentikan
        oleh pemanggil (main.py), supaya data di database tidak tertimpa data yang setengah benar."""  # docstring: keterangan method
        self._siapkan()  # buat database/tabel bila belum ada
        koneksi = self._buka_koneksi()  # buka koneksi
        try:  # coba baca semua tabel
            kursor = koneksi.cursor()  # buat kursor
            kursor.execute("SELECT nomor, waktu, pesan FROM log_aktivitas ORDER BY nomor")  # SELECT membaca data; ORDER BY nomor mengurutkan menurut nomor
            baris_log = kursor.fetchall()  # fetchall() mengambil semua baris hasil query sebagai list
            kursor.execute("SELECT nim, nama, no_hp FROM mahasiswa ORDER BY nim")  # baca mahasiswa, urut menurut NIM
            baris_mahasiswa = kursor.fetchall()  # ambil hasilnya
            kursor.execute("SELECT kode, nama, kategori, kondisi, status FROM alat ORDER BY kode")  # baca alat, urut menurut kode
            baris_alat = kursor.fetchall()  # ambil hasilnya
            kursor.execute("SELECT nama FROM kategori ORDER BY nama")  # baca kategori, urut menurut nama
            baris_kategori = kursor.fetchall()  # ambil hasilnya
            kursor.execute("SELECT id, nim, tanggal_pinjam, batas_kembali, status FROM transaksi "  # baca transaksi
                           "ORDER BY LENGTH(id), id")  # LENGTH(id) = panjang ID dulu, lalu ID, agar T10 berada setelah T9 (bukan sebelum T2)
            baris_transaksi = kursor.fetchall()  # ambil hasilnya
            kursor.execute("SELECT id_transaksi, kode_alat, tanggal_kembali, kondisi_kembali, terlambat "  # baca detail transaksi
                           "FROM detail_transaksi ORDER BY id_transaksi, kode_alat")  # urut menurut ID transaksi lalu kode alat
            baris_detail = kursor.fetchall()  # ambil hasilnya
            kursor.close()  # tutup kursor
        except mysql.connector.Error as e:  # tangkap error dari MySQL
            raise PenyimpananError(f"Gagal membaca dari database: {self._pesan_error(e)}")  # ubah menjadi error aplikasi
        finally:  # selalu dijalankan
            koneksi.close()  # tutup koneksi; semua data sudah diambil ke memori

        # koneksi sudah ditutup; sisanya memeriksa isi data lalu mengisi service
        self._muat_log(baris_log)  # isi log
        self._muat_mahasiswa(baris_mahasiswa)  # isi mahasiswa
        self._muat_alat(baris_alat, baris_kategori)  # isi alat dan kategori
        self._muat_transaksi(baris_transaksi, baris_detail)  # harus setelah mahasiswa dan alat, karena transaksi memerlukan keduanya
        self._cek_konsistensi()  # periksa status alat cocok dengan transaksi aktif

    def _muat_log(self, baris_log):  # mengisi LogService dari baris tabel log_aktivitas
        daftar = []  # list kosong untuk hasil
        for nomor, waktu, pesan in baris_log:  # bongkar tiap baris menjadi tiga variabel: nomor, waktu, pesan
            daftar.append({"waktu": waktu.strftime(FORMAT_WAKTU), "pesan": teks(pesan)})  # strftime(FORMAT_WAKTU) mengubah waktu dari MySQL kembali menjadi teks; teks() memastikan pesan berupa str
        self._log.muat(daftar)  # serahkan daftar ke LogService

    def _muat_mahasiswa(self, baris_mahasiswa):  # mengisi MahasiswaService dari baris tabel mahasiswa
        daftar = []  # list kosong untuk hasil
        for nim, nama, no_hp in baris_mahasiswa:  # bongkar tiap baris menjadi nim, nama, no_hp
            nim = teks(nim)  # pastikan nim berupa teks
            nama = teks(nama)  # pastikan nama berupa teks
            if nim.strip() == "" or nama.strip() == "":  # strip() buang spasi; bila NIM atau nama kosong, data dianggap rusak
                raise self._salah("mahasiswa", f"nim '{nim}'", "NIM dan nama tidak boleh kosong.")  # lempar error yang menyebut tabel dan NIM-nya
            daftar.append(Mahasiswa(nim, nama, teks(no_hp)))  # buat objek Mahasiswa dan masukkan ke daftar
        self._mhs.muat(daftar)  # serahkan daftar ke MahasiswaService

    def _muat_alat(self, baris_alat, baris_kategori):  # mengisi AlatService dari baris tabel alat dan kategori
        daftar = []  # list kosong untuk hasil
        for kode, nama, kategori, kondisi, status in baris_alat:  # bongkar tiap baris menjadi lima variabel
            kode = teks(kode)  # pastikan semua nilai berupa teks (lima baris berikut)
            nama = teks(nama)  # idem untuk nama
            kategori = teks(kategori)  # idem untuk kategori
            kondisi = teks(kondisi)  # idem untuk kondisi
            status = teks(status)  # idem untuk status
            if status not in Status_Valid:  # status harus salah satu yang sah
                raise self._salah("alat", f"kode {kode}", f"Status '{status}' tidak dikenal.")  # lempar error yang menyebut kode alatnya
            try:  # coba buat objek Alat
                alat = Alat(kode, nama, kategori, kondisi)  # kondisi yang tidak sah ditolak di sini (objek Alat memeriksanya sendiri)
            except LabError as e:  # LabError = error aplikasi yang dilempar Alat
                raise self._salah("alat", f"kode {kode}", str(e))  # str(e) = teks pesan error; diubah menjadi pesan yang menyebut tabel dan kode alat
            # status harus cocok dengan kondisi:
            # alat Tersedia/Dipinjam harus berkondisi Baik; alat Rusak/Pemeliharaan tidak boleh Baik
            kondisi_baik = (kondisi == Kondisi_Baik)  # True bila kondisi alat adalah "Baik"
            if (status == Status_Tersedia or status == Status_Dipinjam) and not kondisi_baik:  # Tersedia/Dipinjam tetapi kondisi bukan Baik = tidak masuk akal
                raise self._salah("alat", f"kode {kode}", f"status '{status}' tidak cocok dengan kondisi '{kondisi}'.")  # lempar error ketidakcocokan
            if (status == Status_Rusak or status == Status_Pemeliharaan) and kondisi_baik:  # Rusak/Pemeliharaan tetapi kondisi Baik = tidak masuk akal
                raise self._salah("alat", f"kode {kode}", f"status '{status}' tidak cocok dengan kondisi '{kondisi}'.")  # lempar error ketidakcocokan
            alat.status = status  # pasang status dari database (bukan tebakan dari kondisi)
            daftar.append(alat)  # masukkan alat ke daftar

        daftar_kategori = []  # list kosong untuk kategori
        for (nama,) in baris_kategori:  # (nama,) membongkar baris yang hanya berisi satu kolom
            daftar_kategori.append(teks(nama))  # simpan nama kategori sebagai teks
        self._alat.muat(daftar, daftar_kategori)  # serahkan alat dan kategori ke AlatService

    def _muat_transaksi(self, baris_transaksi, baris_detail):  # mengisi TransaksiService dari baris tabel transaksi dan detail_transaksi
        # langkah 1: simpan tiap transaksi ke dict {id: data}
        data_trx = {}  # dictionary kosong: kunci = ID transaksi, isi = data transaksi
        for id_trx, nim, tgl_pinjam, tgl_batas, status in baris_transaksi:  # bongkar tiap baris transaksi menjadi lima variabel
            id_trx = teks(id_trx)  # pastikan ID berupa teks
            status = teks(status)  # pastikan status berupa teks
            if status not in status_valid:  # status transaksi harus salah satu yang sah
                raise self._salah("transaksi", f"id {id_trx}", f"Status '{status}' tidak dikenal.")  # lempar error yang menyebut ID transaksinya
            data_trx[id_trx] = {"nim": teks(nim), "pinjam": tgl_pinjam, "batas": tgl_batas,  # simpan data transaksi; tanggal dari MySQL sudah bertipe tanggal
                                "status": status, "detail": []}  # "detail" = daftar kosong, diisi di langkah 2

        # langkah 2: tempelkan tiap baris detail ke transaksi induknya
        for id_trx, kode, tgl_kembali, kondisi, terlambat in baris_detail:  # bongkar tiap baris detail menjadi lima variabel
            id_trx = teks(id_trx)  # pastikan nilai berupa teks (tiga baris berikut)
            kode = teks(kode)  # idem untuk kode alat
            kondisi = teks(kondisi)  # idem untuk kondisi (None tetap None)
            if id_trx not in data_trx:  # detail harus menunjuk transaksi yang ada
                raise self._salah("detail_transaksi", f"id_transaksi {id_trx}", "transaksi tidak ada di tabel transaksi.")  # lempar error bila transaksi induknya tidak ada
            if terlambat != 0 and terlambat != 1:  # kolom terlambat hanya boleh 0 atau 1
                raise self._salah("detail_transaksi", f"{id_trx}/{kode}", "kolom terlambat harus 0 atau 1.")  # lempar error nilai tidak sah
            if (tgl_kembali is None and kondisi is not None) or (tgl_kembali is not None and kondisi is None):  # tanggal kembali dan kondisi kembali harus sama-sama terisi atau sama-sama kosong (None = NULL)
                raise self._salah("detail_transaksi", f"{id_trx}/{kode}",  # lempar error bila hanya salah satunya yang terisi
                                  "tanggal_kembali dan kondisi_kembali harus sama-sama terisi atau sama-sama kosong (NULL).")  # sambungan pesan error
            if kondisi is not None and kondisi not in Kondisi_Valid:  # bila kondisi kembali terisi, harus salah satu kondisi yang sah
                raise self._salah("detail_transaksi", f"{id_trx}/{kode}", f"kondisi '{kondisi}' tidak dikenal.")  # lempar error kondisi tidak dikenal
            data_trx[id_trx]["detail"].append({"kode": kode, "tanggal": tgl_kembali, "kondisi": kondisi,  # tempelkan detail ini ke transaksi induknya
                                               "terlambat": (terlambat == 1)})  # (terlambat == 1) mengubah angka 1/0 menjadi True/False

        # langkah 3: periksa tiap transaksi lalu ubah menjadi objek Transaksi
        daftar = []  # list kosong untuk objek Transaksi
        for id_trx in data_trx:  # ulangi untuk setiap ID transaksi
            d = data_trx[id_trx]  # ambil data transaksi itu
            detail_list = d["detail"]  # ambil daftar detail (alat) miliknya
            if len(detail_list) == 0:  # transaksi tanpa alat tidak masuk akal
                raise PenyimpananError(f"Transaksi {id_trx} tidak memiliki alat di tabel detail_transaksi.")  # lempar error

            kodes = []  # list kode alat milik transaksi ini
            sudah_kembali = 0  # penghitung alat yang sudah dikembalikan
            for item in detail_list:  # periksa tiap alat di transaksi
                kodes.append(item["kode"])  # catat kode alatnya
                if item["tanggal"] is not None:  # bila punya tanggal kembali, berarti sudah dikembalikan
                    sudah_kembali = sudah_kembali + 1  # tambah hitungan satu

            # status transaksi dihitung ulang dari detail, lalu dibandingkan dengan yang tersimpan
            if sudah_kembali == len(kodes):  # semua alat sudah kembali
                harapan = status_selesai  # status seharusnya selesai
            elif sudah_kembali == 0:  # belum ada yang kembali
                harapan = status_dipinjam  # status seharusnya dipinjam
            else:  # sebagian sudah kembali
                harapan = status_sebagian  # status seharusnya sebagian
            if d["status"] != harapan:  # status tersimpan berbeda dari hitungan = data tidak konsisten
                raise PenyimpananError(  # lempar error yang menyebut status tersimpan dan yang seharusnya
                    f"Transaksi {id_trx}: status '{d['status']}' tidak sesuai dengan detail alat "  # bagian pertama pesan
                    f"(seharusnya '{harapan}').")  # bagian kedua pesan

            trx = Transaksi(id_trx, d["nim"], kodes, d["pinjam"])  # buat objek Transaksi dari data database
            trx.batas_kembali = d["batas"]  # pasang batas kembali dari database
            trx.status = d["status"]  # pasang status dari database
            for item in detail_list:  # isi hasil pengembalian tiap alat
                detail = trx.items[item["kode"]]  # ambil objek detail milik alat itu di dalam transaksi
                detail.tanggal_kembali = item["tanggal"]  # pasang tanggal kembali
                detail.kondisi_kembali = item["kondisi"]  # pasang kondisi kembali
                detail.terlambat = item["terlambat"]  # pasang penanda terlambat
            daftar.append(trx)  # masukkan transaksi ke daftar

        try:  # coba serahkan daftar transaksi ke service
            self._trx.muat(daftar)  # TransaksiService memeriksa bahwa NIM dan kode alat di tiap transaksi memang ada
        except LabError as e:  # LabError dilempar bila ada yang tidak cocok
            raise PenyimpananError(f"Data tidak konsisten: {e}")  # ubah menjadi PenyimpananError

    def _cek_konsistensi(self):  # pemeriksa terakhir: status alat harus cocok dengan transaksi aktif
        """Pastikan status alat sesuai dengan transaksi aktif."""  # docstring: keterangan method
        # 1. satu alat yang belum kembali hanya boleh ada di satu transaksi aktif
        pemakai = {}  # {kode alat: [id transaksi yang masih memakainya]} (dictionary kosong)
        for trx in self._trx.aktif():  # periksa setiap transaksi yang belum selesai
            for kode in trx.belum_kembali():  # belum_kembali() = kode alat yang belum dikembalikan di transaksi itu
                if kode not in pemakai:  # bila kode alat belum punya catatan di dictionary
                    pemakai[kode] = []  # buat daftar kosong untuknya
                pemakai[kode].append(trx.id)  # catat ID transaksi yang memakai alat ini
        for kode in pemakai:  # periksa tiap alat yang tercatat
            ids = pemakai[kode]  # ambil daftar ID transaksinya
            if len(ids) > 1:  # satu alat dipakai lebih dari satu transaksi aktif adalah hal yang mustahil
                raise PenyimpananError(  # lempar error; ', '.join(ids) menyambung ID dipisah koma
                    f"Alat {kode} belum dikembalikan di lebih dari satu transaksi aktif ({', '.join(ids)}).")  # isi pesan error

        # 2. alat berstatus Dipinjam harus tercatat di sebuah transaksi aktif
        for alat in self._alat.semua():  # periksa semua alat
            if alat.status == Status_Dipinjam and len(alat.transaksi_aktif) == 0:  # status Dipinjam tetapi tidak ada transaksi aktif yang mencatatnya
                raise PenyimpananError(  # lempar error
                    f"Alat {alat.kode} berstatus Dipinjam tetapi tidak ada transaksi aktif yang mencatatnya.")  # isi pesan error

        # 3. alat yang belum kembali di transaksi aktif harus berstatus Dipinjam
        for trx in self._trx.aktif():  # periksa setiap transaksi yang belum selesai
            for kode in trx.belum_kembali():  # periksa tiap alat yang belum dikembalikan
                if self._alat.ambil(kode).status != Status_Dipinjam:  # ambil(kode) mengambil objek alatnya; statusnya harus Dipinjam
                    raise PenyimpananError(  # lempar error bila statusnya bukan Dipinjam
                        f"Transaksi {trx.id}: alat {kode} belum dikembalikan tetapi statusnya bukan Dipinjam.")  # isi pesan error