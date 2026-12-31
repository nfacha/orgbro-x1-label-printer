"""Label sizes from the app, in mm."""
from dataclasses import dataclass

DOTS = 8          # per mm
HEAD = 96         # dots across the print head


@dataclass(frozen=True)
class Label:
    name: str
    length: float | None   # printable length, None = as long as the content
    height: float          # printable height
    x: float = 0           # blank margin before the printable area
    gap: bool = True       # die-cut label (True) or continuous tape


LABELS = [
    Label("15 mm continuous", None, 11, gap=False),
    Label("12 x 40", 35, 10, 2.5),
    Label("12.5 x 74 cable", 68, 10.5, 3),
    Label("14 x 22", 18, 11, 2),
    Label("14 x 30", 26, 11, 2),
    Label("14 x 40", 35, 11, 2.5),
    Label("14 x 50", 45, 11, 2.5),
    Label("15 x 30", 26, 11, 2),
]
BY_NAME = {l.name: l for l in LABELS}
