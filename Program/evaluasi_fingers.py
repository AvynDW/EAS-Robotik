"""Evaluasi citra tunggal Fingers tanpa kamera dan tanpa perintah motor."""
import argparse
import csv
import hashlib
import json
import re
import sys
from collections import Counter
from pathlib import Path

import cv2
import mediapipe as mp
import numpy as np

ROOT = Path(__file__).resolve().parent
if sys.flags.isolated:
    sys.path.insert(0, str(ROOT))
from roda_independen import MODEL, MIN_YAKIN, baca_tangan


def audit(root):
    hashes = {}
    counts = {}
    for split in ('train', 'test'):
        files = sorted((root / split).glob('*.png'))
        if not files:
            raise ValueError(f'Tidak ada PNG di {root / split}')
        other = root / 'fingers' / split
        if other.exists() and {p.name for p in files} != {p.name for p in other.glob('*.png')}:
            raise ValueError(f'Daftar berkas {split} berbeda pada salinan kedua.')
        labels = Counter()
        hashes[split] = set()
        for file in files:
            label = re.search(r'_([0-5][LR])\.png$', file.name)
            if not label:
                raise ValueError(file.name)
            labels[label[1]] += 1
            data = file.read_bytes()
            if other.exists() and data != (other / file.name).read_bytes():
                raise ValueError(f'Salinan tidak identik: {file.name}')
            hashes[split].add(hashlib.sha256(data).digest())
        counts[split] = dict(n=len(files), unik=len(hashes[split]), kelas=dict(sorted(labels.items())), salinan_identik=other.exists())
    counts['irisan_hash_train_test'] = len(hashes['train'] & hashes['test'])
    return counts


def prediksi(detektor, path, margin=0):
    rgb = cv2.cvtColor(cv2.imread(str(path)), cv2.COLOR_BGR2RGB)
    if margin:
        rgb = cv2.copyMakeBorder(rgb, margin, margin, margin, margin, cv2.BORDER_REPLICATE)
    hasil = detektor.detect(mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb))
    hands = baca_tangan(hasil, np)
    if len(hands) != 1:
        return ('tanpa_deteksi' if not hands else 'ganda', '', '', '')
    t = hands[0]
    sisi = {'Left': 'L', 'Right': 'R'}.get(t.label, '')
    status = 'diterima'
    if not sisi or t.yakin < MIN_YAKIN:
        status = 'sisi_ragu'
    elif t.jumlah is None:
        status = 'jari_ragu'
    return status, t.jumlah, sisi, round(t.yakin, 6)


def ringkas(rows):
    matriks = [[0] * 7 for _ in range(6)]
    pasangan = 0
    for _, n, sisi, status, pred, label, _ in rows:
        kolom = pred if status == 'diterima' else 6
        matriks[n][kolom] += 1
        pasangan += int(kolom == n and sisi == label)
    valid = len(rows) - sum(r[6] for r in matriks)
    benar = sum(matriks[i][i] for i in range(6))
    f1 = []
    for i in range(6):
        penyebut = sum(matriks[i]) + sum(r[i] for r in matriks)
        f1.append(2 * matriks[i][i] / penyebut if penyebut else 0)
    return dict(n=len(rows), status=dict(Counter(r[3] for r in rows)), matriks=matriks,
                diterima=valid, benar_jumlah=benar, benar_jumlah_sisi=pasangan,
                cakupan=valid / len(rows), akurasi=benar / len(rows),
                akurasi_bersyarat=benar / valid if valid else None, f1_makro=sum(f1) / 6)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--dataset', type=Path, default=ROOT.parent / 'Dataset')
    parser.add_argument('--hasil', type=Path, default=ROOT.parent / 'Hasil')
    parser.add_argument('--margin', type=int, choices=(0, 32), default=0)
    args = parser.parse_args()
    args.hasil.mkdir(exist_ok=False, parents=True)
    info = audit(args.dataset)
    print(info, flush=True)
    opsi = mp.tasks.vision.HandLandmarkerOptions(
        base_options=mp.tasks.BaseOptions(model_asset_buffer=MODEL.read_bytes()),
        running_mode=mp.tasks.vision.RunningMode.IMAGE, num_hands=2)
    rows = []
    with mp.tasks.vision.HandLandmarker.create_from_options(opsi) as detektor:
        for path in sorted((args.dataset / 'test').glob('*.png')):
            rows.append((path.name, int(path.stem[-2]), path.stem[-1], *prediksi(detektor, path, args.margin)))
    with (args.hasil / 'prediksi.csv').open('x', encoding='utf8', newline='') as out:
        writer = csv.writer(out)
        writer.writerow(['berkas', 'jumlah', 'sisi', 'status', 'prediksi', 'label_sisi', 'skor_sisi'])
        writer.writerows(rows)
    hasil = dict(audit=info, mediapipe=mp.__version__, margin=args.margin, hasil=ringkas(rows))
    (args.hasil / 'ringkasan.json').write_text(json.dumps(hasil, indent=2), encoding='utf8')
    print(hasil['hasil'])


if __name__ == '__main__':
    main()
