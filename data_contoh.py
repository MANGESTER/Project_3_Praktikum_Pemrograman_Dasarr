from models.exceptions import DataSudahAdaError

DATA_MAHASISWA = [("M001", "Dika", "081234567890"), ("M002", "Abyan", "081234567891"),
                  ("M003", "Ayun", "081234567892"), ("M004", "Adibah", "081234567893")]
DATA_ALAT = [("A001", "Laptop", "perangkat komputasi"), ("A002", "Raspberry Pi", "perangkat komputasi"),
             ("A003", "Router", "perangkat jaringan"), ("A004", "Kabel LAN", "perangkat jaringan"),
             ("A005", "Kamera Digital", "perangkat multimedia"), ("A006", "Tripod", "perangkat multimedia"),
             ("A007", "Multimeter", "perangkat elektronik"), ("A008", "Multimeter", "perangkat elektronik")]


def muat_data_contoh(mhs, alat):  # Membuat fungsi untuk memasukkan data contoh mahasiswa dan alat
    nim_ada = {m.nim for m in mhs.semua()}  # Mengambil seluruh NIM mahasiswa yang sudah tersimpan dan memasukkannya ke dalam set
    kode_ada = {a.kode for a in alat.semua()}  # Mengambil seluruh kode alat yang sudah tersimpan dan memasukkannya ke dalam set
    bentrok = [n for n, _, _ in DATA_MAHASISWA if n in nim_ada] + [k for k, _, _ in DATA_ALAT if k in kode_ada]  # Memeriksa data contoh yang memiliki NIM atau kode alat sama dengan data yang sudah tersimpan, lalu menggabungkan hasilnya ke dalam list bentrok
    if bentrok:  # Memeriksa apakah ditemukan data yang memiliki kesamaan atau bentrok
        raise DataSudahAdaError("Data contoh tidak dimuat karena sudah ada: " + ", ".join(bentrok)  # Menghentikan proses dan menampilkan pesan bahwa data contoh tidak dimuat karena sudah ada
                                + ". Hapus data tersebut atau mulai dari database yang kosong.")  # Menambahkan saran untuk menghapus data yang bentrok atau menggunakan database kosong
    for nim, nama, hp in DATA_MAHASISWA:  # Melakukan perulangan untuk mengambil setiap data mahasiswa yang terdiri dari NIM, nama, dan nomor HP
        mhs.tambah(nim, nama, hp)  # Menambahkan data mahasiswa ke dalam penyimpanan melalui metode tambah()
    for kode, nama, kat in DATA_ALAT:  # Melakukan perulangan untuk mengambil setiap data alat yang terdiri dari kode, nama, dan kategori
        alat.tambah(kode, nama, kat)  # Menambahkan data alat ke dalam penyimpanan melalui metode tambah()