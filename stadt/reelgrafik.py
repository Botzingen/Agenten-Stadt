"""Grafik fürs Reel: Schrift, Wort-für-Wort-Untertitel, animierte Karten, Kamera-Einstellungen, Bild-Finish.

Schrift: Montserrat (SIL Open Font License, liegt in studio/schrift/).
"""
import math
import re
from pathlib import Path

from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont

B, H = 1080, 1920
GELB, WEISS, INK = (255, 203, 5), (255, 255, 255), (20, 33, 61)
SCHRIFT = Path(__file__).resolve().parent.parent / "studio" / "schrift" / "Montserrat.ttf"
_CACHE = {}


def schrift(groesse, gewicht=800):
    """Montserrat in beliebiger Stärke (100–900); Ersatz: DejaVu."""
    groesse = max(8, int(groesse))
    k = (groesse, gewicht)
    if k not in _CACHE:
        try:
            ft = ImageFont.truetype(str(SCHRIFT), groesse)
            ft.set_variation_by_axes([gewicht])
        except Exception:
            ersatz = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if gewicht >= 600 else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
            ft = ImageFont.truetype(ersatz, groesse) if Path(ersatz).exists() else ImageFont.load_default(size=groesse)
        _CACHE[k] = ft
    return _CACHE[k]


def ease(t):
    t = max(0.0, min(1.0, t))
    return t * t * (3 - 2 * t)


def ease_out_back(t, s=1.6):
    t = max(0.0, min(1.0, t)) - 1
    return 1 + (s + 1) * t ** 3 + s * t ** 2


# ------------------------------------------------------------------ Untertitel (Wort für Wort)
def woerter(text, start, dauer):
    """Verteilt die Wörter nach Länge (+ Pausen an Satzzeichen) auf die Sprechdauer."""
    ws = [w for w in re.split(r"\s+", (text or "").strip()) if w]
    if not ws:
        return []
    gew = [len(w) + 2 + (4 if w[-1] in ".!?" else 2 if w[-1] in ",:;–" else 0) for w in ws]
    summe = sum(gew)
    t, aus = start, []
    for w, g in zip(ws, gew):
        d = dauer * g / summe
        aus.append((t, t + d, w))
        t += d
    return aus


def gruppen(wortliste, max_woerter=3, max_zeichen=18):
    """1–3 Wörter pro Einblendung, Bruch nach Satzzeichen."""
    aus, akt = [], []
    for w in wortliste:
        if akt and (len(akt) >= max_woerter or len(" ".join(x[2] for x in akt + [w])) > max_zeichen):
            aus.append(akt)
            akt = []
        akt.append(w)
        if w[2][-1] in ".!?,:;":
            aus.append(akt)
            akt = []
    if akt:
        aus.append(akt)
    return aus


def untertitel(bild, t, gruppenliste, y=1330):
    """Zeichnet die aktive Wortgruppe: groß, weißer Text mit dicker Kontur, aktuelles Wort gelb mit Pop."""
    g = next((g for g in gruppenliste if g[0][0] - 0.05 <= t < g[-1][1] + 0.12), None)
    if not g:
        return
    d = ImageDraw.Draw(bild, "RGBA")
    basis = 96
    seit = t - g[0][0]
    rein = ease_out_back(seit / 0.16, 2.2) if seit < 0.16 else 1.0   # ganze Gruppe springt rein
    teile = []
    for t0, t1, w in g:
        aktiv = t0 <= t < t1 + 0.05
        pop = 1 + 0.16 * max(0.0, 1 - (t - t0) / 0.14) if aktiv and t >= t0 else 1.0
        groesse = int(basis * pop * (0.75 + 0.25 * rein))
        teile.append((w, groesse, GELB if aktiv else WEISS))
    # Zeilen bauen (max. 960 px)
    zeilen, zeile, breite = [], [], 0
    luecke = 22
    for w, gr, farbe in teile:
        bw = d.textlength(w, font=schrift(gr, 850))
        if zeile and breite + luecke + bw > 960:
            zeilen.append((zeile, breite))
            zeile, breite = [], 0
        zeile.append((w, gr, farbe, bw))
        breite += bw + (luecke if len(zeile) > 1 else 0)
    if zeile:
        zeilen.append((zeile, breite))
    yy = y - (len(zeilen) - 1) * 60
    for zeile, breite in zeilen:
        x = (B - breite) / 2
        for w, gr, farbe, bw in zeile:
            ft = schrift(gr, 850)
            dy = (basis - gr) * 0.55
            d.text((x + 5, yy + dy + 8), w, font=ft, fill=(0, 0, 0, 140), stroke_width=10, stroke_fill=(0, 0, 0, 140))
            d.text((x, yy + dy), w, font=ft, fill=farbe, stroke_width=10, stroke_fill=(0, 0, 0))
            x += bw + luecke
        yy += 118


