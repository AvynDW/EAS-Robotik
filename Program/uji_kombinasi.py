"""Uji semua pasangan keluaran secara deterministik; tidak membuka port atau kamera."""
import csv
import sys
from itertools import product
from pathlib import Path

if sys.flags.isolated:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
from roda_independen import Tangan, Level, dua_tangan, MIN_YAKIN
from protokol import paket


def periksa(kiri, kanan):
    tangan = [Tangan(sisi, 0.99, tuple(i < jumlah for i in range(5)), [])
              for sisi, jumlah in [('Right', kanan), ('Left', kiri)]]
    level = [Level(), Level()]
    masukan = dua_tangan(tangan, MIN_YAKIN)
    awal = [l.update(x, 0) for l, x in zip(level, masukan)]
    stabil = [l.update(x, 0.31) for l, x in zip(level, masukan)]
    nol = [l.update(0, 0.32) for l in level]
    data = paket(*stabil)
    benar = (awal == nol == [0, 0] and stabil == [kiri, kanan]
             and data == f'W{"ABCDEF"[kiri]}{"ABCDEF"[kanan]}\n'.encode('ascii'))
    return [kiri, kanan, data.decode('ascii').strip(), benar]


if __name__ == '__main__':
    baris = [periksa(l, r) for l, r in product(range(6), repeat=2)]
    csv_out = csv.writer(sys.stdout, lineterminator='\n')
    csv_out.writerow(['kiri', 'kanan', 'kode_tanpa_LF', 'lulus'])
    csv_out.writerows(baris)
    if not all(row[-1] for row in baris):
        raise SystemExit('Ada kombinasi yang gagal.')
