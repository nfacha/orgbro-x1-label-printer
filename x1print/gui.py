"""The window: design on the left, exact preview below, print."""
import ctypes
import queue
import sys
import threading
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

from PIL import Image, ImageGrab, ImageOps, ImageTk

from . import job, render, settings
from .labels import BY_NAME, LABELS
from .transport import Printer


class App(ttk.Frame):
    def __init__(self, root):
        super().__init__(root, padding=12)
        self.root, self.saved = root, settings.load()
        self.images = []      # [(name, image)]
        self.bitmap = self.timer = None
        self.results = queue.Queue()
        self.v = {}
        self.columnconfigure(0, weight=1)
        self.columnconfigure(1, weight=1)
        self.build_text()
        self.build_image()
        self.build_print()
        self.canvas = tk.Canvas(self, height=self.winfo_pixels("6c"), bg="#d9d9d9", highlightthickness=0)
        self.canvas.grid(row=2, column=0, columnspan=2, sticky="nsew", pady=8)
        self.canvas.bind("<Configure>", lambda _: self.draw())
        self.rowconfigure(2, weight=1)
        self.message = ttk.Label(self, text="")
        self.message.grid(row=3, column=0, columnspan=2, sticky="w")
        self.refresh()
        self.poll()

    def var(self, name, value):
        kind = {bool: tk.BooleanVar, int: tk.IntVar, float: tk.DoubleVar}.get(type(value), tk.StringVar)
        self.v[name] = kind(value=value)
        self.v[name].trace_add("write", lambda *_: self.later())
        return self.v[name]

    def choice(self, parent, label, name, value, values, row, width=22):
        ttk.Label(parent, text=label).grid(row=row, column=0, sticky="w", pady=2)
        box = ttk.Combobox(parent, textvariable=self.var(name, value), values=values, state="readonly", width=width)
        box.grid(row=row, column=1, sticky="w")
        return box

    def build_text(self):
        f = ttk.LabelFrame(self, text="Text", padding=8)
        f.grid(row=0, column=0, sticky="nsew", padx=(0, 8))
        self.text = tk.Text(f, height=4, width=36, undo=True, font="TkTextFont")
        self.text.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 6))
        self.text.bind("<<Modified>>", self.typed)
        default = render.default_font()
        names = render.families()
        font = self.saved["font"] if self.saved["font"] in names else default
        self.choice(f, "Font", "font", font, names, 1, 28)
        self.choice(f, "Align", "align", "center", ["left", "center", "right"], 2)
        ttk.Label(f, text="Size, mm (0 = fill)").grid(row=3, column=0, sticky="w", padx=(0, 8))
        ttk.Spinbox(f, textvariable=self.var("size", "0"), from_=0, to=12, increment=0.5, width=6).grid(
            row=3, column=1, sticky="w")
        row = ttk.Frame(f)
        row.grid(row=4, column=0, columnspan=2, sticky="w", pady=4)
        ttk.Checkbutton(row, text="Bold", variable=self.var("bold", False)).pack(side="left")
        ttk.Checkbutton(row, text="Italic", variable=self.var("italic", False)).pack(side="left", padx=8)

    def build_image(self):
        f = ttk.LabelFrame(self, text="Images (one label each)", padding=8)
        f.grid(row=0, column=1, sticky="nsew")
        row = ttk.Frame(f)
        row.grid(row=0, column=0, columnspan=2, sticky="w", pady=(0, 6))
        for label, command in (("Add...", self.open_images), ("Paste", self.paste_image),
                               ("Remove", self.remove_image), ("Clear", self.clear_images)):
            ttk.Button(row, text=label, command=command).pack(side="left", padx=(0, 4))
        side = ttk.Frame(f)
        side.grid(row=0, column=2, rowspan=9, sticky="nsew", padx=(10, 0))
        f.columnconfigure(2, weight=1)
        self.list = tk.Listbox(side, width=24, height=8, exportselection=False)
        bar = ttk.Scrollbar(side, command=self.list.yview)
        self.list.config(yscrollcommand=bar.set)
        bar.pack(side="right", fill="y")
        self.list.pack(side="left", fill="both", expand=True)
        self.list.bind("<<ListboxSelect>>", lambda _: self.refresh())
        self.choice(f, "Side of the text", "image_side", "left", ["left", "right"], 1, 10)
        self.choice(f, "Size on die-cut labels", "fit", "fit", ["fit", "fill", "stretch"], 2, 10)
        self.choice(f, "Rotate", "rotate", "auto", ["auto", "0", "90", "180", "270"], 3, 10)
        for i, (label, name, value, low, high) in enumerate((
                ("Threshold", "threshold", 128.0, 1, 255), ("Brightness", "brightness", 1.0, 0.2, 3),
                ("Contrast", "contrast", 1.0, 0.2, 3))):
            ttk.Label(f, text=label).grid(row=4 + i, column=0, sticky="w")
            ttk.Scale(f, variable=self.var(name, value), from_=low, to=high, length=self.winfo_pixels("4c")).grid(
                row=4 + i, column=1, sticky="w")
        row = ttk.Frame(f)
        row.grid(row=7, column=0, columnspan=2, sticky="w", pady=4)
        for label, name, value in (("Photo shading", "dither", True), ("Invert", "invert", False),
                                   ("Crop margins", "crop", True)):
            ttk.Checkbutton(row, text=label, variable=self.var(name, value)).pack(side="left", padx=(0, 8))
        ttk.Checkbutton(f, text="Enlarge text beside QR codes", variable=self.var("enlarge", True)).grid(
            row=8, column=0, columnspan=2, sticky="w")

    def build_print(self):
        f = ttk.LabelFrame(self, text="Print", padding=8)
        f.grid(row=1, column=0, columnspan=2, sticky="ew", pady=(8, 0))

        def add(label, make):
            ttk.Label(f, text=label).pack(side="left", padx=(0, 4))
            make.pack(side="left", padx=(0, 12))
        label = self.saved["label"] if self.saved["label"] in BY_NAME else LABELS[0].name
        density = self.saved["density"] if self.saved["density"] in job.DENSITIES else "medium"
        add("Label", ttk.Combobox(f, textvariable=self.var("label", label), values=list(BY_NAME),
                                  state="readonly", width=17))
        self.length = ttk.Spinbox(f, textvariable=self.var("length", "0"), from_=0, to=300, increment=5, width=5)
        add("Length, mm (0 = auto)", self.length)
        add("Darkness", ttk.Combobox(f, textvariable=self.var("density", density), values=list(job.DENSITIES),
                                     state="readonly", width=8))
        add("Shift, dots", ttk.Spinbox(f, textvariable=self.var("shift", str(self.saved["shift"])),
                                       from_=-4, to=4, width=4))
        add("Copies", ttk.Spinbox(f, textvariable=self.var("copies", "1"), from_=1, to=50, width=4))
        self.print_button = ttk.Button(f, text="Print", command=self.print)
        self.print_button.pack(side="right")
        self.status_button = ttk.Button(f, text="Check printer", command=self.check)
        self.status_button.pack(side="right", padx=4)

    def typed(self, _):
        if self.text.edit_modified():
            self.text.edit_modified(False)
            self.later()

    def later(self):
        if self.timer:
            self.after_cancel(self.timer)
        self.timer = self.after(200, self.refresh)

    def number(self, name, low, high, kind=float):
        try:
            value = kind(self.v[name].get())
        except (ValueError, tk.TclError):
            raise ValueError(f"{name.capitalize()} must be a number.") from None
        if not low <= value <= high:
            raise ValueError(f"{name.capitalize()} must be from {low} to {high}.")
        return value

    def render(self, image):
        g = {k: v.get() for k, v in self.v.items() if k not in ("size", "length", "shift", "copies")}
        label = BY_NAME[g["label"]]
        turn = render.AUTO if g["rotate"] == "auto" else int(g["rotate"])
        return render.render(render.Design(
            self.text.get("1.0", "end-1c"), g["font"], self.number("size", 0, 12), g["bold"], g["italic"],
            g["align"], image, g["image_side"], g["fit"], turn, g["invert"], g["crop"], g["enlarge"], g["dither"],
            round(g["threshold"]), g["brightness"], g["contrast"],
            0 if label.gap else self.number("length", 0, 300)), label)

    def refresh(self):
        self.timer = None
        self.length.state(["disabled" if BY_NAME[self.v["label"].get()].gap else "!disabled"])
        n = len(self.images)
        self.print_button.config(text=f"Print {n} images" if n > 1 else "Print")
        try:
            at = (self.list.curselection() or (0,))[0]
            self.bitmap = self.render(self.images[at][1] if n else None)
            text = f"{self.bitmap.width / 8:g} x {self.bitmap.height / 8:g} mm"
            text = f"Image {at + 1} of {n}, {text}" if n > 1 else text
            info = self.bitmap.info
            self.say(". ".join(t for t in (text, info["note"], info["warning"]) if t))
        except (ValueError, OSError) as e:
            self.bitmap = None
            self.say(str(e))
        self.draw()

    def draw(self):
        c = self.canvas
        c.delete("all")
        if not self.bitmap:
            return
        w, h = self.bitmap.size
        scale = min((c.winfo_width() - 20) / w, (c.winfo_height() - 20) / h, 4)
        if scale <= 0:
            return
        size = max(1, int(w * scale)), max(1, int(h * scale))
        how = Image.Resampling.NEAREST if scale >= 1 else Image.Resampling.BOX
        self.shown = ImageTk.PhotoImage(self.bitmap.convert("L").resize(size, how))
        c.create_image(c.winfo_width() // 2, c.winfo_height() // 2, image=self.shown)

    def say(self, text):
        self.message.config(text=text)

    def select(self, at):
        self.list.selection_clear(0, "end")
        if self.images:
            at = min(at, len(self.images) - 1)
            self.list.selection_set(at)
            self.list.see(at)
        self.refresh()

    def add_images(self, items):
        first = len(self.images)
        for name, img in items:
            img = ImageOps.exif_transpose(img)
            img.thumbnail((3000, 3000))      # far more than the printer can show
            self.images.append((name, img))
            self.list.insert("end", name)
        if len(self.images) > first:
            self.select(first)

    def remove_image(self):
        if chosen := self.list.curselection():
            self.list.delete(chosen[0])
            del self.images[chosen[0]]
            self.select(chosen[0])

    def clear_images(self):
        self.list.delete(0, "end")
        self.images.clear()
        self.refresh()

    def open_images(self):
        self.load_images(filedialog.askopenfilenames(filetypes=[
            ("Images", "*.png *.jpg *.jpeg *.bmp *.gif *.webp *.tif *.tiff"), ("All files", "*.*")]))

    def load_images(self, paths):
        good, bad = [], []
        for path in paths:
            try:
                img = Image.open(path)
                img.load()
                good.append((Path(path).name, img))
            except (OSError, Image.DecompressionBombError):
                bad.append(Path(path).name)
        self.add_images(good)
        if bad:
            messagebox.showerror("X1 Print", "Could not open:\n" + "\n".join(bad))

    def paste_image(self):
        try:
            got = ImageGrab.grabclipboard()
        except (NotImplementedError, OSError):
            return messagebox.showerror("X1 Print", "Pasting images on Linux needs wl-clipboard or xclip.")
        if isinstance(got, list) and got:
            self.load_images(got)
        elif isinstance(got, Image.Image):
            self.add_images([("Pasted image", got)])
        else:
            messagebox.showinfo("X1 Print", "There is no image on the clipboard.")

    def work(self, message, task):
        for b in (self.print_button, self.status_button):
            b.state(["disabled"])
        self.say(message)

        def run():
            try:
                self.results.put((True, task()))
            except Exception as e:  # shown to the user
                self.results.put((False, str(e)))
        threading.Thread(target=run, daemon=True).start()

    def poll(self):
        try:
            ok, text = self.results.get_nowait()
        except queue.Empty:
            pass
        else:
            for b in (self.print_button, self.status_button):
                b.state(["!disabled"])
            self.say(text)
            if not ok:
                messagebox.showerror("X1 Print", text)
        self.after(100, self.poll)

    def check(self):
        def task():
            with Printer() as p:
                return p.status().summary()
        self.work("Connecting...", task)

    def print(self):
        self.refresh()
        try:
            pages = [self.render(img) for _, img in self.images or [(None, None)]]
            shift, copies = self.number("shift", -4, 4, int), self.number("copies", 1, 50, int)
        except (ValueError, OSError) as e:
            return messagebox.showerror("X1 Print", str(e))
        bad = [f"{i}: {p.info['warning']}" for i, p in enumerate(pages, 1) if p.info["warning"]]
        if bad and not messagebox.askyesno("X1 Print", "\n".join(bad) + "\n\nPrint anyway?", icon="warning"):
            return
        g = {k: self.v[k].get() for k in ("label", "font", "density")}
        settings.save(g | {"shift": shift})
        commands = job.build(pages, BY_NAME[g["label"]], g["density"], copies, shift)

        def task():
            with Printer() as p:
                return "Printed. " + p.print_job(commands, 30 + 20 * copies * len(pages)).summary()
        self.work("Printing...", task)


def window():
    if sys.platform == "win32":
        ctypes.windll.shcore.SetProcessDpiAwareness(1)   # sharp on scaled displays
    root = tk.Tk()
    root.title("X1 Print")
    app = App(root)
    app.pack(fill="both", expand=True)
    root.update_idletasks()
    root.minsize(root.winfo_reqwidth(), root.winfo_reqheight())
    return root, app


def run():
    window()[0].mainloop()
