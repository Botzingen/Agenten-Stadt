"""Kleine 3D-Engine für die Stadt (ohne externe Bibliotheken).

Statisch: Gebäude, Straßen, Rathausplatz mit Brunnen, Bäume, Laternen.
Lebendig: Mitarbeiter (je Gebäude mit Job-Merkmal), Passanten, Autos – alles abhängig von der Zeit t.
Das gleiche Modell nutzt die Stadtansicht im Browser (JavaScript zeichnet dort dieselben Daten).
Orthografische Kamera mit Drehung (yaw) und Neigung (pitch), Maler-Algorithmus, einfache Beleuchtung.
"""
import math
import zlib

# id, Name, Agent, Mitte x, Mitte z, Breite, Tiefe, Höhe, Farbe, Dach
GEBAEUDE = [
    # id, Name, Agent, Mitte x, Mitte z, Breite, Tiefe, Höhe, Farbe, Bauform, Tür (s = Süden, n = Norden)
    ("researcher", "Bibliothek", "Researcher", 6.5, 6.5, 6.5, 5.0, 5.0, "#3d7dd8", "bibliothek", "s"),
    ("kritiker", "Gericht", "Kritiker", 21.0, 5.8, 6.0, 4.6, 5.0, "#7a5bc9", "gericht", "s"),
    ("werkstatt", "Ideenwerkstatt", "Ideen", 35.5, 7.5, 6.0, 5.0, 4.0, "#f08a24", "werkstatt", "s"),
    ("bank", "Bank", "Finanzen", 6.8, 20.5, 6.0, 5.0, 5.5, "#1f8a4c", "bank", "s"),
    ("rathaus", "Rathaus", "Bürgermeister", 21.0, 18.5, 7.0, 5.6, 6.0, "#c0392b", "rathaus", "s"),
    ("analyst", "Observatorium", "Analyst", 35.0, 21.0, 5.0, 5.0, 5.0, "#2b3f66", "observatorium", "s"),
    ("markthalle", "Markthalle", "Sealed", 6.2, 36.0, 8.0, 5.0, 3.6, "#2a9d8f", "markthalle", "n"),
    ("laden", "Laden", "Verkäufer", 21.5, 35.5, 5.5, 4.6, 3.8, "#c2185b", "laden", "n"),
    ("studio", "Studio", "Studio", 35.0, 35.0, 5.0, 5.0, 5.0, "#14213d", "studio", "n"),
    ("news", "Kiosk", "News", 36.2, 17.6, 3.0, 2.4, 2.5, "#0f8b8d", "kiosk", "n"),
    ("bauhof", "Bauhof", "Bauleiter", 45.0, 6.5, 7.0, 5.0, 2.8, "#e0a100", "bauhof", "s"),
]
STRASSEN = (14, 28)          # x- und z-Lage der Straßen
GROESSE = 42                  # Stadt reicht von 0 bis 42
MITTE = (24.5, 0.0, 19.5)   # etwas nach Osten, damit der Bauhof mit ins Bild passt
BAEUME = [(-2, 1), (-1, 9), (0.5, 17.5), (-1.5, 25), (0, 33), (-1, 41), (43, 1), (44, 10), (43, 30), (44, 44), (9, 44), (17, 43.5), (30, 44), (3, -2), (25, -1.5), (33, -2.5), (2.5, 2.5), (11, 2), (17, 11.5), (25, 11), (31, 2.5), (40, 3), (40.5, 12), (2, 13), (11.5, 16.5),
          (2.5, 27), (11.5, 26.5), (31.0, 17.8), (40, 27.5), (31, 30), (25.5, 31), (16.5, 30.5), (2, 40),
          (11, 40.5), (26, 40.5), (40.5, 40), (31, 40.5), (17, 2.5), (41, 19.5), (2.5, 31),
          (-5, 6), (-6, 22), (-4, 37), (47, 8), (48, 24), (46, 39), (8, -5), (24, -6), (37, -4), (9, 47), (23, 48), (36, 46)]
LATERNEN = [(12.6, 5), (12.6, 19), (12.6, 33), (29.4, 9), (29.4, 23), (29.4, 37), (8, 12.6), (24, 12.6), (8, 29.4), (35, 29.4)]

# Mitarbeiter: Gebäude, Hemdfarbe, Merkmal, Weg (Punkte x,z) oder fester Platz (x, z, Blickwinkel), Tempo
LEUTE = [
    {"haus": "researcher", "hemd": "#3d7dd8", "merkmal": "lupe", "weg": [(3, 11.4), (10, 11.4), (10, 12.6), (3, 12.6)], "tempo": 0.9},
    {"haus": "kritiker", "hemd": "#1d1d24", "merkmal": "hammer", "platz": (21, 12.3, 0)},
    {"haus": "werkstatt", "hemd": "#f08a24", "merkmal": "idee", "weg": [(32.5, 12.0), (38.5, 12.0)], "tempo": 0.7},
    {"haus": "bank", "hemd": "#1f8a4c", "merkmal": "geldsack", "weg": [(10.5, 24.8), (12.8, 24.8), (12.8, 33.5), (17.5, 33.5), (12.8, 33.5), (12.8, 24.8)], "tempo": 1.1},
    {"haus": "rathaus", "hemd": "#e3350d", "merkmal": "kette", "platz": (21, 24.4, 0)},
    {"haus": "analyst", "hemd": "#2b3f66", "merkmal": "klemmbrett", "weg": [(32, 25.8), (38, 25.8), (38, 26.6), (32, 26.6)], "tempo": 0.6},
    {"haus": "markthalle", "hemd": "#2a9d8f", "merkmal": "kisten", "weg": [(1.0, 30.4), (11.6, 30.4), (11.6, 29.6), (1.0, 29.6)], "tempo": 0.8},
    {"haus": "laden", "hemd": "#c2185b", "merkmal": "schild", "platz": (23.9, 31.7, 175)},
    {"haus": "studio", "hemd": "#14213d", "merkmal": "kamera", "platz": (32.2, 31.2, 160)},
    {"haus": "bauhof", "hemd": "#f39c12", "merkmal": "helm", "weg": [(41.5, 10.4), (48.5, 10.4), (48.5, 11.4), (41.5, 11.4)], "tempo": 0.8},
    {"haus": "news", "hemd": "#0f8b8d", "merkmal": "zeitung", "weg": [(33.2, 19.0), (33.2, 15.8), (39.0, 15.8)], "tempo": 0.7},
    {"haus": None, "hemd": "#ffcb05", "merkmal": "", "weg": [(15, 15), (27, 15), (27, 27), (15, 27)], "tempo": 1.3},
    {"haus": None, "hemd": "#8e44ad", "merkmal": "", "weg": [(29, 2), (29, 40), (27, 40), (27, 2)], "tempo": 1.0},
    {"haus": None, "hemd": "#ecf0f1", "merkmal": "", "weg": [(1, 15.2), (41, 15.2)], "tempo": 1.2},
]
AUTOS = [
    {"farbe": "#ffcb05", "weg": [(14.5, 0), (14.5, 42), (13.5, 42), (13.5, 0)], "tempo": 4.0},
    {"farbe": "#e74c3c", "weg": [(0, 27.5), (42, 27.5), (42, 28.5), (0, 28.5)], "tempo": 3.2},
]
HAUT = (241, 194, 160)
HAARE = [(70, 45, 30), (150, 95, 50), (35, 30, 30), (230, 190, 110), (180, 80, 40), (120, 120, 125)]


def person_pos(haus, t):
    """Wo steht/läuft die Person eines Hauses zum Zeitpunkt t? (x, Brusthöhe, z) – für Nahaufnahmen."""
    for p in LEUTE:
        if p.get("haus") != haus:
            continue
        if "weg" in p:
            x, z, w = _auf_weg(p["weg"], t * p["tempo"] + (zlib.crc32(p["hemd"].encode()) % 10))
        else:
            x, z, w = p["platz"]
        return (x, 1.25 * GROESSE_FIGUR, z), w
    return None, None