# ------------------------------------------------------------------ Karten / Einblendungen
def ebene_einblenden(bild, ebene, t_lokal, t_ende=None):
    """Legt eine RGBA-Ebene (Karte) mit Einflug von unten und Ausblenden am Ende über das Bild."""
    rein = ease_out_back(t_lokal / 0.42, 1.4)
    raus = 1.0 if t_ende is None else ease((t_ende - t_lokal) / 0.25)
    sichtbar = max(0.0, min(1.0, min(t_lokal / 0.2, 1.0) * raus))
    if sichtbar <= 0.01:
        return
    dy = int((1 - rein) * 160 + (1 - raus) * 40)
    if sichtbar < 0.99:
        alpha = ebene.getchannel("A").point(lambda a: int(a * sichtbar))
        ebene = ebene.copy()
        ebene.putalpha(alpha)
    bild.paste(ebene, (0, dy), ebene)


def panel(d, y0, y1, x0=60, x1=B - 60):
    """Moderne Karte: Schatten, dunkles Glas, gelber Akzent."""
    d.rounded_rectangle([x0 + 6, y0 + 14, x1 + 6, y1 + 14], radius=40, fill=(0, 0, 0, 90))
    d.rounded_rectangle([x0, y0, x1, y1], radius=40, fill=(13, 22, 41, 228), outline=(255, 255, 255, 38), width=3)
    d.rounded_rectangle([x0 + 40, y0, x0 + 190, y0 + 10], radius=5, fill=GELB)


# ------------------------------------------------------------------ Kamera
EINSTELLUNGEN = [
    # name, yaw-Versatz, Yaw-Drehung pro s, Pitch, Zoom-Faktor Anfang, Ende
    ("weit", 0, 7, 34, 0.80, 0.95),
    ("ran", 55, -4, 28, 1.05, 1.35),
    ("oben", -40, 6, 52, 0.95, 1.10),
    ("tief", 120, -8, 22, 1.05, 1.2),
]


def schnitte(dauer, start_nr=0, laenge=5.0):
    """Teilt eine Szene in Einstellungen von ca. laenge Sekunden (kurze Szenen = eine ruhige Einstellung)."""
    n = max(1, round(dauer / laenge))
    return [(i * dauer / n, (i + 1) * dauer / n, EINSTELLUNGEN[(start_nr + i) % len(EINSTELLUNGEN)]) for i in range(n)]


