"""X1 packets: 64 CMD SEQ LEN(2, LE) PAYLOAD CHECKSUM(4, LE) 9B. See docs/protocol.md."""
import struct
from dataclasses import dataclass

RASTER, FEED, SEEK, FEED_BACK, DENSITY, SPEED = 0x00, 0x02, 0x03, 0x04, 0x09, 0x0A
STATUS, FIRMWARE, SERIAL, PAPER = 0x10, 0x11, 0x12, 0x72
# Everything else is refused, above all firmware update (0B, 0C) and serial number writes (0D).
ALLOWED = {RASTER, FEED, SEEK, FEED_BACK, DENSITY, SPEED, STATUS, FIRMWARE, SERIAL, PAPER}


def checksum(frame):
    """Sum over the frame without its checksum bytes. The printer fills this in on replies."""
    return (0x12345678 + sum(frame[:-5]) + frame[-1]) & 0xFFFFFFFF


class PacketBuilder:
    def __init__(self):
        self.seq = 0

    def __call__(self, cmd, payload=b""):
        if cmd not in ALLOWED:
            raise ValueError(f"command {cmd:#04x} is not allowed")
        # Like the app, leave the checksum of outgoing packets at zero.
        frame = struct.pack("<BBBH", 0x64, cmd, self.seq, len(payload)) + payload + b"\0\0\0\0\x9b"
        self.seq = (self.seq + 1) & 0x3F
        return frame


def split_frames(buf):
    """Return ([(cmd, payload)], unread remainder)."""
    frames = []
    while True:
        start = buf.find(b"\x64")
        if start < 0:
            return frames, b""
        buf = buf[start:]
        if len(buf) < 5:
            return frames, buf
        end = struct.unpack_from("<H", buf, 3)[0] + 10
        if end > 1024:
            buf = buf[1:]
        elif len(buf) < end:
            return frames, buf
        elif buf[end - 1] != 0x9B:
            buf = buf[1:]
        else:
            frames.append((buf[1], buf[5:end - 5]))
            buf = buf[end:]


@dataclass
class Status:
    printing: bool
    charging: bool
    cover_open: bool
    low_battery: bool
    overheating: bool
    paper_out: bool
    battery: int | None

    @classmethod
    def parse(cls, p):
        a, b = p[2], p[3]
        return cls(bool(a & 8), bool(a & 4), bool(b & 1), bool(b & 2), bool(b & 4), bool(b & 8),
                   p[7] if len(p) > 7 and p[7] <= 100 else None)

    def problem(self):
        if self.cover_open:
            return "The printer cover is open."
        if self.paper_out:
            return "The printer is out of paper."
        if self.overheating:
            return "The printer is too hot. Let it cool down."
        return None

    def summary(self):
        text = self.problem() or ("Printing" if self.printing else "Ready")
        if self.battery is not None:
            text += f", battery {self.battery}%"
        if self.charging:
            text += " (charging)"
        elif self.low_battery:
            text += " (low)"
        return text
