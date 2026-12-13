import json
from pathlib import Path

from reportlab.lib.utils import simpleSplit
from reportlab.pdfbase import pdfmetrics as fm
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen.canvas import Canvas

for name in ["Regular", "Bold"]:
    fm.registerFont(
        TTFont(name, "/usr/share/fonts/truetype/lato/Lato-" + name + ".ttf")
    )
notes = [r.strip().split("|") for r in Path("tekst.txt").read_text().splitlines()]
Path("public/notes.js").write_text(
    "const notes=" + json.dumps(notes, ensure_ascii=False)
)
c = Canvas("prezentacja/Scenariusz.pdf", pagesize=(595, 842))
c.setTitle("Kolejka • tekst i wskazówki do próby")


def txt(x, y, t, z=12, color="#191920", f="Regular"):
    c.setFillColor(color)
    c.setFont(f, z)
    c.drawString(x, y, t)


for i in range(0, 12, 3):
    c.setFillColor("#191920")
    c.rect(0, 780, 595, 62, fill=1, stroke=0)
    txt(30, 805, "LockedIn   /    PRÓBA  05:00", 14, "#ffffff", "Bold")
    txt(510, 805, f"{i // 3 + 1}   /   4", 13, "#ffffff")
    y = 745
    for j in range(i, i + 3):
        time, title, cue, speech, button = notes[j]
        txt(30, y, time, 15, "#bf001b", "Bold")
        txt(105, y, title, 17, "#191920", "Bold")
        txt(505, y, f"# {j + 1:02d}", 11)
        y -= 23
        for line in simpleSplit(cue, "Bold", 11, 530):
            txt(30, y, line, 11, "#bf001b", "Bold")
            y -= 14
        y -= 6
        for line in simpleSplit(speech, "Regular", 15.5, 524):
            txt(30, y, line, 15.5)
            y -= 20
        y -= 5
        txt(30, y, "→  " + button, 11, "#bf001b", "Bold")
        y -= 14
        c.setStrokeColor("#cee1dd")
        c.line(30, y, 565, y)
        y -= 42
    print(i, y)
    txt(
        30,
        21,
        "F   pełny ekran      /      ← →   przewijaj      /      R   od początku      /      dolny pasek   wybór ekranu",
        10,
    )
    c.showPage()
c.save()
