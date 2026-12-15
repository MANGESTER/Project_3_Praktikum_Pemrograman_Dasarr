# Mengimpor berbagai jenis exception (penanganan kesalahan) dari folder models.
from models.exceptions import AturanBisnisError, DataSudahAdaError, DataTidakDitemukanError, ValidasiError

# Mengimpor class Mahasiswa untuk membuat objek data mahasiswa.
from models.mahasiswa import Mahasiswa

# Mengimpor fungsi wajib untuk memvalidasi input agar tidak kosong.
from utils.validasi import wajib


# Membuat class MahasiswaService untuk mengelola data mahasiswa.
class MahasiswaService:
    """CRUD mahasiswa. Data disimpan di dict {nim: Mahasiswa} (akses O(1))."""

    # Konstruktor yang dijalankan saat objek MahasiswaService dibuat.
    def __init__(self, log):
        # Membuat dictionary kosong untuk menyimpan data mahasiswa.
        self._data = {}
        # Menyimpan objek log untuk mencatat setiap aktivitas.
        self._log = log

    # Menandakan bahwa method ini dapat dipanggil tanpa membuat objek class.
    @staticmethod
    # Membuat method untuk memvalidasi nomor HP mahasiswa.
    def _cek_hp(no_hp):
        # Memastikan nomor HP wajib diisi dan tidak kosong.
        no_hp = wajib(no_hp, "Nomor HP")
        # Memeriksa apakah nomor HP hanya berisi angka dan panjangnya 8-15 digit.
        if not no_hp.isdigit() or not 8 <= len(no_hp) <= 15:
            # Menampilkan kesalahan jika nomor HP tidak sesuai ketentuan.
            raise ValidasiError("Nomor HP harus berupa angka 8-15 digit.")
        # Mengembalikan nomor HP jika valid.
        return no_hp

    # Method untuk menambahkan data mahasiswa baru.
    def tambah(self, nim, nama, no_hp):
        # Memvalidasi NIM agar tidak kosong.
        nim = wajib(nim, "NIM")
        # Memvalidasi nama agar tidak kosong.
        nama = wajib(nama, "Nama")
        # Memvalidasi nomor HP menggunakan method _cek_hp.
        no_hp = self._cek_hp(no_hp)
        # Memeriksa apakah NIM sudah ada di dalam dictionary.
        if nim in self._data:
            # Menampilkan kesalahan jika NIM sudah terdaftar.
            raise DataSudahAdaError(f"NIM {nim} sudah terdaftar.")
        # Membuat objek Mahasiswa dan menyimpannya berdasarkan NIM.
        self._data[nim] = Mahasiswa(nim, nama, no_hp)
        # Mencatat aktivitas penambahan mahasiswa ke dalam log.
        self._log.catat(f"Mahasiswa {nim} ditambahkan")
        # Mengembalikan data mahasiswa yang baru ditambahkan.
        return self._data[nim]

    # Method untuk mengambil data mahasiswa berdasarkan NIM.
    def ambil(self, nim):
        # Mencari mahasiswa berdasarkan NIM, jika tidak ada hasilnya None.
        mhs = self._data.get(nim)
        # Memeriksa apakah data mahasiswa tidak ditemukan.
        if mhs is None:
            # Menampilkan kesalahan jika mahasiswa tidak ditemukan.
            raise DataTidakDitemukanError(f"Mahasiswa dengan NIM {nim} tidak ditemukan.")
        # Mengembalikan objek mahasiswa yang ditemukan.
        return mhs

    # Method untuk mengedit nama dan nomor HP mahasiswa.
    def edit(self, nim, nama=None, no_hp=None):
        # Mengambil data mahasiswa berdasarkan NIM.
        mhs = self.ambil(nim)
        # Validasi semua input terlebih dahulu sebelum mengubah data.Nama baru divalidasi jika diberikan, jika tidak nilainya None.
        nama_baru = wajib(nama, "Nama") if nama else None
        # Nomor HP baru divalidasi jika diberikan, jika tidak nilainya None.
        hp_baru = self._cek_hp(no_hp) if no_hp else None
        # Memeriksa apakah nama baru tersedia.
        if nama_baru:
            # Mengubah nama mahasiswa dengan nama yang baru.
            mhs.nama = nama_baru
        # Memeriksa apakah nomor HP baru tersedia.
        if hp_baru:
            # Mengubah nomor HP mahasiswa dengan nomor yang baru.
            mhs.no_hp = hp_baru
        # Mencatat aktivitas pengubahan data mahasiswa.
        self._log.catat(f"Mahasiswa {nim} diubah")
        # Mengembalikan data mahasiswa setelah diperbarui.
        return mhs

    # Method untuk menghapus data mahasiswa.
    def hapus(self, nim):
        """Aturan 6: tidak boleh dihapus bila masih punya transaksi aktif."""
        # Mengambil data mahasiswa berdasarkan NIM.
        mhs = self.ambil(nim)
        # Memeriksa apakah mahasiswa masih memiliki transaksi aktif.
        if mhs.status_aktif:
            # Menampilkan kesalahan jika mahasiswa masih memiliki transaksi aktif.
            raise AturanBisnisError(
                f"Mahasiswa {nim} masih memiliki transaksi aktif ({', '.join(mhs.transaksi_aktif)}); tidak dapat dihapus."
            )
        # Menghapus data mahasiswa dari dictionary berdasarkan NIM.
        del self._data[nim]
        # Mencatat aktivitas penghapusan mahasiswa ke dalam log.
        self._log.catat(f"Mahasiswa {nim} dihapus")

    # Method untuk mencari mahasiswa berdasarkan NIM atau nama.
    def cari(self, keyword):
        # Menghapus spasi di awal/akhir dan mengubah kata kunci menjadi huruf kecil.
        k = keyword.strip().lower()
        # Mengembalikan daftar mahasiswa yang NIM atau namanya mengandung kata kunci.
        return [m for m in self._data.values() if k in m.nim.lower() or k in m.nama.lower()]

    # Method untuk memuat data mahasiswa dari file.
    def muat(self, daftar):
        """Ganti seluruh data dengan daftar Mahasiswa dari file."""
        # Mengganti seluruh isi dictionary dengan data mahasiswa dari daftar.
        self._data = {m.nim: m for m in daftar}

    # Method untuk mengambil seluruh data mahasiswa.
    def semua(self):
        # Mengembalikan semua data mahasiswa dalam bentuk list.
        return list(self._data.values())
