# Penyimpanan Database MySQL (Proyek 3)

Proyek 2 menyimpan data ke file `.csv`. Proyek 3 mengganti tempat penyimpanannya menjadi **database MySQL**
(Laragon) dengan library `mysql-connector-python`. Aturan bisnis, model, service, dan menu **tidak berubah**:
hanya class penyimpanan yang diganti, dari `PenyimpananCsv` menjadi `PenyimpananMysql`. Keduanya punya
method yang sama (`muat()` dan `simpan()`), jadi `main.py` dan `MenuCLI` tidak perlu tahu data disimpan di mana.

## Yang berubah dari Proyek 2

| Bagian | Proyek 2 (CSV) | Proyek 3 (MySQL) |
|---|---|---|
| Tempat data | 6 file di folder `data/` | 6 tabel di database `lab_peminjaman` |
| Class penyimpanan | `PenyimpananCsv` | `PenyimpananMysql` (`services/penyimpanan_mysql_service.py`) |
| Library | modul bawaan `csv`, `os` | `mysql-connector-python` |
| Pengaturan | folder `data/` | `config.py` (host, port, user, password, nama database) |
| Skema | judul kolom di baris pertama | `database/schema.sql` (tabel, tipe data, primary key, foreign key) |
| Bila gagal menyimpan di tengah | file bisa tidak sinkron | **rollback**: semua perubahan dibatalkan |
| Validasi saat memuat | jumlah kolom, format tanggal, ID ganda, dll. | ditangani database (tipe data, primary key); pemeriksaan aturan bisnis tetap dilakukan Python |
| File baru | - | `config.py`, `database/schema.sql`, `cek_koneksi.py`, `migrasi_csv_ke_mysql.py`, `requirements.txt` |
| File yang diubah sedikit | - | `main.py`, `ui/menu.py` (teks), `utils/validasi.py` (batas panjang), `models/exceptions.py` (teks) |

## Skema database

```
mahasiswa (nim PK) ───< transaksi (id PK, nim) ───< detail_transaksi (id_transaksi PK+FK, kode_alat PK) >─── alat (kode PK)

kategori (nama PK)          log_aktivitas (nomor PK)
```

| Tabel | Kolom | Keterangan |
|---|---|---|
| `mahasiswa` | `nim` (PK), `nama`, `no_hp` | `no_hp` bertipe teks agar angka 0 di depan tidak hilang |
| `alat` | `kode` (PK), `nama`, `kategori`, `kondisi`, `status` | |
| `kategori` | `nama` (PK) | |
| `transaksi` | `id` (PK), `nim`, `tanggal_pinjam`, `batas_kembali`, `status` | tanggal bertipe `DATE` |
| `detail_transaksi` | `id_transaksi` + `kode_alat` (PK gabungan), `tanggal_kembali`, `kondisi_kembali`, `terlambat` | `id_transaksi` adalah foreign key ke `transaksi.id` (`ON DELETE CASCADE`); `tanggal_kembali` dan `kondisi_kembali` bernilai `NULL` selama alat belum kembali; `terlambat` bernilai 0 atau 1 |
| `log_aktivitas` | `nomor` (PK), `waktu` (`DATETIME`), `pesan` | |

Satu transaksi bisa berisi banyak alat, jadi dipecah menjadi dua tabel: `transaksi` (induk) dan `detail_transaksi`
(satu baris untuk satu alat dalam satu transaksi). Status "aktif" mahasiswa dan alat **tidak disimpan**; dihitung ulang
dari transaksi saat data dimuat, sehingga tidak mungkin bertentangan dengan isi transaksi.

## Alur kerja

```
Program dibuka        -> muat()   : pastikan database dan tabel ada, SELECT semua tabel, periksa, isi service
Setiap aksi berhasil  -> simpan() : dalam satu transaksi: DELETE semua tabel, INSERT ulang dari memori, COMMIT
Menu 0 / Ctrl+C       -> simpan sekali lagi, lalu keluar
```

**`muat()`**
1. `_siapkan()`: membuat database (`CREATE DATABASE IF NOT EXISTS`) dan tabel (isi `schema.sql`, semuanya
   `CREATE TABLE IF NOT EXISTS`) bila belum ada. Jadi di komputer baru cukup menjalankan `python main.py`.
2. Menjalankan enam `SELECT`, lalu koneksi ditutup.
3. Memeriksa isinya dengan aturan bisnis, lalu mengisi service: status alat harus cocok dengan kondisinya,
   status transaksi dihitung ulang dari detail alat, transaksi harus punya alat, dan `_cek_konsistensi()` memeriksa
   status alat terhadap transaksi aktif. Bila ada yang salah, `PenyimpananError` dilempar dan program berhenti.

**`simpan()`**
1. `_kumpulkan_data()` mengubah isi service menjadi baris-baris siap simpan (belum menyentuh database).
2. Membuka koneksi, lalu `DELETE FROM` setiap tabel (tabel anak dulu), dan `INSERT` ulang (tabel induk dulu)
   memakai `executemany`.
3. `commit()` bila semua berhasil. Bila ada error MySQL: `rollback()` lalu `PenyimpananError`.
   Menu menampilkan peringatan, data tetap aman di memori, dan penyimpanan dicoba lagi pada aksi berikutnya.

## Keputusan desain

