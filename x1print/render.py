"""Draw text and images as a black and white label, the way the app does:
pictures get Atkinson dithering, text gets a plain threshold.
QR and similar codes are redrawn dot-exact, see codes.py."""
from dataclasses import dataclass
from functools import lru_cache

import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageEnhance, ImageFont, ImageOps

from . import codes, system
from .labels import DOTS, HEAD

MAX_LENGTH = 300 * DOTS
AUTO = -1


@dataclass
class Design:
    text: str = ""
    font: str = ""             # empty = default_font()
    size: float = 0            # text height in mm, 0 = fill the label
    bold: bool = False
    italic: bool = False
    align: str = "center"
    image: Image.Image | None = None
    image_side: str = "left"   # of the text
    fit: str = "fit"           # fit, fill or stretch
    rotate: int = AUTO         # degrees; AUTO turns the image if it prints larger that way
    invert: bool = False
    crop: bool = True
    enlarge: bool = True       # text beside a code gets the full height instead of its original size
    dither: bool = True
    threshold: int = 128
    brightness: float = 1.0
    contrast: float = 1.0
    length: float = 0          # mm on continuous tape, 0 = automatic


def atkinson(grey, threshold=128):
    """uint8 array to bool array, True = white."""
    h, w = grey.shape
    px = [[float(v) for v in row] + [0.0, 0.0] for row in grey]
    px += [[0.0] * (w + 2) for _ in range(2)]
    out = np.zeros((h, w), bool)
    for y in range(h):
        a, b, c = px[y], px[y + 1], px[y + 2]
        for x in range(w):
            white = a[x] >= threshold
            out[y, x] = white
            e = (a[x] - (255 if white else 0)) / 8
            if e:
                a[x + 1] += e
                a[x + 2] += e
                if x:
                    b[x - 1] += e
                b[x] += e
                b[x + 1] += e
                c[x] += e
    return out


fonts = lru_cache(1)(system.installed_fonts)


def families():
    return sorted(n for n in fonts() if not n.endswith(system.STYLES))


def default_font():
    names = families()
    if not names:
        raise ValueError("No fonts found. On Linux, install fontconfig and at least one TrueType font.")
    return next((n for n in ("Arial", "Liberation Sans", "DejaVu Sans") if n in names), names[0])


def load_font(name, bold, italic, size):
    table = fonts()
    name = name or default_font()
    if name not in table:
        raise ValueError(f"font not found: {name}")
    style = " Bold" * bold + " Italic" * italic
    path, index = table.get(name + style) or table[name]
    return ImageFont.truetype(path, size, index=index)


