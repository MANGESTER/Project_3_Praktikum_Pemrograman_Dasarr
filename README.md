# Praktikum Pemrograman Dasar - Proyek 3 (Integrasi Database Python dan MySQL)

# Sistem Pengelolaan Peminjaman Peralatan Laboratorium

Aplikasi CLI berbasis Python (OOP) untuk mengelola mahasiswa, alat, peminjaman, dan pengembalian alat laboratorium.
Selama program berjalan data berada di `list`/`dict`/`set`, dan **disimpan permanen ke database MySQL**
(Laragon) sehingga tetap ada saat program dibuka lagi (Proyek 3). Pada Proyek 2 data disimpan ke file `.csv`;
di Proyek 3 hanya lapisan penyimpanannya yang diganti, logika bisnis dan menu tidak berubah.

## Anggota Kelompok
| Nama | Peran utama |
|---|---|
| Dika | Model (`models/`), UML final |
| Abyan | `TransaksiService`, pengujian skenario peminjaman/pengembalian |
| Ayun | `MahasiswaService`, `AlatService`, Tantangan A & C |
| Adibah | `MenuCLI`, `main.py`, `LogService`, `StatistikService`, dokumentasi |

## Deskripsi Sistem
Mengatasi masalah pencatatan manual: ketersediaan alat, riwayat peminjaman, keterlambatan, dan kondisi alat setelah dikembalikan.
Aturan bisnis yang diterapkan:
1. Alat yang tidak tersedia tidak bisa dipinjam (transaksi ditolak seluruhnya / atomic).
2. Maks. 2 transaksi aktif per mahasiswa.
3. Satu transaksi dapat berisi banyak alat (`dict`), lama pinjam 1-7 hari.
4. Pengembalian sebagian diperbolehkan; transaksi `selesai` hanya bila semua alat kembali.
5. Hanya alat berkondisi **baik** yang kembali tersedia; rusak ringan/berat tidak.
6. Mahasiswa/alat yang masih ada di transaksi aktif tidak dapat dihapus.

Tantangan yang dikerjakan: **A** pencarian fleksibel, **B** statistik, **C** pemeliharaan, **D** log aktivitas.

## Struktur Program
```
lab_peminjaman/
├── main.py                  # titik masuk (memuat data dari MySQL lalu menjalankan menu)
├── config.py                # pengaturan koneksi database (host, port, user, password, nama database)
├── requirements.txt         # library yang dibutuhkan: mysql-connector-python
├── cek_koneksi.py           # mengecek koneksi Python ke MySQL
├── migrasi_csv_ke_mysql.py  # memindahkan data CSV (Proyek 2) ke MySQL, opsional
├── database/schema.sql      # definisi tabel (dibaca otomatis oleh program)
├── data_contoh.py           # data contoh (menu 16)
├── models/                  # Mahasiswa, Alat, Transaksi, DetailPinjam, exceptions
├── services/                # MahasiswaService, AlatService, TransaksiService, LogService, StatistikService,
│                            # PenyimpananMysql (baca/tulis database), PenyimpananCsv (Proyek 2, tidak dipakai lagi)
├── ui/menu.py               # MenuCLI (hanya input/output)
├── utils/validasi.py
├── tests/                   # test_skenario.py, test_penyimpanan_mysql.py (database), test_penyimpanan.py (CSV)
└── docs/                    # UML, dokumentasi penyimpanan (penyimpanan_mysql.md, penyimpanan_csv.md)
```

## Cara Menjalankan (Windows + Laragon)
Butuh Python 3.8+ dan Laragon.

1. **Jalankan Laragon**, lalu klik **Start All**. Pastikan MySQL berstatus running.
2. **Pasang library** (sekali saja), buka terminal di folder proyek:
   ```bash
   pip install -r requirements.txt
   ```
3. **Cek koneksi** (opsional, sangat membantu bila ada masalah):
   ```bash
   python cek_koneksi.py
   ```
4. **Jalankan aplikasi.** Database `lab_peminjaman` dan semua tabelnya dibuat otomatis bila belum ada:
   ```bash
   python main.py                    # menu 16 = muat data contoh
   ```
5. **Lihat isi database**: di Laragon klik tombol **Database** (membuka HeidiSQL) atau buka phpMyAdmin,
   lalu pilih database `lab_peminjaman`.
6. **Jalankan pengujian:**
   ```bash
   python -m unittest discover -v
   ```
   Tes database memakai database terpisah `lab_peminjaman_uji` yang dibuat dan dihapus otomatis.
   Bila MySQL tidak berjalan, tes database dilewati (skipped), bukan gagal.

Pengaturan bawaan sesuai Laragon (host `127.0.0.1`, port `3306`, user `root`, password kosong).
Bila berbeda, ubah di `config.py`.

Punya data lama di folder `data/` (Proyek 2)? Pindahkan sekali dengan `python migrasi_csv_ke_mysql.py`.

## Penyimpanan Database MySQL
Data tersimpan otomatis setelah setiap aksi yang berhasil dan saat keluar (menu 0), ke 6 tabel:
`mahasiswa`, `alat`, `kategori`, `transaksi`, `detail_transaksi`, `log_aktivitas`.
Penyimpanan berjalan dalam satu transaksi database, jadi bila gagal di tengah jalan semua perubahan dibatalkan
(rollback) dan database tetap konsisten. Untuk memulai dari data kosong, hapus database `lab_peminjaman`
lewat HeidiSQL atau phpMyAdmin.
Skema tabel, alasan desain, dan keterbatasan: [`docs/penyimpanan_mysql.md`](docs/penyimpanan_mysql.md).

## Pembagian Kontribusi
Lihat [`docs/pembagian_tugas.md`](docs/pembagian_tugas.md). Setiap anggota commit memakai akun GitHub masing-masing.

## Dokumentasi
`docs/penyimpanan_mysql.md` · `docs/penyimpanan_csv.md` (Proyek 2) · `docs/UML_Final/` · `docs/uml_anggota/`
