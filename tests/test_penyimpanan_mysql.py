"""Pengujian penyimpanan ke database MySQL (Proyek 3).

Tes yang memakai database butuh MySQL yang sedang berjalan (di Laragon: tombol Start All).
Bila MySQL tidak berjalan atau library belum dipasang, tes tersebut DILEWATI otomatis (skipped),
bukan gagal. Tes memakai database terpisah bernama 'lab_peminjaman_uji' yang dibuat dan dihapus
sendiri, sehingga data di database asli ('lab_peminjaman') tidak tersentuh.
"""
import unittest
from datetime import date, timedelta

try:
    import mysql.connector
except ImportError:
    mysql = None

import services.penyimpanan_mysql_service as modul_mysql
from config import KONFIGURASI_DB
from models.alat import Kondisi_Baik, Kondisi_Rusak_Berat, Status_Dipinjam, Status_Pemeliharaan
from models.exceptions import PenyimpananError, ValidasiError
from models.transaksi import status_sebagian, status_selesai
from services.alat_service import AlatService
from services.log_service import LogService
from services.mahasiswa_service import MahasiswaService
from services.penyimpanan_mysql_service import PenyimpananMysql, teks
from services.transaksi_service import TransaksiService

HARI_INI = date(2026, 8, 10)
NAMA_DB_UJI = "lab_peminjaman_uji"
SEMUA_TABEL = {"mahasiswa", "alat", "kategori", "transaksi", "detail_transaksi", "log_aktivitas"}


def konfigurasi_uji():
    """Salinan konfigurasi dengan nama database khusus pengujian."""
    konfigurasi = dict(KONFIGURASI_DB)
    konfigurasi["database"] = NAMA_DB_UJI
    return konfigurasi


def jalankan_sql(sql, params=(), dengan_database=True):
    """Jalankan satu perintah SQL langsung ke MySQL. Hasil SELECT/SHOW dikembalikan sebagai list."""
    k = konfigurasi_uji()
    if dengan_database:
        koneksi = mysql.connector.connect(host=k["host"], port=k["port"], user=k["user"],
                                          password=k["password"], database=k["database"], charset="utf8mb4")
    else:
        koneksi = mysql.connector.connect(host=k["host"], port=k["port"], user=k["user"],
                                          password=k["password"], charset="utf8mb4")
    try:
        kursor = koneksi.cursor()
        kursor.execute(sql, params)
        hasil = []
        if sql.strip().upper().startswith(("SELECT", "SHOW")):
            hasil = kursor.fetchall()
        koneksi.commit()
        kursor.close()
        return hasil
    finally:
        koneksi.close()


def buat_aplikasi():
    """Rangkai satu set service baru yang terhubung ke database uji."""
    log = LogService()
    mhs = MahasiswaService(log)
    alat = AlatService(log)
    trx = TransaksiService(mhs, alat, log)
    simpanan = PenyimpananMysql(konfigurasi_uji(), log, mhs, alat, trx)
    return log, mhs, alat, trx, simpanan


