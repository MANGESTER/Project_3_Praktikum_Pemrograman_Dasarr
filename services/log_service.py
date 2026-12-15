from datetime import datetime                    # untuk mengambil tanggal dan jam saat ini

class LogService:                                # kelas pencatat riwayat aktivitas (tambah data, buat transaksi, dll.)
    """Tantangan D: log aktivitas disimpan dalam list of dict."""

    def __init__(self):                          # dipanggil sekali saat LogService dibuat di main.py
        self._entries = []                       # daftar log di memori; awalnya kosong, tiap isi berupa dict {"waktu": ..., "pesan": ...}

    def catat(self, pesan):                      # menambah satu catatan log baru
        self._entries.append({"waktu": datetime.now().strftime("%Y-%m-%d %H:%M"), "pesan": pesan})  # ambil waktu sekarang, ubah ke teks seperti "2026-12-13 23:00", lalu simpan bersama pesannya di akhir daftar

    def muat(self, entries):                     # dipanggil PenyimpananMysql saat program dimulai
        """Ganti isi log dengan data dari file (tanpa mencatat log baru)."""
        self._entries = list(entries)            # ganti seluruh isi log dengan data dari database; list() membuat salinan agar daftar asli tidak ikut berubah, dan tidak lewat catat() sehingga waktunya tidak diganti jadi sekarang

    def semua(self):                             # mengambil seluruh log
        return list(self._entries)               # dikembalikan sebagai salinan, jadi pemanggil tidak bisa merusak log aslinya

    def format_baris(self):                      # menyiapkan log dalam bentuk teks siap tampil di menu 14
        return [f"[{e['waktu']}] {e['pesan']}" for e in self._entries]  # tiap log diubah jadi satu baris teks seperti "[2026-12-13 23:00] Mahasiswa M001 ditambahkan"