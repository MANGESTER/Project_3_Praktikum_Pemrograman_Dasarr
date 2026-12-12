from models.exceptions import ValidasiError

# Batas panjang input. Sama dengan ukuran kolom teks di database (VARCHAR(100)),
# supaya data yang lolos validasi pasti muat saat disimpan ke MySQL.
MAKS_PANJANG = 100


def wajib(nilai, label):
    """Pastikan teks tidak kosong dan tidak terlalu panjang; kembalikan teks yang sudah di-strip."""
    nilai = (nilai or "").strip()
    if not nilai:
        raise ValidasiError(f"{label} tidak boleh kosong.")
    if len(nilai) > MAKS_PANJANG:
        raise ValidasiError(f"{label} maksimal {MAKS_PANJANG} karakter.")
    return nilai
