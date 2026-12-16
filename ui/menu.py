from datetime import date, datetime  # date = tipe tanggal; datetime dipakai untuk mengubah teks tanggal menjadi tanggal

from data_contoh import muat_data_contoh  # fungsi pengisi data contoh (dipakai menu 16)
from models.alat import Kondisi_Valid  # daftar kondisi alat yang sah (untuk pilihan kondisi)
from models.exceptions import LabError, PenyimpananError, ValidasiError  # LabError = induk semua error aplikasi; PenyimpananError = gagal simpan; ValidasiError = input tidak valid
from models.transaksi import max_hari  # batas lama peminjaman (hari)


class MenuCLI:  # class tampilan menu di terminal (CLI = Command Line Interface)
    """Lapisan antarmuka: hanya membaca input & mencetak. Logika ada di services."""  # docstring: menu hanya menerima input dan menampilkan hasil; aturan bisnis ada di service

    def __init__(self, mahasiswa, alat, transaksi, statistik, log, penyimpanan=None):  # konstruktor: dijalankan sekali saat objek dibuat di main.py; penyimpanan=None artinya boleh tidak diisi
        self.mhs, self.alat, self.trx, self.stat, self.log = mahasiswa, alat, transaksi, statistik, log  # menyimpan lima service sekaligus (tuple unpacking: nilai kanan dibagikan berurutan ke variabel kiri)
        self.penyimpanan = penyimpanan  # bila None, data tidak disimpan ke database  # simpan objek penyimpanan MySQL
        self._aksi = {  # dictionary pemetaan: kunci = pilihan menu (teks), isi = method yang dijalankan
            "1": self.kelola_mahasiswa, "2": self.kelola_alat, "3": self.buat_transaksi,  # menu 1-3 (method ditulis tanpa tanda kurung: hanya disimpan, belum dijalankan)
            "4": self.tampil_transaksi, "5": self.proses_pengembalian, "6": self.cari_transaksi,  # menu 4-6
            "7": lambda: self._cetak(self.alat.daftar_tersedia(), "Alat tersedia"),  # lambda = fungsi mini tanpa nama; dipakai karena perlu mengirim argumen ke _cetak saat dipilih
            "8": lambda: self._cetak(self.alat.daftar_dipinjam(), "Alat sedang dipinjam"),  # menu 8: tampilkan alat yang sedang dipinjam
            "9": lambda: self._cetak(self.alat.daftar_rusak(), "Alat rusak"),  # menu 9: tampilkan alat rusak
            "10": self.riwayat_mahasiswa, "11": self.cari_alat, "12": self.pemeliharaan,  # menu 10-12
            "13": self.statistik, "14": self.tampil_log, "15": self.kelola_kategori,  # menu 13-15
            "16": self.data_contoh,  # menu 16: muat data contoh
        }  # akhir dictionary

    def _nama_mhs(self, nim):  # mengambil nama mahasiswa dari NIM; awalan _ = pembantu internal
        try:  # coba cari mahasiswanya
            return self.mhs.ambil(nim).nama  # ambil mahasiswa lalu kembalikan namanya
        except LabError:  # bila tidak ditemukan (mis. sudah dihapus)
            return "(sudah dihapus)"  # tampilkan keterangan ini sebagai gantinya

    def _nama_alat(self, kode):  # mengambil nama alat dari kodenya
        try:  # coba cari alatnya
            return self.alat.ambil(kode).nama  # ambil alat lalu kembalikan namanya
        except LabError:  # bila tidak ditemukan
            return "(alat sudah dihapus)"  # tampilkan keterangan ini sebagai gantinya

    @staticmethod  # method statis: tidak memakai self
    def _tanya(label):  # menampilkan pertanyaan dan membaca jawaban pengguna
        return input(f"{label}: ").strip()  # input() menampilkan label lalu membaca ketikan; strip() membuang spasi di pinggir

    @staticmethod  # method statis: tidak memakai self
    def _tanya_tanggal():  # meminta pengguna mengetik tanggal
        teks = input("Tanggal (YYYY-MM-DD, kosong = hari ini): ").strip()  # baca ketikan tanggal sebagai teks, buang spasi pinggir
        if not teks:  # bila dikosongkan
            return date.today()  # pakai tanggal hari ini
        try:  # coba ubah teks menjadi tanggal
            return datetime.strptime(teks, "%Y-%m-%d").date()  # strptime(teks, format) mengubah teks "2026-12-13" menjadi waktu; .date() mengambil bagian tanggalnya saja
        except ValueError:  # ValueError terjadi bila format teks tidak cocok
            raise ValidasiError("Format tanggal harus YYYY-MM-DD.")  # raise = melempar error dengan pesan yang jelas

    @staticmethod  # method statis: tidak memakai self
    def _cetak(daftar, judul):  # mencetak sebuah daftar dengan judul
        print(f"\n== {judul} ({len(daftar)}) ==")  # cetak judul dan jumlah isi; \n = baris kosong di atasnya
        if not daftar:  # bila daftarnya kosong
            print("(kosong)")  # tampilkan keterangan kosong
        for item in daftar:  # ulangi untuk setiap isi daftar
            print(" -", item)  # cetak satu item dengan awalan " -"; item tampil sesuai tampilan teks objeknya

    def _cetak_transaksi(self, daftar, judul):  # mencetak daftar transaksi secara rinci
        print(f"\n== {judul} ({len(daftar)}) ==")  # cetak judul dan jumlah transaksi
        if not daftar:  # bila daftarnya kosong
            print("(kosong)")  # tampilkan keterangan kosong
        for t in daftar:  # ulangi untuk setiap transaksi
            print(f"\n{t.id} | {t.nim} ({self._nama_mhs(t.nim)}) | pinjam {t.tanggal_pinjam} | batas {t.batas_kembali} | {t.status.upper()}")  # satu baris ringkasan: ID, NIM beserta nama, tanggal pinjam, batas kembali, status dengan huruf besar (upper())
            for kode, d in t.items.items():  # t.items adalah dict alat di transaksi; .items() mengambil pasangan (kode alat, detail)
                if d.sudah_kembali:  # bila alat ini sudah dikembalikan
                    tl = " TERLAMBAT" if d.terlambat else ""  # isi tl dengan " TERLAMBAT" bila terlambat, jika tidak teks kosong (bentuk "A if kondisi else B")
                    info = f"kembali {d.tanggal_kembali}, kondisi {d.kondisi_kembali}{tl}"  # susun keterangan pengembalian
                else:  # bila belum dikembalikan
                    info = "masih dipinjam"  # keterangan untuk alat yang belum kembali
                print(f"    - {kode} {self._nama_alat(kode)}: {info}")  # cetak satu baris alat: kode, nama, dan keterangannya

    def _pilih_kondisi(self):  # meminta pengguna memilih kondisi alat lewat nomor
        for i, k in enumerate(Kondisi_Valid, 1):  # enumerate(daftar, 1) memberi nomor urut mulai dari 1: i = nomor, k = kondisinya
            print(f"  {i}. {k}")  # cetak pilihan, mis. "1. Baik"
        pilihan = self._tanya("Pilih kondisi (nomor)")  # baca nomor yang diketik pengguna
        if not pilihan.isdecimal() or not 1 <= int(pilihan) <= len(Kondisi_Valid):  # isdecimal() cek isinya hanya angka; lalu cek nomornya ada dalam rentang pilihan
            raise ValidasiError("Pilihan kondisi tidak valid.")  # tolak bila bukan angka atau di luar rentang
        return Kondisi_Valid[int(pilihan) - 1]  # ubah ke angka lalu kurangi 1 (indeks list mulai dari 0), kembalikan kondisinya

    def _simpan(self):  # menyimpan seluruh data ke MySQL
        """Simpan seluruh data ke database MySQL. Kegagalan menyimpan hanya ditampilkan sebagai peringatan."""  # docstring: bila gagal, program tidak berhenti, hanya memberi peringatan
        if self.penyimpanan is None:  # bila tidak ada objek penyimpanan
            return  # tidak ada yang disimpan, keluar dari method
        try:  # coba simpan
            self.penyimpanan.simpan()  # menulis semua data di memori ke MySQL
        except PenyimpananError as e:  # bila penyimpanan gagal
            print(f"[!] PERINGATAN: data belum tersimpan ke database. {e}")  # tampilkan peringatan beserta penyebabnya

    def jalan(self):  # method utama: menjalankan menu berulang-ulang sampai pengguna memilih keluar
        while True:  # perulangan tak berhenti, sampai ada return
            print("""
=== SISTEM PEMINJAMAN PERALATAN LABORATORIUM ===
 1. Kelola data mahasiswa        9. Tampilkan alat rusak
 2. Kelola data alat            10. Riwayat peminjaman mahasiswa
 3. Buat transaksi peminjaman   11. Cari alat (kode/nama/kategori)
 4. Tampilkan transaksi         12. Pemeliharaan alat
 5. Proses pengembalian alat    13. Statistik peminjaman
 6. Cari transaksi (mahasiswa)  14. Log aktivitas
 7. Tampilkan alat tersedia     15. Kelola kategori alat
 8. Tampilkan alat dipinjam     16. Muat data contoh
 0. Keluar""")  # mencetak teks menu 2 kolom; tanda kutip tiga (""") memungkinkan teks berbaris-baris
            pilihan = self._tanya("Pilih menu")  # baca nomor menu yang diketik pengguna
            if pilihan == "0":  # bila memilih keluar
                self._simpan()  # simpan data terakhir kali
                print("Data tersimpan. Terima kasih.")  # pesan penutup
                return  # keluar dari method jalan(), program selesai
            aksi = self._aksi.get(pilihan)  # cari method untuk pilihan itu di dictionary; .get() memberi None bila tidak ada
            if aksi is None:  # pilihan tidak ada di daftar menu
                print("[!] Menu tidak dikenal.")  # beri tahu pengguna
                continue  # kembali ke awal perulangan, tampilkan menu lagi
            try:  # coba jalankan menu yang dipilih
                aksi()  # menjalankan method yang dipilih (tanda kurung = dijalankan sekarang)
                self._simpan()  # setiap aksi yang berhasil langsung disimpan ke database
            except LabError as e:  # bila terjadi error aplikasi (validasi, aturan, data tidak ada, dll.)
                print(f"[!] {e}")  # tampilkan pesan errornya; program tetap berjalan

    def kelola_mahasiswa(self):  # submenu kelola mahasiswa
        print("\n1.Tambah 2.Edit 3.Hapus 4.Cari 5.Lihat semua")  # tampilkan pilihan submenu
        p = self._tanya("Pilih")  # baca pilihan
        if p == "1":  # tambah mahasiswa
            m = self.mhs.tambah(self._tanya("NIM"), self._tanya("Nama"), self._tanya("No HP"))  # tanya NIM, nama, no HP berurutan lalu kirim ke service; hasilnya mahasiswa baru
            print("Ditambahkan:", m)  # tampilkan mahasiswa yang ditambahkan
        elif p == "2":  # edit mahasiswa
            nim = self._tanya("NIM yang diedit")  # tanya NIM yang akan diubah
            print("(kosongkan bila tidak diubah)")  # petunjuk: jawaban kosong berarti tidak diubah
            print("Diubah:", self.mhs.edit(nim, self._tanya("Nama baru"), self._tanya("No HP baru")))  # tanya nama baru dan no HP baru, kirim ke service, lalu tampilkan hasilnya
        elif p == "3":  # hapus mahasiswa
            self.mhs.hapus(self._tanya("NIM yang dihapus"))  # tanya NIM lalu hapus lewat service (ditolak bila masih punya transaksi aktif)
            print("Mahasiswa dihapus.")  # konfirmasi (hanya tampil bila penghapusan berhasil)
        elif p == "4":  # cari mahasiswa
            self._cetak(self.mhs.cari(self._tanya("NIM / nama")), "Hasil pencarian")  # tanya kata kunci, cari, lalu cetak hasilnya
        elif p == "5":  # lihat semua
            self._cetak(self.mhs.semua(), "Semua mahasiswa")  # cetak semua mahasiswa

    def kelola_alat(self):  # submenu kelola alat
        print("\n1.Tambah 2.Edit 3.Hapus 4.Cari 5.Lihat semua")  # tampilkan pilihan submenu
        p = self._tanya("Pilih")  # baca pilihan
        if p == "1":  # tambah alat
            print("Kategori tersedia:", ", ".join(self.alat.daftar_kategori()), "(boleh ketik kategori baru)")  # tampilkan kategori yang ada; ", ".join(...) menyambung daftar dipisah koma
            kode, nama, kat = self._tanya("Kode alat"), self._tanya("Nama alat"), self._tanya("Kategori")  # tanya kode, nama, kategori berurutan lalu simpan ke tiga variabel sekaligus
            print("Kondisi awal:")  # judul pilihan kondisi
            a = self.alat.tambah(kode, nama, kat, self._pilih_kondisi())  # minta pilihan kondisi, lalu tambahkan alat lewat service
            print("Ditambahkan:", a)  # tampilkan alat yang ditambahkan
        elif p == "2":  # edit alat
            kode = self._tanya("Kode alat yang diedit")  # tanya kode alat yang diubah
            print("(kosongkan bila tidak diubah)")  # petunjuk: jawaban kosong berarti tidak diubah
            print("Diubah:", self.alat.edit(kode, self._tanya("Nama baru"), self._tanya("Kategori baru")))  # tanya nama dan kategori baru, kirim ke service, tampilkan hasilnya
        elif p == "3":  # hapus alat
            self.alat.hapus(self._tanya("Kode alat yang dihapus"))  # tanya kode lalu hapus lewat service (ditolak bila masih ada di transaksi aktif)
            print("Alat dihapus.")  # konfirmasi (hanya tampil bila berhasil)
        elif p == "4":  # cari alat
            self.cari_alat()  # memanggil method pencarian alat di bawah
        elif p == "5":  # lihat semua
            self._cetak(self.alat.semua(), "Semua alat")  # cetak semua alat

    def cari_alat(self):  # mencari alat berdasarkan kode, nama, atau kategori
        print("Cari berdasarkan: 1.Kode 2.Nama 3.Kategori 4.Semua")  # tampilkan pilihan mode
        mode = {"1": "kode", "2": "nama", "3": "kategori", "4": "semua"}.get(self._tanya("Pilih"))  # dictionary pengubah nomor jadi nama mode; .get() memberi None bila nomornya tidak ada
        if mode is None:  # pilihan tidak dikenal
            raise ValidasiError("Pilihan tidak valid.")  # tolak dengan pesan error
        self._cetak(self.alat.cari(self._tanya("Kata kunci"), mode), "Hasil pencarian alat")  # tanya kata kunci, cari lewat service dengan mode itu, cetak hasilnya

    def kelola_kategori(self):  # menambah kategori alat baru
        print("Kategori saat ini:", ", ".join(self.alat.daftar_kategori()))  # tampilkan kategori yang sudah ada, dipisah koma
        baru = self._tanya("Kategori baru (kosong = batal)")  # tanya nama kategori baru; kosong = batal
        if baru:  # bila tidak kosong
            print("Kategori ditambahkan:", self.alat.tambah_kategori(baru))  # tambahkan lewat service lalu tampilkan nama kategorinya

    def pemeliharaan(self):  # mengelola alat rusak dan alat dalam perbaikan
        self._cetak(self.alat.daftar_rusak(), "Alat rusak (belum dipelihara)")  # tampilkan alat rusak
        self._cetak(self.alat.daftar_pemeliharaan(), "Alat dalam pemeliharaan")  # tampilkan alat yang sedang diperbaiki
        print("\n1.Kirim ke pemeliharaan 2.Selesai diperbaiki")  # tampilkan pilihan
        p = self._tanya("Pilih")  # baca pilihan
        if p == "1":  # kirim alat ke pemeliharaan
            print("Dimasukkan:", self.alat.kirim_ke_pemeliharaan(self._tanya("Kode alat")))  # tanya kode alat, kirim ke pemeliharaan lewat service, tampilkan hasilnya
        elif p == "2":  # perbaikan selesai
            print("Kembali tersedia:", self.alat.selesai_pemeliharaan(self._tanya("Kode alat")))  # tanya kode alat, tandai selesai diperbaiki, tampilkan hasilnya

    def buat_transaksi(self):  # membuat transaksi peminjaman baru
        self._cetak(self.alat.daftar_tersedia(), "Alat tersedia")  # tampilkan alat yang boleh dipinjam
        nim = self._tanya("NIM peminjam")  # tanya NIM peminjam
        kode = self._tanya("Kode alat (pisahkan dengan koma)").split(",")  # tanya kode alat; split(",") memecah teks di setiap koma menjadi list, contoh "A001,A002" menjadi ["A001", "A002"]
        lama = self._tanya(f"Lama pinjam hari (1-{max_hari}, kosong = {max_hari})")  # tanya lama peminjaman dalam hari
        if lama and not lama.isdecimal():  # bila diisi tetapi bukan angka
            raise ValidasiError("Lama pinjam harus berupa angka.")  # tolak dengan pesan error
        trx = self.trx.buat(nim, kode, int(lama) if lama else max_hari)  # buat transaksi lewat service; int(lama) if lama else max_hari = pakai angka yang diketik, atau max_hari bila dikosongkan
        print(f"Transaksi {trx.id} berhasil dibuat. Batas kembali: {trx.batas_kembali}")  # konfirmasi beserta batas kembali

    def tampil_transaksi(self):  # menampilkan semua transaksi
        self._cetak_transaksi(self.trx.semua(), "Semua transaksi")  # cetak semua transaksi secara rinci

    def proses_pengembalian(self):  # mencatat pengembalian alat
        id_trx = self._tanya("ID transaksi")  # tanya ID transaksi
        trx = self.trx.ambil(id_trx)  # ambil transaksinya; error bila tidak ada
        print("Alat yang belum kembali:", ", ".join(trx.belum_kembali()) or "-")  # tampilkan kode alat yang belum kembali, dipisah koma; bila kosong, tampilkan "-" (or memilih nilai pertama yang tidak kosong)
        pengembalian = {}  # dictionary kosong: {kode alat: kondisi}
        while True:  # perulangan sampai pengguna mengosongkan jawaban
            kode = self._tanya("Kode alat yang dikembalikan (kosong = selesai input)")  # tanya kode alat yang dikembalikan
            if not kode:  # bila dikosongkan
                break  # hentikan perulangan
            pengembalian[kode] = self._pilih_kondisi()  # minta kondisi alat itu, lalu simpan ke dictionary dengan kode sebagai kunci
        tanggal = self._tanya_tanggal()  # tanya tanggal pengembalian (kosong = hari ini)
        self.trx.kembalikan(id_trx, pengembalian, tanggal)  # catat pengembalian lewat service (semua dicek dulu sebelum ada yang diubah)
        print(f"Pengembalian dicatat. Status transaksi: {trx.status}")  # konfirmasi beserta status transaksi terbaru

    def cari_transaksi(self):  # mencari transaksi lewat NIM atau nama mahasiswa
        self._cetak_transaksi(self.trx.cari_by_mahasiswa(self._tanya("NIM / nama mahasiswa")), "Transaksi mahasiswa")  # tanya kata kunci, cari lewat service, cetak hasilnya secara rinci

    def riwayat_mahasiswa(self):  # menampilkan riwayat peminjaman satu mahasiswa
        self._cetak_transaksi(self.trx.riwayat(self._tanya("NIM")), "Riwayat peminjaman")  # tanya NIM, ambil riwayatnya, cetak secara rinci

    def statistik(self):  # menampilkan statistik peminjaman
        print("\n== Statistik Peminjaman ==")  # judul
        print("Alat paling sering dipinjam:")  # subjudul
        for kode, n in self.stat.alat_terbanyak():  # ambil 3 alat teratas; tiap isinya (kode, jumlah) dibongkar ke kode dan n
            print(f"  - {kode} {self._nama_alat(kode)}: {n}x")  # cetak kode, nama alat, dan jumlah peminjaman
        print("Mahasiswa paling sering meminjam:")  # subjudul
        for nim, n in self.stat.mahasiswa_terbanyak():  # ambil 3 mahasiswa teratas
            print(f"  - {nim} {self._nama_mhs(nim)}: {n} transaksi")  # cetak NIM, nama, dan jumlah transaksinya
        print(f"Transaksi selesai: {self.stat.jumlah_selesai()} | aktif: {self.stat.jumlah_aktif()}")  # cetak jumlah transaksi selesai dan aktif

    def tampil_log(self):  # menampilkan log aktivitas
        baris = self.log.format_baris()  # ambil log dalam bentuk daftar teks siap tampil
        print(f"\n== Log Aktivitas ({len(baris)}) ==")  # cetak judul beserta jumlah log
        for b in baris:  # ulangi untuk setiap baris log
            print(b)  # cetak satu baris log

    def data_contoh(self):  # mengisi data contoh
        muat_data_contoh(self.mhs, self.alat)  # menambahkan mahasiswa dan alat contoh lewat service
        print("Data contoh dimuat (4 mahasiswa, 8 alat).")  # konfirmasi