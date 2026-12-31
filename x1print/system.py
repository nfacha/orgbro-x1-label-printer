"""The parts that differ between Windows and Linux: paired printers and installed fonts."""
import os
import subprocess
import sys

WINDOWS = sys.platform == "win32"
NAMES = ("X1", "AP6")      # Bluetooth names the X1 uses
STYLES = (" Bold", " Italic", " Light", " Semibold", " Semilight", " Black", " Oblique")

if WINDOWS:
    import winreg


def run(*command):
    """Output of a system program, or "" if it is missing or fails."""
    env = dict(os.environ)
    if getattr(sys, "frozen", False):      # do not hand our bundled libraries to system programs
        env.pop("LD_LIBRARY_PATH", None)
        if "LD_LIBRARY_PATH_ORIG" in env:
            env["LD_LIBRARY_PATH"] = env["LD_LIBRARY_PATH_ORIG"]
    try:
        return subprocess.run(command, capture_output=True, text=True, timeout=10, env=env, check=True).stdout
    except (OSError, subprocess.SubprocessError):
        return ""


def parse_bluetoothctl(text):
    """Lines look like: Device AA:BB:CC:DD:EE:FF Name"""
    rows = (line.split(" ", 2) for line in text.splitlines())
    return [(r[2].strip(), r[1].upper()) for r in rows if len(r) == 3 and r[0] == "Device"]


def paired_devices():
    """[(name, address)] of every paired Bluetooth device."""
    if not WINDOWS:
        return parse_bluetoothctl(run("bluetoothctl", "devices", "Paired") or run("bluetoothctl", "paired-devices"))
    found = []
    try:
        root = winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE,
                              r"SYSTEM\CurrentControlSet\Services\BTHPORT\Parameters\Devices")
    except OSError:
        return found
    with root:
        for i in range(winreg.QueryInfoKey(root)[0]):
            addr = winreg.EnumKey(root, i)
            with winreg.OpenKey(root, addr) as key:
                try:
                    name = bytes(winreg.QueryValueEx(key, "Name")[0])
                except OSError:
                    continue
            found.append((name.split(b"\0")[0].decode("utf-8", "replace"),
                          ":".join(addr[j:j + 2] for j in range(0, 12, 2)).upper()))
    return found


def paired_printers():
    return [(name, addr) for name, addr in paired_devices() if name.upper().startswith(NAMES)]


def parse_fc_list(text):
    found = {}
    for line in text.splitlines():
        family, style, path, index = line.split("|")
        if not path.lower().endswith((".ttf", ".otf", ".ttc")):
            continue
        name = family.split(",")[0]
        for word in style.split(",")[0].split():
            if word not in ("Regular", "Book", "Roman", "Normal"):
                name += " " + word
        found.setdefault(name, (path, int(index) & 0xFFFF))
    return found


def installed_fonts():
    """{name: (file, index in the file)}"""
    if not WINDOWS:
        return parse_fc_list(run("fc-list", "--format", "%{family}|%{style}|%{file}|%{index}\n"))
    found = {}
    for hive in (winreg.HKEY_LOCAL_MACHINE, winreg.HKEY_CURRENT_USER):
        try:
            key = winreg.OpenKey(hive, r"SOFTWARE\Microsoft\Windows NT\CurrentVersion\Fonts")
        except OSError:
            continue
        with key:
            for i in range(winreg.QueryInfoKey(key)[1]):
                name, path, _ = winreg.EnumValue(key, i)
                if not str(path).lower().endswith((".ttf", ".otf", ".ttc")):
                    continue
                if not os.path.isabs(path):
                    path = os.path.join(os.environ["WINDIR"], "Fonts", path)
                for index, part in enumerate(name.rsplit(" (", 1)[0].split(" & ")):
                    found[part.strip()] = (path, index if path.lower().endswith(".ttc") else 0)
    return found
