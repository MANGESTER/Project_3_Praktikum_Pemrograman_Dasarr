from models.exceptions import ValidasiError

# Batas panjang input. Sama dengan ukuran kolom teks di database (VARCHAR(100)),
# supaya data yang lolos validasi pasti muat saat disimpan ke MySQL.
MAKS_PANJANG = 100


def wajib(nilai, label):  # fungsi pemeriksa input; nilai = teks yang diperiksa, label = nama isian untuk pesan error (mis. "NIM", "Nama")
    """Pastikan teks tidak kosong dan tidak terlalu panjang; kembalikan teks yang sudah di-strip."""  # docstring: fungsi memastikan teks terisi dan tidak kepanjangan, lalu mengembalikan teks yang sudah dirapikan
    nilai = (nilai or "").strip()  # (nilai or "") memakai teks kosong bila nilai bernilai None (agar tidak error); strip() membuang spasi di awal dan akhir; hasilnya disimpan kembali ke nilai
    if not nilai:  # bila teksnya kosong (termasuk yang tadinya hanya berisi spasi)
        raise ValidasiError(f"{label} tidak boleh kosong.")  # raise = melempar error; pesannya menyebut isian mana yang kosong, contoh "NIM tidak boleh kosong."
    if len(nilai) > MAKS_PANJANG:  # len() menghitung jumlah karakter; bila melebihi batas
        raise ValidasiError(f"{label} maksimal {MAKS_PANJANG} karakter.")  # tolak dengan pesan yang menyebut isian dan batasnya
    return nilai  # teks lolos semua pemeriksaan, kembalikan teks yang sudah dirapikan