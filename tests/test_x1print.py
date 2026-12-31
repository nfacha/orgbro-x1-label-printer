import socket
import threading
import time
import unittest

import numpy as np
import zxingcpp
from PIL import Image, ImageDraw

from x1print import codes, job, protocol, render, system
from x1print.transport import Printer, PrinterError
from x1print.labels import BY_NAME, HEAD, LABELS

TAPE = LABELS[0]


class Protocol(unittest.TestCase):
    REPLY = bytes.fromhex("64ff010800ef070330090332492f5a34129b")   # real answer from the X1

    def test_packet(self):
        b = protocol.PacketBuilder()
        self.assertEqual(b(0x10).hex(), "6410000000000000009b")
        self.assertEqual(b(0x0A, b"\x19").hex(), "640a01010019000000009b")
        for _ in range(62):
            b(0x10)
        self.assertEqual(b(0x10)[2], 0)

    def test_dangerous_commands_refused(self):
        for cmd in (0x0B, 0x0C, 0x0D, 0x22, 0x31):
            with self.assertRaises(ValueError):
                protocol.PacketBuilder()(cmd)

    def test_real_reply(self):
        self.assertEqual(int.from_bytes(self.REPLY[-5:-1], "little"), protocol.checksum(self.REPLY))
        frames, rest = protocol.split_frames(b"\x00" + self.REPLY + self.REPLY[:7])
        self.assertEqual((len(frames), rest), (1, self.REPLY[:7]))
        s = protocol.Status.parse(frames[0][1])
        self.assertEqual((s.battery, s.problem(), s.printing), (73, None, False))


class System(unittest.TestCase):
    def test_bluetoothctl(self):
        text = "Device AA:BB:CC:00:11:22 X1\nDevice 01:02:03:04:05:06 My Headphones\nnoise\n"
        self.assertEqual(system.parse_bluetoothctl(text),
                         [("X1", "AA:BB:CC:00:11:22"), ("My Headphones", "01:02:03:04:05:06")])

    def test_fc_list(self):
        text = "Noto Sans,Noto|Bold,Fett|/f/a.ttf|0\nNoto Sans|Regular|/f/b.ttc|65538\nOld|Regular|/f/c.pcf|0\n"
        self.assertEqual(system.parse_fc_list(text), {"Noto Sans Bold": ("/f/a.ttf", 0), "Noto Sans": ("/f/b.ttc", 2)})

    def test_fonts_installed(self):
        self.assertIn(render.default_font(), render.families())


class Connection(unittest.TestCase):
    def run_job(self, silent, flags=0x30, timeout=20):
        """Print to a simulated X1 that ignores everything for `silent` seconds after the job arrives."""
        ours, theirs = socket.socketpair()
        answer = bytearray(Protocol.REPLY)
        busy = [None]

        def x1():
            buf = b""
            try:
                while data := theirs.recv(4096):
                    frames, buf = protocol.split_frames(buf + data)
                    for cmd, _ in frames:
                        if cmd == protocol.FEED:
                            busy[0] = time.monotonic() + silent
                            answer[8] = flags
                        elif cmd == protocol.STATUS and (busy[0] is None or time.monotonic() > busy[0]):
                            theirs.sendall(answer)
            except OSError:
                pass
        threading.Thread(target=x1, daemon=True).start()
        printer = Printer("00:00:00:00:00:00")
        printer.sock = ours
        try:
            return printer.print_job([(protocol.FEED, b"\x08\0")], timeout)
        finally:
            ours.close()
            theirs.close()

    def test_silent_while_printing(self):
        self.assertEqual(self.run_job(silent=5).battery, 73)

    def test_problem_after_silence(self):
        with self.assertRaisesRegex(PrinterError, "out of paper"):
            self.run_job(silent=3, flags=0x38)

    def test_never_confirms(self):
        with self.assertRaisesRegex(PrinterError, "Check the paper"):
            self.run_job(silent=60, timeout=3)


