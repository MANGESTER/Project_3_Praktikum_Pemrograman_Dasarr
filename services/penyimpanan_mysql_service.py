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
import os
from datetime import datetime

try:
    import mysql.connector
except ImportError:
    mysql = None  # library belum dipasang; PenyimpananMysql akan memberi pesan yang jelas

from models.alat import (Alat, Kondisi_Baik, Kondisi_Valid, Status_Dipinjam, Status_Pemeliharaan,
                         Status_Rusak, Status_Tersedia, Status_Valid)
from models.exceptions import LabError, PenyimpananError
from models.mahasiswa import Mahasiswa
from models.transaksi import Transaksi, status_dipinjam, status_sebagian, status_selesai, status_valid

FORMAT_WAKTU = "%Y-%m-%d %H:%M"  # format waktu di LogService
LOKASI_SKEMA = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "database", "schema.sql")

# Urutan menghapus: tabel anak dulu (detail_transaksi), baru tabel induknya
TABEL_UNTUK_DIHAPUS = ("detail_transaksi", "transaksi", "alat", "kategori", "mahasiswa", "log_aktivitas")

SQL_TAMBAH_MAHASISWA = "INSERT INTO mahasiswa (nim, nama, no_hp) VALUES (%s, %s, %s)"
SQL_TAMBAH_ALAT = "INSERT INTO alat (kode, nama, kategori, kondisi, status) VALUES (%s, %s, %s, %s, %s)"
SQL_TAMBAH_KATEGORI = "INSERT INTO kategori (nama) VALUES (%s)"
SQL_TAMBAH_TRANSAKSI = ("INSERT INTO transaksi (id, nim, tanggal_pinjam, batas_kembali, status) "
                        "VALUES (%s, %s, %s, %s, %s)")
SQL_TAMBAH_DETAIL = ("INSERT INTO detail_transaksi (id_transaksi, kode_alat, tanggal_kembali, kondisi_kembali, terlambat) "
                     "VALUES (%s, %s, %s, %s, %s)")
SQL_TAMBAH_LOG = "INSERT INTO log_aktivitas (nomor, waktu, pesan) VALUES (%s, %s, %s)"


def teks(nilai):
    """Pastikan nilai dari database berupa str.

    Beberapa versi library mengembalikan bytes untuk kolom dengan collation _bin."""
    if isinstance(nilai, (bytes, bytearray)):
        return nilai.decode("utf-8")
    return nilai


