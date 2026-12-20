# Kendali kecepatan dua roda robot ESP32 dengan gestur kedua tangan

Kamera laptop menangkap kedua tangan. MediaPipe mendeteksi 21 titik per tangan. Program Python memeriksa sudut ruas dan posisi ujung jari terhadap telapak, lalu mengubah jumlah jari terbuka menjadi dua level daya. Tangan kiri mengatur roda kiri dan tangan kanan mengatur roda kanan. Ini bukan pengukuran RPM: gesekan, baterai, dan beban memengaruhi putaran aktual.

## Menjalankan dari PowerShell (Windows, Python 3.11)

Buka PowerShell di folder yang memuat `roda_independen.py`. Di laptop praktikum, mulai dari `C:\Users\Avin Dharma\Documents\Project\Robot\EAS\Program`. Lingkungan Python diletakkan di luar folder pengumpulan agar tidak ikut disalin.

```powershell
$py = '..\..\.venv-eas\Scripts\python.exe'
# Hanya jika lingkungan belum tersedia:
if (!(Test-Path $py)) {
    py -3.11 -m venv ..\..\.venv-eas
    & $py -I -m pip install -r .\requirements.txt
}
& $py -I -B .\roda_independen.py --test
& $py -I -B .\uji_roda.py --test
```

Untuk pindah laptop, salin seluruh folder `Program`, termasuk `model` dan `FirmwareRoda`. Pada komputer lain, lokasi `.venv-eas` boleh diubah; gunakan jalur yang sama saat membuat lingkungan dan menentukan `$py`.

## Urutan demo

Jalankan satu perintah pada satu waktu. Tutup jendela kamera dengan **Q** atau **Esc** sebelum berganti mode.

```powershell
& $py -I -B .\roda_independen.py --latihan
& $py -I -B .\roda_independen.py
& $py -I -B .\roda_independen.py --check-robot
& $py -I -B .\roda_independen.py --robot --jejak
```

- **Latihan**: coba kepalan dan 1–5 jari per tangan. Hijau berarti terbuka, abu-abu terlipat, jingga meragukan. Persentase menunjukkan keyakinan label kiri/kanan, bukan akurasi jumlah jari. **L** berpindah antara latihan dan simulasi.
- **Simulasi** (tanpa argumen): dua kepalan stabil selama 300 ms mengaktifkan kontrol. Coba `(5,0)`, `(0,5)`, dan `(0,0)`. Periksa sisi bar sebelum menjalankan motor. Latihan dan simulasi tidak membuka serial.
- **Cek robot**: tutup Serial Monitor Arduino. Program mencari satu CP2102 dan menunggu `ROBOT_RODA_V1` pada 115200 baud tanpa mengirim perintah. Jika ada beberapa port, tambahkan `--port COM13` sesuai port perangkat.
- **Robot**: angkat roda dan siapkan pemutus daya motor. Tahan dua kepalan untuk mengaktifkan. Kepalan menghentikan sisi terkait; gerakan nonnol harus stabil 300 ms. Spasi mengunci STOP sampai program dibuka ulang. Jika kamera lain yang terbuka, pilih `--camera 1`.

Jika jari ambigu, keluaran langsung nol untuk kedua roda. Jika ambigu berlanjut 650 ms, tangan hilang, label tangan tidak meyakinkan, atau jeda kamera mencapai 300 ms, kendali dinonaktifkan dan perlu dua kepalan lagi. `--jejak` menampilkan sampel data tiap 250 ms, bukan rekaman setiap paket. Contoh `WFA` berarti kiri 5, kanan 0. Log kirim bukan bukti roda berputar. Untuk mengisolasi kendala dari kamera, gunakan `uji_roda.py --sisi kiri --level 1` dengan roda tetap terangkat. Level 5 menggunakan daya lebih tinggi; jangan menahan motor yang macet.

## Isi program

| Berkas | Fungsi |
|---|---|
| `roda_independen.py` | Deteksi, pemetaan jari, stabilisasi, dashboard, dan pengujian sintetis |
| `protokol.py` | Koneksi CP2102, identitas firmware, aktivasi dan format paket bersama |
| `uji_roda.py` | Uji pulsa satu roda tanpa kamera, dengan konfirmasi `SIAP` |
| `FirmwareRoda/FirmwareRoda.ino` | Arduino ESP32 Dev Module, core Espressif 2.0.17; PWM 30 kHz, 8 bit |
| `model/hand_landmarker.task` | [Model pralatih MediaPipe Hand Landmarker](https://storage.googleapis.com/mediapipe-models/hand_landmarker/hand_landmarker/float16/1/hand_landmarker.task), bukan dataset latih milik proyek |

Firmware memakai GPIO kiri `22/23/21` dan kanan `17/18/16` (IN1/IN2/PWM). Level 0–5 dipetakan ke duty `0, 85, 100, 115, 130, 215` dari 255. ESP32 menonaktifkan keluaran jika tidak menerima perintah valid selama 350 ms. Tidak perlu upload ulang jika firmware terakhir yang sama sudah terpasang. Sebelum mengganti firmware, pastikan pin sesuai unit, matikan daya motor dan pastikan izin penggantian firmware.

## Evaluasi EAS tanpa kamera atau motor

Dari folder `Program` dengan `$py` seperti di atas, jalankan:

```powershell
& $py -I -B .\evaluasi_fingers.py --dataset ..\Dataset --hasil ..\HasilUlang
& $py -I -B .\evaluasi_fingers.py --dataset ..\Dataset --margin 32 --hasil ..\HasilUlang\margin32
& $py -I -B .\uji_kombinasi.py
```

Pilih nama keluaran yang belum ada. `evaluasi_fingers.py` mengaudit `train` dan `test`, membandingkan salinan `fingers/` bila tersedia, lalu memproses hanya `test`. Nama citra harus berakhiran `_0L.png` hingga `_5R.png`. Citra dibaca tanpa pencerminan atau pelatihan ulang. Mode IMAGE memanggil `baca_tangan` yang sama dengan kamera; satu citra tidak digunakan untuk mengaktifkan motor. Cek `prediksi.csv` dan `ringkasan.json`; kolom matriks terakhir berarti tanpa keputusan. `uji_kombinasi.py` memeriksa 36 pasangan level dengan status jari buatan, bukan 36 percobaan fisik.

## Batas hasil pengujian

`--test` memakai data sintetis dan citra kosong untuk memeriksa logika, bukan untuk mengukur akurasi pengguna. Keberhasilan uji pulsa kiri level 5 pada eksperimen sebelumnya tidak membuktikan kendali kamera dua tangan bekerja pada semua level. Untuk pengukuran nyata, catat pasangan level yang diminta, pembacaan kamera, paket yang dikirim, dan gerak aktual secara terpisah.
