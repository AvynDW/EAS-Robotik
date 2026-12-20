"""Kendali roda kiri dan kanan berbasis gestur dua tangan."""

import argparse
import sys
from dataclasses import dataclass
from pathlib import Path
from time import monotonic


# Python -I tidak menambahkan folder skrip ke jalur impor.
if sys.flags.isolated:
    sys.path.insert(0, str(Path(__file__).resolve().parent))

from protokol import aktifkan, buka_robot, paket

MODEL = Path(__file__).resolve().parent / "model" / "hand_landmarker.task"
STABIL = 0.30
DEADLINE = 0.30
MIN_YAKIN = 0.80


class Level:
    def __init__(self):
        self.aktual = self.calon = 0
        self.sejak = 0.0

    def update(self, terbaca, waktu):
        if terbaca != self.calon:
            self.calon, self.sejak = terbaca, waktu
        if terbaca == 0 or waktu - self.sejak >= STABIL:
            self.aktual = terbaca
        return self.aktual


JARI = ((1, 2, 3, 4), (5, 6, 7, 8), (9, 10, 11, 12),
        (13, 14, 15, 16), (17, 18, 19, 20))
WARNA = {"Left": (255, 200, 55), "Right": (155, 115, 255)}


def status_jari(titik, np):
    def kosinus(u, v):
        panjang = np.linalg.norm(u) * np.linalg.norm(v)
        return np.dot(u, v) / panjang if panjang > 1e-9 else 0.0

    if not np.isfinite(titik).all():
        return (None,) * 5
    telapak = titik[0]
    lebar = np.linalg.norm(titik[5] - titik[17])
    if lebar < 1e-6:
        return (None,) * 5
    status = []
    for i, ruas in enumerate(JARI):
        a, b, c, d = titik[list(ruas)]
        lurus = min(kosinus(b - a, c - b), kosinus(c - b, d - c))
        if i == 0:
            jarak = np.linalg.norm(d - titik[5]) / lebar
            arah = kosinus(d - c, titik[5] - titik[17])
            buka = lurus > 0.68 and jarak > 0.50 and arah > 0.15
            tutup = lurus < 0.45 or jarak < 0.40 or arah < -0.10
        else:
            arah = kosinus(d - a, a - telapak)
            jarak = (np.linalg.norm(d - telapak) - np.linalg.norm(b - telapak)) / lebar
            buka = lurus > 0.62 and arah > 0.48 and jarak > 0.10
            tutup = lurus < 0.38 or arah < 0.18 or jarak < 0.03
        status.append(True if buka else False if tutup else None)
    return tuple(status)


@dataclass
class Tangan:
    label: str
    yakin: float
    jari: tuple
    gambar: object

    @property
    def jumlah(self):
        return None if None in self.jari else sum(self.jari)


def baca_tangan(hasil, np):
    tangan = []
    for kategori, titik, gambar in zip(hasil.handedness, hasil.hand_world_landmarks, hasil.hand_landmarks):
        if kategori:
            p = kategori[0]
            jari = status_jari(np.array([(q.x, q.y, q.z) for q in titik]), np)
            tangan.append(Tangan(p.category_name, p.score, jari, gambar))
    return tangan


def dua_tangan(tangan, yakin):
    sisi = {}
    for t in tangan:
        if t.yakin < yakin or t.label not in WARNA or t.label in sisi or t.jumlah is None:
            return None
        sisi[t.label] = t.jumlah
    if len(sisi) != 2:
        return None
    return sisi["Left"], sisi["Right"]


def alasan_gestur(tangan):
    if len(tangan) != 2:
        return "Perlu dua tangan terlihat"
    if {t.label for t in tangan} != set(WARNA) or any(t.yakin < MIN_YAKIN for t in tangan):
        return "Label kiri/kanan meragukan"
    if any(t.jumlah is None for t in tangan):
        return JARI_AMBIGU
    return None


JEDA_JARI = 0.65
JARI_AMBIGU = "Ada jari yang meragukan"


def gangguan_gestur(hambatan, jeda, sekarang, sejak):
    if jeda >= DEADLINE:
        return None, f"Jeda kamera: {jeda * 1000:.0f} ms"
    if hambatan != JARI_AMBIGU:
        return None, hambatan
    sejak = sekarang if sejak is None else sejak
    return sejak, hambatan if sekarang - sejak >= JEDA_JARI else None


def siap_otomatis(jari, sekarang, sejak, terkunci):
    if terkunci or jari != (0, 0):
        return None, False
    sejak = sekarang if sejak is None else sejak
    return sejak, sekarang - sejak >= STABIL


