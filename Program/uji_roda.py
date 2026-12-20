import argparse
import sys
from pathlib import Path
from time import monotonic, sleep


# Python -I tidak menambahkan folder skrip ke jalur impor.
if sys.flags.isolated:
    sys.path.insert(0, str(Path(__file__).resolve().parent))

from protokol import aktifkan, buka_robot, paket


def pulsa(link, sisi, level, waktu=monotonic, tunggu=sleep):
    kiri, kanan = (level, 0) if sisi == "kiri" else (0, level)
    akhir = waktu() + 0.65
    while waktu() < akhir:
        link.write(paket(kiri, kanan))
        tunggu(0.05)


def uji():
    from types import SimpleNamespace

    for sisi, harapan in (("kiri", b"WFA\n"), ("kanan", b"WAF\n")):
        data = []
        waktu = iter((0, 0, 0.05, 0.70))
        pulsa(SimpleNamespace(write=data.append), sisi, 5, lambda: next(waktu), lambda _: None)
        assert data == [harapan, harapan]
    print("Lulus: paket uji hanya meminta gerak pada sisi yang dipilih.")


def main():
    parser = argparse.ArgumentParser(description="Uji satu roda tanpa kamera, di meja uji dengan roda terangkat.")
    parser.add_argument("--sisi", choices=("kiri", "kanan"))
    parser.add_argument("--level", type=int, choices=range(1, 6), default=1)
    parser.add_argument("--port")
    parser.add_argument("--test", action="store_true")
    args = parser.parse_args()
    if args.test:
        uji()
        return
    if not args.sisi:
        parser.error("tentukan --sisi kiri atau --sisi kanan")
    print(f"Uji roda {args.sisi}, level {args.level}, maksimal sekitar 0,65 detik.")
    print("Angkat kedua roda, nyalakan daya motor, dan siapkan sakelar pemutus daya.")
    if input("Ketik SIAP untuk menjalankan: ").strip() != "SIAP":
        print("Dibatalkan. Tidak ada perintah dikirim.")
        return
    try:
        link = buka_robot(args.port)
        try:
            aktifkan(link)
            print("ARMED dikonfirmasi. Mengirim pulsa uji...", flush=True)
            pulsa(link, args.sisi, args.level)
        finally:
            try:
                link.write(b"S\n")
            finally:
                link.close()
    except (RuntimeError, OSError) as error:
        raise SystemExit(str(error)) from None
    print("STOP dikirim. Catat apakah roda terpilih berputar, berdengung, atau tetap diam.")


if __name__ == "__main__":
    main()
