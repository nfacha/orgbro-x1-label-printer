import os
import time
import tkinter as tk
import unittest
from unittest import mock

from PIL import Image, ImageGrab

from x1print import gui
from x1print.protocol import Status


class FakePrinter:
    jobs = []

    def __enter__(self):
        return self

    def __exit__(self, *_):
        pass

    def print_job(self, commands, timeout):
        self.jobs.append(commands)
        return Status(False, False, False, False, False, False, 80)


class Window(unittest.TestCase):
    def setUp(self):
        for p in (mock.patch.object(gui, "Printer", FakePrinter), mock.patch.object(gui.settings, "save"),
                  mock.patch.object(gui.settings, "load", lambda: dict(gui.settings.DEFAULTS))):
            p.start()
            self.addCleanup(p.stop)
        try:
            self.root, self.app = gui.window()
        except tk.TclError as e:
            if os.environ.get("CI"):
                raise
            self.skipTest(f"no display: {e}")
        self.addCleanup(self.root.destroy)

    def pump(self, seconds=0.6):
        end = time.monotonic() + seconds
        while time.monotonic() < end:
            self.root.update()
            time.sleep(0.01)

    def test_design_and_print(self):
        app = self.app
        app.text.insert("1.0", "Tools\nBox 3")
        grey = Image.linear_gradient("L")
        app.add_images([("one", grey), ("two", grey), ("three", grey)])
        app.remove_image()
        self.pump()
        self.assertEqual([n for n, _ in app.images], ["two", "three"])
        self.assertEqual(app.print_button.cget("text"), "Print 2 images")
        app.print()
        self.pump()
        self.assertEqual(app.message.cget("text"), "Printed. Ready, battery 80%")
        self.assertEqual(len(FakePrinter.jobs), 1)
        app.v["size"].set("abc")
        self.pump()
        self.assertIn("must be a number", app.message.cget("text"))
        app.v["size"].set("0")
        app.v["label"].set("14 x 40")
        self.pump()
        self.assertEqual(app.bitmap.size, (280, 88))
        if path := os.environ.get("X1PRINT_SCREENSHOT"):
            self.screenshot(path)

    def screenshot(self, path):
        """Used to refresh docs/window.png."""
        from test_x1print import Codes
        self.app.text.delete("1.0", "end")
        self.app.clear_images()
        self.app.v["label"].set("15 mm continuous")
        self.app.add_images([("shelf-3.png", Codes().label_image()), ("shelf-4.png", Codes().label_image())])
        self.root.attributes("-topmost", True)
        self.root.geometry("+30+30")
        self.pump(1)
        x, y = self.root.winfo_rootx(), self.root.winfo_rooty()
        ImageGrab.grab((x, y, x + self.root.winfo_width(), y + self.root.winfo_height())).save(path)


if __name__ == "__main__":
    unittest.main()
