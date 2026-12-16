from datetime import date  # mengimpor class date (tipe tanggal: tahun-bulan-hari)

from models.exceptions import (AturanBisnisError, DataTidakDitemukanError, ValidasiError)  # jenis error khusus: aturan dilanggar, data tidak ada, input tidak valid
from models.transaksi import max_hari, Transaksi  # max_hari = batas lama peminjaman (hari); Transaksi = class data transaksi


class TransaksiService:  # class yang menampung aturan bisnis peminjaman dan pengembalian
    """Mengelola peminjaman & pengembalian. Data: dict {id: Transaksi}.

    `_per_mahasiswa` adalah indeks {nim: [id, ...]} agar riwayat mahasiswa
    tidak perlu memindai seluruh transaksi.
    """  # docstring: keterangan class; _per_mahasiswa = daftar ID transaksi per NIM, supaya riwayat satu mahasiswa cepat dicari

    MAKS_TRANSAKSI_AKTIF = 2  # konstanta class: satu mahasiswa maksimal punya 2 transaksi aktif (Aturan 2)

    def __init__(self, mahasiswa_service, alat_service, log):  # konstruktor: dijalankan sekali saat objek dibuat di main.py; self = objek itu sendiri
        self._mhs = mahasiswa_service  # simpan service mahasiswa (untuk mencari mahasiswa); awalan _ = hanya dipakai di dalam class ini
        self._alat = alat_service  # simpan service alat (untuk mengambil dan mengubah status alat)
        self._log = log  # simpan service log agar tiap aksi bisa dicatat
        self._data = {}  # penyimpanan transaksi di memori: kunci = ID transaksi, isi = objek Transaksi
        self._per_mahasiswa = {}  # indeks: kunci = NIM, isi = daftar ID transaksi milik mahasiswa itu
        self._urut = 0  # penghitung nomor urut transaksi terakhir; dipakai untuk membuat ID baru (T001, T002, ...)

    def buat(self, nim, daftar_kode, lama_hari=max_hari, tanggal=None):  # membuat transaksi peminjaman baru; lama_hari bawaan = max_hari; tanggal bawaan = None
        tanggal = tanggal or date.today()  # bila tanggal tidak diisi (None), pakai tanggal hari ini; "or" memilih nilai pertama yang tidak kosong
        mhs = self._mhs.ambil(nim)  # ambil mahasiswanya; otomatis error bila NIM tidak ditemukan
        if not 1 <= lama_hari <= max_hari:  # cek lama peminjaman harus antara 1 dan max_hari
            raise ValidasiError(f"Lama peminjaman harus 1-{max_hari} hari.")  # raise = melempar error; tolak dengan pesan
        kode_list = list(dict.fromkeys(k.strip().upper() for k in daftar_kode if k.strip()))  # untuk tiap kode: buang spasi, ubah ke huruf besar, abaikan yang kosong; dict.fromkeys membuang kode dobel sambil menjaga urutan; list() mengubah hasilnya jadi list
        if not kode_list:  # bila daftarnya kosong
            raise ValidasiError("Minimal satu alat harus dipilih.")  # tolak: harus ada minimal satu alat
        # Aturan 2
        if len(mhs.transaksi_aktif) >= self.MAKS_TRANSAKSI_AKTIF:  # len() menghitung transaksi aktif mahasiswa; bila sudah mencapai batas
            raise AturanBisnisError(  # tolak peminjaman
                f"Mahasiswa {nim} sudah memiliki {self.MAKS_TRANSAKSI_AKTIF} transaksi aktif."  # isi pesan error
            )
        # Aturan 1 - validasi SEMUA alat dulu sebelum ada perubahan data (atomic)
        alat_list = [self._alat.ambil(k) for k in kode_list]  # ambil objek alat untuk tiap kode; error bila ada kode yang tidak ada
        tidak_tersedia = [f"{a.kode} ({a.nama}, {a.status})" for a in alat_list if not a.tersedia]  # kumpulkan alat yang tidak tersedia dalam bentuk teks "kode (nama, status)"
        if tidak_tersedia:  # bila ada minimal satu alat yang tidak tersedia
            raise AturanBisnisError("Transaksi ditolak, alat tidak tersedia: " + ", ".join(tidak_tersedia))  # tolak semuanya; ", ".join(...) menyambung daftar dipisah koma

        self._urut += 1  # tambah penghitung satu (+= artinya "tambah lalu simpan")
        id_trx = f"T{self._urut:03d}"  # buat ID: huruf T diikuti nomor 3 digit berawalan nol (:03d), contoh T001
        trx = Transaksi(id_trx, nim, kode_list, tanggal, lama_hari)  # buat objek Transaksi baru
        for a in alat_list:  # untuk setiap alat yang dipinjam
            a.pinjam(id_trx)  # ubah status alat menjadi Dipinjam dan catat ID transaksinya
        mhs.transaksi_aktif.append(id_trx)  # tambahkan ID transaksi ke daftar transaksi aktif mahasiswa
        self._data[id_trx] = trx  # simpan transaksi di dict dengan ID sebagai kunci
        self._per_mahasiswa.setdefault(nim, []).append(id_trx)  # setdefault(nim, []) mengambil daftar milik NIM itu, atau membuat daftar kosong bila belum ada; append menambahkan ID transaksi

        self._log.catat(f"Transaksi {id_trx} dibuat oleh mahasiswa {nim}")  # catat pembuatan transaksi ke log
        for a in alat_list:  # untuk setiap alat
            self._log.catat(f"Alat {a.kode} ({a.nama}) dipinjam pada transaksi {id_trx}")  # catat peminjaman tiap alat ke log
        return trx  # kembalikan transaksi yang baru dibuat

    def kembalikan(self, id_trx, pengembalian, tanggal=None):  # mencatat pengembalian alat; bisa sebagian
        """pengembalian: dict {kode_alat: kondisi}. Boleh sebagian (Aturan 4)."""  # docstring: pengembalian berupa dict kode alat -> kondisi saat dikembalikan
        tanggal = tanggal or date.today()  # bila tanggal tidak diisi, pakai hari ini
        trx = self.ambil(id_trx)  # ambil transaksinya; error bila tidak ada
        if not trx.aktif:  # bila transaksi sudah tidak aktif (semua alat sudah kembali)
            raise AturanBisnisError(f"Transaksi {id_trx} sudah selesai.")  # tolak: sudah selesai
        if not pengembalian:  # bila tidak ada alat yang dipilih
            raise ValidasiError("Pilih minimal satu alat yang dikembalikan.")  # tolak: pilih minimal satu alat
        pengembalian = {k.strip().upper(): v for k, v in pengembalian.items()}  # dict comprehension: rapikan kode alat (buang spasi, huruf besar), nilainya (kondisi) tetap; .items() mengambil pasangan kode dan kondisi
        for kode, kondisi in pengembalian.items():  # validasi semua dulu
            trx.validasi_pengembalian(kode, kondisi, tanggal)  # periksa tiap alat tanpa mengubah data; error bila ada yang tidak sah, sehingga tidak ada perubahan setengah jalan

        hasil = []  # list kosong untuk menampung detail hasil pengembalian
        for kode, kondisi in pengembalian.items():  # sekarang semua sudah valid, boleh mengubah data satu per satu
            detail = trx.catat_pengembalian(kode, kondisi, tanggal)  # catat pengembalian di transaksi; hasilnya objek detail (tanggal, kondisi, terlambat)
            alat = self._alat.ambil(kode)  # ambil objek alatnya
            alat.kembalikan(kondisi)  # Aturan 5: ubah status alat sesuai kondisi saat dikembalikan
            self._log.catat(  # catat pengembalian ke log
                f"Alat {kode} ({alat.nama}) dikembalikan pada {id_trx} dalam kondisi {kondisi}"  # bagian pertama pesan log
                + (" (TERLAMBAT)" if detail.terlambat else "")  # tambahkan tulisan " (TERLAMBAT)" hanya bila alat dikembalikan terlambat; bila tidak, tambahkan teks kosong
            )
            hasil.append(detail)  # simpan detailnya ke daftar hasil

        if not trx.aktif:  # setelah semua dicatat, bila transaksi tidak aktif lagi (semua alat sudah kembali)
            self._mhs.ambil(trx.nim).transaksi_aktif.remove(trx.id)  # hapus ID transaksi dari daftar transaksi aktif mahasiswa; remove() membuang satu nilai dari list
            for k in trx.items:  # untuk setiap kode alat di transaksi itu
                self._alat.ambil(k).transaksi_aktif.remove(trx.id)  # alat tidak lagi tercatat di transaksi aktif
            self._log.catat(f"Transaksi {trx.id} selesai")  # catat bahwa transaksi selesai
        return hasil  # kembalikan daftar detail pengembalian

    def muat(self, daftar):  # dipanggil PenyimpananMysql saat program dimulai untuk mengisi semua transaksi
        """Ganti seluruh transaksi dengan data dari file, lalu sambungkan ulang status aktifnya.

        Mahasiswa dan alat harus sudah dimuat lebih dulu. Bila data tidak konsisten,
        DataTidakDitemukanError dilempar (dibungkus menjadi PenyimpananError oleh pemanggil).
        """  # docstring: mengganti semua transaksi lalu menyambung ulang status aktif; mahasiswa dan alat harus dimuat lebih dulu
        self._data = {t.id: t for t in daftar}  # ubah daftar transaksi menjadi dict {id: Transaksi}, menggantikan isi lama
        self._per_mahasiswa = {}  # kosongkan