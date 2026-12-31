"""Build the release archive for this system into dist/. Needs PyInstaller."""
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "dist"
WINDOWS = sys.platform == "win32"


def freeze(script, name, *extra):
    subprocess.run([sys.executable, "-m", "PyInstaller", "--noconfirm", "--clean", "--onefile", "--name", name,
                    "--paths", str(ROOT), "--distpath", str(OUT / "x1print"), "--workpath", str(ROOT / "build"),
                    "--specpath", str(ROOT / "build"), *extra, str(ROOT / "packaging" / script)], check=True)


def main():
    shutil.rmtree(OUT, ignore_errors=True)
    if WINDOWS:
        freeze("window.py", "X1 Print", "--windowed")
        freeze("cli.py", "x1print", "--console")
    else:
        freeze("cli.py", "x1print")
    for name in ("LICENSE", "README.md", "THIRD-PARTY.md"):
        shutil.copy(ROOT / name, OUT / "x1print")
    shutil.copytree(ROOT / "docs", OUT / "x1print" / "docs")
    name, kind = ("x1print-windows-x64", "zip") if WINDOWS else ("x1print-linux-x86_64", "gztar")
    print(shutil.make_archive(str(OUT / name), kind, OUT, "x1print"))


if __name__ == "__main__":
    main()