class Job(unittest.TestCase):
    def test_gap_job_matches_capture(self):
        cmds = job.build([Image.new("1", (280, 88), 1)], BY_NAME["14 x 40"])
        self.assertEqual([(c, p.hex()) for c, p in cmds if c],
                         [(0x0A, "19"), (9, "09"), (3, "022003"), (2, "0900"), (3, "012003")])
        self.assertEqual(sum(len(p) for c, p in cmds if not c), 280 * 12)

    def test_copies(self):
        cmds = job.build([Image.new("1", (8, 88), 1)], BY_NAME["14 x 40"], copies=3)
        self.assertEqual([p[0] for c, p in cmds if c == 3], [2, 0, 0, 1])
        cmds = job.build([Image.new("1", (8, 88), 1)], TAPE, copies=3)
        self.assertEqual([p[0] for c, p in cmds if c == 2], [72, 72, 72, 24])

    def test_several_images(self):
        pages = [Image.new("1", (w, 88), 1) for w in (24, 48)]
        cmds = job.build(pages, BY_NAME["14 x 40"], copies=2)
        self.assertEqual([p[0] for c, p in cmds if c == 3], [2, 0, 0, 0, 1])
        self.assertEqual([len(p) for c, p in cmds if c == 0], [288, 288, 288] * 2)

    def test_raster_bits(self):
        img = Image.new("1", (5, HEAD), 1)
        img.putpixel((2, HEAD - 1), 0)          # bottom dot of the third column
        data = job.raster(img)
        self.assertEqual(data, bytes(24) + b"\x80" + bytes(35))


class Render(unittest.TestCase):
    def test_atkinson_keeps_shade(self):
        for grey in (64, 128, 192):
            share = render.atkinson(np.full((88, 200), grey, "uint8")).mean() * 255
            self.assertLess(abs(share - grey), 30)

    def test_all_labels(self):
        photo = Image.linear_gradient("L").convert("RGBA")
        for label in LABELS:
            for d in (render.Design("Hello\nWorld"), render.Design(image=photo, fit="fill"),
                      render.Design("Hi", image=photo, image_side="right")):
                img = render.render(d, label)
                full = d.image is not None and not label.gap
                self.assertEqual(img.height, HEAD if full else round(label.height * 8))
                if label.length:
                    self.assertEqual(img.width, round(label.length * 8))
                job.build([img], label)

    def test_images_print_as_large_as_possible(self):
        black = lambda w, h: render.Design(image=Image.new("L", (w, h), 0))
        self.assertEqual(render.render(black(300, 100), TAPE).size, (288, 96))
        self.assertEqual(render.render(black(100, 300), TAPE).size, (288, 96))    # turned sideways
        framed = Image.new("L", (900, 900), 255)
        framed.paste(0, (300, 400, 600, 500))
        self.assertEqual(render.render(render.Design(image=framed), TAPE).size, (288, 96))
        ink = render.render(black(100, 200), BY_NAME["14 x 40"]).convert("L").point(lambda v: 255 - v).getbbox()
        self.assertEqual((ink[2] - ink[0], ink[3] - ink[1]), (176, 88))

    def test_transparent_is_white(self):
        img = render.render(render.Design(image=Image.new("RGBA", (50, 50), (0, 0, 0, 0))), TAPE)
        self.assertEqual(img.getextrema(), (255, 255))

    def test_errors(self):
        for d in (render.Design(), render.Design("x" * 5000), render.Design("a", font="No Such Font"),
                  render.Design("hello", size=30)):
            with self.assertRaises(ValueError):
                render.render(d, BY_NAME["14 x 22"])


def qr(text, scale=9, level="M"):
    made = zxingcpp.create_barcode(text, zxingcpp.QRCode, ec_level=level)
    return codes.draw(codes.grid_of(made), scale, border=4), made


