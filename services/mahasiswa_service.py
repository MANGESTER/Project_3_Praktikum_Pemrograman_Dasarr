from models.exceptions import AturanBisnisError, DataSudahAdaError, DataTidakDitemukanError, ValidasiError  # jenis-jenis error khusus aplikasi
from models.mahasiswa import Mahasiswa           # class Mahasiswa (model data: nim, nama, no_hp)
from utils.validasi import wajib                 # fungsi pembantu: memastikan input tidak kosong, lalu merapikannya


class MahasiswaService:                          # kelas yang menampung semua aturan bisnis untuk mahasiswa
    """CRUD mahasiswa. Data disimpan di dict {nim: Mahasiswa} (akses O(1))."""

    def __init__(self, log):                     # dipanggil saat MahasiswaService dibuat di main.py
        self._data = {}                          # penyimpanan mahasiswa di memori: kunci = NIM, isi = objek Mahasiswa (mencari lewat NIM langsung, tanpa memeriksa satu per satu)
        self._log = log                          # simpan LogService agar tiap aksi bisa dicatat

    @staticmethod                                # method statis: tidak butuh self, karena hanya memeriksa satu nilai
    def _cek_hp(no_hp):                          # pembantu internal (awalan _) untuk memvalidasi nomor HP
        no_hp = wajib(no_hp, "Nomor HP")         # pastikan tidak kosong dan buang spasi di pinggir
        if not no_hp.isdigit() or not 8 <= len(no_hp) <= 15:  # tolak bila ada huruf/simbol, atau panjangnya di luar 8-15 karakter
            raise ValidasiError("Nomor HP harus berupa angka 8-15 digit.")  # pesan error untuk pengguna
        return no_hp                             # nomor valid dikembalikan

    def tambah(self, nim, nama, no_hp):          # menambah mahasiswa baru
        nim = wajib(nim, "NIM")                  # NIM wajib diisi
        nama = wajib(nama, "Nama")               # nama wajib diisi
        no_hp = self._cek_hp(no_hp)              # nomor HP diperiksa formatnya
        if nim in self._data:                    # NIM harus unik
            raise DataSudahAdaError(f"NIM {nim} sudah terdaftar.")  # tolak bila sudah dipakai
        self._data[nim] = Mahasiswa(nim, nama, no_hp)  # buat objek Mahasiswa dan simpan di dict dengan NIM sebagai kunci
        self._log.catat(f"Mahasiswa {nim} ditambahkan")  # catat ke log
        return self._data[nim]                   # kembalikan objek yang baru dibuat

    def ambil(self, nim):                        # mengambil satu mahasiswa berdasarkan NIM
        mhs = self._data.get(nim)                # cari di dict; .get() mengembalikan None (bukan error) bila tidak ada
        if mhs is None:                          # tidak ditemukan
            raise DataTidakDitemukanError(f"Mahasiswa dengan NIM {nim} tidak ditemukan.")  # beri pesan error
        return mhs                               # kembalikan objek mahasiswa

    def edit(self, nim, nama=None, no_hp=None):  # mengubah nama dan/atau no HP; yang tidak diisi dibiarkan (None)
        mhs = self.ambil(nim)                    # ambil mahasiswanya (otomatis error bila tidak ada)
        # validasi semua input dulu, baru ubah data: edit yang gagal tidak boleh mengubah apa pun
        nama_baru = wajib(nama, "Nama") if nama else None  # bila nama diisi, periksa dulu; bila tidak, None
        hp_baru = self._cek_hp(no_hp) if no_hp else None   # sama untuk nomor HP
        if nama_baru:                            # semua validasi sudah lolos, baru boleh mengubah data
            mhs.nama = nama_baru                 # ganti nama
        if hp_baru:
            mhs.no_hp = hp_baru                  # ganti nomor HP
        self._log.catat(f"Mahasiswa {nim} diubah")  # catat ke log
        return mhs                               # kembalikan mahasiswa yang sudah diubah

    def hapus(self, nim):                        # menghapus mahasiswa
        """Aturan 6: tidak boleh dihapus bila masih punya transaksi aktif."""
        mhs = self.ambil(nim)                    # ambil mahasiswanya (error bila tidak ada)
        if mhs.status_aktif:                     # True bila mahasiswa masih punya transaksi yang belum selesai
            raise AturanBisnisError(             # tolak penghapusan
                f"Mahasiswa {nim} masih memiliki transaksi aktif ({', '.join(mhs.transaksi_aktif)}); tidak dapat dihapus."  # sebutkan ID transaksinya
            )
        del self._data[nim]                      # hapus dari dict
        self._log.catat(f"Mahasiswa {nim} dihapus")  # catat ke log

    def cari(self, keyword):                     # mencari mahasiswa lewat NIM atau nama
        k = keyword.strip().lower()              # buang spasi di pinggir dan ubah ke huruf kecil agar pencarian tidak peka huruf besar/kecil
        return [m for m in self._data.values() if k in m.nim.lower() or k in m.nama.lower()]  # ambil semua mahasiswa yang NIM atau namanya mengandung kata kunci (cocok sebagian)

    def muat(self, daftar):                      # dipanggil PenyimpananMysql saat program dimulai
        """Ganti seluruh data dengan daftar Mahasiswa dari file."""
        self._data = {m.nim: m for m in daftar}  # ubah daftar mahasiswa dari database menjadi dict {nim: Mahasiswa}, menggantikan isi lama

    def semua(self):                             # mengambil semua mahasiswa
        return list(self._data.values())         # dikembalikan sebagai list