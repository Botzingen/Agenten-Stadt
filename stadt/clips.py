"""Deine echten Aufnahmen fürs Reel: Fotos und kurze Videos in studio/clips/.

Dateinamen sind die Namen, mit denen du sie dem Regisseur nennst, z. B. "hook_booster.mp4" oder "glurak_tisch.jpg".
Erlaubt: .jpg .jpeg .png .webp (Fotos, mit langsamem Zoom) und .mp4 .mov .m4v .webm (Videos, ohne Ton).
Das Studio schneidet sie hochkant (1080x1920) zu und legt Untertitel und Einblendungen darüber.
"""
import json
import re
import shutil
import subprocess
from pathlib import Path

from PIL import Image, ImageOps

FOTO = {".jpg", ".jpeg", ".png", ".webp"}
VIDEO = {".mp4", ".mov", ".m4v", ".webm"}
NAME = re.compile(r"^[a-z0-9][a-z0-9_\-]{0,60}\.[a-z0-9]{2,4}$")


def ordner(basis):
    return Path(basis) / "studio" / "clips"


def _dauer(pfad):
    probe = shutil.which("ffprobe")
    if not probe:
        return None
    try:
        out = subprocess.run([probe, "-v", "error", "-show_entries", "format=duration", "-of", "json", str(pfad)],
                             capture_output=True, text=True, timeout=30).stdout
        return round(float(json.loads(out)["format"]["duration"]), 1)
    except Exception:
        return None


def liste(basis):
    """Alle nutzbaren Clips (Name = kleingeschriebener Dateiname)."""
    o = ordner(basis)
    aus = []
    if not o.exists():
        return aus
    for p in sorted(o.iterdir()):
        endung = p.suffix.lower()
        if not p.is_file() or endung not in FOTO | VIDEO:
            continue
        aus.append({"name": p.name, "art": "foto" if endung in FOTO else "video",
                    "dauer": _dauer(p) if endung in VIDEO else None, "mb": round(p.stat().st_size / 1e6, 1)})
    return aus


def finden(basis, name):
    """Clip per Name finden – auch ohne Endung oder mit anderer Groß-/Kleinschreibung."""
    name = (name or "").strip().lower()
    for c in liste(basis):
        if c["name"].lower() == name or Path(c["name"]).stem.lower() == Path(name).stem.lower():
            return ordner(basis) / c["name"], c
    return None, None


def vorschau(basis, docs):
    """Kleine Vorschaubilder für die Stadtansicht (docs/clips/<name>.jpg)."""
    ziel = Path(docs) / "clips"
    ziel.mkdir(parents=True, exist_ok=True)
    namen = set()
    for c in liste(basis):
        quelle = ordner(basis) / c["name"]
        bild = ziel / (c["name"] + ".jpg")
        namen.add(bild.name)
        if bild.exists() and bild.stat().st_mtime >= quelle.stat().st_mtime:
            continue
        try:
            if c["art"] == "foto":
                im = Image.open(quelle)
                im = ImageOps.exif_transpose(im).convert("RGB")
            else:
                ff = shutil.which("ffmpeg")
                if not ff:
                    continue
                tmp = ziel / ("_" + bild.name)
                subprocess.run([ff, "-y", "-loglevel", "error", "-ss", "0.5", "-i", str(quelle), "-frames:v", "1", str(tmp)], timeout=60)
                if not tmp.exists():
                    continue
                im = Image.open(tmp).convert("RGB")
                tmp.unlink()
            ImageOps.fit(im, (216, 384)).save(bild, quality=80)
        except Exception:
            continue
    for alt in ziel.glob("*.jpg"):
        if alt.name not in namen:
            alt.unlink()


class Quelle:
    """Liefert Bild für Bild (PIL, B x H) aus einem Foto oder Video."""

    def __init__(self, pfad, breite, hoehe, fps, sekunden):
        self.pfad, self.B, self.H, self.fps = Path(pfad), breite, hoehe, fps
        self.n = max(1, int(sekunden * fps))
        self.i = 0
        self.proc = None
        if self.pfad.suffix.lower() in FOTO:
            im = ImageOps.exif_transpose(Image.open(self.pfad)).convert("RGB")
            self.foto = ImageOps.fit(im, (int(breite * 1.12), int(hoehe * 1.12)), Image.LANCZOS)
        else:
            self.foto = None
            vf = (f"scale={breite}:{hoehe}:force_original_aspect_ratio=increase,crop={breite}:{hoehe},fps={fps},format=rgb24")
            self.proc = subprocess.Popen([shutil.which("ffmpeg"), "-loglevel", "error", "-stream_loop", "-1", "-i", str(self.pfad),
                                          "-an", "-vf", vf, "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
                                         stdout=subprocess.PIPE)
            self.letztes = Image.new("RGB", (breite, hoehe))

    def bild(self):
        p = self.i / max(self.n - 1, 1)
        self.i += 1
        if self.foto is not None:  # langsamer Zoom (Ken Burns)
            fw, fh = self.foto.size
            s = 1.0 - 0.1 * p
            w, h = int(fw * s), int(fh * s)
            x, y = (fw - w) // 2, int((fh - h) * 0.4)
            return self.foto.crop((x, y, x + w, y + h)).resize((self.B, self.H), Image.BILINEAR)
        daten = self.proc.stdout.read(self.B * self.H * 3)
        if len(daten) == self.B * self.H * 3:
            self.letztes = Image.frombytes("RGB", (self.B, self.H), daten)
        return self.letztes.copy()

    def schliessen(self):
        if self.proc:
            self.proc.kill()
            self.proc.wait()