class PenyimpananMysql:
    """Membaca (muat) dan menulis (simpan) seluruh data aplikasi ke database MySQL."""

    def __init__(self, konfigurasi, log, mahasiswa_service, alat_service, transaksi_service):
        # konfigurasi: dict berisi host, port, user, password, database (lihat config.py)
        self._konfigurasi = konfigurasi
        self._log = log
        self._mhs = mahasiswa_service
        self._alat = alat_service
        self._trx = transaksi_service
        self._siap = False  # sudah memastikan database dan tabel ada?

    @property
    def nama_database(self):
        return self._konfigurasi["database"]

    @property
    def alamat(self):
        return f"{self._konfigurasi['host']}:{self._konfigurasi['port']}"

    # ------------------------------------------------------------------ KONEKSI
    def _pesan_error(self, e):
        """Ubah error MySQL menjadi pesan yang mudah dipahami."""
        kode = getattr(e, "errno", None)
        if kode == 2003 or kode == 2002:
            return (f"Tidak dapat terhubung ke MySQL di {self.alamat}. "
                    "Pastikan Laragon sudah dijalankan (tombol Start All) dan MySQL berstatus running.")
        if kode == 1045:
            return "Username atau password MySQL salah. Periksa DB_USER dan DB_PASSWORD di config.py."
        if kode == 1049 or kode == 1146:
            return ("Database atau tabel tidak ditemukan (mungkin terhapus). "
                    "Akan dibuat ulang otomatis pada penyimpanan berikutnya.")
        return f"Kesalahan MySQL: {e}"

    def _buka_koneksi(self, dengan_database=True):
        """Buka koneksi baru ke MySQL. Koneksi dibuka saat dibutuhkan dan ditutup setelah selesai."""
        if mysql is None:
            raise PenyimpananError("Library 'mysql-connector-python' belum terpasang. "
                                   "Jalankan: pip install mysql-connector-python")
        k = self._konfigurasi
        try:
            if dengan_database:
                return mysql.connector.connect(host=k["host"], port=k["port"], user=k["user"],
                                               password=k["password"], database=k["database"],
                                               charset="utf8mb4", connection_timeout=5)
            return mysql.connector.connect(host=k["host"], port=k["port"], user=k["user"],
                                           password=k["password"], charset="utf8mb4", connection_timeout=5)
        except mysql.connector.Error as e:
            if getattr(e, "errno", None) == 1049:
                self._siap = False  # database terhapus: dibuat ulang saat penyimpanan berikutnya
            raise PenyimpananError(self._pesan_error(e))

    @staticmethod
    def _batalkan(koneksi):
        """Rollback; bila koneksi sudah putus, abaikan saja (server otomatis membatalkan)."""
        try:
            koneksi.rollback()
        except mysql.connector.Error:
            pass

    def _baca_skema(self):
        """Baca database/schema.sql, lalu pecah menjadi daftar perintah SQL."""
        try:
            with open(LOKASI_SKEMA, "r", encoding="utf-8") as f:
                isi = f.read()
        except OSError as e:
            raise PenyimpananError(f"File skema database tidak dapat dibaca: {e}")
        baris_sql = []
        for baris in isi.splitlines():
            if not baris.strip().startswith("--"):  # lewati baris komentar
                baris_sql.append(baris)
        daftar_perintah = []
        for potongan in "\n".join(baris_sql).split(";"):
            if potongan.strip() != "":
                daftar_perintah.append(potongan.strip())
        return daftar_perintah

    def _siapkan(self):
        """Pastikan database dan semua tabel sudah ada; bila belum, dibuat otomatis."""
        if self._siap:
            return
        nama_db = self._konfigurasi["database"]
        if not nama_db.replace("_", "").isalnum():
            raise PenyimpananError("Nama database hanya boleh berisi huruf, angka, dan garis bawah (_).")
        daftar_perintah = self._baca_skema()

        # langkah 1: buat database (koneksi tanpa memilih database)
        koneksi = self._buka_koneksi(dengan_database=False)
        try:
            kursor = koneksi.cursor()
            kursor.execute(f"CREATE DATABASE IF NOT EXISTS `{nama_db}` "
                           "CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci")
            kursor.close()
        except mysql.connector.Error as e:
            raise PenyimpananError(f"Gagal membuat database '{nama_db}': {self._pesan_error(e)}")
        finally:
            koneksi.close()

        # langkah 2: buat tabel (koneksi ke database tersebut)
        koneksi = self._buka_koneksi()
        try:
            kursor = koneksi.cursor()
            for perintah in daftar_perintah:
                kursor.execute(perintah)
            kursor.close()
        except mysql.connector.Error as e:
            raise PenyimpananError(f"Gagal membuat tabel: {self._pesan_error(e)}")
        finally:
            koneksi.close()
        self._siap = True

    # ------------------------------------------------------------------ MENULIS
    def _kumpulkan_data(self):
        """Ambil data dari semua service dan ubah menjadi baris-baris siap simpan (belum menyentuh database)."""
        data = {}

        baris = []
        for m in self._mhs.semua():
            baris.append((m.nim, m.nama, m.no_hp))
        data["mahasiswa"] = baris

        baris = []
        for a in self._alat.semua():
            baris.append((a.kode, a.nama, a.kategori, a.kondisi, a.status))
        data["alat"] = baris

        baris = []
        for k in self._alat.daftar_kategori():
            baris.append((k,))
        data["kategori"] = baris

        # satu transaksi bisa berisi banyak alat, jadi alatnya masuk ke tabel detail (satu alat = satu baris)
        baris_transaksi = []
        baris_detail = []
        for t in self._trx.semua():
            baris_transaksi.append((t.id, t.nim, t.tanggal_pinjam, t.batas_kembali, t.status))
            for d in t.items.values():
                terlambat = 0
                if d.terlambat:
                    terlambat = 1
                baris_detail.append((t.id, d.kode_alat, d.tanggal_kembali, d.kondisi_kembali, terlambat))
        data["transaksi"] = baris_transaksi
        data["detail"] = baris_detail

        baris = []
        nomor = 1
        for e in self._log.semua():
            try:
                waktu = datetime.strptime(e["waktu"], FORMAT_WAKTU)
            except ValueError:
                raise PenyimpananError(f"Format waktu log tidak valid: {e['waktu']}")
            baris.append((nomor, waktu, e["pesan"]))
            nomor = nomor + 1
        data["log"] = baris
        return data

    def _masukkan(self, kursor, sql, daftar_baris):
        """Masukkan banyak baris sekaligus (executemany). Daftar kosong dilewati."""
        if len(daftar_baris) > 0:
            kursor.executemany(sql, daftar_baris)

    def simpan(self):
        """Samakan isi database dengan data di memori. Gagal -> rollback dan PenyimpananError."""
        data = self._kumpulkan_data()  # bila ada data tidak valid, ketahuan sebelum menyentuh database
        self._siapkan()
        koneksi = self._buka_koneksi()
        try:
            kursor = koneksi.cursor()
            # 1. kosongkan semua tabel
            for tabel in TABEL_UNTUK_DIHAPUS:
                kursor.execute(f"DELETE FROM {tabel}")
            # 2. isi ulang, tabel induk dulu
            self._masukkan(kursor, SQL_TAMBAH_MAHASISWA, data["mahasiswa"])
            self._masukkan(kursor, SQL_TAMBAH_ALAT, data["alat"])
            self._masukkan(kursor, SQL_TAMBAH_KATEGORI, data["kategori"])
            self._masukkan(kursor, SQL_TAMBAH_TRANSAKSI, data["transaksi"])
            self._masukkan(kursor, SQL_TAMBAH_DETAIL, data["detail"])
            self._masukkan(kursor, SQL_TAMBAH_LOG, data["log"])
            # 3. semua berhasil -> simpan permanen
            koneksi.commit()
            kursor.close()
        except mysql.connector.Error as e:
            self._batalkan(koneksi)
            if getattr(e, "errno", None) == 1146:
                self._siap = False  # tabel terhapus: dibuat ulang saat penyimpanan berikutnya
            raise PenyimpananError(f"Gagal menyimpan ke database (perubahan dibatalkan): {self._pesan_error(e)}")
        finally:
            koneksi.close()

    # ------------------------------------------------------------------ MEMBACA
    @staticmethod
    def _salah(tabel, kunci, pesan):
        """Buat PenyimpananError yang menyebut nama tabel dan baris yang bermasalah."""
        return PenyimpananError(f"Tabel {tabel}, {kunci}: {pesan}")

    def muat(self):
        """Isi semua service dari database.

        Bila isi database tidak konsisten, PenyimpananError dilempar dan program dihentikan
        oleh pemanggil (main.py), supaya data di database tidak tertimpa data yang setengah benar."""
        self._siapkan()
        koneksi = self._buka_koneksi()
        try:
            kursor = koneksi.cursor()
            kursor.execute("SELECT nomor, waktu, pesan FROM log_aktivitas ORDER BY nomor")
            baris_log = kursor.fetchall()
            kursor.execute("SELECT nim, nama, no_hp FROM mahasiswa ORDER BY nim")
            baris_mahasiswa = kursor.fetchall()
            kursor.execute("SELECT kode, nama, kategori, kondisi, status FROM alat ORDER BY kode")
            baris_alat = kursor.fetchall()
            kursor.execute("SELECT nama FROM kategori ORDER BY nama")
            baris_kategori = kursor.fetchall()
            kursor.execute("SELECT id, nim, tanggal_pinjam, batas_kembali, status FROM transaksi "
                           "ORDER BY LENGTH(id), id")
            baris_transaksi = kursor.fetchall()
            kursor.execute("SELECT id_transaksi, kode_alat, tanggal_kembali, kondisi_kembali, terlambat "
                           "FROM detail_transaksi ORDER BY id_transaksi, kode_alat")
            baris_detail = kursor.fetchall()
            kursor.close()
        except mysql.connector.Error as e:
            raise PenyimpananError(f"Gagal membaca dari database: {self._pesan_error(e)}")
        finally:
            koneksi.close()

        # koneksi sudah ditutup; sisanya memeriksa isi data lalu mengisi service
        self._muat_log(baris_log)
        self._muat_mahasiswa(baris_mahasiswa)
        self._muat_alat(baris_alat, baris_kategori)
        self._muat_transaksi(baris_transaksi, baris_detail)  # harus setelah mahasiswa dan alat
        self._cek_konsistensi()

    def _muat_log(self, baris_log):
        daftar = []
        for nomor, waktu, pesan in baris_log:
            daftar.append({"waktu": waktu.strftime(FORMAT_WAKTU), "pesan": teks(pesan)})
        self._log.muat(daftar)

    def _muat_mahasiswa(self, baris_mahasiswa):
        daftar = []
        for nim, nama, no_hp in baris_mahasiswa:
            nim = teks(nim)
            nama = teks(nama)
            if nim.strip() == "" or nama.strip() == "":
                raise self._salah("mahasiswa", f"nim '{nim}'", "NIM dan nama tidak boleh kosong.")
            daftar.append(Mahasiswa(nim, nama, teks(no_hp)))
        self._mhs.muat(daftar)

    def _muat_alat(self, baris_alat, baris_kategori):
        daftar = []
        for kode, nama, kategori, kondisi, status in baris_alat:
            kode = teks(kode)
            nama = teks(nama)
            kategori = teks(kategori)
            kondisi = teks(kondisi)
            status = teks(status)
            if status not in Status_Valid:
                raise self._salah("alat", f"kode {kode}", f"Status '{status}' tidak dikenal.")
            try:
                alat = Alat(kode, nama, kategori, kondisi)  # kondisi yang tidak sah ditolak di sini
            except LabError as e:
                raise self._salah("alat", f"kode {kode}", str(e))
            # status harus cocok dengan kondisi:
            # alat Tersedia/Dipinjam harus berkondisi Baik; alat Rusak/Pemeliharaan tidak boleh Baik
            kondisi_baik = (kondisi == Kondisi_Baik)
            if (status == Status_Tersedia or status == Status_Dipinjam) and not kondisi_baik:
                raise self._salah("alat", f"kode {kode}", f"status '{status}' tidak cocok dengan kondisi '{kondisi}'.")
            if (status == Status_Rusak or status == Status_Pemeliharaan) and kondisi_baik:
                raise self._salah("alat", f"kode {kode}", f"status '{status}' tidak cocok dengan kondisi '{kondisi}'.")
            alat.status = status
            daftar.append(alat)

        daftar_kategori = []
        for (nama,) in baris_kategori:
            daftar_kategori.append(teks(nama))
        self._alat.muat(daftar, daftar_kategori)

    def _muat_transaksi(self, baris_transaksi, baris_detail):
        # langkah 1: simpan tiap transaksi ke dict {id: data}
        data_trx = {}
        for id_trx, nim, tgl_pinjam, tgl_batas, status in baris_transaksi:
            id_trx = teks(id_trx)
            status = teks(status)
            if status not in status_valid:
                raise self._salah("transaksi", f"id {id_trx}", f"Status '{status}' tidak dikenal.")
            data_trx[id_trx] = {"nim": teks(nim), "pinjam": tgl_pinjam, "batas": tgl_batas,
                                "status": status, "detail": []}

        # langkah 2: tempelkan tiap baris detail ke transaksi induknya
        for id_trx, kode, tgl_kembali, kondisi, terlambat in baris_detail:
            id_trx = teks(id_trx)
            kode = teks(kode)
            kondisi = teks(kondisi)
            if id_trx not in data_trx:
                raise self._salah("detail_transaksi", f"id_transaksi {id_trx}", "transaksi tidak ada di tabel transaksi.")
            if terlambat != 0 and terlambat != 1:
                raise self._salah("detail_transaksi", f"{id_trx}/{kode}", "kolom terlambat harus 0 atau 1.")
            if (tgl_kembali is None and kondisi is not None) or (tgl_kembali is not None and kondisi is None):
                raise self._salah("detail_transaksi", f"{id_trx}/{kode}",
                                  "tanggal_kembali dan kondisi_kembali harus sama-sama terisi atau sama-sama kosong (NULL).")
            if kondisi is not None and kondisi not in Kondisi_Valid:
                raise self._salah("detail_transaksi", f"{id_trx}/{kode}", f"kondisi '{kondisi}' tidak dikenal.")
            data_trx[id_trx]["detail"].append({"kode": kode, "tanggal": tgl_kembali, "kondisi": kondisi,
                                               "terlambat": (terlambat == 1)})

        # langkah 3: periksa tiap transaksi lalu ubah menjadi objek Transaksi
        daftar = []
        for id_trx in data_trx:
            d = data_trx[id_trx]
            detail_list = d["detail"]
            if len(detail_list) == 0:
                raise PenyimpananError(f"Transaksi {id_trx} tidak memiliki alat di tabel detail_transaksi.")

            kodes = []
            sudah_kembali = 0
            for item in detail_list:
                kodes.append(item["kode"])
                if item["tanggal"] is not None:
                    sudah_kembali = sudah_kembali + 1

            # status transaksi dihitung ulang dari detail, lalu dibandingkan dengan yang tersimpan
            if sudah_kembali == len(kodes):
                harapan = status_selesai
            elif sudah_kembali == 0:
                harapan = status_dipinjam
            else:
                harapan = status_sebagian
            if d["status"] != harapan:
                raise PenyimpananError(
                    f"Transaksi {id_trx}: status '{d['status']}' tidak sesuai dengan detail alat "
                    f"(seharusnya '{harapan}').")

            trx = Transaksi(id_trx, d["nim"], kodes, d["pinjam"])
            trx.batas_kembali = d["batas"]
            trx.status = d["status"]
            for item in detail_list:
                detail = trx.items[item["kode"]]
                detail.tanggal_kembali = item["tanggal"]
                detail.kondisi_kembali = item["kondisi"]
                detail.terlambat = item["terlambat"]
            daftar.append(trx)

        try:
            self._trx.muat(daftar)
        except LabError as e:
            raise PenyimpananError(f"Data tidak konsisten: {e}")

    def _cek_konsistensi(self):
        """Pastikan status alat sesuai dengan transaksi aktif."""
        # 1. satu alat yang belum kembali hanya boleh ada di satu transaksi aktif
        pemakai = {}  # {kode alat: [id transaksi yang masih memakainya]}
        for trx in self._trx.aktif():
            for kode in trx.belum_kembali():
                if kode not in pemakai:
                    pemakai[kode] = []
                pemakai[kode].append(trx.id)
        for kode in pemakai:
            ids = pemakai[kode]
            if len(ids) > 1:
                raise PenyimpananError(
                    f"Alat {kode} belum dikembalikan di lebih dari satu transaksi aktif ({', '.join(ids)}).")

        # 2. alat berstatus Dipinjam harus tercatat di sebuah transaksi aktif
        for alat in self._alat.semua():
            if alat.status == Status_Dipinjam and len(alat.transaksi_aktif) == 0:
                raise PenyimpananError(
                    f"Alat {alat.kode} berstatus Dipinjam tetapi tidak ada transaksi aktif yang mencatatnya.")

        # 3. alat yang belum kembali di transaksi aktif harus berstatus Dipinjam
        for trx in self._trx.aktif():
            for kode in trx.belum_kembali():
                if self._alat.ambil(kode).status != Status_Dipinjam:
                    raise PenyimpananError(
                        f"Transaksi {trx.id}: alat {kode} belum dikembalikan tetapi statusnya bukan Dipinjam.")