- **Menyamakan seluruh isi database dengan memori dalam satu transaksi.** Cara ini paling sederhana dan tidak mengubah
  service sama sekali. Karena memakai transaksi, penyimpanan bersifat "semua berhasil atau tidak sama sekali":
  bila program mati atau listrik padam sebelum `COMMIT`, MySQL (InnoDB) membatalkan perubahan itu, sehingga database
  tetap berisi data dari penyimpanan sebelumnya. Ini lebih aman daripada versi CSV.
- **Koneksi dibuka saat dibutuhkan lalu ditutup.** Menghindari koneksi basi (misalnya MySQL di-restart) dan
  membuat kode mudah dibaca: buka, kerjakan, tutup (`try ... finally`).
- **Query berparameter** (`%s`). Nilai dari pengguna tidak pernah digabung langsung ke teks SQL, sehingga aman dari
  SQL injection. Contoh nama `'; DROP TABLE mahasiswa; --` tersimpan sebagai teks biasa (ada di tes).
- **`nim` di `transaksi` dan `kode_alat` di `detail_transaksi` bukan foreign key.** Riwayat transaksi yang sudah
  selesai harus tetap ada walau mahasiswa atau alatnya sudah dihapus (aplikasi menampilkannya sebagai
  "sudah dihapus"). Hanya `detail_transaksi.id_transaksi` yang foreign key.
- **Kolom kunci memakai `COLLATE utf8mb4_bin`.** Collation bawaan MySQL tidak membedakan huruf besar dan kecil,
  sedangkan `dict` Python membedakannya (`"M001"` dan `"m001"` adalah dua NIM). Tanpa ini, menyimpan keduanya
  akan gagal karena dianggap kunci ganda.
- **Charset `utf8mb4`.** Mendukung semua karakter, termasuk emoji dan huruf berakses.
- **Batas 100 karakter** untuk teks input (`utils/validasi.py`) sama dengan ukuran kolom `VARCHAR(100)`, sehingga data
  yang lolos validasi pasti muat di database dan tidak membuat penyimpanan gagal terus-menerus.
- **Urutan tampilan** data setelah dimuat mengikuti urutan kunci (`ORDER BY`), bukan urutan saat data dimasukkan.

## Contoh query untuk dicoba di HeidiSQL / phpMyAdmin

```sql
SELECT * FROM alat WHERE status = 'Tersedia';

SELECT kategori, COUNT(*) AS jumlah FROM alat GROUP BY kategori;

SELECT t.id, m.nama, t.tanggal_pinjam, t.batas_kembali, t.status
FROM transaksi t JOIN mahasiswa m ON m.nim = t.nim;

SELECT d.id_transaksi, a.nama AS alat, d.tanggal_kembali, d.terlambat
FROM detail_transaksi d JOIN alat a ON a.kode = d.kode_alat;

SELECT * FROM log_aktivitas ORDER BY nomor DESC LIMIT 10;
```

## Keterbatasan

- **Jangan mengedit data lewat HeidiSQL atau phpMyAdmin saat program sedang berjalan.** Setiap aksi di program
  menulis ulang isi database dari memori, sehingga perubahan manual itu akan tertimpa. Edit data hanya saat
  program ditutup; saat program dibuka lagi, data dibaca ulang dan diperiksa.
- **Satu program saja** yang boleh terhubung ke database yang sama pada satu waktu; dua program akan saling menimpa.
- Seluruh tabel ditulis ulang pada setiap aksi. Cukup untuk ribuan data; untuk data jauh lebih besar perlu `INSERT`,
  `UPDATE`, dan `DELETE` per baris di setiap service.
- Password database ada di `config.py`. Bawaan Laragon (kosong) aman untuk dikomit; bila Anda mengisi password asli,
  jangan komit file tersebut.

## Bila terjadi masalah

| Pesan | Penyebab dan solusi |
|---|---|
| `Library 'mysql-connector-python' belum terpasang` | Jalankan `pip install -r requirements.txt` |
| `Tidak dapat terhubung ke MySQL di 127.0.0.1:3306` | MySQL belum jalan: buka Laragon, klik **Start All**. Cek juga port di `config.py` |
| `Username atau password MySQL salah` | Samakan `DB_USER` dan `DB_PASSWORD` di `config.py` dengan pengaturan MySQL Anda |
| `Database atau tabel tidak ditemukan (mungkin terhapus)` | Database terhapus saat program berjalan. Data masih ada di memori: lakukan aksi apa saja lagi, database dan tabel dibuat ulang otomatis dan semua data ditulis kembali |
| `Tabel ..., ...: ...` atau `Transaksi ...: status ... tidak sesuai` | Isi database diubah manual dan tidak konsisten. Perbaiki lewat HeidiSQL atau hapus database untuk mulai dari kosong |

Untuk memeriksa koneksi, jalankan `python cek_koneksi.py`.

## Pengujian

`tests/test_penyimpanan_mysql.py` berisi pengujian penyimpanan database: membuat database dan tabel otomatis,
simpan lalu muat ulang, transaksi aktif tersambung kembali, pengembalian sebagian, karakter khusus dan emoji,
huruf besar/kecil pada NIM, rollback saat gagal di tengah, foreign key, dan penolakan data yang diubah manual
menjadi tidak konsisten. Tes database memakai database terpisah `lab_peminjaman_uji` dan dilewati otomatis bila
MySQL tidak berjalan. Tes yang tidak butuh MySQL (pesan error koneksi, pembacaan skema, batas panjang input) selalu dijalankan.
