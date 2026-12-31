"""Find QR and similar codes in pictures and redraw them dot-exact.

A code only scans reliably if each of its squares is the same whole number of printer dots,
with no shading. Two dots per square is the practical minimum."""
from dataclasses import dataclass

import numpy as np
import zxingcpp
from PIL import Image, ImageDraw

FORMATS = [zxingcpp.QRCode, zxingcpp.MicroQRCode, zxingcpp.DataMatrix, zxingcpp.Aztec]
MIN_DOTS = 2


@dataclass
class Code:
    text: str
    data: bytes
    grid: Image.Image      # one pixel per square, black on white
    corners: np.ndarray    # 4 x 2, in pixels of the picture
    is_qr: bool

    @property
    def size(self):
        c = self.corners
        return min(np.linalg.norm(c[1] - c[0]), np.linalg.norm(c[2] - c[1]))

    def outline(self, scale, margin):
        """Corners after scaling the picture, moved outwards by `margin` squares."""
        middle = self.corners.mean(axis=0)
        grow = 1 + 2 * margin / max(self.grid.size)
        return [tuple(p) for p in (middle + (self.corners - middle) * grow) * scale]


def grid_of(barcode):
    return Image.fromarray(np.array(barcode.to_image(scale=1, add_quiet_zones=False)))


def read(img):
    return [b for b in zxingcpp.read_barcodes(np.asarray(img), formats=FORMATS) if b.valid]


def find(img):
    """Codes in a greyscale picture."""
    zoom = 1
    found = read(img)
    if not found and max(img.size) < 600:
        zoom = 4
        big = Image.new("L", (img.width * zoom + 80, img.height * zoom + 80), 255)
        big.paste(img.resize((img.width * zoom, img.height * zoom), Image.Resampling.NEAREST), (40, 40))
        found = read(big)
    out = []
    for b in found:
        p = b.position
        corners = np.array([(q.x, q.y) for q in (p.top_left, p.top_right, p.bottom_right, p.bottom_left)], float)
        if zoom > 1:
            corners = (corners - 40) / zoom
        out.append(Code(b.text, b.bytes, grid_of(b), corners, b.format == zxingcpp.QRCode))
    return out


def alone(img, code):
    """True if there is nothing in the picture except the code."""
    mask = Image.new("L", img.size, 255)
    ImageDraw.Draw(mask).polygon(code.outline(1, 1.5), fill=0)
    rest = np.asarray(img)[np.asarray(mask) > 0]
    return rest.size == 0 or (abs(rest - np.median(rest)) > 60).mean() < 0.005


def split(img, code):
    """For a code with text or a logo beside it on white: (the rest, whether it comes first).
    None if the rest surrounds the code or the background is not white."""
    side = code.corners[1] - code.corners[0]
    turns = round(np.degrees(np.arctan2(side[1], side[0])) / 90) % 4
    rest = img.copy()
    ImageDraw.Draw(rest).polygon(code.outline(1, 1.5), fill=255)
    if np.median(np.asarray(rest)) < 240:
        return None
    box = rest.point(lambda v: 255 * (v < 200)).getbbox()
    if not box:
        return None
    left, top = code.corners.min(axis=0)
    right, bottom = code.corners.max(axis=0)
    slack = code.size / max(code.grid.size)
    before = box[2] <= left + slack, box[3] <= top + slack
    after = box[0] >= right - slack, box[1] >= bottom - slack
    if not any(before + after):
        return None
    rest = rest.crop(box).rotate(90 * turns, expand=True)
    # Reading order, once the code is upright: only something on its left comes first.
    first = (before[0], before[1], after[0], after[1])[turns]
    return rest, first


def simpler(code, room):
    """The same content as a QR code with fewer squares, or None."""
    if not code.is_qr:
        return None
    for level in ("H", "Q", "M", "L"):
        try:
            made = zxingcpp.create_barcode(code.text, zxingcpp.QRCode, ec_level=level)
        except (ValueError, RuntimeError):
            continue
        grid = grid_of(made)
        if room // grid.width >= MIN_DOTS:
            back = read(draw(grid, 4, border=4))
            if len(back) == 1 and back[0].bytes == code.data:
                return grid
    return None


def draw(grid, dots, border=0):
    out = Image.new("L", tuple((s + 2 * border) * dots for s in grid.size), 255)
    out.paste(grid.resize((grid.width * dots, grid.height * dots), Image.Resampling.NEAREST), (border * dots,) * 2)
    return out


def fit(code, room):
    """(grid, dots per square, note, warning) for a code that may be `room` dots wide."""
    grid, note = code.grid, ""
    dots = int(room // max(grid.size))
    if dots < MIN_DOTS and (small := simpler(code, room)):
        grid, dots = small, int(room // small.width)
        note = " (redrawn with fewer squares, same content)"
    if dots < MIN_DOTS:
        return grid, dots, "", (f"The code in this image has {max(code.grid.size)} squares per side. "
                                "That is too fine for its size on this label, so it will probably not scan.")
    return grid, dots, f"code: {dots} dots per square{note}", ""


def readable(label, codes):
    """Does the finished black and white label still contain every code?"""
    big = draw(label.convert("L"), 4, border=10)
    return {c.data for c in codes} <= {b.bytes for b in read(big)}
