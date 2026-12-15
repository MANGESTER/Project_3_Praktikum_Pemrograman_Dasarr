"""Penyimpanan permanen ke file .csv

Setiap jenis data disimpan di satu file CSV di folder data/.
Baris pertama berisi nama kolom, baris berikutnya berisi data.
Pemisah kolom adalah koma (,). Tanda kutip ditangani otomatis oleh modul csv.

    data/mahasiswa.csv         nim,nama,no_hp
    data/alat.csv              kode,nama,kategori,kondisi,status
    data/kategori.csv          kategori
    data/transaksi.csv         id,nim,tanggal_pinjam,batas_kembali,status
    data/detail_transaksi.csv  id_transaksi,kode_alat,tanggal_kembali,kondisi_kembali,terlambat
    data/log.csv               waktu,pesan

Status "aktif" mahasiswa dan alat TIDAK disimpan; dihitung ulang dari transaksi saat file dimuat,
sehingga tidak mungkin berbeda dengan isi transaksi.

Alur kerja:
    muat()   -> baca semua file CSV, periksa isinya, lalu isi service (dipanggil saat program mulai)
    simpan() -> tulis semua data di memori ke file CSV (dipanggil setelah setiap aksi berhasil)
"""
import csv                                       # modul bawaan Python untuk membaca/menulis file CSV
import os                                        # untuk urusan folder dan path file
from datetime import date                        # tipe tanggal (tahun-bulan-hari)

from models.alat import (Alat, Kondisi_Baik, Kondisi_Valid, Status_Dipinjam, Status_Pemeliharaan,
                         Status_Rusak, Status_Tersedia, Status_Valid)  # class Alat + konstanta kondisi/status yang sah
from models.exceptions import LabError, PenyimpananError  # LabError = induk semua error aplikasi; PenyimpananError = gagal baca/tulis data
from models.mahasiswa import Mahasiswa           # class Mahasiswa
from models.transaksi import Transaksi, status_dipinjam, status_sebagian, status_selesai, status_valid  # class Transaksi + konstanta status transaksi

KOSONG = "-"  # penanda nilai kosong (mis. tanggal kembali alat yang belum dikembalikan)  # CSV tidak punya "kosong" sejati, jadi dipakai tanda "-"
PEMISAH = ","  # pemisah kolom

NAMA_FILE = {                                    # kamus: nama singkat -> nama file aslinya
    "mahasiswa": "mahasiswa.csv",
    "alat": "alat.csv",
    "kategori": "kategori.csv",
    "transaksi": "transaksi.csv",
    "detail": "detail_transaksi.csv",
    "log": "log.csv",
}

# nama kolom pertama tiap file; dipakai untuk mengenali (dan melewati) baris judul
KOLOM_PERTAMA = {
    "mahasiswa": "nim",
    "alat": "kode",
    "kategori": "kategori",
    "transaksi": "id",
    "detail": "id_transaksi",
    "log": "waktu",
}


def tanggal_ke_teks(nilai):                      # fungsi pembantu: tanggal -> teks untuk ditulis ke file
    """Ubah tanggal menjadi teks 'YYYY-MM-DD'. Bila kosong (None), hasilnya '-'."""
    if nilai is None:                            # alat belum dikembalikan = tidak ada tanggal
        return KOSONG                            # tulis "-"
    return nilai.isoformat()                     # ubah jadi teks seperti "2026-12-13"


def teks_ke_tanggal(teks):                       # kebalikannya: teks dari file -> tanggal
    """Ubah teks 'YYYY-MM-DD' menjadi tanggal. Teks '-' menjadi None."""
    if teks == KOSONG:                           # tanda kosong
        return None                              # kembalikan None (tidak ada tanggal)
    return date.fromisoformat(teks)              # ubah jadi objek tanggal; teks yang formatnya salah memunculkan ValueError