# ------------------------------------------------------------------ Bild-Finish
class Finish:
    """Boden bis zum Horizont, Farb-Look, Miniatur-Unschärfe (Tilt-Shift), Dunst und Vignette.
    Einmal vorbereitet, pro Bild billig angewendet."""

    def __init__(self, breite=B, hoehe=H, gras=(120, 170, 95)):
        self.B, self.H = breite, hoehe
        # Hintergrund = Wiese bis zum Horizont (die Kamera schaut schräg von oben, Himmel sieht man nicht)
        self.himmel = Image.new("RGB", (breite, hoehe))
        d = ImageDraw.Draw(self.himmel)
        d.rectangle([0, 0, breite, hoehe], fill=tuple(gras))
        # Dunst oben (Ferne)
        self.dunst = Image.new("RGB", (breite, hoehe), (250, 228, 200))   # warmer Abenddunst (Cozy-Miniatur)
        self.dunst_maske = Image.linear_gradient("L").rotate(180).resize((breite, hoehe)).point(lambda v: int(max(0, v - 150) * 0.85))
        # Tilt-Shift: oben und unten unscharf, Mitte scharf
        m = Image.linear_gradient("L").resize((1, hoehe))
        self.tilt_maske = m.point(lambda v: int(min(255, max(0, abs(v - 135) - 55) * 3.2))).resize((breite, hoehe))
        # Vignette: außen dunkler
        vg = Image.radial_gradient("L").resize((breite // 4, hoehe // 4))
        self.vignette = vg.point(lambda v: int(max(0, v - 120) * 0.7)).resize((breite, hoehe), Image.BILINEAR).filter(ImageFilter.GaussianBlur(6))
        self.schwarz = Image.new("RGB", (breite, hoehe), (8, 12, 24))
        kurve = lambda off, k: [min(255, max(0, int(128 + (i - 128) * k + off))) for i in range(256)]
        self.lut = kurve(9, 1.06) + kurve(4, 1.05) + kurve(-6, 1.03)   # warm: Rot etwas hoch, Blau etwas runter

    def anwenden(self, bild):
        bild = bild.point(self.lut)
        bild = ImageEnhance.Color(bild).enhance(1.16)
        klein = bild.resize((self.B // 4, self.H // 4), Image.BILINEAR).filter(ImageFilter.GaussianBlur(2.2))
        bild.paste(klein.resize((self.B, self.H), Image.BILINEAR), (0, 0), self.tilt_maske)
        bild.paste(self.dunst, (0, 0), self.dunst_maske)
        bild.paste(self.schwarz, (0, 0), self.vignette)
        return bild


def fortschritt(d, anteil):
    d.rectangle([0, 0, B, 10], fill=(0, 0, 0, 90))
    d.rectangle([0, 0, int(B * max(0.0, min(1.0, anteil))), 10], fill=GELB)


def ki_hinweis(d, text="KI-Stimme"):
    ft = schrift(26, 600)
    w = d.textlength(text, font=ft)
    d.rounded_rectangle([B - 60 - w - 36, 170, B - 60, 214], radius=22, fill=(0, 0, 0, 110))
    d.text((B - 60 - w - 18, 177), text, font=ft, fill=(255, 255, 255, 220))


def hook_text(bild, text, t, y=760):
    """Großer Hook-Text am Anfang: Wort für Wort, letztes Wort gelb."""
    d = ImageDraw.Draw(bild, "RGBA")
    ws = (text or "").split()
    if not ws:
        return
    zeilen, zeile = [], []
    for w in ws:
        probe = " ".join(zeile + [w])
        if zeile and d.textlength(probe, font=schrift(118, 900)) > 940:
            zeilen.append(zeile)
            zeile = []
        zeile.append(w)
    zeilen.append(zeile)
    i = 0
    y0 = y - len(zeilen) * 70
    for z_nr, zeile in enumerate(zeilen):
        breite = sum(d.textlength(w, font=schrift(118, 900)) for w in zeile) + 26 * (len(zeile) - 1)
        x = (B - breite) / 2
        for w in zeile:
            t0 = 0.12 + i * 0.16
            if t >= t0:
                k = ease_out_back((t - t0) / 0.22, 2.4)
                gr = int(118 * (0.6 + 0.4 * k))
                ft = schrift(gr, 900)
                farbe = GELB if i == len(ws) - 1 else WEISS
                bw_voll = d.textlength(w, font=schrift(118, 900))
                bw = d.textlength(w, font=ft)
                d.text((x + (bw_voll - bw) / 2, y0 + z_nr * 140 + (118 - gr) * 0.5), w, font=ft, fill=farbe,
                       stroke_width=11, stroke_fill=(0, 0, 0))
            x += d.textlength(w, font=schrift(118, 900)) + 26
            i += 1


SPRECHER_FARBEN = {"Mia": (255, 111, 145), "Ben": (64, 156, 255)}


def sprecher_chip(bild, name, t_lokal, y=1238):
    """Kleines Namensschild über den Untertiteln: wer gerade spricht (Duo)."""
    d = ImageDraw.Draw(bild, "RGBA")
    ft = schrift(34, 800)
    a = int(255 * min(1.0, t_lokal / 0.25))
    w = d.textlength(name, font=ft)
    x0 = (B - w) / 2 - 26
    farbe = SPRECHER_FARBEN.get(name, (255, 203, 5))
    d.rounded_rectangle([x0, y, x0 + w + 52, y + 52], radius=26, fill=farbe + (int(a * 0.92),))
    d.ellipse([x0 + 12, y + 20, x0 + 24, y + 32], fill=(255, 255, 255, a))
    d.text((x0 + 32, y + 6), name, font=ft, fill=(255, 255, 255, a))
