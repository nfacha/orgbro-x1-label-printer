"""Try the programs that build.py made: command line, drawing with a font, and opening the window."""
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from x1print import __version__  # noqa: E402

FOLDER = ROOT / "dist" / "x1print"
WINDOWS = sys.platform == "win32"
CLI = FOLDER / ("x1print.exe" if WINDOWS else "x1print")
WINDOW = [FOLDER / "X1 Print.exe"] if WINDOWS else [CLI]

version = subprocess.run([CLI, "--version"], capture_output=True, text=True, check=True, timeout=60).stdout.strip()
assert version == __version__, version

with tempfile.TemporaryDirectory() as tmp:
    out = Path(tmp) / "label.png"
    subprocess.run([CLI, "print", "--text", "Hello", "--preview", out], check=True, timeout=60)
    assert out.stat().st_size > 100

window = subprocess.Popen(WINDOW)
try:
    code = window.wait(12)
    sys.exit(f"The window closed by itself with exit code {code}")
except subprocess.TimeoutExpired:
    print("Command line, drawing and window work.")
finally:
    if WINDOWS:     # a one-file program runs as two processes
        subprocess.run(["taskkill", "/F", "/T", "/PID", str(window.pid)], capture_output=True)
    window.terminate()
