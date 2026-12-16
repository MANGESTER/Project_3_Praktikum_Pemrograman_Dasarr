from collections import Counter  # mengimpor Counter, class bawaan Python untuk menghitung berapa kali sebuah nilai muncul

class StatistikService:  # class yang menghitung statistik peminjaman
    """Tantangan B: statistik peminjaman (dihitung dari data transaksi)."""  # docstring: keterangan class, tidak dijalankan

    def __init__(self, transaksi_service):  # konstruktor: dijalankan sekali saat objek dibuat di main.py; self = objek itu sendiri
        self._trx = transaksi_service  # simpan TransaksiService; awalan _ = hanya dipakai di dalam class ini. Statistik tidak punya data sendiri, semuanya dihitung dari transaksi

    @staticmethod  # @staticmethod: method ini tidak memakai self, jadi tidak butuh objek untuk dijalankan
    def _teratas(counter, n):  # method pembantu internal (awalan _) untuk mengambil n data teratas dari hasil hitungan
        return counter.most_common(n)  # most_common(n) mengembalikan n nilai yang paling sering muncul, urut dari terbanyak, berbentuk list [(nilai, jumlah), ...]

    def alat_terbanyak(self, n=3):  # mencari alat yang paling sering dipinjam; n=3 = tampilkan 3 teratas bila tidak ditentukan
        c = Counter(kode for t in self._trx.semua() for kode in t.items)  # for t in ...semua() = ambil tiap transaksi; for kode in t.items = ambil kode tiap alat di transaksi itu (kunci dict items); Counter menghitung berapa kali tiap kode muncul
        return self._teratas(c, n)  # kembalikan n kode alat teratas beserta jumlahnya, contoh [("A001", 4), ("A002", 2)]

    def mahasiswa_terbanyak(self, n=3):  # mencari mahasiswa yang paling sering meminjam; n=3 = 3 teratas bila tidak ditentukan
        c = Counter(t.nim for t in self._trx.semua())  # ambil NIM dari tiap transaksi; Counter menghitung berapa kali tiap NIM muncul (= berapa kali transaksi)
        return self._teratas(c, n)  # kembalikan n NIM teratas beserta jumlah transaksinya, contoh [("M001", 3), ("M002", 1)]

    def jumlah_selesai(self):  # menghitung transaksi yang sudah selesai
        return len(self._trx.selesai())  # selesai() = daftar transaksi yang semua alatnya sudah kembali; len() menghitung isinya

    def jumlah_aktif(self):  # menghitung transaksi yang masih berjalan
        return len(self._trx.aktif())  # aktif() = daftar transaksi yang belum selesai (dipinjam atau sebagian kembali); len() menghitung isinya