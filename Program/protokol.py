"""Protokol USB serial untuk FirmwareRoda (115200 baud)."""

from time import monotonic

HELLO = b"ROBOT_RODA_V1\r\n"


def paket(kiri, kanan):
    if not (0 <= kiri <= 5 and 0 <= kanan <= 5):
        raise ValueError("Level roda harus 0 sampai 5.")
    return bytes((ord('W'), ord('A') + kiri, ord('A') + kanan, 10))


def port_robot(comports):
    port = [p.device for p in comports() if (p.vid, p.pid) == (0x10C4, 0xEA60)]
    if len(port) != 1:
        raise RuntimeError("Butuh tepat satu CP2102; periksa USB atau tentukan --port COMx.")
    return port[0]


def tunggu(link, pesan, batas):
    buffer = bytearray()
    while monotonic() < batas:
        buffer.extend(link.read(128))
        while b"\n" in buffer:
            baris, _, buffer = buffer.partition(b"\n")
            if baris + b"\n" == pesan:
                return True
        if len(buffer) > 256:
            buffer.clear()
    return False


def buka_robot(port):
    import serial
    from serial.tools.list_ports import comports

    link = serial.Serial(baudrate=115200, timeout=0.03, write_timeout=0.1)
    link.port = port or port_robot(comports)
    link.dtr = link.rts = False
    try:
        link.open()
        if not tunggu(link, HELLO, monotonic() + 3):
            raise RuntimeError(f"{link.port}: firmware roda independen tidak terdeteksi; tidak ada perintah dikirim.")
        return link
    except BaseException:
        link.close()
        raise


def aktifkan(link):
    link.reset_input_buffer()
    link.write(b"A\n")
    if not tunggu(link, b"ARMED\r\n", monotonic() + 0.25):
        raise RuntimeError("ESP32 tidak mengonfirmasi aktivasi.")