def dashboard(cv2, np, frame, tangan, keluaran, aktif, latihan, robot, fps, alasan=""):
    lebar, tinggi = 960, 540
    kanvas = np.full((tinggi, lebar, 3), (31, 24, 19), dtype=np.uint8)
    video = cv2.resize(frame, (640, 480))
    cv2.line(video, (320, 0), (320, 480), (95, 95, 95), 1)
    for t in tangan:
        titik = [(int(p.x * 640), int(p.y * 480)) for p in t.gambar]
        warna = WARNA.get(t.label, (160, 160, 160))
        for (pangkal, *ruas), nilai in zip(JARI, t.jari):
            for a, b in zip((0, pangkal, *ruas), (pangkal, *ruas)):
                cv2.line(video, titik[a], titik[b], warna, 2, cv2.LINE_AA)
            lampu = (100, 235, 135) if nilai is True else (90, 180, 255) if nilai is None else (150, 150, 150)
            cv2.circle(video, titik[ruas[-1]], 6, lampu, -1, cv2.LINE_AA)
    kanvas[40:520, :640] = video
    font = cv2.FONT_HERSHEY_SIMPLEX

    def teks(isi, x, y, ukuran=0.53, warna=(235, 234, 228)):
        cv2.putText(kanvas, isi, (x, y), font, ukuran, warna, 1, cv2.LINE_AA)

    mode = "ROBOT" if robot else "LATIHAN" if latihan else "SIMULASI"
    teks(f"RODA INDEPENDEN  /  {mode}", 16, 27, 0.66)
    teks(f"{fps:.0f} FPS", 545, 27)
    for i, (label, judul) in enumerate((("Left", "KIRI"), ("Right", "KANAN"))):
        y = 66 + 175 * i
        warna = WARNA[label]
        teks(f"TANGAN {judul}  >  RODA {judul}", 657, y, 0.60, warna)
        opsi = [t for t in tangan if t.label == label]
        t = opsi[0] if len(opsi) == 1 else None
        if t:
            jumlah = t.jumlah if t.jumlah is not None else "?"
            teks(f"Jari {jumlah}   |   label {t.yakin:.0%}", 657, y + 28)
            for n, (nama, nilai) in enumerate(zip(("IBU", "TEL", "TEN", "MAN", "KEL"), t.jari)):
                x = 657 + 56 * n
                warna_jari = (110, 230, 140) if nilai is True else (100, 185, 255) if nilai is None else (145, 143, 140)
                teks(nama + ("+" if nilai is True else "?" if nilai is None else "-"), x, y + 55, 0.44, warna_jari)
        else:
            teks("Tidak terlihat" if not opsi else "Label ganda - geser tangan", 657, y + 28)
        teks(f"Level {keluaran[i]}/5", 657, y + 92)
        for n in range(5):
            x = 657 + n * 55
            cv2.rectangle(kanvas, (x, y + 105), (x + 44, y + 122), warna if n < keluaran[i] else (66, 58, 54), -1)
    status = "AKTIF" if aktif else "STOP"
    teks(status if not latihan else "LATIHAN: roda tidak aktif", 657, 439, 0.60)
    teks(alasan, 657, 464, 0.48)
    teks("Dua kepalan: aktif otomatis | Spasi: STOP", 12, 534, 0.41)
    teks("L: latihan/simulasi | Q: keluar" if not robot else "Q: keluar", 657, 494, 0.46)
    teks("Hijau: buka  |  Abu: lipat  |  Jingga: ragu", 657, 521, 0.40)
    return kanvas


