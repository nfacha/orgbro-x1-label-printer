"""Small settings file in the user's home folder."""
import json
from pathlib import Path

FILE = Path.home() / ".x1print.json"
DEFAULTS = {"shift": 0, "label": "15 mm continuous", "font": "", "density": "medium"}


def load():
    try:
        saved = json.loads(FILE.read_text("utf-8"))
        return DEFAULTS | {k: v for k, v in saved.items() if k in DEFAULTS and type(v) is type(DEFAULTS[k])}
    except (OSError, ValueError, AttributeError):
        return dict(DEFAULTS)


def save(values):
    FILE.write_text(json.dumps(values, indent=2), "utf-8")
