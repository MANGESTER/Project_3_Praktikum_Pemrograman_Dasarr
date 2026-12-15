import sys # untuk sys.exit(): menghentikan program bila terjadi masalah

from config import KONFIGURASI_DB  #pengaturan koneksi MySQL (host, port, user, password, nama database) dari config.py
from models.exceptions import PenyimpananError  #jenis error khusus untuk kegagalan akses database
from services.alat_service import AlatService  #aturan bisnis data alat
from services.log_service import LogService #pencatat log aktivitas
from services.mahasiswa_service import MahasiswaService  #aturan bisnis data mahasiswa
from services.penyimpanan_mysql_service import PenyimpananMysql #class yang membaca/menulis data ke MySQL
from services.statistik_service import StatistikService #menghitung statistik peminjaman
from services.transaksi_service import TransaksiService #aturan bisnis peminjaman & pengembalian
from ui.menu import MenuCLI #tampilan menu di terminal (input/output saja)


def main(): #fungsi utama: tempat semua bagian program dirakit
    log = LogService()  #buat pencatat log (masih kosong, belum ada data dari database)
    mahasiswa = MahasiswaService(log) #buatservice mahasiswa; log dikirim agar aktivitasnya tercatat
    alat = AlatService(log) #buat service alat dengan log yang sama
    transaksi = TransaksiService(mahasiswa, alat, log) #service transaksi butuh data mahasiswa & alat untuk memeriksa aturan
    statistik = StatistikService(transaksi) #statistik dihitung dari data transaksi
    penyimpanan = PenyimpananMysql(KONFIGURASI_DB, log, mahasiswa, alat, transaksi)  #penghubung ke MySQL; memegang semua service agar bisa mengisi dan membaca datanya

    try:  #coba muat data dari database
        penyimpanan.muat() #buat database/tabel bila belum ada, lalu isi semua service dengan data dari MySQL
    except PenyimpananError as e: #bila gagal (mis. MySQL belum menyala, password salah)
        print(f"[!] Data di database tidak dapat dimuat: {e}") #tampilkan penyebab error dari MySQL
        print("    Program dihentikan agar data di database tidak tertimpa.") #alasan berhenti: bila lanjut, data kosong di memori bisa menimpa data asli saat disimpan
        print("    Periksa: Laragon sudah Start All dan pengaturan di config.py sudah benar.") #petunjuk perbaikan
        print("    Untuk mengecek koneksi, jalankan: python cek_koneksi.py") #alat bantu untuk mengetes koneksi
        sys.exit(1) #hentikan program; angka 1 artinya berakhir karena ada masalah

    print(f"Terhubung ke database '{penyimpanan.nama_database}' ({penyimpanan.alamat}): "
          f"{len(mahasiswa.semua())} mahasiswa, {len(alat.semua())} alat, {len(transaksi.semua())} transaksi.")  #tanda berhasil terhubung, beserta jumlah data yang termuat
    try: #jalankan menu; dibungkus agar penghentian paksa tetap aman
        MenuCLI(mahasiswa, alat, transaksi, statistik, log, penyimpanan).jalan() #tampilkan menu dan proses pilihan pengguna; penyimpanan dikirim agar menu bisa menyimpan ke MySQL
    except (KeyboardInterrupt, EOFError):#bila pengguna menekan Ctrl+C atau input terputus tanpa memilih menu 0
        print("\nProgram dihentikan. Menyimpan data...") #beri tahu bahwa data akan disimpan dulu
        try:  #coba simpan data yang ada di memori
            penyimpanan.simpan() #tulis semua data dari memori ke MySQL
        except PenyimpananError as e: #bila penyimpanan gagal
            print(f"[!] PERINGATAN: data belum tersimpan ke database. {e}")  #beri peringatan bahwa data belum aman


if __name__ == "__main__":  #True hanya bila file ini dijalankan langsung (python main.py), bukan di-import
    main()                  # mulai program
    main()
