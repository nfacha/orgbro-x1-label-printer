# x1print

Print text, images and QR codes to an **ORGBRO X1** Bluetooth label printer from Windows or Linux, without the phone app.

![The window with two QR labels loaded](docs/window.png)

- Text in any installed font, sized to fill the label
- Several images in one go, one label each
- Photos with dithering; drawings and text stay sharp
- QR, Micro QR, Data Matrix and Aztec codes are redrawn dot-exact and read back before printing
- 15 mm continuous tape and the common die-cut label sizes
- A window and a command line

This is an unofficial project. It is not connected to ORGBRO or to the makers of the XeasyLabel app.

## Install

Download the archive for your system from the **Releases** page and unpack it.

| System | Start the window | Command line |
|---|---|---|
| Windows 10/11, 64-bit | `X1 Print.exe` | `x1print.exe` |
| Linux, x86-64 | `./x1print` | `./x1print` with a command |

The Windows programs are not signed, so SmartScreen may warn about them. Each release has a `SHA256SUMS.txt` to check
your download against.

The Linux build is made on Ubuntu 24.04 and needs an equally recent system (glibc 2.39), `bluez` and `fontconfig`.
On older systems, run it from source.

### From source

Needs Python 3.10 or newer with Tk and Bluetooth sockets. The python.org installer for Windows and the `python3` and
`python3-tk` packages of Debian and Ubuntu have both.

```
python -m venv .venv
.venv/bin/pip install .          # Windows: .venv\Scripts\pip install .
.venv/bin/x1print                # Windows: .venv\Scripts\x1print
```

## First print

1. Turn the printer on and close the phone app. The printer talks to one device at a time.
2. Pair **X1** in your system's Bluetooth settings.
3. Start the window and press **Check printer**. It should say "Ready".
4. Type some text and press **Print**.

## Documentation

- [Using the window](docs/app.md)
- [Command line](docs/cli.md)
- [Bluetooth protocol](docs/protocol.md)

## What has been tested

| | Status |
|---|---|
| X1 with 15 mm continuous tape, from Windows 11 | Printed on a real printer |
| Die-cut labels | Commands match a published capture of the phone app; not printed yet |
| Linux | Automated tests only; not tried with a real printer yet |

Reports for other labels and systems are welcome.

## Development

```
python -m pip install -r requirements.txt
python -m unittest discover -s tests
```

No printer is needed for the tests. `python packaging/build.py` makes the release archive for your system and needs
PyInstaller. GitHub Actions tests and builds every push for Windows and Linux.

To publish a release, set `__version__` in `x1print/__init__.py`, commit, then push a matching tag such as `v0.1.0`.

## Licence

[GPL-3.0](LICENSE). Libraries included in the downloads have their own licences, see [THIRD-PARTY.md](THIRD-PARTY.md).