class PenyimpananCsv:                            # kelas yang membaca (muat) dan menulis (simpan) semua data
    """Membaca (muat) dan menulis (simpan) seluruh data aplikasi ke folder berisi file .csv."""

    def __init__(self, folder, log, mahasiswa_service, alat_service, transaksi_service):  # semua service dikirim dari main.py
        self._folder = folder                    # folder tempat file CSV disimpan
        self._log = log                          # service log
        self._mhs = mahasiswa_service            # service mahasiswa
        self._alat = alat_service                # service alat
        self._trx = transaksi_service            # service transaksi

    @property                                    # membuat method ini bisa dibaca seperti atribut: obj.folder
    def folder(self):
        return self._folder

    def _path(self, kunci):                      # pembantu: membuat path lengkap file
        return os.path.join(self._folder, NAMA_FILE[kunci])  # gabungkan folder + nama file, mis. data/alat.csv

    # ------------------------------------------------------------------ MENULIS
    def _tulis_file(self, kunci, judul, daftar_baris):  # menulis satu file CSV
        """Tulis satu file CSV: baris judul dulu, lalu satu baris untuk setiap data."""
        # utf-8-sig menambah BOM di awal file supaya Excel mengenali huruf berakses
        with open(self._path(kunci), "w", encoding="utf-8-sig", newline="") as f:  # "w" = tulis (isi lama diganti); newline="" mencegah baris kosong ekstra di Windows; with menutup file otomatis
            penulis = csv.writer(f, delimiter=PEMISAH)  # pembuat baris CSV; tanda kutip ditangani otomatis
            penulis.writerow(judul)              # tulis baris judul kolom
            for baris in daftar_baris:           # tiap data ditulis sebagai satu baris
                penulis.writerow(baris)

    def simpan(self):                            # menyimpan SEMUA data di memori ke file
        """Tulis semua data di memori ke file CSV. Gagal menulis -> PenyimpananError."""
        try:
            os.makedirs(self._folder, exist_ok=True)  # buat folder data/ bila belum ada; exist_ok=True = tidak error bila sudah ada

            # mahasiswa.csv
            baris = []                           # wadah baris yang akan ditulis
            for m in self._mhs.semua():          # ambil semua mahasiswa dari service
                baris.append([m.nim, m.nama, m.no_hp])  # satu mahasiswa = satu baris 3 kolom
            self._tulis_file("mahasiswa", ["nim", "nama", "no_hp"], baris)  # tulis ke mahasiswa.csv

            # alat.csv
            baris = []
            for a in self._alat.semua():
                baris.append([a.kode, a.nama, a.kategori, a.kondisi, a.status])  # satu alat = satu baris 5 kolom
            self._tulis_file("alat", ["kode", "nama", "kategori", "kondisi", "status"], baris)

            # kategori.csv
            baris = []
            for k in self._alat.daftar_kategori():
                baris.append([k])                # satu kategori = satu baris 1 kolom
            self._tulis_file("kategori", ["kategori"], baris)

            # transaksi.csv dan detail_transaksi.csv
            # satu transaksi bisa berisi banyak alat, jadi alatnya ditulis di file detail (satu alat = satu baris)
            baris_transaksi = []                 # baris untuk transaksi.csv
            baris_detail = []                    # baris untuk detail_transaksi.csv
            for t in self._trx.semua():          # periksa tiap transaksi
                baris_transaksi.append([t.id, t.nim, tanggal_ke_teks(t.tanggal_pinjam),
                                        tanggal_ke_teks(t.batas_kembali), t.status])  # satu transaksi = satu baris (tanggal diubah ke teks)
                for d in t.items.values():       # tiap alat di dalam transaksi itu
                    kondisi = d.kondisi_kembali
                    if kondisi is None:          # alat belum dikembalikan
                        kondisi = KOSONG         # tulis "-"
                    terlambat = "0"              # anggap tepat waktu
                    if d.terlambat:
                        terlambat = "1"          # 1 = terlambat
                    baris_detail.append([t.id, d.kode_alat, tanggal_ke_teks(d.tanggal_kembali),
                                         kondisi, terlambat])  # satu alat dalam transaksi = satu baris
            self._tulis_file("transaksi", ["id", "nim", "tanggal_pinjam", "batas_kembali", "status"],
                             baris_transaksi)
            self._tulis_file("detail", ["id_transaksi", "kode_alat", "tanggal_kembali",
                                        "kondisi_kembali", "terlambat"], baris_detail)

            # log.csv
            baris = []
            for e in self._log.semua():
                baris.append([e["waktu"], e["pesan"]])  # satu catatan log = satu baris 2 kolom
            self._tulis_file("log", ["waktu", "pesan"], baris)
        except OSError as e:                     # gagal menulis (folder terkunci, disk penuh, file dibuka di Excel, dll.)
            raise PenyimpananError(f"Gagal menulis data ke folder '{self._folder}': {e}")  # ubah menjadi error aplikasi

    # ------------------------------------------------------------------ MEMBACA
    def _baca_file(self, kunci, jumlah_kolom):   # membaca satu file CSV mentah
        """Baca satu file CSV. Hasilnya list berisi (nomor_baris, [kolom, ...]).

        File yang belum ada dianggap data kosong. Baris judul dan baris kosong dilewati."""
        nama = NAMA_FILE[kunci]                  # nama file, untuk pesan error
        hasil = []                               # wadah hasil bacaan
        if not os.path.exists(self._path(kunci)):  # file belum ada (mis. program pertama kali dijalankan)
            return hasil                         # anggap data kosong, bukan error
        try:
            # utf-8-sig: file dengan maupun tanpa BOM sama-sama terbaca
            with open(self._path(kunci), "r", encoding="utf-8-sig", newline="") as f:  # "r" = baca
                pembaca = csv.reader(f, delimiter=PEMISAH)  # pembaca CSV: tiap baris menjadi list kolom
                baris_pertama = True             # penanda: baris pertama yang belum diperiksa
                for kolom in pembaca:            # baca baris demi baris
                    no = pembaca.line_num        # nomor baris di file, untuk pesan error
                    if "".join(kolom).strip() == "":  # semua kolom kosong
                        continue  # baris kosong  # lewati
                    if baris_pertama:            # baris tidak kosong yang pertama
                        baris_pertama = False
                        if kolom[0].strip().lower() == KOLOM_PERTAMA[kunci]:  # kolom pertamanya = nama judul kolom
                            continue  # ini baris judul kolom, bukan data  # lewati
                    if len(kolom) != jumlah_kolom:  # jumlah kolom salah
                        raise PenyimpananError(
                            f"{nama} baris {no}: diharapkan {jumlah_kolom} kolom, ditemukan {len(kolom)}.")
                    hasil.append((no, kolom))    # simpan nomor baris + isi kolomnya
        except OSError as e:                     # file tidak bisa dibuka
            raise PenyimpananError(f"{nama} tidak dapat dibaca: {e}")
        except UnicodeDecodeError:               # file bukan UTF-8
            raise PenyimpananError(f"{nama} harus disimpan dengan encoding UTF-8.")
        except csv.Error as e:                   # format CSV rusak
            raise PenyimpananError(f"{nama} baris {pembaca.line_num}: format CSV tidak valid ({e}).")
        return hasil                             # kembalikan semua baris data

    @staticmethod                                # method statis: tidak memakai self
    def _salah(nama_file, no, pesan):            # pembuat pesan error seragam
        """Buat PenyimpananError yang menyebut nama file dan nomor barisnya."""
        return PenyimpananError(f"{nama_file} baris {no}: {pesan}")  # dikembalikan (bukan di-raise); pemanggil yang melempar dengan raise

    def muat(self):                              # memuat SEMUA data dari file ke service
        """Isi semua service dari file CSV.

        Bila file rusak atau tidak konsisten, PenyimpananError dilempar dan program dihentikan
        oleh pemanggil (main.py), supaya data lama tidak tertimpa data yang setengah benar."""
        self._muat_log()                         # 1. isi log
        self._muat_mahasiswa()                   # 2. isi mahasiswa
        self._muat_alat()                        # 3. isi alat + kategori
        self._muat_transaksi()  # harus terakhir: transaksi memakai data mahasiswa dan alat
        self._cek_konsistensi()                  # 5. periksa status alat cocok dengan transaksi

    def _muat_log(self):
        daftar = []
        for no, kolom in self._baca_file("log", 2):  # log.csv punya 2 kolom
            daftar.append({"waktu": kolom[0], "pesan": kolom[1]})  # ubah tiap baris jadi dict
        self._log.muat(daftar)                   # serahkan ke LogService

    def _muat_mahasiswa(self):
        daftar = []
        nim_terpakai = []                        # untuk mendeteksi NIM dobel
        for no, kolom in self._baca_file("mahasiswa", 3):  # mahasiswa.csv punya 3 kolom
            nim = kolom[0]
            nama = kolom[1]
            no_hp = kolom[2]
            if nim == "" or nama == "":          # NIM atau nama kosong
                raise self._salah("mahasiswa.csv", no, "NIM dan nama tidak boleh kosong.")
            if nim in nim_terpakai:              # NIM sudah muncul di baris sebelumnya
                raise self._salah("mahasiswa.csv", no, f"NIM {nim} muncul lebih dari sekali.")
            nim_terpakai.append(nim)
            daftar.append(Mahasiswa(nim, nama, no_hp))  # buat objek Mahasiswa
        self._mhs.muat(daftar)                   # serahkan ke MahasiswaService

    def _muat_alat(self):
        daftar = []
        kode_terpakai = []                       # untuk mendeteksi kode alat dobel
        for no, kolom in self._baca_file("alat", 5):  # alat.csv punya 5 kolom
            kode = kolom[0]
            nama = kolom[1]
            kategori = kolom[2]
            kondisi = kolom[3]
            status = kolom[4]
            if kode in kode_terpakai:            # kode dobel
                raise self._salah("alat.csv", no, f"Kode {kode} muncul lebih dari sekali.")
            if status not in Status_Valid:       # status bukan salah satu yang sah
                raise self._salah("alat.csv", no, f"Status '{status}' tidak dikenal.")
            try:
                alat = Alat(kode, nama, kategori, kondisi)  # kondisi yang tidak sah ditolak di sini
            except LabError as e:                # Alat menolak data (mis. kondisi tidak sah)
                raise self._salah("alat.csv", no, str(e))  # beri tahu baris mana yang salah
            # status harus cocok dengan kondisi:
            # alat Tersedia/Dipinjam harus berkondisi Baik; alat Rusak/Pemeliharaan tidak boleh Baik
            kondisi_baik = (kondisi == Kondisi_Baik)  # True bila kondisinya "Baik"
            if (status == Status_Tersedia or status == Status_Dipinjam) and not kondisi_baik:
                raise self._salah("alat.csv", no, f"status '{status}' tidak cocok dengan kondisi '{kondisi}'.")
            if (status == Status_Rusak or status == Status_Pemeliharaan) and kondisi_baik:
                raise self._salah("alat.csv", no, f"status '{status}' tidak cocok dengan kondisi '{kondisi}'.")
            alat.status = status                 # pasang status dari file (bukan tebakan dari kondisi)
            kode_terpakai.append(kode)
            daftar.append(alat)

        daftar_kategori = []
        for no, kolom in self._baca_file("kategori", 1):  # kategori.csv punya 1 kolom
            daftar_kategori.append(kolom[0])
        self._alat.muat(daftar, daftar_kategori)  # serahkan alat dan kategori ke AlatService

    def _muat_transaksi(self):
        # langkah 1: baca transaksi.csv ke dict {id: data}
        data_trx = {}
        for no, kolom in self._baca_file("transaksi", 5):  # transaksi.csv punya 5 kolom
            id_trx = kolom[0]
            nim = kolom[1]
            tgl_pinjam = kolom[2]
            batas = kolom[3]
            status = kolom[4]
            if id_trx in data_trx:               # ID transaksi dobel
                raise self._salah("transaksi.csv", no, f"ID {id_trx} muncul lebih dari sekali.")
            if status not in status_valid:       # status transaksi tidak dikenal
                raise self._salah("transaksi.csv", no, f"Status '{status}' tidak dikenal.")
            try:
                tanggal_pinjam = date.fromisoformat(tgl_pinjam)  # ubah teks ke tanggal
                batas_kembali = date.fromisoformat(batas)
            except ValueError:                   # format tanggal salah
                raise self._salah("transaksi.csv", no, "Tanggal harus berformat YYYY-MM-DD.")
            data_trx[id_trx] = {"nim": nim, "pinjam": tanggal_pinjam, "batas": batas_kembali,
                                "status": status, "detail": []}  # "detail" diisi di langkah 2

        # langkah 2: baca detail_transaksi.csv, tempelkan tiap baris ke transaksi induknya
        for no, kolom in self._baca_file("detail", 5):  # detail_transaksi.csv punya 5 kolom
            id_trx = kolom[0]
            kode = kolom[1]
            tgl_kembali = kolom[2]
            kondisi = kolom[3]
            terlambat = kolom[4]
            if id_trx not in data_trx:           # detail menunjuk transaksi yang tidak ada
                raise self._salah("detail_transaksi.csv", no, f"Transaksi {id_trx} tidak ada di transaksi.csv.")
            if terlambat != "0" and terlambat != "1":  # hanya 0 atau 1
                raise self._salah("detail_transaksi.csv", no, "Kolom terlambat harus 0 atau 1.")
            try:
                tanggal = teks_ke_tanggal(tgl_kembali)  # "-" menjadi None
            except ValueError:
                raise self._salah("detail_transaksi.csv", no, "Tanggal harus berformat YYYY-MM-DD atau '-'.")
            if kondisi == KOSONG:                # "-" berarti belum ada kondisi kembali
                kondisi = None
            if (tanggal is None and kondisi is not None) or (tanggal is not None and kondisi is None):  # satu terisi, satu kosong
                raise self._salah("detail_transaksi.csv", no,
                                  "tanggal_kembali dan kondisi_kembali harus sama-sama terisi atau sama-sama '-'.")
            if kondisi is not None and kondisi not in Kondisi_Valid:  # kondisi bukan yang sah
                raise self._salah("detail_transaksi.csv", no, f"kondisi '{kondisi}' tidak dikenal.")
            data_trx[id_trx]["detail"].append({"kode": kode, "tanggal": tanggal, "kondisi": kondisi,
                                               "terlambat": (terlambat == "1")})  # tempelkan ke transaksi induknya

        # langkah 3: periksa tiap transaksi lalu ubah menjadi objek Transaksi
        daftar = []
        for id_trx in data_trx:
            d = data_trx[id_trx]
            detail_list = d["detail"]
            if len(detail_list) == 0:            # transaksi tanpa alat tidak masuk akal
                raise PenyimpananError(f"Transaksi {id_trx} tidak memiliki alat di detail_transaksi.csv.")

            kodes = []                           # daftar kode alat di transaksi ini
            sudah_kembali = 0                    # hitung alat yang sudah dikembalikan
            for item in detail_list:
                kodes.append(item["kode"])
                if item["tanggal"] is not None:  # ada tanggal kembali = sudah dikembalikan
                    sudah_kembali = sudah_kembali + 1
            for kode in kodes:
                if kodes.count(kode) > 1:        # kode yang sama muncul lebih dari sekali
                    raise PenyimpananError(f"Transaksi {id_trx}: ada kode alat yang tercatat dua kali.")

            # status transaksi dihitung ulang dari detail, lalu dibandingkan dengan yang tertulis di file
            if sudah_kembali == len(kodes):      # semua sudah kembali
                harapan = status_selesai
            elif sudah_kembali == 0:             # belum ada yang kembali
                harapan = status_dipinjam
            else:                                # sebagian sudah kembali
                harapan = status_sebagian
            if d["status"] != harapan:           # status di file tidak cocok dengan hitungan
                raise PenyimpananError(
                    f"Transaksi {id_trx}: status '{d['status']}' tidak sesuai dengan detail alat "
                    f"(seharusnya '{harapan}').")

            trx = Transaksi(id_trx, d["nim"], kodes, d["pinjam"])  # buat objek Transaksi
            trx.batas_kembali = d["batas"]       # pasang batas kembali dari file
            trx.status = d["status"]             # pasang status dari file
            for item in detail_list:             # isi hasil pengembalian tiap alat
                detail = trx.items[item["kode"]]
                detail.tanggal_kembali = item["tanggal"]
                detail.kondisi_kembali = item["kondisi"]
                detail.terlambat = item["terlambat"]
            daftar.append(trx)

        try:
            self._trx.muat(daftar)               # serahkan ke TransaksiService
        except LabError as e:                    # mis. NIM atau kode alat di transaksi tidak ada
            raise PenyimpananError(f"Data tidak konsisten: {e}")

    def _cek_konsistensi(self):
        """Pastikan status alat sesuai dengan transaksi aktif."""
        # 1. satu alat yang belum kembali hanya boleh ada di satu transaksi aktif
        pemakai = {}  # {kode alat: [id transaksi yang masih memakainya]}
        for trx in self._trx.aktif():            # hanya transaksi yang belum selesai
            for kode in trx.belum_kembali():     # alat yang belum dikembalikan
                if kode not in pemakai:
                    pemakai[kode] = []
                pemakai[kode].append(trx.id)
        for kode in pemakai:
            ids = pemakai[kode]
            if len(ids) > 1:                     # satu alat dipakai dua transaksi sekaligus: mustahil
                raise PenyimpananError(
                    f"Alat {kode} belum dikembalikan di lebih dari satu transaksi aktif ({', '.join(ids)}).")

        # 2. alat berstatus Dipinjam harus tercatat di sebuah transaksi aktif
        for alat in self._alat.semua():
            if alat.status == Status_Dipinjam and len(alat.transaksi_aktif) == 0:  # dipinjam tapi tidak ada transaksinya
                raise PenyimpananError(
                    f"Alat {alat.kode} berstatus Dipinjam tetapi tidak ada transaksi aktif yang mencatatnya.")

        # 3. alat yang belum kembali di transaksi aktif harus berstatus Dipinjam
        for trx in self._trx.aktif():
            for kode in trx.belum_kembali():
                if self._alat.ambil(kode).status != Status_Dipinjam:  # ada transaksi, tapi alat tidak berstatus Dipinjam
                    raise PenyimpananError(
        f"Transaksi {trx.id}: alat {kode} belum dikembalikan tetapi statusnya bukan Dipinjam.")