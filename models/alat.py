from models.exceptions import AturanBisnisError, ValidasiError  # Mengimpor AturanBisnisError untuk menangani pelanggaran aturan bisnis dan ValidasiError untuk menangani kesalahan validasi data

Kondisi_Baik = 'Baik'  # Menentukan nilai kondisi alat ketika alat dalam keadaan baik
Kondisi_Rusak_Ringan = 'Rusak Ringan'  # Menentukan nilai kondisi alat ketika mengalami kerusakan ringan
Kondisi_Rusak_Berat = 'Rusak Berat'  # Menentukan nilai kondisi alat ketika mengalami kerusakan berat
Kondisi_Valid = (Kondisi_Baik, Kondisi_Rusak_Ringan, Kondisi_Rusak_Berat)  # Menggabungkan seluruh kondisi alat yang diperbolehkan ke dalam tuple

Status_Tersedia = 'Tersedia'  # Menentukan status alat yang siap dipinjam
Status_Dipinjam = 'Dipinjam'  # Menentukan status alat yang sedang dipinjam
Status_Rusak = 'Rusak'  # Menentukan status alat yang mengalami kerusakan
Status_Pemeliharaan = 'Pemeliharaan'  # Menentukan status alat yang sedang diperbaiki atau dirawat
Status_Valid = (Status_Tersedia, Status_Dipinjam, Status_Rusak, Status_Pemeliharaan)  # Menggabungkan seluruh status alat yang diperbolehkan ke dalam tuple

def cek_kondisi(kondisi):  # Membuat fungsi untuk memeriksa apakah kondisi alat sesuai dengan nilai yang diperbolehkan
    if kondisi not in Kondisi_Valid:  # Memeriksa apakah kondisi yang diberikan tidak termasuk dalam daftar kondisi valid
        raise ValidasiError(f"Kondisi harus salah satu dari: {', '.join(Kondisi_Valid)}")  # Menampilkan kesalahan validasi jika kondisi tidak sesuai dengan pilihan yang tersedia
    return kondisi  # Mengembalikan nilai kondisi jika sudah dinyatakan valid

class Alat:  # Membuat class Alat sebagai cetakan objek untuk menyimpan dan mengelola data alat
    def __init__(self, kode, nama, kategori, kondisi=Kondisi_Baik):  # Membuat konstruktor untuk menginisialisasi data alat dengan kondisi awal Baik jika tidak ditentukan
        self.kode = kode  # Menyimpan kode identitas alat ke dalam atribut objek
        self.nama = nama  # Menyimpan nama alat ke dalam atribut objek
        self.kategori = kategori  # Menyimpan kategori alat ke dalam atribut objek
        self.kondisi = cek_kondisi(kondisi)  # Memeriksa dan menyimpan kondisi alat agar sesuai dengan ketentuan
        self.status = Status_Tersedia if kondisi == Kondisi_Baik else Status_Rusak  # Menentukan status awal alat, yaitu Tersedia jika kondisinya Baik dan Rusak jika kondisinya selain Baik
        # ID transaksi AKTIF yang masih mencatat alat ini (dipakai Aturan 6)  # Menjelaskan bahwa daftar berikut menyimpan ID transaksi aktif yang berkaitan dengan alat
        self.transaksi_aktif = []  # Membuat list kosong untuk menyimpan ID transaksi aktif yang menggunakan alat

    @property  # Menjadikan metode berikut sebagai property sehingga dapat dipanggil seperti atribut
    def tersedia(self):  # Membuat property untuk memeriksa apakah alat sedang tersedia
        return self.status == Status_Tersedia  # Mengembalikan True jika status alat Tersedia dan False jika tidak

    def pinjam(self, id_transaksi):  # Membuat metode untuk memproses peminjaman alat berdasarkan ID transaksi
        if not self.tersedia:  # Memeriksa apakah alat sedang tidak tersedia untuk dipinjam
            raise AturanBisnisError(f'Alat {self.kode} ({self.nama}) tidak tersedia (status: {self.status})')  # Menampilkan kesalahan jika alat tidak dapat dipinjam
        self.status = Status_Dipinjam  # Mengubah status alat menjadi Dipinjam setelah peminjaman berhasil
        self.transaksi_aktif.append(id_transaksi)  # Menambahkan ID transaksi ke dalam daftar transaksi aktif alat

    def kembalikan(self, kondisi):  # Membuat metode untuk memproses pengembalian alat dengan kondisi yang diberikan
        self.kondisi = cek_kondisi(kondisi)  # Memeriksa dan menyimpan kondisi alat setelah dikembalikan
        # transaksi_aktif sengaja tidak dihapus di sini: dilepas TransaksiService saat transaksi selesai  # Menjelaskan bahwa penghapusan ID transaksi aktif dilakukan oleh TransaksiService
        self.status = Status_Tersedia if kondisi == Kondisi_Baik else Status_Rusak  # Mengubah status menjadi Tersedia jika kondisi Baik, atau Rusak jika kondisinya mengalami kerusakan

    def kirim_ke_pemeliharaan(self):  # Membuat metode untuk mengirim alat ke proses pemeliharaan
        if self.status != Status_Rusak:  # Memeriksa apakah status alat bukan Rusak
            raise AturanBisnisError(f"Hanya alat berstatus 'Rusak' yang dapat dipelihara (status {self.kode}: {self.status})")  # Menampilkan kesalahan jika alat tidak berstatus Rusak
        self.status = Status_Pemeliharaan  # Mengubah status alat menjadi Pemeliharaan

    def selesai_pemeliharaan(self):  # Membuat metode untuk menandai bahwa proses pemeliharaan alat telah selesai
        if self.status != Status_Pemeliharaan:  # Memeriksa apakah alat benar-benar sedang dalam proses pemeliharaan
            raise AturanBisnisError(f'Alat {self.kode} tidak sedang dalam pemeliharaan')  # Menampilkan kesalahan jika alat tidak sedang dalam pemeliharaan
        self.kondisi = Kondisi_Baik  # Mengubah kondisi alat menjadi Baik setelah pemeliharaan selesai
        self.status = Status_Tersedia  # Mengubah status alat menjadi Tersedia kembali

    def __str__(self):  # Membuat metode khusus untuk menentukan bentuk teks ketika objek Alat ditampilkan
        return f'{self.kode} | {self.nama} | {self.kategori} | Kondisi: {self.kondisi} | Status: {self.status}'  # Mengembalikan informasi alat dalam bentuk teks yang berisi kode, nama, kategori, kondisi, dan status