def hex_rgb(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def _box(x0, y0, z0, x1, y1, z1, farbe, art="wand", gid=None):
    """Achsenparalleler Quader als 5 Flächen (ohne Boden): (Punkte, Normale, Farbe, Art, Gebäude-ID)."""
    p = [(x0, y0, z0), (x1, y0, z0), (x1, y0, z1), (x0, y0, z1), (x0, y1, z0), (x1, y1, z0), (x1, y1, z1), (x0, y1, z1)]
    return [([p[4], p[5], p[6], p[7]], (0, 1, 0), farbe, "dach", gid),
            ([p[0], p[1], p[5], p[4]], (0, 0, -1), farbe, art, gid),
            ([p[2], p[3], p[7], p[6]], (0, 0, 1), farbe, art, gid),
            ([p[3], p[0], p[4], p[7]], (-1, 0, 0), farbe, art, gid),
            ([p[1], p[2], p[6], p[5]], (1, 0, 0), farbe, art, gid)]


def box_gedreht(cx, cy, cz, b, h, t, winkel, farbe, art="figur"):
    """Gedrehter Quader (um die Hochachse) – für Leute und Autos. cy = Unterkante."""
    a = math.radians(winkel)
    ca, sa = math.cos(a), math.sin(a)

    def pt(dx, dy, dz):
        return (cx + dx * ca - dz * sa, cy + dy, cz + dx * sa + dz * ca)

    def n(dx, dz):
        return (dx * ca - dz * sa, 0, dx * sa + dz * ca)

    hb, ht = b / 2, t / 2
    p = [pt(-hb, 0, -ht), pt(hb, 0, -ht), pt(hb, 0, ht), pt(-hb, 0, ht),
         pt(-hb, h, -ht), pt(hb, h, -ht), pt(hb, h, ht), pt(-hb, h, ht)]
    return [([p[4], p[5], p[6], p[7]], (0, 1, 0), farbe, art, None),
            ([p[0], p[1], p[5], p[4]], n(0, -1), farbe, art, None),
            ([p[2], p[3], p[7], p[6]], n(0, 1), farbe, art, None),
            ([p[3], p[0], p[4], p[7]], n(-1, 0), farbe, art, None),
            ([p[1], p[2], p[6], p[5]], n(1, 0), farbe, art, None)]


def _pyramide(x0, y0, z0, x1, z1, hoehe, farbe, gid):
    sx, sz = (x0 + x1) / 2, (z0 + z1) / 2
    spitze = (sx, y0 + hoehe, sz)
    ecken = [(x0, y0, z0), (x1, y0, z0), (x1, y0, z1), (x0, y0, z1)]
    out = []
    for i in range(4):
        a, b = ecken[i], ecken[(i + 1) % 4]
        mx, mz = (a[0] + b[0]) / 2 - sx, (a[2] + b[2]) / 2 - sz
        l = math.hypot(mx, mz) or 1
        nv = (mx / l * hoehe, max(l, 0.1), mz / l * hoehe)
        nl = math.sqrt(sum(c * c for c in nv))
        out.append(([a, b, spitze], tuple(c / nl for c in nv), farbe, "dach", gid))
    return out


def fenster(x0, y0, z0, x1, y1, z1, gid, licht_muster):
    out = []
    reihen = max(1, int((y1 - y0 - 0.8) / 1.1))
    for seite in range(4):
        breite = (x1 - x0) if seite in (0, 1) else (z1 - z0)
        spalten = max(1, int(breite / 1.3))
        for r in range(reihen):
            for s in range(spalten):
                yb = y0 + 0.6 + r * 1.1
                a = (s + 0.25) / spalten * breite
                b = (s + 0.75) / spalten * breite
                an = licht_muster(gid, seite, r, s)
                e = 0.03
                if seite == 0:
                    pts, n = [(x0 + a, yb, z0 - e), (x0 + b, yb, z0 - e), (x0 + b, yb + 0.6, z0 - e), (x0 + a, yb + 0.6, z0 - e)], (0, 0, -1)
                elif seite == 1:
                    pts, n = [(x0 + b, yb, z1 + e), (x0 + a, yb, z1 + e), (x0 + a, yb + 0.6, z1 + e), (x0 + b, yb + 0.6, z1 + e)], (0, 0, 1)
                elif seite == 2:
                    pts, n = [(x0 - e, yb, z0 + b), (x0 - e, yb, z0 + a), (x0 - e, yb + 0.6, z0 + a), (x0 - e, yb + 0.6, z0 + b)], (-1, 0, 0)
                else:
                    pts, n = [(x1 + e, yb, z0 + a), (x1 + e, yb, z0 + b), (x1 + e, yb + 0.6, z0 + b), (x1 + e, yb + 0.6, z0 + a)], (1, 0, 0)
                out.append((pts, n, (255, 226, 120) if an else (22, 30, 52), "fenster_an" if an else "fenster", gid))
    return out


def _norm(v):
    l = math.sqrt(sum(c * c for c in v)) or 1
    return tuple(c / l for c in v)


def flaeche(pts, farbe, art="wand", gid=None, innen=None):
    """Beliebige ebene Fläche; Normale aus den Punkten, bei Bedarf vom Punkt 'innen' weg gedreht."""
    a, b, c = pts[0], pts[1], pts[2]
    u = (b[0] - a[0], b[1] - a[1], b[2] - a[2])
    v = (c[0] - a[0], c[1] - a[1], c[2] - a[2])
    n = _norm((u[1] * v[2] - u[2] * v[1], u[2] * v[0] - u[0] * v[2], u[0] * v[1] - u[1] * v[0]))
    if innen is not None:
        m = [sum(p[i] for p in pts) / len(pts) for i in range(3)]
        if sum((m[i] - innen[i]) * n[i] for i in range(3)) < 0:
            n = tuple(-c for c in n)
    return (pts, n, farbe, art, gid)


def prisma(cx, cz, y0, y1, r, n, farbe, art="wand", gid=None, deckel=True):
    """Senkrechtes n-Eck-Prisma (Säulen, Türme, Münzen)."""
    ring = [(cx + r * math.cos(2 * math.pi * i / n), cz + r * math.sin(2 * math.pi * i / n)) for i in range(n)]
    out = []
    for i in range(n):
        (ax, az), (bx, bz) = ring[i], ring[(i + 1) % n]
        mx, mz = (ax + bx) / 2 - cx, (az + bz) / 2 - cz
        out.append(([(ax, y0, az), (bx, y0, bz), (bx, y1, bz), (ax, y1, az)], _norm((mx, 0, mz)), farbe, art, gid))
    if deckel:
        out.append(([(x, y1, z) for x, z in ring], (0, 1, 0), farbe, "dach" if art == "wand" else art, gid))
    return out


def _symbol_box(x0, y0, z0, x1, y1, z1, farbe, gid):
    return [(p, n, f, "symbol", g) for p, n, f, _, g in _box(x0, y0, z0, x1, y1, z1, farbe, gid=gid)]


def _tuer_z(cz, d, tuer):
    return cz + d / 2 if tuer == "s" else cz - d / 2


SYMBOL_MITTE = {}


def symbol(gid, cx, y, cz):
    """Schwebendes Merkmal über dem Gebäude (wippt, dreht sich zur Kamera). Gibt (Flächen, Kugeln) zurück."""
    SYMBOL_MITTE[gid] = (cx, cz)
    f, k = [], []
    S = "symbol"
    if gid == "researcher":      # aufgeschlagenes Buch
        f.append(flaeche([(cx - 1.4, y, cz), (cx, y - 0.3, cz), (cx, y - 0.3 + 1.2, cz + 0.1), (cx - 1.4, y + 1.1, cz + 0.4)], (250, 248, 240), S, gid))
        f.append(flaeche([(cx, y - 0.3, cz), (cx + 1.4, y, cz), (cx + 1.4, y + 1.1, cz + 0.4), (cx, y - 0.3 + 1.2, cz + 0.1)], (240, 236, 225), S, gid))
        f += _symbol_box(cx - 0.08, y - 0.4, cz - 0.05, cx + 0.08, y + 0.95, cz + 0.15, (200, 60, 50), gid)
    elif gid == "kritiker":      # Waage
        f += _symbol_box(cx - 0.08, y - 0.6, cz - 0.08, cx + 0.08, y + 1.2, cz + 0.08, (212, 175, 55), gid)
        f += _symbol_box(cx - 1.5, y + 1.0, cz - 0.07, cx + 1.5, y + 1.15, cz + 0.07, (212, 175, 55), gid)
        for sx in (-1.4, 1.4):
            f += _symbol_box(cx + sx - 0.02, y + 0.3, cz - 0.02, cx + sx + 0.02, y + 1.0, cz + 0.02, (180, 150, 50), gid)
            f += [(p, n, c, S, g) for p, n, c, _, g in prisma(cx + sx, cz, y + 0.15, y + 0.3, 0.55, 10, (230, 195, 70), gid=gid)]
        f += [(p, n, c, S, g) for p, n, c, _, g in prisma(cx, cz, y - 0.75, y - 0.6, 0.5, 8, (180, 150, 50), gid=gid)]
    elif gid == "bank":          # Münzstapel
        for i in range(4):
            f += [(p, n, c, S, g) for p, n, c, _, g in prisma(cx + (i % 2) * 0.12, cz, y + i * 0.28, y + i * 0.28 + 0.24, 0.85, 12, (240, 195, 50) if i % 2 else (225, 175, 35), gid=gid)]
    elif gid == "markthalle":    # Booster-Display
        f += _symbol_box(cx - 0.9, y, cz - 0.6, cx + 0.9, y + 1.1, cz + 0.6, (227, 53, 13), gid)
        f += _symbol_box(cx - 0.92, y + 0.4, cz - 0.62, cx + 0.92, y + 0.65, cz + 0.62, (255, 203, 5), gid)
        f += _symbol_box(cx - 0.75, y + 1.1, cz - 0.45, cx + 0.75, y + 1.4, cz + 0.45, (42, 117, 187), gid)
    elif gid == "laden":         # Preisschild
        pts = [(cx - 1.2, y, cz), (cx + 0.6, y, cz), (cx + 1.2, y + 0.6, cz), (cx + 0.6, y + 1.2, cz), (cx - 1.2, y + 1.2, cz)]
        f.append(flaeche(pts, (255, 203, 5), S, gid))
        f.append(flaeche([(cx - 0.9, y + 0.4, cz + 0.02), (cx + 0.2, y + 0.4, cz + 0.02), (cx + 0.2, y + 0.8, cz + 0.02), (cx - 0.9, y + 0.8, cz + 0.02)], (194, 24, 91), S, gid))
        k.append(((cx + 0.6, y + 0.6, cz), 0.12, (60, 50, 40)))
    elif gid == "studio":        # Play-Taste
        f.append(flaeche([(cx - 1.1, y, cz), (cx + 1.1, y, cz), (cx + 1.1, y + 1.5, cz), (cx - 1.1, y + 1.5, cz)], (227, 53, 13), S, gid))
        f.append(flaeche([(cx - 0.35, y + 0.35, cz + 0.05), (cx + 0.5, y + 0.75, cz + 0.05), (cx - 0.35, y + 1.15, cz + 0.05)], (255, 255, 255), S, gid))
        f.append(flaeche([(cx - 0.35, y + 0.35, cz - 0.05), (cx + 0.5, y + 0.75, cz - 0.05), (cx - 0.35, y + 1.15, cz - 0.05)], (255, 255, 255), S, gid))
    elif gid == "analyst":       # Balkendiagramm mit Pfeil
        for i, hh in enumerate((0.5, 0.9, 1.4)):
            f += _symbol_box(cx - 1.0 + i * 0.75, y, cz - 0.2, cx - 0.5 + i * 0.75, y + hh, cz + 0.2, ((31, 138, 76), (42, 157, 143), (255, 203, 5))[i], gid)
        f.append(flaeche([(cx - 1.1, y + 0.6, cz + 0.3), (cx + 1.0, y + 1.8, cz + 0.3), (cx + 0.9, y + 1.95, cz + 0.3), (cx - 1.2, y + 0.75, cz + 0.3)], (227, 53, 13), S, gid))
    elif gid == "werkstatt":     # Glühbirne
        k.append(((cx, y + 0.9, cz), 0.85, (255, 226, 120)))
        f += [(p, n, c, S, g) for p, n, c, _, g in prisma(cx, cz, y - 0.2, y + 0.2, 0.35, 8, (190, 195, 205), gid=gid)]
    elif gid == "rathaus":       # Stadtfahne
        f += _symbol_box(cx - 1.0, y - 0.8, cz - 0.06, cx - 0.88, y + 1.6, cz + 0.06, (200, 200, 205), gid)
        for i, farbe in enumerate(((227, 53, 13), (255, 203, 5), (227, 53, 13))):
            welle = 0.12 * i
            f.append(flaeche([(cx - 0.88, y + 1.5 - i * 0.33, cz), (cx + 0.9, y + 1.5 - i * 0.33 + welle, cz),
                              (cx + 0.9, y + 1.17 - i * 0.33 + welle, cz), (cx - 0.88, y + 1.17 - i * 0.33, cz)], farbe, S, gid))
        k.append(((cx - 0.94, y + 1.7, cz), 0.12, (255, 203, 5)))
    elif gid == "bauhof":        # Bauhelm
        k.append(((cx, y + 0.35, cz), 0.9, (255, 203, 5)))
        f += [(p, n, c, S, g) for p, n, c, _, g in prisma(cx, cz, y + 0.2, y + 0.35, 1.25, 14, (240, 185, 0), gid=gid)]
    elif gid == "news":          # Zeitung
        f.append(flaeche([(cx - 0.9, y, cz), (cx + 0.9, y, cz), (cx + 0.9, y + 1.2, cz), (cx - 0.9, y + 1.2, cz)], (250, 250, 245), S, gid))
        for i in range(4):
            yy = y + 0.85 - i * 0.22
            f.append(flaeche([(cx - 0.7, yy, cz + 0.03), (cx + (0.7 if i else 0.1), yy, cz + 0.03), (cx + (0.7 if i else 0.1), yy + 0.12 + (0.1 if i == 0 else 0), cz + 0.03), (cx - 0.7, yy + 0.12 + (0.1 if i == 0 else 0), cz + 0.03)], (60, 60, 70) if i == 0 else (150, 150, 160), S, gid))
    g = 1.5  # Symbole größer, damit man sie auch von weitem erkennt
    sk = lambda p: (cx + (p[0] - cx) * g, y + (p[1] - y) * g, cz + (p[2] - cz) * g)
    f = [([sk(p) for p in pts], n, c, a, gg) for pts, n, c, a, gg in f]
    return f, [(sk(p), r * g, c, gid + "#s") for p, r, c in k]


def modell(aktiv=None, licht=1.0):
    """Statischer Teil der Stadt: (Flächen, Kugeln, Gebäude-Info)."""
    aktiv = aktiv if aktiv is not None else {g[0] for g in GEBAEUDE}
    flaechen, kugeln, info = [], [], {}

    def muster(gid, seite, r, s):
        h = (zlib.crc32(f"{gid}{seite}{r}{s}".encode()) % 100) / 100
        return gid in aktiv and h < 0.75 * licht + 0.05 and (r + s + seite) % 4 != 1

    # ---------- Boden und Straßennetz (Reihenfolge = Zeichenreihenfolge der flachen Teile) ----------
    lo, hi = -16, GROESSE + 16
    flaechen.append(([(lo, -0.02, lo), (hi, -0.02, lo), (hi, -0.02, hi), (lo, -0.02, hi)], (0, 1, 0), (132, 178, 96), "boden", None))
    GEH, FAHR = (196, 192, 182), (62, 68, 86)
    for v in STRASSEN:   # Gehwege
        flaechen.append(([(v - 2.0, 0, lo), (v + 2.0, 0, lo), (v + 2.0, 0, hi), (v - 2.0, 0, hi)], (0, 1, 0), GEH, "strasse", None))
        flaechen.append(([(lo, 0, v - 2.0), (hi, 0, v - 2.0), (hi, 0, v + 2.0), (lo, 0, v + 2.0)], (0, 1, 0), GEH, "strasse", None))
    for v in STRASSEN:   # Fahrbahnen
        flaechen.append(([(v - 1.3, 0, lo), (v + 1.3, 0, lo), (v + 1.3, 0, hi), (v - 1.3, 0, hi)], (0, 1, 0), FAHR, "strasse", None))
        flaechen.append(([(lo, 0, v - 1.3), (hi, 0, v - 1.3), (hi, 0, v + 1.3), (lo, 0, v + 1.3)], (0, 1, 0), FAHR, "strasse", None))
    kreuzungen = [(a, b) for a in STRASSEN for b in STRASSEN]
    for v in STRASSEN:   # Mittelstreifen (nicht auf Kreuzungen)
        p = lo + 1
        while p < hi - 1:
            if all(abs(p + 0.6 - k) > 3.2 for k in STRASSEN):
                flaechen.append(([(v - 0.06, 0, p), (v + 0.06, 0, p), (v + 0.06, 0, p + 1.2), (v - 0.06, 0, p + 1.2)], (0, 1, 0), (235, 235, 225), "strasse", None))
                flaechen.append(([(p, 0, v - 0.06), (p + 1.2, 0, v - 0.06), (p + 1.2, 0, v + 0.06), (p, 0, v + 0.06)], (0, 1, 0), (235, 235, 225), "strasse", None))
            p += 2.4
    for kx, kz in kreuzungen:   # Zebrastreifen an allen vier Seiten
        for i in range(5):
            o = -1.1 + i * 0.5
            for sz in (-1, 1):
                z0 = kz + sz * 1.55
                flaechen.append(([(kx + o, 0, z0 - 0.25), (kx + o + 0.25, 0, z0 - 0.25), (kx + o + 0.25, 0, z0 + 0.25), (kx + o, 0, z0 + 0.25)], (0, 1, 0), (240, 240, 232), "strasse", None))
                x0 = kx + sz * 1.55
                flaechen.append(([(x0 - 0.25, 0, kz + o), (x0 + 0.25, 0, kz + o), (x0 + 0.25, 0, kz + o + 0.25), (x0 - 0.25, 0, kz + o + 0.25)], (0, 1, 0), (240, 240, 232), "strasse", None))
    # Rathausplatz mit Brunnen
    flaechen.append(([(16.0, 0, 22.0), (26.0, 0, 22.0), (26.0, 0, 26.0), (16.0, 0, 26.0)], (0, 1, 0), (215, 205, 185), "strasse", None))
    flaechen += prisma(18.2, 24.3, 0, 0.45, 1.0, 10, (175, 175, 180))
    kugeln.append(((18.2, 0.6, 24.3), 0.55, (120, 190, 235), None))
    flaechen += prisma(18.2, 24.3, 0.45, 1.2, 0.12, 6, (175, 175, 180))
    # Wege von jeder Tür bis zum Gehweg
    for gid, _, _, cx, cz, w, d, h, _, dach, tuer in GEBAEUDE:
        tz = _tuer_z(cz, d, tuer)
        ziel = min((v + (2.0 if tuer == "n" else -2.0) for v in STRASSEN), key=lambda v: abs(v - tz))
        za, zb = sorted((tz, ziel))
        px = cx - w / 2 + 1.8 if dach == "bauhof" else cx
        flaechen.append(([(px - 0.75, 0, za), (px + 0.75, 0, za), (px + 0.75, 0, zb), (px - 0.75, 0, zb)], (0, 1, 0), (205, 200, 188), "strasse", None))

    # ---------- Gebäude ----------
    for gid, name, agent, cx, cz, w, d, h, farbe, dach, tuer in GEBAEUDE:
        c = hex_rgb(farbe)
        x0, x1, z0, z1 = cx - w / 2, cx + w / 2, cz - d / 2, cz + d / 2
        tz = _tuer_z(cz, d, tuer)
        vorn = 1 if tuer == "s" else -1
        weiss = (245, 243, 236)
        oben = h
        if dach == "bibliothek":
            flaechen += _box(x0, 0, z0, x1, h, z1, c, gid=gid)
            flaechen += fenster(x0, 0, z0, x1, h, z1, gid, muster)
            flaechen += _box(x0 - 0.2, h, z0 - 0.2, x1 + 0.2, h + 0.5, z1 + 0.2, weiss, gid=gid)
            for i in range(3):  # Stufen
                flaechen += _box(cx - 2.2 + i * 0.2, 0, tz + vorn * (1.4 - i * 0.4) - 0.2, cx + 2.2 - i * 0.2, 0.15 * (i + 1), tz + vorn * (1.4 - i * 0.4) + 0.2, (220, 215, 205), gid=gid)
            for sx in (-1.8, -0.6, 0.6, 1.8):
                flaechen += prisma(cx + sx, tz + vorn * 0.5, 0.45, h, 0.2, 8, weiss, gid=gid)
            flaechen += _box(x0 + 0.3, h - 0.6, tz + vorn * 0.3 - 0.4, x1 - 0.3, h, tz + vorn * 0.3 + 0.4, weiss, gid=gid)
        elif dach == "gericht":
            flaechen += _box(x0, 0, z0, x1, h, z1, (235, 230, 220), gid=gid)
            flaechen += fenster(x0, 0, z0, x1, h, z1, gid, muster)
            for i in range(3):
                flaechen += _box(x0 - 0.4 + i * 0.2, 0, tz + vorn * (1.9 - i * 0.5) - 0.25, x1 + 0.4 - i * 0.2, 0.18 * (i + 1), tz + vorn * (1.9 - i * 0.5) + 0.25, (215, 210, 200), gid=gid)
            for i in range(6):
                flaechen += prisma(x0 + 0.4 + i * (w - 0.8) / 5, tz + vorn * 0.9, 0.5, h, 0.24, 8, weiss, gid=gid)
            dz0, dz1 = sorted((z0, tz + vorn * 1.3))
            flaechen += _box(x0 - 0.2, h, dz0 - 0.2, x1 + 0.2, h + 0.4, dz1 + 0.2, weiss, gid=gid)
            mz = (dz0 + dz1) / 2
            for zz, s_ in ((dz0 - 0.2, -1), (dz1 + 0.2, 1)):  # Giebeldreiecke
                flaechen.append(flaeche([(x0 - 0.2, h + 0.4, zz), (x1 + 0.2, h + 0.4, zz), (cx, h + 2.0, zz)], weiss, "wand", gid, innen=(cx, h + 1, mz)))
            for s_ in (-1, 1):  # Dachflächen
                xs = x0 - 0.3 if s_ < 0 else x1 + 0.3
                flaechen.append(flaeche([(xs, h + 0.4, dz0 - 0.3), (xs, h + 0.4, dz1 + 0.3), (cx, h + 2.0, dz1 + 0.3), (cx, h + 2.0, dz0 - 0.3)], c, "dach", gid, innen=(cx, h, mz)))
            oben = h + 2.0
        elif dach == "rathaus":
            flaechen += _box(x0, 0, z0, x1, h, z1, c, gid=gid)
            flaechen += fenster(x0, 0, z0, x1, h, z1, gid, muster)
            flaechen += _box(x0 - 0.2, h, z0 - 0.2, x1 + 0.2, h + 0.35, z1 + 0.2, (255, 220, 120), gid=gid)
            flaechen += _box(cx - 1.4, h, cz - 1.4, cx + 1.4, h + 2.8, cz + 1.4, c, gid=gid)
            flaechen += _box(cx - 1.6, h + 2.8, cz - 1.6, cx + 1.6, h + 3.1, cz + 1.6, (255, 220, 120), gid=gid)
            flaechen += _pyramide(cx - 1.5, h + 3.1, cz - 1.5, cx + 1.5, cz + 1.5, 1.8, (40, 90, 80), gid)
            kugeln.append(((cx, h + 1.5, cz + vorn * 1.45), 0.8, (255, 255, 255), gid))   # Uhr
            flaechen += _box(cx - 1.8, 2.6, tz + vorn * 0.1, cx + 1.8, 2.8, tz + vorn * 1.0, (255, 220, 120), gid=gid)  # Balkon
            oben = h + 4.9
        elif dach == "bank":
            flaechen += _box(x0, 0, z0, x1, h, z1, c, gid=gid)
            flaechen += fenster(x0, 0, z0, x1, h, z1, gid, muster)
            flaechen += _box(x0 - 0.3, h - 0.5, z0 - 0.3, x1 + 0.3, h + 0.2, z1 + 0.3, (212, 175, 55), gid=gid)
            flaechen += _box(x0 - 0.15, h + 0.2, z0 - 0.15, x1 + 0.15, h + 0.6, z1 + 0.15, (235, 230, 220), gid=gid)
            for sx in (-2.2, -1.2, 1.2, 2.2):
                flaechen += prisma(cx + sx, tz + vorn * 0.45, 0, h - 0.5, 0.22, 8, (235, 230, 220), gid=gid)
            flaechen += _box(cx - 0.9, 0, tz - 0.05, cx + 0.9, 2.0, tz + 0.05, (212, 175, 55), gid=gid)  # Tresortür
            oben = h + 0.6
        elif dach == "markthalle":
            flaechen += _box(x0, 0, z0, x1, h, z1, (220, 200, 160), gid=gid)
            flaechen += fenster(x0, 0, z0, x1, h, z1, gid, muster)
            for xx in (x0 - 0.3, x1 + 0.3):  # Giebel
                flaechen.append(flaeche([(xx, h, z0 - 0.4), (xx, h, z1 + 0.4), (xx, h + 2.4, cz)], (220, 200, 160), "wand", gid, innen=(cx, h + 1, cz)))
            for s_ in (-1, 1):
                zz = z0 - 0.6 if s_ < 0 else z1 + 0.6
                flaechen.append(flaeche([(x0 - 0.4, h - 0.2, zz), (x1 + 0.4, h - 0.2, zz), (x1 + 0.4, h + 2.5, cz), (x0 - 0.4, h + 2.5, cz)], c, "dach", gid, innen=(cx, h, cz)))
            for i in range(3):  # Marktstände vor der Halle
                sx = x0 + 1.0 + i * (w - 2.0) / 2
                sz = tz + vorn * 2.3
                flaechen += _box(sx - 0.8, 0, sz - 0.5, sx + 0.8, 0.9, sz + 0.5, (150, 110, 70))
                farbe_s = ((227, 53, 13), (255, 203, 5), (42, 117, 187))[i]
                flaechen.append(flaeche([(sx - 1.0, 1.9, sz - 0.8), (sx + 1.0, 1.9, sz - 0.8), (sx + 1.0, 1.6, sz + 0.8), (sx - 1.0, 1.6, sz + 0.8)], farbe_s, "dach", innen=(sx, 0, sz)))
                for px in (-0.9, 0.9):
                    flaechen += _box(sx + px - 0.05, 0, sz - 0.05, sx + px + 0.05, 1.8, sz + 0.05, (90, 70, 50))
            oben = h + 2.5
        elif dach == "laden":
            flaechen += _box(x0, 0, z0, x1, h, z1, c, gid=gid)
            flaechen += fenster(x0, 2.0, z0, x1, h, z1, gid, muster)
            sz = tz + vorn * 0.04
            flaechen.append(flaeche([(x0 + 0.4, 0.4, sz), (cx - 0.7, 0.4, sz), (cx - 0.7, 2.0, sz), (x0 + 0.4, 2.0, sz)], (170, 215, 240), "fenster_an", gid, innen=(cx, 1, cz)))
            flaechen.append(flaeche([(cx + 0.7, 0.4, sz), (x1 - 0.4, 0.4, sz), (x1 - 0.4, 2.0, sz), (cx + 0.7, 2.0, sz)], (170, 215, 240), "fenster_an", gid, innen=(cx, 1, cz)))
            for i in range(6):  # gestreifte Markise
                a = x0 + i * w / 6
                flaechen.append(flaeche([(a, 2.3, tz + vorn * 1.3), (a + w / 6, 2.3, tz + vorn * 1.3), (a + w / 6, 2.9, tz), (a, 2.9, tz)],
                                        (255, 255, 255) if i % 2 else c, "dach", gid, innen=(cx, 0, cz)))
            flaechen += _box(x0 + 0.4, h, cz - 0.15, x1 - 0.4, h + 1.0, cz + 0.15, (255, 255, 255), gid=gid)  # Ladenschild
            oben = h + 1.0
        elif dach == "studio":
            flaechen += _box(x0, 0, z0, x1, h, z1, c, gid=gid)
            flaechen += fenster(x0, 0, z0, x1, h, z1, gid, muster)
            sz = tz + vorn * 0.06
            flaechen.append(flaeche([(x0 + 0.5, h * 0.6, sz), (x1 - 0.5, h * 0.6, sz), (x1 - 0.5, h * 0.6 + 0.8, sz), (x0 + 0.5, h * 0.6 + 0.8, sz)], (227, 53, 13), "fenster_an", gid, innen=(cx, 1, cz)))
            flaechen += _box(cx + 0.6, h, cz - 0.1, cx + 0.8, h + 3.0, cz + 0.1, (235, 235, 240), gid=gid)  # Antenne
            kugeln.append(((cx + 0.7, h + 3.15, cz), 0.3, (227, 53, 13), gid))
            flaechen += prisma(cx - 1.2, cz, h, h + 0.5, 0.15, 6, (200, 200, 210), gid=gid)
            kugeln.append(((cx - 1.2, h + 1.1, cz), 0.85, (235, 238, 245), gid))   # Satellitenschüssel
            oben = h + 2.2
        elif dach == "observatorium":
            flaechen += prisma(cx, cz, 0, h, min(w, d) / 2, 14, c, gid=gid)
            flaechen += prisma(cx, cz, h, h + 0.3, min(w, d) / 2 + 0.2, 14, (235, 235, 240), gid=gid)
            kugeln.append(((cx, h + 0.3, cz), min(w, d) / 2 - 0.1, (223, 231, 245), gid))
            flaechen += box_gedreht(cx + 1.0, h + 1.2, cz - 0.6, 0.5, 0.5, 2.6, 35, (60, 70, 90))   # Teleskop
            for i in range(6):  # runde Fenster
                a = 2 * math.pi * i / 6
                r = min(w, d) / 2 + 0.03
                for yy in (1.2, 3.0):
                    kugeln.append(((cx + r * math.cos(a), yy, cz + r * math.sin(a)), 0.28, (255, 226, 120) if gid in aktiv and (i + int(yy)) % 3 else (22, 30, 52), gid))
            flaechen += _box(cx - 0.6, 0, tz - (0.1 if tuer == "s" else -0.1) - 0.05, cx + 0.6, 1.6, tz + 0.05, (40, 30, 28), gid=gid)
            oben = h + 2.4
        elif dach == "werkstatt":
            flaechen += _box(x0, 0, z0, x1, h, z1, c, gid=gid)
            flaechen += fenster(x0, 0, z0, x1, h, z1, gid, muster)
            zaehne = 3
            for i in range(zaehne):  # Sägezahndach mit Glas
                a, b = x0 + i * w / zaehne, x0 + (i + 1) * w / zaehne
                flaechen.append(flaeche([(a, h, z0), (a, h, z1), (b, h + 1.4, z1), (b, h + 1.4, z0)], tuple(int(v * 0.8) for v in c), "dach", gid, innen=(a + 0.5, h - 1, cz)))
                flaechen.append(flaeche([(b, h, z0), (b, h + 1.4, z0), (b, h + 1.4, z1), (b, h, z1)], (170, 215, 240), "fenster_an", gid, innen=(b - 1, h, cz)))
                flaechen.append(flaeche([(a, h, z0), (b, h, z0), (b, h + 1.4, z0)], c, "wand", gid, innen=(cx, h, cz)))
                flaechen.append(flaeche([(a, h, z1), (b, h + 1.4, z1), (b, h, z1)], c, "wand", gid, innen=(cx, h, cz)))
            flaechen += prisma(x0 + 0.8, z0 + 0.8, h, h + 2.6, 0.35, 8, (150, 90, 70), gid=gid)  # Schornstein
            oben = h + 1.6
        elif dach == "kiosk":
            flaechen += _box(x0, 0, z0, x1, h, z1, c, gid=gid)
            for i in range(4):
                a = x0 + i * w / 4
                flaechen.append(flaeche([(a, 1.9, tz + vorn * 0.9), (a + w / 4, 1.9, tz + vorn * 0.9), (a + w / 4, 2.4, tz), (a, 2.4, tz)],
                                        (255, 255, 255) if i % 2 else (15, 139, 141), "dach", gid, innen=(cx, 0, cz)))
            flaechen += _box(x0 - 0.1, h, z0 - 0.1, x1 + 0.1, h + 0.25, z1 + 0.1, (255, 255, 255), gid=gid)
            flaechen += _box(x1 + 0.1, 0, tz - 0.4, x1 + 0.6, 1.2, tz + 0.4, (240, 240, 235), gid=gid)  # Zeitungsständer
            oben = h + 0.3
        elif dach == "bauhof":
            # Baucontainer als Büro, Lagerplatz mit Zaun, Kran und Material
            flaechen += _box(x0, 0, z0 + 1.0, x0 + 3.6, h, z1, c, gid=gid)
            flaechen += fenster(x0, 0, z0 + 1.0, x0 + 3.6, h, z1, gid, muster)
            flaechen += _box(x0, h, z0 + 1.0, x0 + 3.6, h + 0.15, z1, (90, 90, 95), gid=gid)
            flaechen += _box(x0 + 0.2, h + 0.15, z0 + 1.2, x0 + 3.4, h + 0.15 + h * 0.9, z1 - 0.2, (52, 120, 190), gid=gid)  # 2. Container
            flaechen += fenster(x0 + 0.2, h + 0.15, z0 + 1.2, x0 + 3.4, h + 0.15 + h * 0.9, z1 - 0.2, gid, muster)
            for i in range(9):   # Bauzaun
                xx = x0 + 3.9 + i * 0.4
                flaechen += _box(xx, 0, z1 - 0.05, xx + 0.05, 1.0, z1 + 0.05, (200, 200, 205), gid=gid)
            flaechen += _box(x0 + 3.9, 0.9, z1 - 0.03, x1 + 0.4, 1.0, z1 + 0.03, (227, 53, 13), gid=gid)
            mx, mz = x1 - 0.6, z0 + 0.8   # Kran
            flaechen += _box(mx - 0.25, 0, mz - 0.25, mx + 0.25, 8.0, mz + 0.25, (240, 185, 0), gid=gid)
            flaechen += _box(mx - 3.0, 7.6, mz - 0.18, mx + 1.6, 8.0, mz + 0.18, (240, 185, 0), gid=gid)
            flaechen += _box(mx + 1.0, 7.0, mz - 0.35, mx + 1.6, 7.6, mz + 0.35, (120, 120, 125), gid=gid)      # Gegengewicht
            flaechen += _box(mx - 2.45, 3.6, mz - 0.02, mx - 2.4, 7.6, mz + 0.02, (60, 60, 65), gid=gid)       # Seil
            flaechen += _box(mx - 2.9, 2.9, mz - 0.4, mx - 1.95, 3.6, mz + 0.4, (160, 110, 70), gid=gid)        # Last
            for i, farbe in enumerate(((180, 130, 80), (160, 115, 70), (200, 150, 95))):   # Bretter-Stapel
                flaechen += _box(x0 + 4.2, i * 0.25, z0 + 0.4 + i * 0.05, x0 + 5.8, i * 0.25 + 0.22, z0 + 1.4 - i * 0.05, farbe, gid=gid)
            flaechen += _pyramide(x0 + 4.7, 0, z0 + 2.2, x0 + 5.9, z0 + 3.4, 0.9, (190, 170, 140), gid)          # Sandhaufen
            oben = 6.0
        # Tür (außer Observatorium, das hat eine eigene)
        if dach == "bauhof":
            flaechen += _box(x0 + 1.25, 0, tz - 0.05, x0 + 2.35, 1.5, tz + 0.05, (55, 40, 32), gid=gid)
        elif dach != "observatorium":
            flaechen += _box(cx - 0.55, 0, tz - 0.05, cx + 0.55, 1.5, tz + 0.05, (55, 40, 32), gid=gid)
        # schwebendes Symbol
        sy = oben + (1.0 if dach == "rathaus" else 2.2 if dach == "bauhof" else 2.2)
        sx_ = x0 + 1.8 if dach == "bauhof" else cx   # Bauhof: Symbol über dem Container, nicht im Kran
        sf, sk = symbol(gid, sx_, sy, cz)
        flaechen += sf
        kugeln += sk
        info[gid] = {"name": name, "agent": agent, "mitte": (cx, oben / 2, cz), "oben": (sx_, sy + 2.6, cz)}
    def frei(x, z, rand):
        if any(abs(x - v) < 2.0 + rand for v in STRASSEN) or (15.5 < x < 26.5 and 21.5 < z < 26.5):
            return False
        return all(not (g[3] - g[5] / 2 - rand - 1 < x < g[3] + g[5] / 2 + rand + 1 and g[4] - g[6] / 2 - rand - 3 < z < g[4] + g[6] / 2 + rand + 3) for g in GEBAEUDE)

    for bx, bz in BAEUME:
        if not frei(bx, bz, 0.8):
            continue
        groesse = 0.8 + (zlib.crc32(f"{bx}{bz}".encode()) % 50) / 100
        flaechen += _box(bx - 0.15, 0, bz - 0.15, bx + 0.15, 0.9, bz + 0.15, (110, 80, 50))
        gruen = [(78, 150, 72), (98, 160, 70), (64, 135, 80)][zlib.crc32(f"{bz}".encode()) % 3]
        kugeln.append(((bx, 0.9 + groesse, bz), groesse, (gruen[0] + int(groesse * 15), gruen[1], gruen[2]), None))
        kugeln.append(((bx + 0.3, 1.25 + groesse * 1.3, bz - 0.2), groesse * 0.6, (gruen[0] + 25, gruen[1] + 20, gruen[2]), None))
        for k_ in range(3):   # Blumen am Fuß
            wk = (zlib.crc32(f"{bx}{bz}{k_}".encode()) % 628) / 100
            kugeln.append(((bx + math.cos(wk) * 1.0, 0.12, bz + math.sin(wk) * 1.0), 0.14,
                           [(255, 130, 160), (255, 214, 90), (250, 250, 245), (190, 140, 255)][k_ % 4], None))
    for lx, lz in LATERNEN:
        flaechen += _box(lx - 0.06, 0, lz - 0.06, lx + 0.06, 2.4, lz + 0.06, (60, 60, 70))
        kugeln.append(((lx, 2.55, lz), 0.2, (255, 236, 150), None))
    return flaechen, kugeln, info


# ---------------------------------------------------------------- Leben
def _auf_weg(weg, s):
    """Position und Blickwinkel nach Strecke s auf einem geschlossenen Weg."""
    stuecke = []
    for i in range(len(weg)):
        a, b = weg[i], weg[(i + 1) % len(weg)]
        stuecke.append((a, b, math.hypot(b[0] - a[0], b[1] - a[1])))
    gesamt = sum(l for _, _, l in stuecke) or 1
    s %= gesamt
    for a, b, l in stuecke:
        if s <= l:
            k = s / l if l else 0
            return a[0] + (b[0] - a[0]) * k, a[1] + (b[1] - a[1]) * k, math.degrees(math.atan2(b[1] - a[1], b[0] - a[0])) - 90
        s -= l
    return weg[0][0], weg[0][1], 0


GROESSE_FIGUR = 1.9  # Leute etwas größer als echt, damit man sie im Video erkennt


def figur(x, z, winkel, hemd, merkmal, t, laeuft):
    """Eine Person mit Job-Merkmal. Gibt (Flächen, Kugeln) zurück."""
    g = GROESSE_FIGUR
    f, k = [], []
    a = math.radians(winkel)
    vor = (-math.sin(a), math.cos(a))
    seite = (math.cos(a), math.sin(a))

    def teil(ds, dy, dv, b, h, t_, farbe):  # ds = seitlich, dv = nach vorn (in Figur-Einheiten)
        f.extend(box_gedreht(x + (seite[0] * ds + vor[0] * dv) * g, dy * g, z + (seite[1] * ds + vor[1] * dv) * g,
                             b * g, h * g, t_ * g, winkel, farbe))

    def kugel(ds, dy, dv, r, farbe):
        k.append(((x + (seite[0] * ds + vor[0] * dv) * g, dy * g, z + (seite[1] * ds + vor[1] * dv) * g), r * g, farbe))

    schritt = math.sin(t * 7) * 0.12 if laeuft else 0
    hc = hex_rgb(hemd)
    for sgn in (-1, 1):
        teil(0.09 * sgn, 0, schritt * sgn, 0.12, 0.45, 0.12, (40, 45, 60))          # Beine
        teil(0.25 * sgn, 0.5, -schritt * sgn, 0.1, 0.38, 0.1, hc)                    # Arme
    teil(0, 0.45, 0, 0.38, 0.45, 0.22, hc)                                            # Körper
    kugel(0, 1.06, 0, 0.16, HAUT)                                                     # Kopf
    haar = HAARE[zlib.crc32(hemd.encode()) % len(HAARE)]
    if merkmal not in ("helm",):
        kugel(0, 1.17, -0.075, 0.135, haar)                                           # Haare (oben/hinten)
    for sgn in (-1, 1):
        kugel(0.06 * sgn, 1.08, 0.145, 0.028, (35, 30, 40))                           # Augen
    kugel(0, 1.0, 0.15, 0.03, (215, 120, 110))                                        # Mund/Lächeln
    if merkmal == "lupe":
        # Der Researcher: Brille, roter Schal, großes Buch und eine dicke goldene Lupe
        for sgn in (-1, 1):
            kugel(0.065 * sgn, 1.08, 0.16, 0.05, (40, 40, 55))
            kugel(0.065 * sgn, 1.08, 0.175, 0.032, (190, 225, 250))
        teil(0, 0.86, 0.02, 0.36, 0.08, 0.26, (205, 45, 55))                          # Schal
        teil(0.1, 0.7, 0.14, 0.08, 0.2, 0.04, (205, 45, 55))
        lupe_y = 0.95 + math.sin(t * 2.2) * 0.06
        teil(0.27, lupe_y - 0.22, 0.3, 0.05, 0.2, 0.05, (110, 70, 40))                # Griff
        kugel(0.27, lupe_y, 0.32, 0.15, (255, 203, 5))
        kugel(0.27, lupe_y, 0.36, 0.11, (200, 235, 255))
        teil(-0.25, 0.62, 0.2, 0.26, 0.32, 0.1, (150, 60, 45))                      # Buch
        teil(-0.25, 0.62, 0.26, 0.2, 0.26, 0.02, (245, 235, 210))
    elif merkmal == "hammer":
        teil(0.25, 0.85 + abs(math.sin(t * 3)) * 0.25, 0.3, 0.22, 0.1, 0.12, (120, 80, 40))
        teil(0, 1.18, 0, 0.3, 0.06, 0.3, (20, 20, 25))                               # Barett
    elif merkmal == "idee":
        kugel(0, 1.55 + math.sin(t * 3) * 0.08, 0, 0.17, (255, 226, 120) if int(t * 2) % 4 else (255, 250, 210))
    elif merkmal == "geldsack":
        kugel(0.25, 0.55, 0.28, 0.18, (230, 185, 40))
    elif merkmal == "kette":
        teil(0, 1.2, 0, 0.26, 0.26, 0.26, (30, 30, 36))                               # Zylinder
        teil(0, 1.2, 0, 0.38, 0.03, 0.38, (30, 30, 36))
        teil(0, 0.72, 0.12, 0.26, 0.08, 0.02, (255, 203, 5))
        teil(-0.3, 0.95 + math.sin(t * 5) * 0.12, 0, 0.1, 0.35, 0.1, hc)             # winkt
    elif merkmal == "klemmbrett":
        teil(0.2, 0.7, 0.28, 0.22, 0.3, 0.04, (245, 245, 240))
    elif merkmal == "kisten":
        teil(0, 0.6, 0.3, 0.34, 0.22, 0.26, (240, 200, 120))
        teil(0, 0.84, 0.3, 0.34, 0.22, 0.26, (42, 157, 143))
    elif merkmal == "schild":
        teil(0, 0.45, 0.01, 0.4, 0.4, 0.24, (255, 255, 255))                          # Schürze
        teil(0, 0, 0.5, 0.05, 0.9, 0.05, (90, 70, 50))
        teil(0, 0.75, 0.5, 0.5, 0.35, 0.05, (255, 255, 255))
    elif merkmal == "zeitung":
        teil(0, 1.18, 0, 0.34, 0.08, 0.34, (60, 60, 70))                            # Schiebermütze
        hoch = 0.95 + (math.sin(t * 2.5) > 0.7) * 0.2                                # winkt mit der Zeitung
        teil(0.27, hoch, 0.3, 0.32, 0.4, 0.03, (245, 245, 238))
        teil(-0.3, 0.55, 0.05, 0.2, 0.3, 0.32, (200, 170, 120))                     # Umhängetasche
    elif merkmal == "helm":
        kugel(0, 1.16, 0, 0.17, (255, 203, 5))                                        # Bauhelm
        teil(0, 1.1, 0.03, 0.42, 0.04, 0.42, (255, 203, 5))
        teil(0.25, 0.75, 0.3, 0.3, 0.22, 0.03, (120, 170, 230))                       # Bauplan
    elif merkmal == "kamera":
        teil(0.25, 0.95, 0.3, 0.26, 0.2, 0.32, (25, 25, 30))
        kugel(0.25, 1.08, 0.48, 0.05, (227, 53, 13) if int(t * 2) % 2 else (90, 20, 10))
        for sgn in (-1, 0, 1):
            teil(0.25 + 0.15 * sgn, 0, 0.3, 0.04, 0.95, 0.04, (60, 60, 70))           # Stativ
    return f, k


def leben(t, blick=None):
    """Alles, was sich bewegt, zum Zeitpunkt t (Sekunden): (Flächen, Kugeln).
    blick: {haus: winkel} – diese Person dreht sich zur Kamera (Nahaufnahme) und bleibt dafür stehen."""
    f, k = [], []
    blick = blick or {}
    for p in LEUTE:
        if p.get("haus") in blick:
            pos, _w = person_pos(p["haus"], t)
            ff, kk = figur(pos[0], pos[2], blick[p["haus"]], p["hemd"], p["merkmal"], t, False)
        elif "weg" in p:
            x, z, w = _auf_weg(p["weg"], t * p["tempo"] + (zlib.crc32(p["hemd"].encode()) % 10))
            ff, kk = figur(x, z, w, p["hemd"], p["merkmal"], t, True)
        else:
            x, z, w = p["platz"]
            ff, kk = figur(x, z, w + math.sin(t * 0.8) * 8, p["hemd"], p["merkmal"], t, False)
        f += ff
        k += kk
    for a in AUTOS:
        x, z, w = _auf_weg(a["weg"], t * a["tempo"])
        c = hex_rgb(a["farbe"])
        f += box_gedreht(x, 0.2, z, 1.4, 0.75, 2.8, w, c)
        f += box_gedreht(x, 0.95, z, 1.25, 0.55, 1.4, w, (200, 225, 245))
        for vz in (-0.9, 0.9):
            for vx in (-0.72, 0.72):
                ra, ca_, sa_ = math.radians(w), 0, 0
                ca_, sa_ = math.cos(ra), math.sin(ra)
                f += box_gedreht(x + vx * ca_ - vz * sa_, 0, z + vx * sa_ + vz * ca_, 0.15, 0.45, 0.5, w, (25, 25, 30))
    return f, [(p, r, farbe, None) for p, r, farbe in k]


# ---------------------------------------------------------------- Kamera & Zeichnen
class Kamera:
    def __init__(self, yaw=35, pitch=32, ziel=MITTE, zoom=1.0, breite=1080, hoehe=1920, y_mitte=0.5):
        self.yaw, self.pitch, self.ziel, self.zoom = yaw, pitch, ziel, zoom
        self.breite, self.hoehe, self.y_mitte = breite, hoehe, y_mitte
        a, b = math.radians(yaw), math.radians(pitch)
        self.ca, self.sa, self.cb, self.sb = math.cos(a), math.sin(a), math.cos(b), math.sin(b)
        self.s = breite / 56 * zoom
        self.vorn_grenze = None   # Nahaufnahme: alles, was näher an der Kamera liegt, weglassen (wie eine Nah-Ebene)

    def projiziere(self, p):
        x, y, z = p[0] - self.ziel[0], p[1] - self.ziel[1], p[2] - self.ziel[2]
        xr = x * self.ca - z * self.sa
        zr = x * self.sa + z * self.ca
        return (self.breite / 2 + xr * self.s, self.hoehe * self.y_mitte - (y * self.cb - zr * self.sb) * self.s, y * self.sb + zr * self.cb)

    def sichtbar(self, n):
        zr = n[0] * self.sa + n[2] * self.ca
        return n[1] * self.sb + zr * self.cb > 0.01


LICHT = (-0.45, 0.8, -0.35)


def schattierung(farbe, n, art):
    if art == "fenster_an":
        return farbe
    l = math.sqrt(sum(c * c for c in LICHT))
    d = max(0.0, (n[0] * LICHT[0] + n[1] * LICHT[1] + n[2] * LICHT[2]) / l)
    f = 0.64 + 0.40 * d
    warm = (1.04, 1.0, 0.92) if d > 0.3 else (0.97, 0.98, 1.04)   # Sonne warm, Schatten leicht kühl
    return tuple(min(255, int(c * f * w_)) for c, w_ in zip(farbe, warm))


def _wippen(gid, t):
    return 0.3 * math.sin(t * 2 + zlib.crc32(gid.encode()) % 7)


def _zur_kamera(pts, n, gid, kamera, t):
    """Dreht ein Symbol um die Hochachse seines Gebäudes, sodass es zur Kamera schaut, und lässt es wippen."""
    cx, cz = SYMBOL_MITTE.get(gid, (0, 0))
    sa, ca, dy = kamera.sa, kamera.ca, _wippen(gid, t)
    neu = [(cx + (p[0] - cx) * ca + (p[2] - cz) * sa, p[1] + dy, cz - (p[0] - cx) * sa + (p[2] - cz) * ca) for p in pts]
    return neu, (n[0] * ca + n[2] * sa, n[1], -n[0] * sa + n[2] * ca)


def zeichnen(draw, kamera, flaechen, kugeln, versatz=(0, 0), skal=1.0, t=0.0):
    """Maler-Algorithmus. Gibt Bildschirm-Umrisse der Gebäude zurück."""
    liste = []
    for pts, n, farbe, art, gid in flaechen:
        if art not in ("boden", "strasse", "symbol") and not kamera.sichtbar(n):
            continue
        if art == "symbol":
            pts, n = _zur_kamera(pts, n, gid, kamera, t)
        proj = [kamera.projiziere(p) for p in pts]
        tiefe = sum(p[2] for p in proj) / len(proj)
        if art in ("fenster", "fenster_an"):
            tiefe += 0.05
        if kamera.vorn_grenze is not None and art not in ("boden", "strasse") and min(p[2] for p in proj) > kamera.vorn_grenze:
            continue
        if art == "boden":
            tiefe = -1e9
        elif art == "strasse":
            tiefe = -1e8 + proj[0][2] * 0  # Straßen, Plätze, Wege immer unten
        liste.append((tiefe, "poly", [((x + versatz[0]) * skal, (y + versatz[1]) * skal) for x, y, _ in proj], schattierung(farbe, n, art), gid))
    for (p, r, farbe, gid) in kugeln:
        if gid and gid.endswith("#s"):
            gid = gid[:-2]
            p = _zur_kamera([p], (0, 0, 1), gid, kamera, t)[0][0]
        x, y, tf = kamera.projiziere(p)
        if kamera.vorn_grenze is not None and tf - r > kamera.vorn_grenze:
            continue
        liste.append((tf + r * 0.5, "kugel", ((x + versatz[0]) * skal, (y + versatz[1]) * skal, r * kamera.s * skal), farbe, gid))
    liste.sort(key=lambda e: e[0])
    umrisse = {}
    for _, typ, geo, farbe, gid in liste:
        if typ == "poly":
            draw.polygon(geo, fill=farbe)
            if gid:
                xs, ys = [g[0] for g in geo], [g[1] for g in geo]
                u = umrisse.setdefault(gid, [1e9, 1e9, -1e9, -1e9])
                u[0], u[1], u[2], u[3] = min(u[0], *xs), min(u[1], *ys), max(u[2], *xs), max(u[3], *ys)
        else:
            x, y, r = geo
            draw.ellipse([x - r, y - r, x + r, y + r], fill=farbe)
            if r > 3:
                hl = tuple(min(255, int(c * 1.15 + 20)) for c in farbe)
                draw.ellipse([x - r * 0.55, y - r * 0.65, x - r * 0.05, y - r * 0.2], fill=hl)
    return umrisse


def wolken(draw, breite, hoehe, t, skal=1.0):
    """Ziehende Wolken im Himmel (2D, hinter der Stadt)."""
    for i, (y, g, v) in enumerate([(0.12, 1.0, 9), (0.22, 0.7, 6), (0.08, 0.55, 4)]):
        x = ((t * v * 6 + i * 420) % (breite + 600)) - 300
        r = 60 * g
        for dx, dy, rr in ((0, 0, 1.0), (r * 0.9, r * 0.15, 0.8), (-r * 0.9, r * 0.2, 0.75), (r * 0.4, -r * 0.35, 0.8)):
            draw.ellipse([(x + dx - r * rr) * skal, (hoehe * y + dy - r * rr * 0.75) * skal,
                          (x + dx + r * rr) * skal, (hoehe * y + dy + r * rr * 0.75) * skal], fill=(255, 255, 255, 215))


CODE = {"boden": "b", "strasse": "s", "symbol": "y", "fenster": "f", "fenster_an": "f", "dach": "d", "wand": "w", "figur": "x"}


def fuer_browser():
    """Das Stadtmodell kompakt für die Stadtansicht (dort dreht und zeichnet JavaScript es)."""
    flaechen, kugeln, info = modell()
    f = []
    for pts, n, farbe, art, gid in flaechen:
        f.append([[round(c, 2) for p in pts for c in p], [round(c, 2) for c in n],
                  "#%02x%02x%02x" % schattierung(farbe, n, art), CODE.get(art, "w"), gid or ""])
    k = [[[round(c, 2) for c in p], round(r, 2), "#%02x%02x%02x" % farbe, gid or ""] for p, r, farbe, gid in kugeln]
    return {"f": f, "k": k, "mitte": MITTE, "leute": LEUTE, "autos": AUTOS, "licht": LICHT,
            "info": {g: {"name": v["name"], "agent": v["agent"], "oben": v["oben"], "mitte": v["mitte"]} for g, v in info.items()}}