def jalankan(args):
    import cv2
    import mediapipe as mp
    import numpy as np

    opsi = mp.tasks.vision.HandLandmarkerOptions(
        base_options=mp.tasks.BaseOptions(model_asset_buffer=MODEL.read_bytes()),
        running_mode=mp.tasks.vision.RunningMode.VIDEO,
        num_hands=2,
    )
    link = buka_robot(args.port) if args.robot else None
    kamera = None
    aktif = False
    latihan = args.latihan
    level = [Level(), Level()]
    nama = "Robotika | Kendali Dua Roda"
    waktu_lalu = 0
    frame_lalu = monotonic()
    alasan_stop = "Tahan dua kepalan"
    sejak_kepalan = None
    stop_manual = False
    sejak_ambigu = None
    jejak_lalu = 0.0
    try:
        kamera = cv2.VideoCapture(args.camera, cv2.CAP_MSMF)
        with mp.tasks.vision.HandLandmarker.create_from_options(opsi) as detektor:
            while True:
                ok, frame = kamera.read()
                if not ok:
                    raise RuntimeError("Kamera tidak mengirim gambar.")
                frame = cv2.flip(frame, 1)
                rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                waktu_lalu = max(waktu_lalu + 1, int(monotonic() * 1000))
                hasil = detektor.detect_for_video(mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb), waktu_lalu)
                now = monotonic()
                tangan = baca_tangan(hasil, np)
                jari = dua_tangan(tangan, yakin=MIN_YAKIN)
                jeda = now - frame_lalu
                hambatan = alasan_gestur(tangan) if jari is None else None
                sejak_ambigu, batas_stop = gangguan_gestur(hambatan, jeda, now, sejak_ambigu if aktif else None)
                if aktif and batas_stop:
                    alasan_stop = batas_stop
                    print(f"STOP: {alasan_stop}", flush=True)
                    aktif = False
                    if link:
                        link.write(b"S\n")
                frame_lalu = now
                if not aktif:
                    level = [Level(), Level()]
                    calon = jari if jeda < DEADLINE and not latihan else None
                    sejak_kepalan, siap = siap_otomatis(calon, now, sejak_kepalan, stop_manual)
                    if siap:
                        if link:
                            aktifkan(link)
                        aktif = True
                        sejak_kepalan = None
                        frame_lalu = monotonic()
                if jari is None:
                    level = [Level(), Level()]
                keluaran = tuple(l.update(j, now) for l, j in zip(level, jari)) if aktif and jari is not None else (0, 0)
                terkirim = None
                if link and aktif:
                    data = paket(*keluaran)
                    if link.write(data) != len(data):
                        raise RuntimeError("Paket roda tidak terkirim utuh.")
                    terkirim = data
                if args.jejak and now - jejak_lalu >= 0.25:
                    detail = " ".join(f"{t.label}:{t.yakin:.0%}/" +
                                      "".join("?" if v is None else str(int(v)) for v in t.jari)
                                      for t in tangan) or "tidak terlihat"
                    print(f"JEJAK {detail} | jari={jari} | aktif={aktif} | "
                          f"level={keluaran} | tx={terkirim!r} | jeda={jeda * 1000:.0f}ms", flush=True)
                    jejak_lalu = now
                if aktif:
                    alasan = "Jari ragu - roda 0/0" if jari is None else ("Level dikirim" if link else "Level simulasi")
                else:
                    alasan = "STOP manual - buka ulang" if stop_manual else hambatan or alasan_stop
                cv2.imshow(nama, dashboard(cv2, np, frame, tangan, keluaran, aktif,
                                            latihan, link is not None, 1 / max(jeda, 0.001), alasan))
                tombol = cv2.waitKey(1) & 0xff
                if tombol in (27, ord('q')) or cv2.getWindowProperty(nama, cv2.WND_PROP_VISIBLE) < 1:
                    return
                if tombol == ord(' '):
                    stop_manual = True
                    sejak_kepalan = None
                    aktif = False
                    if link:
                        link.write(b"S\n")
                if tombol == ord('l') and not link:
                    latihan = not latihan
                    aktif = False
                    sejak_kepalan = None
    finally:
        try:
            if link:
                try:
                    link.write(b"S\n")
                finally:
                    link.close()
        finally:
            if kamera is not None:
                kamera.release()
            cv2.destroyAllWindows()