class DasarMysql(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if mysql is None:
            raise unittest.SkipTest("mysql-connector-python belum terpasang (pip install mysql-connector-python)")
        if NAMA_DB_UJI == KONFIGURASI_DB["database"]:
            raise RuntimeError("Nama database uji tidak boleh sama dengan database asli.")
        try:
            jalankan_sql("SELECT 1", dengan_database=False)
        except mysql.connector.Error as e:
            raise unittest.SkipTest(f"MySQL tidak dapat dihubungi ({e}). Jalankan Laragon (Start All) untuk tes ini.")

    def setUp(self):
        jalankan_sql(f"DROP DATABASE IF EXISTS `{NAMA_DB_UJI}`", dengan_database=False)
        self.log, self.mhs, self.alat, self.trx, self.simpanan = buat_aplikasi()
        self.mhs.tambah("M001", "Dika", "081234567890")
        self.mhs.tambah("M002", "Abyan", "081234567891")
        for kode, nama, kat in [("A001", "Kamera", "perangkat multimedia"), ("A002", "Tripod", "perangkat multimedia"),
                                ("A003", "Kabel LAN", "perangkat jaringan"), ("A004", "Multimeter", "perangkat elektronik")]:
            self.alat.tambah(kode, nama, kat)

    def tearDown(self):
        jalankan_sql(f"DROP DATABASE IF EXISTS `{NAMA_DB_UJI}`", dengan_database=False)

    def muat_ulang(self):
        """Simulasi program ditutup lalu dibuka lagi: semua objek baru, hanya database yang sama."""
        log, mhs, alat, trx, simpanan = buat_aplikasi()
        simpanan.muat()
        return log, mhs, alat, trx


class TestSimpanDanMuat(DasarMysql):
    def test_simpan_membuat_database_dan_semua_tabel(self):
        self.simpanan.simpan()
        nama_tabel = set()
        for baris in jalankan_sql("SHOW TABLES"):
            nama_tabel.add(teks(baris[0]))
        self.assertEqual(nama_tabel, SEMUA_TABEL)

    def test_muat_dari_database_kosong_menghasilkan_data_kosong(self):
        log, mhs, alat, trx, simpanan = buat_aplikasi()
        simpanan.muat()
        self.assertEqual(mhs.semua(), [])
        self.assertEqual(alat.semua(), [])
        self.assertEqual(trx.semua(), [])

    def test_data_sama_setelah_simpan_dan_muat_ulang(self):
        self.simpanan.simpan()
        log, mhs, alat, trx = self.muat_ulang()
        self.assertEqual(sorted(m.nim for m in mhs.semua()), ["M001", "M002"])
        self.assertEqual(mhs.ambil("M001").nama, "Dika")
        self.assertEqual(mhs.ambil("M001").no_hp, "081234567890")
        self.assertEqual(sorted(a.kode for a in alat.semua()), ["A001", "A002", "A003", "A004"])
        self.assertEqual(alat.ambil("A003").kategori, "perangkat jaringan")
        self.assertIn("perangkat elektronik", alat.daftar_kategori())
        self.assertEqual(log.semua(), self.log.semua())

    def test_transaksi_aktif_tersambung_ulang_setelah_dimuat(self):
        self.trx.buat("M001", ["A001", "A002"], lama_hari=3, tanggal=HARI_INI)
        self.simpanan.simpan()
        log, mhs, alat, trx = self.muat_ulang()
        t = trx.ambil("T001")
        self.assertTrue(t.aktif)
        self.assertEqual(t.tanggal_pinjam, HARI_INI)
        self.assertEqual(t.batas_kembali, HARI_INI + timedelta(days=3))
        self.assertEqual(sorted(t.items), ["A001", "A002"])
        self.assertTrue(mhs.ambil("M001").status_aktif)
        self.assertEqual(alat.ambil("A001").status, Status_Dipinjam)
        self.assertEqual(alat.ambil("A001").transaksi_aktif, ["T001"])

    def test_pengembalian_sebagian_dan_selesai_tersimpan(self):
        self.trx.buat("M001", ["A001", "A002"], tanggal=HARI_INI)
        self.trx.kembalikan("T001", {"A001": Kondisi_Baik}, tanggal=HARI_INI + timedelta(days=9))  # terlambat
        self.simpanan.simpan()
        log, mhs, alat, trx = self.muat_ulang()
        t = trx.ambil("T001")
        self.assertEqual(t.status, status_sebagian)
        self.assertTrue(t.items["A001"].sudah_kembali)
        self.assertTrue(t.items["A001"].terlambat)
        self.assertEqual(t.items["A001"].tanggal_kembali, HARI_INI + timedelta(days=9))
        self.assertFalse(t.items["A002"].sudah_kembali)
        self.assertIsNone(t.items["A002"].kondisi_kembali)

        trx.kembalikan("T001", {"A002": Kondisi_Baik}, tanggal=HARI_INI + timedelta(days=2))
        simpanan_baru = PenyimpananMysql(konfigurasi_uji(), log, mhs, alat, trx)
        simpanan_baru.simpan()
        log, mhs, alat, trx = self.muat_ulang()
        self.assertEqual(trx.ambil("T001").status, status_selesai)
        self.assertFalse(mhs.ambil("M001").status_aktif)

    def test_alat_rusak_dan_pemeliharaan_tersimpan(self):
        self.trx.buat("M001", ["A001", "A002"], tanggal=HARI_INI)
        self.trx.kembalikan("T001", {"A001": Kondisi_Rusak_Berat, "A002": Kondisi_Baik}, tanggal=HARI_INI)
        self.alat.kirim_ke_pemeliharaan("A001")
        self.simpanan.simpan()
        log, mhs, alat, trx = self.muat_ulang()
        self.assertEqual(alat.ambil("A001").status, Status_Pemeliharaan)
        self.assertEqual(alat.ambil("A001").kondisi, Kondisi_Rusak_Berat)
        self.assertEqual(alat.ambil("A002").status, "Tersedia")

    def test_id_transaksi_berikutnya_melanjutkan_nomor_terakhir(self):
        self.trx.buat("M001", ["A001"], tanggal=HARI_INI)
        self.trx.buat("M002", ["A002"], tanggal=HARI_INI)
        self.simpanan.simpan()
        log, mhs, alat, trx = self.muat_ulang()
        self.assertEqual(trx.buat("M001", ["A003"], tanggal=HARI_INI).id, "T003")

    def test_karakter_khusus_dan_emoji_tersimpan_utuh(self):
        nama_aneh = "Budi \"B\", O'Neil ; \\ -- '; DROP TABLE mahasiswa; -- \U0001F600 caf\u00e9"
        self.mhs.tambah("M010", nama_aneh, "081234567800")
        self.alat.tambah("A010", "Kabel 'HDMI', \"pro\"", "perangkat, khusus")
        self.simpanan.simpan()
        log, mhs, alat, trx = self.muat_ulang()
        self.assertEqual(mhs.ambil("M010").nama, nama_aneh)
        self.assertEqual(alat.ambil("A010").nama, "Kabel 'HDMI', \"pro\"")
        self.assertIn("perangkat, khusus", alat.daftar_kategori())
        self.assertEqual(len(mhs.semua()), 3)  # tabel mahasiswa masih ada dan tidak ikut terhapus

    def test_nim_huruf_besar_dan_kecil_dianggap_berbeda(self):
        self.mhs.tambah("m001", "Dika Kecil", "081234567899")
        self.simpanan.simpan()
        log, mhs, alat, trx = self.muat_ulang()
        self.assertEqual(sorted(m.nim for m in mhs.semua()), ["M001", "M002", "m001"])

    def test_menyimpan_dua_kali_hasilnya_sama(self):
        self.trx.buat("M001", ["A001"], tanggal=HARI_INI)
        self.simpanan.simpan()
        self.simpanan.simpan()
        self.assertEqual(jalankan_sql("SELECT COUNT(*) FROM mahasiswa")[0][0], 2)
        self.assertEqual(jalankan_sql("SELECT COUNT(*) FROM transaksi")[0][0], 1)
        self.assertEqual(jalankan_sql("SELECT COUNT(*) FROM detail_transaksi")[0][0], 1)
        self.assertEqual(jalankan_sql("SELECT COUNT(*) FROM log_aktivitas")[0][0], len(self.log.semua()))

    def test_data_yang_dihapus_hilang_dari_database(self):
        self.simpanan.simpan()
        self.mhs.hapus("M002")
        self.alat.hapus("A004")
        self.simpanan.simpan()
        self.assertEqual(jalankan_sql("SELECT COUNT(*) FROM mahasiswa WHERE nim = %s", ("M002",))[0][0], 0)
        self.assertEqual(jalankan_sql("SELECT COUNT(*) FROM alat WHERE kode = %s", ("A004",))[0][0], 0)
        self.assertEqual(jalankan_sql("SELECT COUNT(*) FROM mahasiswa")[0][0], 1)

    def test_riwayat_transaksi_selesai_tetap_ada_setelah_mahasiswa_dan_alat_dihapus(self):
        self.trx.buat("M001", ["A001"], tanggal=HARI_INI)
        self.trx.kembalikan("T001", {"A001": Kondisi_Baik}, tanggal=HARI_INI)
        self.mhs.hapus("M001")
        self.alat.hapus("A001")
        self.simpanan.simpan()
        log, mhs, alat, trx = self.muat_ulang()
        self.assertEqual(trx.ambil("T001").status, status_selesai)
        self.assertEqual(trx.ambil("T001").nim, "M001")

    def test_data_banyak_tersimpan_dan_termuat_lengkap(self):
        for i in range(200):
            self.mhs.tambah(f"N{i:04d}", f"Nama {i}", "081234567890")
            self.alat.tambah(f"B{i:04d}", f"Alat {i}", "perangkat uji")
        for i in range(100):
            self.trx.buat(f"N{i:04d}", [f"B{i:04d}"], tanggal=HARI_INI)
        self.simpanan.simpan()
        log, mhs, alat, trx = self.muat_ulang()
        self.assertEqual(len(mhs.semua()), 202)
        self.assertEqual(len(alat.semua()), 204)
        self.assertEqual(len(trx.semua()), 100)
        self.assertEqual(len(log.semua()), len(self.log.semua()))


class TestKeamananData(DasarMysql):
    def test_gagal_di_tengah_menyimpan_dibatalkan_dan_data_lama_tetap(self):
        self.simpanan.simpan()  # kondisi awal: M001, M002 dan 4 alat tersimpan
        self.mhs.tambah("M003", "Ayun", "081234567892")
        asli = self.simpanan._masukkan
        hitung = [0]

        def curang(kursor, sql, daftar_baris):
            hitung[0] = hitung[0] + 1
            if hitung[0] == 4:  # gagal saat memasukkan tabel transaksi, setelah mahasiswa dan alat
                raise mysql.connector.Error("kegagalan buatan")
            asli(kursor, sql, daftar_baris)

        self.simpanan._masukkan = curang
        with self.assertRaises(PenyimpananError):
            self.simpanan.simpan()

        log, mhs, alat, trx = self.muat_ulang()
        self.assertEqual(sorted(m.nim for m in mhs.semua()), ["M001", "M002"])  # M003 tidak masuk
        self.assertEqual(len(alat.semua()), 4)  # tabel alat tidak kosong walau sempat dihapus

    def test_database_terhapus_saat_program_berjalan_dibuat_ulang_pada_simpan_berikutnya(self):
        self.trx.buat("M001", ["A001"], tanggal=HARI_INI)
        self.simpanan.simpan()
        jalankan_sql(f"DROP DATABASE IF EXISTS `{NAMA_DB_UJI}`", dengan_database=False)  # mis. salah klik di HeidiSQL
        with self.assertRaises(PenyimpananError):
            self.simpanan.simpan()  # gagal, tetapi data di memori tetap utuh
        self.simpanan.simpan()  # percobaan berikutnya: database dan tabel dibuat ulang, semua data ditulis kembali
        log, mhs, alat, trx = self.muat_ulang()
        self.assertEqual(sorted(m.nim for m in mhs.semua()), ["M001", "M002"])
        self.assertEqual(trx.ambil("T001").status, "Dipinjam")

    def test_database_menolak_detail_tanpa_transaksi(self):
        self.simpanan.simpan()
        with self.assertRaises(mysql.connector.Error):
            jalankan_sql("INSERT INTO detail_transaksi (id_transaksi, kode_alat, terlambat) VALUES ('T999', 'A001', 0)")

    def test_menghapus_transaksi_ikut_menghapus_detailnya(self):
        self.trx.buat("M001", ["A001", "A002"], tanggal=HARI_INI)
        self.simpanan.simpan()
        jalankan_sql("DELETE FROM transaksi WHERE id = 'T001'")
        self.assertEqual(jalankan_sql("SELECT COUNT(*) FROM detail_transaksi")[0][0], 0)


class TestDataRusakDiDatabase(DasarMysql):
    """Data diubah langsung lewat SQL (seperti mengedit di HeidiSQL), lalu program memuatnya."""

    def test_alat_dipinjam_tanpa_transaksi_ditolak(self):
        self.simpanan.simpan()
        jalankan_sql("UPDATE alat SET status = 'Dipinjam' WHERE kode = 'A001'")
        with self.assertRaises(PenyimpananError) as ctx:
            self.muat_ulang()
        self.assertIn("A001", str(ctx.exception))

    def test_status_alat_tidak_dikenal_ditolak(self):
        self.simpanan.simpan()
        jalankan_sql("UPDATE alat SET status = 'Hilang' WHERE kode = 'A001'")
        with self.assertRaises(PenyimpananError) as ctx:
            self.muat_ulang()
        self.assertIn("Hilang", str(ctx.exception))

    def test_status_tidak_cocok_dengan_kondisi_ditolak(self):
        self.simpanan.simpan()
        jalankan_sql("UPDATE alat SET kondisi = 'Rusak Berat' WHERE kode = 'A001'")  # status masih Tersedia
        with self.assertRaises(PenyimpananError):
            self.muat_ulang()

    def test_status_transaksi_tidak_sesuai_detail_ditolak(self):
        self.trx.buat("M001", ["A001"], tanggal=HARI_INI)
        self.simpanan.simpan()
        jalankan_sql("UPDATE transaksi SET status = 'selesai' WHERE id = 'T001'")
        with self.assertRaises(PenyimpananError) as ctx:
            self.muat_ulang()
        self.assertIn("T001", str(ctx.exception))

    def test_transaksi_tanpa_detail_ditolak(self):
        self.trx.buat("M001", ["A001"], tanggal=HARI_INI)
        self.simpanan.simpan()
        jalankan_sql("DELETE FROM detail_transaksi")
        with self.assertRaises(PenyimpananError):
            self.muat_ulang()

    def test_detail_hanya_setengah_terisi_ditolak(self):
        self.trx.buat("M001", ["A001"], tanggal=HARI_INI)
        self.simpanan.simpan()
        jalankan_sql("UPDATE detail_transaksi SET tanggal_kembali = '2026-08-11' WHERE kode_alat = 'A001'")
        with self.assertRaises(PenyimpananError):
            self.muat_ulang()

    def test_transaksi_aktif_dengan_mahasiswa_tidak_ada_ditolak(self):
        self.trx.buat("M001", ["A001"], tanggal=HARI_INI)
        self.simpanan.simpan()
        jalankan_sql("DELETE FROM mahasiswa WHERE nim = 'M001'")
        with self.assertRaises(PenyimpananError):
            self.muat_ulang()


class TestTanpaDatabase(unittest.TestCase):
    """Tes yang tidak membutuhkan MySQL."""

    def setUp(self):
        self.log = LogService()
        self.mhs = MahasiswaService(self.log)
        self.alat = AlatService(self.log)
        self.trx = TransaksiService(self.mhs, self.alat, self.log)

    def test_koneksi_gagal_memberi_pesan_yang_jelas(self):
        if mysql is None:
            self.skipTest("mysql-connector-python belum terpasang")
        konfigurasi = konfigurasi_uji()
        konfigurasi["port"] = 1  # tidak ada MySQL di port ini
        simpanan = PenyimpananMysql(konfigurasi, self.log, self.mhs, self.alat, self.trx)
        with self.assertRaises(PenyimpananError) as ctx:
            simpanan.muat()
        self.assertIn("Laragon", str(ctx.exception))

    def test_library_belum_terpasang_memberi_petunjuk_instalasi(self):
        asli = modul_mysql.mysql
        modul_mysql.mysql = None
        try:
            simpanan = PenyimpananMysql(konfigurasi_uji(), self.log, self.mhs, self.alat, self.trx)
            with self.assertRaises(PenyimpananError) as ctx:
                simpanan.muat()
            self.assertIn("pip install mysql-connector-python", str(ctx.exception))
        finally:
            modul_mysql.mysql = asli

    def test_nama_database_tidak_valid_ditolak(self):
        konfigurasi = konfigurasi_uji()
        konfigurasi["database"] = "lab; DROP DATABASE mysql"
        simpanan = PenyimpananMysql(konfigurasi, self.log, self.mhs, self.alat, self.trx)
        with self.assertRaises(PenyimpananError):
            simpanan.simpan()

    def test_skema_berisi_enam_perintah_create_table(self):
        simpanan = PenyimpananMysql(konfigurasi_uji(), self.log, self.mhs, self.alat, self.trx)
        daftar_perintah = simpanan._baca_skema()
        self.assertEqual(len(daftar_perintah), 6)
        for perintah in daftar_perintah:
            self.assertTrue(perintah.startswith("CREATE TABLE IF NOT EXISTS"), perintah[:40])

    def test_teks_mengubah_bytes_menjadi_str(self):
        self.assertEqual(teks(bytearray("Dika \u00e9".encode("utf-8"))), "Dika \u00e9")
        self.assertEqual(teks(b"M001"), "M001")
        self.assertEqual(teks("M001"), "M001")
        self.assertIsNone(teks(None))

    def test_input_terlalu_panjang_ditolak_sebelum_masuk_database(self):
        with self.assertRaises(ValidasiError):
            self.mhs.tambah("M001", "A" * 101, "081234567890")
        with self.assertRaises(ValidasiError):
            self.alat.tambah("A001", "Laptop", "k" * 101)
        self.mhs.tambah("M002", "A" * 100, "081234567890")  # tepat 100 karakter masih boleh


if __name__ == "__main__":
    unittest.main()