def text_image(d, height, max_width):
    def draw(size):
        font = load_font(d.font, d.bold, d.italic, size)
        probe = ImageDraw.Draw(Image.new("L", (1, 1)))
        opts = dict(font=font, align=d.align, spacing=max(1, size // 8))
        box = probe.multiline_textbbox((0, 0), d.text, **opts)
        return opts, box, box[2] - box[0], box[3] - box[1]

    if d.size:
        opts, box, w, h = draw(max(4, round(d.size * DOTS)))
        if w > max_width or h > height:
            raise ValueError("The text does not fit. Use a smaller size, or automatic size.")
    else:
        low, high = 4, height * 3
        while low < high:
            mid = (low + high + 1) // 2
            _, _, w, h = draw(mid)
            low, high = (mid, high) if w <= max_width and h <= height else (low, mid - 1)
        opts, box, w, h = draw(low)
        if w > max_width or h > height:
            raise ValueError("The text is too long for this label.")
    img = Image.new("L", (max(1, int(w)), max(1, int(h))), 255)
    ImageDraw.Draw(img).multiline_text((-box[0], -box[1]), d.text, fill=0, **opts)
    return img.point(lambda v: 255 if v >= 128 else 0).convert("1")


def flatten(img):
    img = ImageOps.exif_transpose(img).convert("RGBA")
    white = Image.new("RGBA", img.size, "white")
    white.alpha_composite(img)
    return white.convert("L")


def tune(img, d):
    if d.invert:
        img = ImageOps.invert(img)
    return ImageEnhance.Contrast(ImageEnhance.Brightness(img).enhance(d.brightness)).enhance(d.contrast)


def black_white(img, source, d):
    """img is the resized source."""
    grey, tones = np.asarray(img), np.asarray(source)
    # Drawings and scanned text are sharper without shading.
    shade = d.dither and ((tones > 40) & (tones < 215)).mean() > 0.1
    white = atkinson(grey, d.threshold) if shade else grey >= d.threshold
    return Image.fromarray((white * 255).astype("uint8"))


def scaled(img, width, height):
    scale = min(height / img.height, width / img.width)
    return img.resize((max(1, round(img.width * scale)), max(1, round(img.height * scale))),
                      Image.Resampling.LANCZOS)


def beside_code(d, code, rest, first, height, max_width):
    """The code and what stood beside it, each as large as possible and centred. None if there is no room."""
    grid, dots, note, warning = codes.fit(code, min(height, max_width))
    if warning:
        return None
    square = codes.draw(grid, dots)
    gap = 4 * dots
    room = max_width - square.width - gap
    if room < 3 * DOTS:
        return None
    art = black_white(scaled(tune(rest, d), room, height - DOTS), rest, d)
    out = Image.new("L", (square.width + gap + art.width, height), 255)
    out.paste(art, (0 if first else square.width + gap, (height - art.height) // 2))
    out.paste(square, (art.width + gap if first else 0, (height - square.height) // 2))
    return out.convert("1"), dots, note


def picture(d, height, max_width, exact, may_turn):
    """Returns the picture, the codes in it, dots per code square, a note and a warning."""
    img = flatten(d.image)
    found = codes.find(img)
    if len(found) == 1 and codes.alone(img, found[0]):
        grid, dots, note, warning = codes.fit(found[0], min(height, max_width))
        if dots:
            return codes.draw(grid, dots).convert("1"), found, dots, note, warning
    elif len(found) == 1 and d.enlarge and d.fit == "fit" and d.rotate == AUTO:
        parts = codes.split(img, found[0])
        if parts and (made := beside_code(d, found[0], *parts, height, max_width)):
            return made[0], found, made[1], made[2], ""
    if d.crop:
        box = ImageChops.difference(img, Image.new("L", img.size, 255)).point(lambda v: 255 * (v > 16)).getbbox()
        if box:
            img = img.crop(box)
    turn = d.rotate
    if turn == AUTO:
        upright = min(height / img.height, max_width / img.width)
        sideways = min(height / img.width, max_width / img.height)
        turn = 90 if may_turn and sideways > upright * 1.05 else 0
    if turn:
        img = img.rotate(-turn, expand=True, fillcolor=255)
    if found:
        found = codes.find(img) or found      # where they are after cropping and turning
    source = img
    img = tune(img, d)
    if exact and d.fit == "stretch":
        img = img.resize((max_width, height), Image.Resampling.LANCZOS)
    elif exact and d.fit == "fill":
        img = ImageOps.fit(img, (max_width, height), Image.Resampling.LANCZOS)
    else:
        img = scaled(img, max_width, height)
    out = black_white(img, source, d)
    notes, warnings, least = [], [], 0
    if exact and d.fit in ("fill", "stretch"):
        if found:
            warnings.append('This image contains a code. Use the "fit" size so that it stays readable.')
        return out.convert("1"), found, least, "", " ".join(warnings)
    scale = img.width / source.width
    for code in found:
        # Codes have a blank margin of their own, so growing by one square on each side is safe.
        squares = max(code.grid.size)
        grid, dots, note, warning = codes.fit(code, min(code.size * scale * (1 + 2 / squares), *out.size))
        if dots:
            ImageDraw.Draw(out).polygon(code.outline(scale, 1), fill=255)
            x, y = code.corners.mean(axis=0) * scale
            x = min(max(0, round(x - grid.width * dots / 2)), out.width - grid.width * dots)
            y = min(max(0, round(y - grid.height * dots / 2)), out.height - grid.height * dots)
            out.paste(codes.draw(grid, dots), (x, y))
        least = max(least, dots)
        notes += [note] * bool(note)
        warnings += [warning] * bool(warning)
    return out.convert("1"), found, least, ", ".join(notes), " ".join(warnings)


def render(d, label):
    """Returns a mode "1" image. Its info holds "note" and "warning", both about codes."""
    height = round(label.height * DOTS)
    fixed = label.length or d.length
    width = round(fixed * DOTS) if fixed else MAX_LENGTH
    if width > MAX_LENGTH:
        raise ValueError("The label is longer than 300 mm.")
    gap = DOTS
    has_text = bool(d.text.strip())
    if d.image is not None and not label.gap:
        height = HEAD       # tape is wider than the head, so pictures can use all of it
    parts, found, note, warning = [], [], "", ""
    if d.image is not None:
        room = width if not has_text else width // 2 if fixed else width
        img, found, dots, note, warning = picture(d, height, room, exact=bool(fixed) and not has_text,
                                                  may_turn=not has_text)
        parts.append(img)
        gap = max(gap, 4 * dots)       # codes need a blank margin of four squares
    if has_text:
        room = width - (parts[0].width + gap if parts else 0)
        text = text_image(d, height, room)
        parts = parts + [text] if d.image_side == "left" else [text] + parts
    if not parts:
        raise ValueError("Add some text or an image first.")
    used = sum(p.width for p in parts) + gap * (len(parts) - 1)
    out = Image.new("1", (width if fixed else used, height), 1)
    x = {"left": 0, "center": (out.width - used) // 2, "right": out.width - used}[d.align]
    for p in parts:
        out.paste(p, (x, (height - p.height) // 2))
        x += p.width + gap
    if found and not warning and not codes.readable(out, found):
        warning = "The code in this image could not be read back from the finished label."
    out.info.update(note=note, warning=warning)
    return out


def ruler():
    """Full-head test pattern, 40 x 12 mm: border, 5 mm ticks on top, an F to show mirroring."""
    img = Image.new("1", (40 * DOTS, 12 * DOTS), 1)
    dr = ImageDraw.Draw(img)
    dr.rectangle((0, 0, img.width - 1, img.height - 1), outline=0)
    dr.rectangle((4, 4, img.width - 5, img.height - 5), outline=0)
    for mm in range(0, 40, 5):
        dr.line((mm * DOTS, 0, mm * DOTS, 24 if mm % 10 == 0 else 14), fill=0)
    font = load_font("", True, False, 40)
    dr.text((30, 34), "F  TOP X1", font=font, fill=0)
    return img
