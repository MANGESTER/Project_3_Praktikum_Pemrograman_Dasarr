from models.alat import (Kondisi_Baik, Status_Dipinjam, Status_Pemeliharaan, Status_Rusak,
                         Status_Tersedia, Alat)  # konstanta kondisi/status alat dan class Alat dari models
from models.exceptions import AturanBisnisError, DataSudahAdaError, DataTidakDitemukanError, ValidasiError  # jenis-jenis error khusus aplikasi
from utils.validasi import wajib # fungsi pembantu: memastikan input tidak kosong, lalu merapikannya

KATEGORI_AWAL = ("perangkat komputasi", "perangkat jaringan", "perangkat multimedia")  # kategori bawaan yang selalu ada

class AlatService:  # kelas yang menampung semua aturan bisnis untuk alat
    """CRUD alat + pencarian + pemeliharaan. Data: dict {kode: Alat}.

    Kategori disimpan di set sehingga kategori baru dapat ditambahkan saat
    program berjalan tanpa mengubah kode/struktur class.
    """

    def __init__(self, log):                     # dipanggil saat AlatService dibuat; log dikirim dari main.py
        self._data = {}                          # penyimpanan alat di memori: kunci = kode alat, isi = objek Alat
        self._kategori = set(KATEGORI_AWAL)      # kumpulan kategori (set: tidak boleh ada yang dobel), diisi kategori bawaan
        self._log = log                          # simpan LogService agar tiap aksi bisa dicatat

    # ---- kategori ----
    def daftar_kategori(self):                   # mengambil semua kategori
        return sorted(self._kategori)            # dikembalikan urut abjad (set tidak punya urutan)

    def tambah_kategori(self, nama):             # menambah kategori baru
        nama = wajib(nama, "Kategori").lower()   # pastikan tidak kosong, lalu ubah ke huruf kecil agar "Audio" dan "audio" dianggap sama
        if nama in self._kategori:               # cek apakah sudah ada
            raise DataSudahAdaError(f"Kategori '{nama}' sudah ada.")  # tolak dengan pesan error
        self._kategori.add(nama)                 # tambahkan ke set kategori
        self._log.catat(f"Kategori '{nama}' ditambahkan")  # catat aktivitas ke log
        return nama                              # kembalikan nama kategori yang sudah dirapikan

    def tambah(self, kode, nama, kategori, kondisi=Kondisi_Baik):  # menambah alat; kondisi bawaan "Baik" bila tidak diisi
        kode = wajib(kode, "Kode alat").upper()  # kode wajib diisi dan diubah ke huruf besar (a001 -> A001)
        nama = wajib(nama, "Nama alat")          # nama wajib diisi
        kategori = wajib(kategori, "Kategori").lower()  # kategori wajib diisi, disamakan ke huruf kecil
        if kode in self._data:                   # kode alat harus unik
            raise DataSudahAdaError(f"Kode alat {kode} sudah terdaftar.")  # tolak bila sudah dipakai
        self._data[kode] = Alat(kode, nama, kategori, kondisi)  # dibuat dulu: bila kondisi salah, error di sini (objek Alat memeriksa kondisi; bila gagal, belum ada yang masuk ke dict)
        self._kategori.add(kategori)             # kategori baru otomatis ikut terdaftar
        self._log.catat(f"Alat {kode} ({nama}) ditambahkan")  # catat ke log
        return self._data[kode]                  # kembalikan objek alat yang baru dibuat

    def ambil(self, kode):                       # mengambil satu alat berdasarkan kode
        alat = self._data.get(kode.strip().upper())  # buang spasi dan ubah ke huruf besar, lalu cari; .get() mengembalikan None bila tidak ada
        if alat is None:                         # tidak ditemukan
            raise DataTidakDitemukanError(f"Alat dengan kode {kode.strip().upper()} tidak ditemukan.")  # beri pesan error
        return alat                              # kembalikan objek alat

    def edit(self, kode, nama=None, kategori=None):  # mengubah nama dan/atau kategori; parameter yang tidak diisi dibiarkan (None)
        alat = self.ambil(kode)                  # ambil alatnya (otomatis error bila tidak ada)
        # validasi semua input dulu, baru ubah data: edit yang gagal tidak boleh mengubah apa pun
        nama_baru = wajib(nama, "Nama alat") if nama else None  # bila nama diisi, periksa dulu; bila tidak, None
        kategori_baru = wajib(kategori, "Kategori").lower() if kategori else None  # sama untuk kategori, disamakan ke huruf kecil
        if nama_baru:                            # semua validasi sudah lolos, baru boleh mengubah data
            alat.nama = nama_baru                # ganti nama
        if kategori_baru:
            alat.kategori = kategori_baru        # ganti kategori
            self._kategori.add(kategori_baru)    # daftarkan kategori baru bila belum ada
        self._log.catat(f"Alat {alat.kode} diubah")  # catat ke log
        return alat                              # kembalikan alat yang sudah diubah

    def hapus(self, kode):                       # menghapus alat
        """Aturan 6: alat yang masih ada di transaksi aktif tidak boleh dihapus."""
        alat = self.ambil(kode)                  # ambil alatnya (error bila tidak ada)
        if alat.transaksi_aktif:                 # daftar transaksi aktif tidak kosong = alat masih terpakai
            raise AturanBisnisError(             # tolak penghapusan
                f"Alat {alat.kode} masih tercatat di transaksi aktif {', '.join(alat.transaksi_aktif)}; tidak dapat dihapus."  # sebutkan ID transaksinya
            )
        del self._data[alat.kode]                # hapus dari dict
        self._log.catat(f"Alat {alat.kode} dihapus")  # catat ke log

    def muat(self, daftar_alat, daftar_kategori):  # dipanggil PenyimpananMysql saat program dimulai
        """Ganti seluruh data alat dan kategori dengan isi file."""
        self._data = {a.kode: a for a in daftar_alat}  # ubah