class Codes(unittest.TestCase):
    def dot_exact(self, img, dots):
        a = np.asarray(img.convert("L"))
        self.assertTrue((a == np.kron(a[::dots, ::dots], np.ones((dots, dots), "uint8"))).all())

    def test_alone(self):
        for text, squares, dots in (("https://ex.pt", 21, 4), ("https://example.com/abc", 25, 3),
                                    ("x" * 60, 33, 2), ("x" * 120, 45, 2)):
            src, _ = qr(text)
            variants = [src, src.rotate(90), src.convert("RGB").resize((397, 397)), Image.eval(src, lambda v: 255 - v)]
            for v in variants:
                img = render.render(render.Design(image=v), TAPE)
                self.assertEqual(img.info["warning"], "")
                img = img.crop(img.convert("L").point(lambda v: 255 - v).getbbox())
                self.assertEqual(img.size, (squares * dots,) * 2)
                self.dot_exact(img, dots)

    def test_all_labels_and_next_to_text(self):
        src, made = qr("https://example.com/abc")
        for label in LABELS:
            for text in ("", "Scan"):
                img = render.render(render.Design(text, image=src), label)
                self.assertEqual(img.info["warning"], "", (label.name, text))

    def test_inside_a_design(self):
        src, _ = qr("https://example.com/abc", 10)
        art = Image.new("L", (900, 330), 255)
        art.paste(src, (0, 0))
        ImageDraw.Draw(art).text((400, 100), "SHOP", font=render.load_font("", True, False, 150), fill=0)
        img = render.render(render.Design(image=art), TAPE)
        self.assertEqual((img.info["warning"], img.info["note"]), ("", "code: 3 dots per square"))

    def label_image(self):
        """A storage label: code on the left, two lines of text at the top right."""
        src, _ = qr("https://box.example/location/" + "a1b2c3d-" * 4, 5)
        art = Image.new("L", (560, src.height), 255)
        art.paste(src, (0, 0))
        dr = ImageDraw.Draw(art)
        dr.text((240, 4), "Shelf 3", font=render.load_font("", True, False, 38), fill=0)
        dr.text((240, 58), "Storage Location", font=render.load_font("", False, False, 32), fill=0)
        return art

    def test_text_beside_code_is_enlarged_and_centred(self):
        art = self.label_image()
        for turn in (0, 90, 180, 270):
            img = render.render(render.Design(image=art.rotate(turn, expand=True)), TAPE)
            self.assertEqual(img.info["warning"], "")
            ink = img.convert("L").point(lambda v: 255 - v)
            self.assertEqual(ink.crop((0, 0, 66, 96)).getbbox(), (0, 15, 66, 81))       # code first, 2 dots
            text = ink.crop((70, 0, img.width, 96)).getbbox()
            self.assertGreaterEqual(text[3] - text[1], 84)
            self.assertLessEqual(abs(text[1] - (96 - text[3])), 2)
        for label in LABELS[1:]:
            self.assertEqual(render.render(render.Design(image=art), label).info["warning"], "", label.name)

    def test_keep_layout(self):
        art = self.label_image()
        kept = render.render(render.Design(image=art, enlarge=False), TAPE)
        self.assertLess(kept.width, render.render(render.Design(image=art), TAPE).width)

    def test_too_fine_is_simplified_or_reported(self):
        img = render.render(render.Design(image=qr("x" * 150, level="H")[0]), TAPE)
        self.assertIn("fewer squares", img.info["note"])
        self.assertEqual(img.info["warning"], "")
        img = render.render(render.Design(image=qr("Xy%" * 200, 6)[0]), TAPE)
        self.assertIn("not scan", img.info["warning"])

    def test_stretch_warns(self):
        d = render.Design(image=Image.new("L", (900, 330), 255), fit="stretch")
        d.image.paste(qr("abc", 10)[0], (0, 0))
        ImageDraw.Draw(d.image).rectangle((500, 50, 800, 250), fill=0)
        self.assertIn("fit", render.render(d, BY_NAME["14 x 40"]).info["warning"])


if __name__ == "__main__":
    unittest.main()
