
# Mengimpor class dan status alat dari file models.alat.
from models.alat import (Kondisi_Baik, Status_Dipinjam, Status_Pemeliharaan, Status_Rusak,
                         Status_Tersedia, Alat)

# Mengimpor exception untuk menangani berbagai kesalahan dalam program.
from models.exceptions import AturanBisnisError, DataSudahAdaError, DataTidakDitemukanError, ValidasiError

# Mengimpor fungsi wajib untuk memastikan input tidak kosong.
from utils.validasi import wajib

# Menentukan tiga kategori alat yang tersedia sejak awal program.
KATEGORI_AWAL = ("perangkat komputasi", "perangkat jaringan", "perangkat multimedia")


# Membuat class AlatService untuk mengelola data dan proses alat.
class AlatService:
    """CRUD alat + pencarian + pemeliharaan. Data: dict {kode: Alat}.

    Kategori disimpan di set sehingga kategori baru dapat ditambahkan saat
    program berjalan tanpa mengubah kode/struktur class.
    """

    # Konstruktor yang dijalankan saat objek AlatService dibuat.
    def __init__(self, log):
        # Membuat dictionary kosong untuk menyimpan data alat.
        self._data = {}
        # Membuat set berisi kategori awal alat.
        self._kategori = set(KATEGORI_AWAL)
        # Menyimpan objek log untuk mencatat aktivitas program.
        self._log = log

    # ---- kategori ----

    # Method untuk menampilkan seluruh kategori alat yang tersedia.
    def daftar_kategori(self):
        # Mengembalikan kategori dalam bentuk list yang sudah diurutkan.
        return sorted(self._kategori)

    # Method untuk menambahkan kategori alat baru.
    def tambah_kategori(self, nama):
        # Memastikan nama kategori tidak kosong dan mengubahnya menjadi huruf kecil.
        nama = wajib(nama, "Kategori").lower()
        # Memeriksa apakah kategori sudah terdaftar.
        if nama in self._kategori:
            # Menampilkan kesalahan jika kategori sudah ada.
            raise DataSudahAdaError(f"Kategori '{nama}' sudah ada.")
        # Menambahkan kategori baru ke dalam set.
        self._kategori.add(nama)
        # Mencatat aktivitas penambahan kategori ke dalam log.
        self._log.catat(f"Kategori '{nama}' ditambahkan")
        # Mengembalikan nama kategori yang berhasil ditambahkan.
        return nama

    # Method untuk menambahkan data alat baru.
    def tambah(self, kode, nama, kategori, kondisi=Kondisi_Baik):
        # Memastikan kode alat tidak kosong dan mengubahnya menjadi huruf kapital.
        kode = wajib(kode, "Kode alat").upper()
        # Memastikan nama alat tidak kosong.
        nama = wajib(nama, "Nama alat")
        # Memastikan kategori tidak kosong dan mengubahnya menjadi huruf kecil.
        kategori = wajib(kategori, "Kategori").lower()
        # Memeriksa apakah kode alat sudah terdaftar.
        if kode in self._data:
            # Menampilkan kesalahan jika kode alat sudah digunakan.
            raise DataSudahAdaError(f"Kode alat {kode} sudah terdaftar.")
        # Membuat objek Alat dan menyimpannya ke dictionary berdasarkan kode.
        # Jika kondisi alat tidak valid, kesalahan akan muncul saat objek dibuat.
        self._data[kode] = Alat(kode, nama, kategori, kondisi)  # dibuat dulu: bila kondisi salah, error di sini
        # Menambahkan kategori alat ke dalam set kategori.
        self._kategori.add(kategori)
        # Mencatat aktivitas penambahan alat ke dalam log.
        self._log.catat(f"Alat {kode} ({nama}) ditambahkan")
        # Mengembalikan data alat yang baru ditambahkan.
        return self._data[kode]

    # Method untuk mengambil data alat berdasarkan kode.
    def ambil(self, kode):
        # Mencari alat berdasarkan kode yang sudah diubah menjadi huruf kapital.
        alat = self._data.get(kode.strip().upper())
        # Memeriksa apakah data alat tidak ditemukan.
        if alat is None:
            # Menampilkan kesalahan jika kode alat tidak terdaftar.
            raise DataTidakDitemukanError(f"Alat dengan kode {kode.strip().upper()} tidak ditemukan.")
        # Mengembalikan objek alat yang ditemukan.
        return alat

    # Method untuk mengedit nama atau kategori alat.
    def edit(self, kode, nama=None, kategori=None):
        # Mengambil data alat berdasarkan kode.
        alat = self.ambil(kode)
        # Memvalidasi seluruh input terlebih dahulu sebelum mengubah data.
        # Memeriksa nama baru jika diberikan, jika tidak nilainya None.
        nama_baru = wajib(nama, "Nama alat") if nama else None
        # Memeriksa kategori baru jika diberikan dan mengubahnya menjadi huruf kecil.
        kategori_baru = wajib(kategori, "Kategori").lower() if kategori else None
        # Memeriksa apakah nama baru tersedia.
        if nama_baru:
            # Mengubah nama alat dengan nama yang baru.
            alat.nama = nama_baru
        # Memeriksa apakah kategori baru tersedia.
        if kategori_baru:
            # Mengubah kategori alat dengan kategori yang baru.
            alat.kategori = kategori_baru
            # Menambahkan kategori baru ke dalam daftar kategori.
            self._kategori.add(kategori_baru)
        # Mencatat aktivitas pengubahan data alat ke dalam log.
        self._log.catat(f"Alat {alat.kode} diubah")
        # Mengembalikan data alat setelah diperbarui.
        return alat

    # Method untuk menghapus data alat.
    def hapus(self, kode):
        """Aturan 6: alat yang masih ada di transaksi aktif tidak boleh dihapus."""
        # Mengambil data alat berdasarkan kode.
        alat = self.ambil(kode)
        # Memeriksa apakah alat masih tercatat dalam transaksi aktif.
        if alat.transaksi_aktif:
            # Menampilkan kesalahan jika alat masih digunakan dalam transaksi aktif.
            raise AturanBisnisError(
                f"Alat {alat.kode} masih tercatat di transaksi aktif {', '.join(alat.transaksi_aktif)}; tidak dapat dihapus."
            )
        # Menghapus data alat dari dictionary berdasarkan kode.
        del self._data[alat.kode]
        # Mencatat aktivitas penghapusan alat ke dalam log.
        self._log.catat(f"Alat {alat.kode} dihapus")

    # Method untuk memuat data alat dan kategori dari file.
    def muat(self, daftar_alat, daftar_kategori):
        """Ganti seluruh data alat dan kategori dengan isi file."""
        # Mengganti seluruh data alat dengan data yang berasal dari daftar_alat.
        self._data = {a.kode: a for a in daftar_alat}
        # Menggabungkan kategori awal, kategori dari file, dan kategori dari data alat.
        # Operator | digunakan untuk menggabungkan beberapa set.
        self._kategori = set(KATEGORI_AWAL) | set(daftar_kategori) | {a.kategori for a in self._data.values()}

    # ---- pencarian (Tantangan A) ----

    # Method untuk mencari alat berdasarkan kode, nama, kategori, atau semua.
    def cari(self, keyword, berdasarkan="semua"):
        """berdasarkan: 'kode' | 'nama' | 'kategori' | 'semua'."""
        # Memastikan kata kunci tidak kosong dan mengubahnya menjadi huruf kecil.
        k = wajib(keyword, "Kata kunci").lower()
        # Membuat list kosong untuk menampung hasil pencarian.
        hasil = []
        # Melakukan perulangan untuk memeriksa setiap data alat.
        for a in self._data.values():
            # Membuat dictionary berisi hasil pemeriksaan kecocokan pencarian.
            cocok = {
                # Memeriksa apakah kode alat sama persis dengan kata kunci.
                "kode": k == a.kode.lower(),
                # Memeriksa apakah nama alat mengandung kata kunci.
                "nama": k in a.nama.lower(),
                # Memeriksa apakah kategori alat mengandung kata kunci.
                "kategori": k in a.kategori.lower(),
            }
            # Jika mode pencarian adalah semua.
            if berdasarkan == "semua":
                # Memeriksa apakah minimal satu bagian data cocok.
                if any(cocok.values()):
                    # Menambahkan alat yang cocok ke dalam hasil pencarian.
                    hasil.append(a)
            # Jika mode pencarian adalah kode, nama, atau kategori.
            elif berdasarkan in cocok:
                # Memeriksa kecocokan berdasarkan mode yang dipilih.
                if cocok[berdasarkan]:
                    # Menambahkan alat yang sesuai ke dalam hasil pencarian.
                    hasil.append(a)
            # Jika mode pencarian tidak sesuai pilihan yang tersedia.
            else:
                # Menampilkan kesalahan karena mode pencarian tidak valid.
                raise ValidasiError("Mode pencarian harus: kode, nama, kategori, atau semua.")
        # Mengembalikan seluruh data alat yang sesuai dengan pencarian.
        return hasil

    # Method internal untuk menyaring alat berdasarkan status tertentu.
    def _filter(self, status):
        # Mengembalikan daftar alat yang memiliki status sesuai parameter.
        return [a for a in self._data.values() if a.status == status]

    # Method untuk mengambil seluruh data alat.
    def semua(self):
        # Mengembalikan seluruh data alat dalam bentuk list.
        return list(self._data.values())

    # Method untuk mengambil daftar alat yang tersedia.
    def daftar_tersedia(self):
        # Memanggil _filter untuk mengambil alat dengan status tersedia.
        return self._filter(Status_Tersedia)

    # Method untuk mengambil daftar alat yang sedang dipinjam.
    def daftar_dipinjam(self):
        # Memanggil _filter untuk mengambil alat dengan status dipinjam.
        return self._filter(Status_Dipinjam)

    # Method untuk mengambil daftar alat yang rusak.
    def daftar_rusak(self):
        # Memanggil _filter untuk mengambil alat dengan status rusak.
        return self._filter(Status_Rusak)

    # Method untuk mengambil daftar alat yang sedang dalam pemeliharaan.
    def daftar_pemeliharaan(self):
        # Memanggil _filter untuk mengambil alat dengan status pemeliharaan.
        return self._filter(Status_Pemeliharaan)

    # ---- pemeliharaan (Tantangan C) ----

    # Method untuk mengirim alat ke proses pemeliharaan.
    def kirim_ke_pemeliharaan(self, kode):
        # Mengambil data alat berdasarkan kode.
        alat = self.ambil(kode)
        # Memanggil method pada objek alat untuk mengubah status menjadi pemeliharaan.
        alat.kirim_ke_pemeliharaan()
        # Mencatat aktivitas pengiriman alat ke pemeliharaan.
        self._log.catat(f"Alat {alat.kode} dimasukkan ke daftar pemeliharaan")
        # Mengembalikan objek alat setelah statusnya diperbarui.
        return alat

    # Method untuk menyelesaikan proses pemeliharaan alat.
    def selesai_pemeliharaan(self, kode):
        # Mengambil data alat berdasarkan kode.
        alat = self.ambil(kode)
        # Memanggil method pada objek alat untuk menyelesaikan pemeliharaan.
        alat.selesai_pemeliharaan()
        # Mencatat aktivitas bahwa alat selesai diperbaiki dan kembali tersedia.
        self._log.catat(f"Alat {alat.kode} selesai diperbaiki dan kembali tersedia")
        # Mengembalikan objek alat setelah proses pemeliharaan selesai.
        return alat