def uji():
    assert gangguan_gestur(JARI_AMBIGU, 0.03, 0, None) == (0, None)
    assert gangguan_gestur(JARI_AMBIGU, 0.03, 0.64, 0) == (0, None)
    assert gangguan_gestur(JARI_AMBIGU, 0.03, 0.65, 0) == (0, JARI_AMBIGU)
    assert gangguan_gestur(None, 0.03, 0.4, 0) == (None, None)
    assert gangguan_gestur("Perlu dua tangan terlihat", 0.03, 0.4, 0) == (None, "Perlu dua tangan terlihat")
    assert gangguan_gestur(None, 0.30, 0.4, 0) == (None, "Jeda kamera: 300 ms")
    print("Lulus: toleransi jari ambigu sesaat, timeout, dan STOP langsung saat tangan hilang.")
    assert siap_otomatis((0, 0), 0, None, False) == (0, False)
    assert siap_otomatis((0, 0), 0.31, 0, False) == (0, True)
    assert siap_otomatis((1, 0), 0.31, 0, False) == (None, False)
    assert siap_otomatis(None, 0.31, 0, False) == (None, False)
    assert siap_otomatis((0, 0), 0.31, 0, True) == (None, False)
    print("Lulus: aktivasi otomatis dari dua kepalan; STOP manual tetap terkunci.")
    from types import SimpleNamespace

    l = Level()
    assert l.update(3, 0) == 0
    assert l.update(3, 0.31) == 3
    assert l.update(5, 0.32) == 3
    assert l.update(0, 0.33) == 0
    assert paket(0, 5) == b"WAF\n" and paket(3, 1) == b"WDB\n"
    from protokol import HELLO, port_robot, tunggu

    potongan = iter([b"ROBOT_RO", b"DA_V1\r\n"])
    assert tunggu(SimpleNamespace(read=lambda _: next(potongan)), HELLO, monotonic() + 1)
    assert port_robot(lambda: [SimpleNamespace(vid=0x10C4, pid=0xEA60, device="COM13")]) == "COM13"
    import cv2
    import numpy as np
    import mediapipe as mp

    opsi = mp.tasks.vision.HandLandmarkerOptions(
        base_options=mp.tasks.BaseOptions(model_asset_buffer=MODEL.read_bytes()), num_hands=2,
    )
    with mp.tasks.vision.HandLandmarker.create_from_options(opsi) as detektor:
        kosong = np.zeros((240, 320, 3), dtype=np.uint8)
        hasil = detektor.detect(mp.Image(image_format=mp.ImageFormat.SRGB, data=kosong))
        assert not baca_tangan(hasil, np)
    print("Lulus: model lokal siap dan tidak mendeteksi tangan pada citra kosong.")

    p = np.zeros((21, 3))
    p[1:5] = [(0.7, 0.3, 0), (1.2, 0.4, 0), (1.7, 0.5, 0), (2.2, 0.6, 0)]
    for i, ruas in enumerate(JARI[1:]):
        x = 1 - i * 2 / 3
        p[list(ruas)] = [(x, 1, 0), (x, 1.3, 0), (x, 1.6, 0), (x, 1.9, 0)]
    for level in range(6):
        contoh = p.copy()
        for ruas in JARI[level:]:
            a = contoh[ruas[0]]
            contoh[list(ruas[1:])] = [a - [0, 0.2, 0], a - [0, 0.4, 0], a - [0, 0.6, 0]]
        if level == 0:
            contoh[2:5] = [(1.0, 0.4, 0), (1.1, 0.65, 0), (1.0, 0.9, 0)]
        harapan = tuple(i < level for i in range(5))
        assert status_jari(contoh, np) == harapan
        assert status_jari(contoh[:, [1, 0, 2]] * 3 + 7, np) == harapan
    kiri = Tangan("Left", 0.95, (True, False, False, False, False), [SimpleNamespace(x=0.3, y=0.4)] * 21)
    kanan = Tangan("Right", 0.97, (False,) * 5, kiri.gambar)
    assert dua_tangan([kanan, kiri], 0.80) == (1, 0)
    assert dua_tangan([kiri], 0.80) is None
    assert dua_tangan([kiri, kiri], 0.80) is None
    assert dua_tangan([kiri, Tangan("Right", 0.97, (None,) * 5, kiri.gambar)], 0.80) is None
    frame = np.zeros((480, 640, 3), dtype=np.uint8)
    assert dashboard(cv2, np, frame, [kiri, kanan], (1, 0), True, False, False, 30).shape == (540, 960, 3)
    print("Lulus: 0-5 jari, regresi jari terlipat, dua sisi, dashboard, stabilisasi, STOP dan serial simulasi.")


def main():
    parser = argparse.ArgumentParser(description="Kendali roda independen dari jumlah jari kedua tangan.")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--robot", action="store_true")
    mode.add_argument("--check-robot", action="store_true")
    mode.add_argument("--test", action="store_true")
    mode.add_argument("--latihan", action="store_true", help="Inspeksi satu atau dua tangan tanpa aktivasi roda")
    parser.add_argument("--port")
    parser.add_argument("--camera", type=int, default=0)
    parser.add_argument("--jejak", action="store_true", help="Tampilkan bacaan gestur dan paket serial di terminal")
    args = parser.parse_args()
    try:
        if args.test:
            uji()
        elif args.check_robot:
            with buka_robot(args.port) as link:
                print(f"{link.port}: firmware roda independen terdeteksi; tidak ada perintah dikirim.")
        else:
            jalankan(args)
    except (RuntimeError, OSError) as error:
        raise SystemExit(str(error)) from None


if __name__ == "__main__":
    main()
