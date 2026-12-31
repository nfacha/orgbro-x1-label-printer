"""Turn a finished black and white label into printer commands."""
import struct

from PIL import Image

from .labels import DOTS, HEAD
from .protocol import DENSITY, FEED, FEED_BACK, RASTER, SEEK, SPEED

DENSITIES = {"light": 5, "medium": 9, "dark": 13}
X1_SPEED = 25
PACKET = 288       # 24 lines of 12 bytes
SEARCH = 800       # dots to look for a label gap


def u16(n):
    return struct.pack("<H", n)


def raster(img, shift=0):
    """img: mode '1', black ink = 0, read left to right. Returns head lines, leftmost column first."""
    if img.height > HEAD:
        raise ValueError(f"label is {img.height} dots high, the head has {HEAD}")
    page = Image.new("1", (img.width, HEAD), 1)
    page.paste(img, (0, (HEAD - img.height) // 2 + shift))
    turned = page.transpose(Image.Transpose.ROTATE_270)
    return bytes(b ^ 0xFF for b in turned.tobytes())


def build(images, label, density="medium", copies=1, shift=0):
    """Each image is one label. Copies repeat the whole set."""
    if copies < 1:
        raise ValueError("copies must be at least 1")
    pages = []
    for img in images:
        data = raster(img, shift)
        pages.append((img.width, [(RASTER, data[i:i + PACKET]) for i in range(0, len(data), PACKET)]))
    pages *= copies
    out = [(SPEED, bytes([X1_SPEED])), (DENSITY, bytes([DENSITIES[density]]))]
    if label.gap:
        out.append((SEEK, b"\x02" + u16(SEARCH)))
        for n, (width, lines) in enumerate(pages, 1):
            mid = int((1 - 1.021) * width / 2 + int(DOTS * label.x - 8))
            if mid:
                out.append((FEED if mid > 0 else FEED_BACK, u16(abs(mid))))
            out += lines
            out.append((SEEK, bytes([n == len(pages)]) + u16(SEARCH)))
    else:
        out.append((FEED_BACK, u16(24)))
        for _, lines in pages:
            out += lines
            out.append((FEED, u16(72)))
        out.append((FEED, u16(24)))
    return out
