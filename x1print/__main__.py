"""Command line. Without arguments it opens the window."""
import argparse
import sys
from pathlib import Path

from PIL import Image

from . import __version__, job, render, settings
from .labels import BY_NAME, LABELS
from .system import paired_printers
from .transport import Printer, PrinterError


def main():
    if len(sys.argv) == 1:
        from .gui import run
        return run()
    p = argparse.ArgumentParser(prog="x1print", description="Print to an ORGBRO X1 label printer.")
    p.add_argument("--version", action="version", version=__version__)
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("gui", help="open the window")
    sub.add_parser("status", help="show the printer status, prints nothing")
    sub.add_parser("fonts", help="list the fonts you can use")
    r = sub.add_parser("ruler", help="print a test pattern")
    q = sub.add_parser("print", help="print text and/or an image")
    q.add_argument("--text", default="", help=r"use \n for a new line")
    q.add_argument("--image", nargs="+", default=[], help="one label is printed per image")
    q.add_argument("--label", default=LABELS[0].name, choices=list(BY_NAME))
    q.add_argument("--length", type=float, default=0, help="mm, continuous tape only; default automatic")
    q.add_argument("--font", default="", help="see: x1print fonts")
    q.add_argument("--size", type=float, default=0, help="text size in mm; default fills the label")
    q.add_argument("--bold", action="store_true")
    q.add_argument("--italic", action="store_true")
    q.add_argument("--align", default="center", choices=["left", "center", "right"])
    q.add_argument("--image-side", default="left", choices=["left", "right"])
    q.add_argument("--fit", default="fit", choices=["fit", "fill", "stretch"])
    q.add_argument("--rotate", default="auto", choices=["auto", "0", "90", "180", "270"])
    q.add_argument("--invert", action="store_true")
    q.add_argument("--no-crop", action="store_true", help="keep empty margins around the image")
    q.add_argument("--keep-layout", action="store_true", help="do not enlarge text beside a QR code")
    q.add_argument("--no-dither", action="store_true")
    q.add_argument("--threshold", type=int, default=128)
    q.add_argument("--brightness", type=float, default=1)
    q.add_argument("--contrast", type=float, default=1)
    q.add_argument("--copies", type=int, default=1)
    for s in (q, r):
        s.add_argument("--density", default="medium", choices=list(job.DENSITIES))
        s.add_argument("--preview", metavar="PNG", help="save a picture instead of printing")
    a = p.parse_args()
    try:
        if a.cmd == "gui":
            from .gui import run
            return run()
        if a.cmd == "fonts":
            return print("\n".join(render.families()))
        if a.cmd == "status":
            print("Paired:", ", ".join(f"{n} {m}" for n, m in paired_printers()) or "none")
            with Printer() as printer:
                print(printer.status().summary())
            return
        if a.cmd == "ruler":
            label, images, copies, shift = LABELS[0], [render.ruler()], 1, 0
        else:
            label, copies, shift = BY_NAME[a.label], a.copies, settings.load()["shift"]
            turn = render.AUTO if a.rotate == "auto" else int(a.rotate)
            images = [render.render(render.Design(
                a.text.replace("\\n", "\n"), a.font, a.size, a.bold, a.italic, a.align,
                Image.open(path) if path else None, a.image_side, a.fit, turn, a.invert, not a.no_crop,
                not a.keep_layout, not a.no_dither, a.threshold, a.brightness, a.contrast, 0 if label.gap else a.length), label)
                for path in a.image or [None]]
        for n, img in enumerate(images, 1):
            for key in ("note", "warning"):
                if img.info.get(key):
                    print(f"Image {n}, {key}: {img.info[key]}")
        if a.preview:
            for n, img in enumerate(images, 1):
                path = Path(a.preview)
                if len(images) > 1:
                    path = path.with_stem(f"{path.stem}-{n}")
                img.save(path)
                print("Saved", path, f"({img.width / 8:g} x {img.height / 8:g} mm)")
            return
        with Printer() as printer:
            print("Done.", printer.print_job(job.build(images, label, a.density, copies, shift),
                                             30 + 20 * copies * len(images)).summary())
    except (PrinterError, ValueError, OSError) as e:
        sys.exit(f"Error: {e}")


if __name__ == "__main__":
    main()
