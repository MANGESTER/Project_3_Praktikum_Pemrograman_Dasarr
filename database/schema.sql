-- Skema database Proyek 3: Sistem Peminjaman Peralatan Laboratorium
--
-- File ini dibaca otomatis oleh program (PenyimpananMysql) saat pertama kali dijalankan,
-- jadi Anda TIDAK perlu mengimpornya sendiri. File ini disediakan sebagai dokumentasi,
-- dan bisa dijalankan manual di HeidiSQL / phpMyAdmin bila diperlukan:
--   1. buat database dengan nama yang sama seperti DB_NAME di config.py
--   2. pilih database itu, lalu jalankan isi file ini
--
-- Catatan: setiap perintah diakhiri titik koma. Komentar hanya boleh di baris sendiri.

-- Kolom kunci memakai COLLATE utf8mb4_bin supaya huruf besar dan kecil dibedakan
-- (sama seperti dictionary Python: "M001" dan "m001" adalah dua NIM yang berbeda).

CREATE TABLE IF NOT EXISTS mahasiswa (
    nim    VARCHAR(100) COLLATE utf8mb4_bin NOT NULL,
    nama   VARCHAR(100) NOT NULL,
    no_hp  VARCHAR(20)  NOT NULL,
    PRIMARY KEY (nim)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS alat (
    kode      VARCHAR(100) COLLATE utf8mb4_bin NOT NULL,
    nama      VARCHAR(100) NOT NULL,
    kategori  VARCHAR(100) NOT NULL,
    kondisi   VARCHAR(20)  NOT NULL,
    status    VARCHAR(20)  NOT NULL,
    PRIMARY KEY (kode)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS kategori (
    nama VARCHAR(100) COLLATE utf8mb4_bin NOT NULL,
    PRIMARY KEY (nama)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- Kolom nim di tabel transaksi dan kode_alat di tabel detail_transaksi SENGAJA tidak dibuat
-- foreign key: riwayat transaksi yang sudah selesai harus tetap tersimpan walau mahasiswa
-- atau alatnya sudah dihapus (aplikasi menampilkannya sebagai "sudah dihapus").

CREATE TABLE IF NOT EXISTS transaksi (
    id              VARCHAR(20)  COLLATE utf8mb4_bin NOT NULL,
    nim             VARCHAR(100) COLLATE utf8mb4_bin NOT NULL,
    tanggal_pinjam  DATE         NOT NULL,
    batas_kembali   DATE         NOT NULL,
    status          VARCHAR(50)  NOT NULL,
    PRIMARY KEY (id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- Satu transaksi bisa berisi banyak alat, jadi alatnya disimpan di tabel detail
-- (satu baris = satu alat dalam satu transaksi).
-- tanggal_kembali dan kondisi_kembali bernilai NULL selama alat belum dikembalikan.

CREATE TABLE IF NOT EXISTS detail_transaksi (
    id_transaksi     VARCHAR(20)  COLLATE utf8mb4_bin NOT NULL,
    kode_alat        VARCHAR(100) COLLATE utf8mb4_bin NOT NULL,
    tanggal_kembali  DATE         NULL,
    kondisi_kembali  VARCHAR(20)  NULL,
    terlambat        TINYINT(1)   NOT NULL DEFAULT 0,
    PRIMARY KEY (id_transaksi, kode_alat),
    FOREIGN KEY (id_transaksi) REFERENCES transaksi (id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS log_aktivitas (
    nomor  INT      NOT NULL,
    waktu  DATETIME NOT NULL,
    pesan  TEXT     NOT NULL,
    PRIMARY KEY (nomor)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
