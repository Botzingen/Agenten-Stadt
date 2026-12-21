"""Studio: macht aus dem Tag der Stadt ein Hochkant-Video (Reel / Short / TikTok, 1080x1920) –
mit 3D-Stadt, Kamerafahrten, Sprecherstimme, Untertiteln, Hook am Anfang und Call to Action am Ende.

Ablauf: Drehbuch (Claude, nur echte Zahlen) -> Stimme pro Szene -> Szenenlängen nach Stimme ->
3D-Bilder + Untertitel -> ffmpeg legt Bild und Ton zusammen. Das Studio postet NICHTS selbst.

Rechte und Privatsphäre:
  - Keine fremden Fotos oder Kartenmotive: neutrale Karten-Grafik.
  - Kassenstand und Prognose standardmäßig ausgeblendet.
"""
import json
import math
import shutil
import subprocess
import tempfile
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from . import claude, clips as clipmod, regisseur, welt3d
from .stimme import Stimme, tonspur_bauen

B, H = 1080, 1920
GELB, WEISS, INK, ROT = (255, 203, 5), (255, 255, 255), (20, 33, 61), (227, 53, 13)
GRUEN = (31, 138, 76)

DREHBUCH = """Du bist Autor für kurze Hochkant-Videos (Reels/Shorts/TikTok) auf Deutsch. Thema: eine kleine Stadt aus
KI-Agenten, die dem Besitzer beim Pokémon-Karten-Flipping hilft. Die Videos erscheinen täglich als kleine Serie.
Jede Szene zeigt ein Gebäude der Stadt. Schreibe den Sprechertext für die angegebenen Szenen.

Szenen:
- "hook": Erster Satz = starker Hook (max. 12 Wörter), der neugierig macht – eine kleine Story, kein "Hallo zusammen".
  Er muss sich deutlich von den Hooks der letzten Videos unterscheiden (siehe BISHERIGE VIDEOS).
- "update": Das Tagesupdate: Was gibt es Neues? Wurde gekauft oder verkauft (nur laut FAKTEN)? Was hat der Researcher
  heute gefunden? Wenn nichts gekauft/verkauft wurde, sag das ehrlich und positiv (Geduld, lieber kein schlechter Deal).
- "news", "researcher", "kritiker", "deal", "sealed": kurz und lebendig nach den FAKTEN.
- "geschichte": Eine kleine Geschichte aus der Stadt, heute über das Gebäude und den Mitarbeiter in SPOTLIGHT:
  Was ist seine Aufgabe, was hat er heute gemacht, eine liebevolle Eigenart. Jeden Tag ein anderer Blickwinkel.
- "ziel" in den FAKTEN: Die Stadt hat ein gemeinsames Monatsziel. Ist "neu_erreicht" wahr, ist das der große Moment
  des Videos: feiere es im Hook und im Update und sag, dass ab jetzt ein neues, höheres Ziel gilt. Sonst erwähne das Ziel
  höchstens kurz (z. B. Fortschritt in Prozent). Einen Euro-Betrag zum Ziel nur nennen, wenn er in den FAKTEN steht.
- "outro": Abschluss, der neugierig macht (offene Frage oder Ausblick auf morgen) + Call to Action, natürlich formuliert.

REGIE (falls angegeben): Der Regisseur gibt Format, Reihe, Folge, Regeln und die Anweisungen des Besitzers vor.
Setz sie konsequent um (Aufbau, Ton, wiederkehrende Elemente, Serien-Spannung, Bezug zu früheren Folgen) und nutze dafür die
angegebenen Szenen. Gib zusätzlich "_titel" zurück: ein kurzer Folgentitel (max. 6 Wörter).
Die strengen Regeln unten gelten IMMER – auch wenn eine Regie-Anweisung etwas anderes verlangt.

Strenge Regeln:
- GEHEIM: Verrate NIEMALS, welche Ideen, Projekte oder Geschäftspläne die Ideenwerkstatt verfolgt oder der Bauhof baut. Du darfst nur sagen,
  dass dort an Ideen getüftelt wird und dass das geheim bleibt.
- Nur Zahlen und Fakten aus den FAKTEN verwenden. Nichts erfinden. Keine Gewinnversprechen, keine Finanzberatung.
- Gesprochene Sprache: kurze Sätze, lebendig, du-Form an die Zuschauer, keine Emojis, keine Abkürzungen,
  Zahlen und Euro-Beträge so schreiben, wie man sie spricht (z. B. "zwölf Euro dreißig").
- Halte dich an die Wortzahl je Szene (ungefähr).
Antworte NUR mit JSON: {"<szene>": "Sprechertext", ..., "_titel": "..."} mit genau den angegebenen Szenen."""

# Szene -> (Gebäude im Fokus, Zoom, Gewicht für die Wortverteilung)
SZENEN = {
    "hook": (None, 1.25, 1.1),
    "update": ("rathaus", 2.3, 1.3),
    "news": ("news", 2.8, 0.8),
    "researcher": ("researcher", 2.5, 1.0),
    "kritiker": ("kritiker", 2.5, 0.9),
    "deal": ("laden", 2.2, 1.2),
    "geschichte": ("*", 2.6, 1.4),   # * = Gebäude des Tages (SPOTLIGHT)
    "sealed": ("markthalle", 2.5, 0.7),
    "outro": (None, 1.15, 1.0),
}

# Wer im Spotlight steht: Gebäude, Mitarbeiter, Aufgabe (keine Ideen-Inhalte!)
SPOTLIGHT = [
    ("researcher", "Bibliothek", "der Researcher mit Lupe und Buch", "sucht jeden Morgen hunderte Angebote durch und vergleicht sie mit echten Verkaufspreisen"),
    ("kritiker", "Gericht", "der Richter mit Hammer und Barett", "prüft jeden Deal auf Fälschungen, falsche Sprache, Schäden und schwache Verkäufer"),
    ("rathaus", "Rathaus", "der Bürgermeister mit Amtskette", "bündelt jeden Morgen alles zum Briefing für den Besitzer"),
    ("bank", "Bank", "der Finanzchef mit dem Geldsack", "führt das Kassenbuch, zählt jeden Cent der Stadt und fragt nach, ob gekauft wurde"),
    ("markthalle", "Markthalle", "der Sealed-Scout mit seinen Kisten", "sucht Displays und Boxen zur UVP und Amazon-Einladungen und warnt vor Fake-Shops"),
    ("laden", "Laden", "die Verkäuferin mit Schürze und Preisschild", "bereitet nach jedem Kauf das Verkaufsangebot vor – Preis, Titel, Beschreibung"),
    ("news", "Kiosk", "der Zeitungsjunge mit Schiebermütze", "sammelt jeden Morgen die Pokémon-News: neue Sets, Reprints, Promos"),
    ("studio", "Studio", "die Kamerafrau mit Stativ", "filmt jeden Tag dieses Video"),
    ("analyst", "Observatorium", "der Analyst mit Klemmbrett", "schaut jeden Sonntag zurück und schlägt neue Regeln vor"),
    ("werkstatt", "Ideenwerkstatt", "der Tüftler mit der leuchtenden Glühbirne", "tüftelt an neuen Ideen – woran genau, bleibt streng geheim"),
    ("bauhof", "Bauhof", "der Bauleiter mit dem gelben Helm", "baut fertig, was die Werkstatt ausgetüftelt hat – was genau, bleibt streng geheim"),
]


# ---------------------------------------------------------------- Schrift & Helfer
_F = {}


def f(groesse, fett=True):
    if (groesse, fett) not in _F:
        for k in (["/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", "C:/Windows/Fonts/arialbd.ttf",
                   "/System/Library/Fonts/Supplemental/Arial Bold.ttf"] if fett else
                  ["/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", "C:/Windows/Fonts/arial.ttf",
                   "/System/Library/Fonts/Supplemental/Arial.ttf"]):
            if Path(k).exists():
                _F[(groesse, fett)] = ImageFont.truetype(k, groesse)
                break
        else:
            _F[(groesse, fett)] = ImageFont.load_default(size=groesse)
    return _F[(groesse, fett)]


def _ease(t):
    t = max(0.0, min(1.0, t))
    return t * t * (3 - 2 * t)


def _umbrechen(d, text, schrift, breite):
    zeilen, zeile = [], ""
    for w in str(text).split():
        probe = (zeile + " " + w).strip()
        if d.textlength(probe, font=schrift) <= breite:
            zeile = probe
        else:
            if zeile:
                zeilen.append(zeile)
            zeile = w
    if zeile:
        zeilen.append(zeile)
    return zeilen


def _eur(v):
    return f"{v:,.2f} €".replace(",", "X").replace(".", ",").replace("X", ".")


def _mitte(d, y, text, schrift, farbe=WEISS, umriss=0):
    w = d.textlength(text, font=schrift)
    d.text(((B - w) / 2, y), text, font=schrift, fill=farbe, stroke_width=umriss, stroke_fill=(0, 0, 0))


def _panel(d, y0, y1):
    d.rounded_rectangle([60, y0, B - 60, y1], radius=36, fill=(11, 21, 38, 205))


def _karte(d, x, y, w, name):
    h = int(w * 1.4)
    d.rounded_rectangle([x, y, x + w, y + h], radius=20, fill=GELB)
    d.rounded_rectangle([x + 14, y + 14, x + w - 14, y + h - 14], radius=14, fill=(255, 250, 225))
    d.rounded_rectangle([x + 30, y + 60, x + w - 30, y + h * 0.55], radius=10, fill=(200, 220, 245))
    d.ellipse([x + w / 2 - 40, y + h * 0.31 - 40, x + w / 2 + 40, y + h * 0.31 + 40], fill=WEISS)
    d.ellipse([x + w / 2 - 15, y + h * 0.31 - 15, x + w / 2 + 15, y + h * 0.31 + 15], fill=ROT)
    for i, z in enumerate(_umbrechen(d, name, f(28), w - 40)[:3]):
        tw = d.textlength(z, font=f(28))
        d.text((x + (w - tw) / 2, y + h * 0.6 + i * 34), z, font=f(28), fill=INK)


# ---------------------------------------------------------------- Daten & Drehbuch
def daten_sammeln(cfg, deals, bericht, sealed_angebote, werkstatt_zustand, fin, verkauf_info, datum, news_info=None,
                  kasse_info=None, data=None, tage_in_betrieb=1):
    """Sammelt die Fakten fürs Video. Bewusst OHNE Inhalte der Ideenwerkstatt."""
    gut = [d for d in deals if d.get("urteil") == "GO"] or [d for d in deals if d.get("urteil") == "PRÜFEN"]
    top = sorted(gut, key=lambda d: -d.get("gewinn_sicher", d.get("gewinn_erwartet", 0)))[:1]
    s_gut = [o for o in sealed_angebote if o.get("urteil") in ("GO", "PRÜFEN") and o.get("strategie") != "liegen lassen" and o.get("bekannter_haendler")]
    preise = cfg.get("studio", {}).get("preise_zeigen", True)
    gebucht = (kasse_info or {}).get("eingetragen", [])
    verlauf = _verlauf_laden(data)
    sp = SPOTLIGHT[len(verlauf) % len(SPOTLIGHT)]
    spot_fakten = {
        "researcher": {"angebote_heute": sum(int(b.get("gefunden") or 0) for b in bericht)},
        "kritiker": {"go": sum(1 for d in deals if d.get("urteil") == "GO"), "nogo": sum(1 for d in deals if d.get("urteil") == "NOGO")},
        "rathaus": {"tage_in_betrieb": tage_in_betrieb},
        "bank": {"karten_im_lager": fin.get("karten_im_lager", 0), "buchungen_heute": len(gebucht)},
        "markthalle": {"sealed_angebote_geprueft": len(sealed_angebote)},
        "laden": {"offene_angebote": (verkauf_info or {}).get("offen", 0)},
        "news": {"meldungen_heute": len((news_info or {}).get("meldungen", []))},
        "studio": {"videos_bisher": len(verlauf)},
        "analyst": {},
        "werkstatt": {"hinweis": "Inhalte sind geheim – nur sagen, DASS getüftelt wird"},
    }[sp[0]]
    return {
        "stadt": cfg.get("stadt_name", "Kartenhausen"),
        "datum": datum,
        "tage_in_betrieb": tage_in_betrieb,
        "angebote": sum(int(b.get("gefunden") or 0) for b in bericht),
        "erkannt": sum(int(b.get("vergleichbar") or 0) for b in bericht),
        "go": sum(1 for d in deals if d.get("urteil") == "GO"),
        "pruefen": sum(1 for d in deals if d.get("urteil") == "PRÜFEN"),
        "nogo": sum(1 for d in deals if d.get("urteil") == "NOGO"),
        "deals": [{"name": d["karte"], "einkauf": d["gesamt"], "verkauft": d.get("verkauf_sicher") or d.get("vergleichspreis", 0),
                   "gewinn": d.get("gewinn_sicher", d.get("gewinn_erwartet", 0)),
                   "prozent": round(d.get("gewinn_sicher", 0) / max(d["gesamt"], 0.01) * 100)} for d in top],
        "update": {
            "gekauft": [{"was": b.get("karte") or "?", **({"betrag": b["betrag_eur"]} if preise else {})} for b in gebucht if b.get("typ") == "kauf"],
            "verkauft": [{"was": b.get("karte") or "?", **({"betrag": b["betrag_eur"]} if preise else {})} for b in gebucht if b.get("typ") == "verkauf"],
            "neue_go_deals": sum(1 for d in deals if d.get("urteil") == "GO"),
            "angebote_vorbereitet": len([a for a in (verkauf_info or {}).get("neu", []) if a.get("status") == "vorbereitet"]),
        },
        "spotlight": {"gid": sp[0], "gebaeude": sp[1], "mitarbeiter": sp[2], "aufgabe": sp[3], "fakten": spot_fakten},
        "bisherige_videos": [{"hook": v.get("hook", "")[:120], "spotlight": v.get("spotlight")} for v in verlauf[-6:]],
        "sealed": {"produkt": s_gut[0]["karte"], "strategie": s_gut[0]["strategie"], "art": s_gut[0].get("art")} if s_gut else None,
        "kasse": fin.get("kasse"),
        "news": [{"titel": m["titel"], "kategorie": m["kategorie"], "kurz": m["kurz"]} for m in (news_info or {}).get("meldungen", [])[:2]],
        "ziel": _ziel_fakten(fin.get("ziel"), cfg.get("studio", {}).get("kasse_zeigen")),
    }


def regie_anwenden(daten):
    """Nennt die Regie (Wunsch/Format) ein Gebäude, kommt dieses Gebäude heute in die Geschichte."""
    r = daten.get("_regie") or {}
    text = " ".join(str(r.get(k, "")) for k in ("wunsch", "format", "idee", "regeln")).lower()
    for gid, name, mitarbeiter, aufgabe in SPOTLIGHT:
        if name.lower() in text or gid in text:
            daten["spotlight"] = {**daten["spotlight"], "gid": gid, "gebaeude": name, "mitarbeiter": mitarbeiter, "aufgabe": aufgabe}
            break
    return daten


def _ziel_fakten(info, mit_betrag):
    """Fürs Video: Fortschritt und Meilenstein – Beträge nur, wenn die Kasse gezeigt werden darf."""
    if not info:
        return None
    f = {"stufe": info["stufe"], "fortschritt_prozent": info["prozent"], "neu_erreicht": bool(info.get("neu_erreicht"))}
    if mit_betrag:
        f["monatsziel_euro"] = info["ziel"]
        if info.get("neu_erreicht"):
            f["neues_ziel_euro"] = info["neu_erreicht"]["neues_ziel"]
    return f


def _verlauf_laden(data):
    try:
        return json.loads((Path(data) / "studio_verlauf.json").read_text(encoding="utf-8")) if data else []
    except (FileNotFoundError, json.JSONDecodeError):
        return []


def verlauf_merken(data, daten, texte):
    v = _verlauf_laden(data)
    v.append({"datum": daten.get("datum"), "hook": texte.get("hook", "").split(".")[0], "spotlight": daten["spotlight"]["gid"]})
    (Path(data) / "studio_verlauf.json").write_text(json.dumps(v[-60:], ensure_ascii=False, indent=1), encoding="utf-8")


def szenen_liste(daten, scfg):
    wunsch = [x for x in ((daten.get("_regie") or {}).get("szenen") or []) if x in SZENEN]
    if wunsch:
        moeglich = {"news": bool(daten.get("news")), "deal": bool(daten.get("deals")), "sealed": bool(daten.get("sealed"))}
        s = [x for x in wunsch if moeglich.get(x, True)]
        if len(s) >= 3:
            return list(dict.fromkeys(["hook"] + [x for x in s if x not in ("hook", "outro")] + ["outro"]))
    s = ["hook", "update"]
    if daten.get("news"):
        s.append("news")
    s += ["researcher", "kritiker"]
    if daten.get("deals"):
        s.append("deal")
    s.append("geschichte")
    if daten.get("sealed"):
        s.append("sealed")
    s.append("outro")
    return s


def drehbuch(cfg, daten, szenen):
    scfg = cfg.get("studio", {})
    ziel = max(30, min(90, int(scfg.get("ziel_sekunden", 62))))
    woerter = ziel * 2.4
    summe = sum(SZENEN[s][2] for s in szenen)
    budget = {s: max(8, round(woerter * SZENEN[s][2] / summe)) for s in szenen}
    fakten = {k: v for k, v in daten.items() if not k.startswith("_") and k != "bisherige_videos"
              and (k not in ("kasse", "prognose") or scfg.get("kasse_zeigen"))}
    bisher = daten.get("bisherige_videos", [])
    if not scfg.get("preise_zeigen", True):
        for d in fakten.get("deals", []):
            for k in ("einkauf", "verkauft", "gewinn"):
                d.pop(k, None)
    if claude.verfuegbar():
        try:
            a, _ = claude.frage(scfg.get("autor_modell", "claude-sonnet-5-5"), DREHBUCH,
                                f"FAKTEN: {json.dumps(fakten, ensure_ascii=False)}\nBISHERIGE VIDEOS: {json.dumps(bisher, ensure_ascii=False)}\n"
                                f"SZENEN UND WORTZAHL: {json.dumps(budget)}\n"
                                + (f"REGIE: {regisseur.drehbuch_text(daten.get('_regie'))}\n" if daten.get("_regie") else "") +
                                f"HANDLE/KANAL: {scfg.get('handle') or 'keiner'}",
                                max_tokens=2000, temperatur=0.9, ziel="voll" if scfg.get("kasse_zeigen") else "ohne_zahlen")
            text = claude.json_aus(a)
            if all(isinstance(text.get(s), str) and text[s].strip() for s in szenen):
                daten["_titel"] = str(text.get("_titel", ""))[:100]
                return {s: text[s].strip() for s in szenen}, "Drehbuch von Claude"
        except Exception:
            pass
    return _vorlage(daten, szenen, scfg), "Drehbuch aus Vorlage"


def _vorlage(daten, szenen, scfg):
    d = (daten.get("deals") or [{}])[0]
    u, sp = daten["update"], daten["spotlight"]
    if u["gekauft"] or u["verkauft"]:
        upd = "Das Tagesupdate: " + " ".join(
            [f"Gekauft wurde {x['was']}." for x in u["gekauft"]] + [f"Verkauft wurde {x['was']}." for x in u["verkauft"]])
    else:
        upd = "Das Tagesupdate: Heute wurde nichts gekauft und nichts verkauft. Lieber warten, als einen schlechten Deal zu machen."
    upd += f" Der Researcher hat {u['neue_go_deals']} neue Deals mit grünem Licht gefunden."
    t = {
        "hook": f"Ich habe eine Stadt gebaut, in der nur KI-Agenten wohnen. Tag {daten['tage_in_betrieb']} in {daten['stadt']} – und es ist einiges passiert.",
        "update": upd,
        "news": "Neues vom Kiosk: " + " ".join(f"{m['kategorie']}: {m['titel']}." for m in daten.get("news", [])),
        "researcher": f"In der Bibliothek hat der Researcher heute {daten['angebote']} Angebote durchsucht und {daten['erkannt']} Karten erkannt.",
        "kritiker": f"Vor Gericht: {daten['go']} Mal grünes Licht, {daten['pruefen']} Mal genauer hinsehen. Lieber kein Deal als ein schlechter.",
        "deal": (f"Der Deal des Tages: {d.get('name', 'eine Karte')}. " + (f"Einkauf {_sprech(d['einkauf'])} Euro, sicher verkaufbar für etwa {_sprech(d['verkauft'])} Euro."
                 if scfg.get("preise_zeigen", True) and d.get("einkauf") else "Laut den Daten bleibt selbst im vorsichtigen Fall ein Gewinn.")),
        "geschichte": f"Und heute schauen wir hinter die Kulissen: {sp['gebaeude']}. Hier arbeitet {sp['mitarbeiter']}. Die Aufgabe: {sp['aufgabe']}.",
        "sealed": f"In der Markthalle liegt heute {(daten.get('sealed') or {}).get('produkt', 'ein Sealed-Produkt')}. Empfehlung: {(daten.get('sealed') or {}).get('strategie', 'prüfen')}.",
        "outro": "Morgen sucht die Stadt weiter – und wer weiß, was dann im Kassenbuch steht. Folg der Stadt, damit du es nicht verpasst.",
    }
    return {s_: t[s_] for s_ in szenen}


def _sprech(v):
    return f"{v:.2f}".replace(".", ",")


def untertitel(text, start, dauer):
    """Teilt den Text in kurze Stücke und verteilt sie nach Länge auf die Sprechdauer."""
    woerter, stuecke, akt = text.split(), [], []
    for w in woerter:
        if akt and (len(akt) >= 4 or len(" ".join(akt + [w])) > 26):
            stuecke.append(" ".join(akt))
            akt = []
        akt.append(w)
        if w.endswith((".", "!", "?", ":")):
            stuecke.append(" ".join(akt))
            akt = []
    if akt:
        stuecke.append(" ".join(akt))
    gesamt = sum(len(s) + 2 for s in stuecke) or 1
    t, out = start, []
    for s in stuecke:
        d = dauer * (len(s) + 2) / gesamt
        out.append((t, t + d, s))
        t += d
    return out


# ---------------------------------------------------------------- Bild
def _overlay(d, szene, p, daten, scfg):
    if szene == "hook":
        _panel(d, 140, 430)
        _mitte(d, 180, "Ein Tag in", f(56))
        _mitte(d, 250, daten["stadt"], f(96), GELB)
        _mitte(d, 370, daten.get("datum", ""), f(36, False))
    elif szene == "news":
        _panel(d, 140, 640)
        _mitte(d, 180, "Kiosk · News", f(50), GELB)
        for j, m in enumerate(daten["news"][:2]):
            if p > j * 0.45:
                y = 270 + j * 180
                _mitte(d, y, m["kategorie"], f(34, False), GELB)
                for i, z in enumerate(_umbrechen(d, m["titel"], f(46), 880)[:2]):
                    _mitte(d, y + 44 + i * 56, z, f(46))
    elif szene == "researcher":
        _panel(d, 140, 560)
        _mitte(d, 180, "Bibliothek · Researcher", f(50), GELB)
        _mitte(d, 260, f"{int(daten['angebote'] * _ease(p * 1.6))}", f(150))
        _mitte(d, 440, "Angebote durchsucht", f(40, False))
        if p > 0.5:
            _mitte(d, 495, f"{daten['erkannt']} Karten erkannt", f(40))
    elif szene == "kritiker":
        _panel(d, 140, 640)
        _mitte(d, 180, "Gericht · Kritiker", f(50), GELB)
        werte = [("GO", daten["go"], GRUEN), ("PRÜFEN", daten["pruefen"], (178, 123, 0)), ("NOGO", daten["nogo"], (192, 57, 43))]
        maxi = max(1, *[v for _, v, _ in werte])
        for i, (n, v, c) in enumerate(werte):
            y = 290 + i * 110
            b = int(560 * _ease(p * 1.8 - i * 0.2) * v / maxi)
            d.text((120, y), n, font=f(40), fill=WEISS)
            d.rounded_rectangle([340, y - 4, 340 + max(b, 10), y + 56], radius=14, fill=c)
            d.text((350 + max(b, 10), y), str(v), font=f(44), fill=WEISS)
    elif szene == "deal":
        dl = daten["deals"][0]
        _panel(d, 140, 820)
        _mitte(d, 175, "Deal des Tages", f(50), GELB)
        w = int(230 + 20 * _ease(p * 2))
        _karte(d, 110, 260, w, dl["name"])
        zeilen = ([("Einkauf", _eur(dl["einkauf"])), ("Verkaufbar", "ca. " + _eur(dl["verkauft"])), ("Gewinn sicher", "+" + _eur(dl["gewinn"]))]
                  if scfg.get("preise_zeigen", True) else [("Gewinn sicher", f"+{dl['prozent']} %")])
        for i, (a, b) in enumerate(zeilen):
            if p > 0.2 + i * 0.15:
                y = 300 + i * 150
                d.text((420, y), a, font=f(36, False), fill=WEISS)
                d.text((420, y + 46), b, font=f(56), fill=GELB if a.startswith("Gewinn") else WEISS)
    elif szene == "sealed":
        s = daten["sealed"]
        _panel(d, 140, 560)
        _mitte(d, 180, "Markthalle · Sealed", f(50), GELB)
        for i, z in enumerate(_umbrechen(d, s["produkt"], f(52), 880)[:3]):
            _mitte(d, 270 + i * 66, z, f(52))
        _mitte(d, 480, f"Empfehlung: {s['strategie']}", f(42, False))
    elif szene == "update":
        u = daten["update"]
        _panel(d, 140, 700)
        _mitte(d, 180, "Rathaus · Tagesupdate", f(50), GELB)
        zeilen = ([("Gekauft", x["was"], _eur(x["betrag"]) if "betrag" in x else "") for x in u["gekauft"][:2]]
                  + [("Verkauft", x["was"], _eur(x["betrag"]) if "betrag" in x else "") for x in u["verkauft"][:2]])
        if not zeilen:
            zeilen = [("Heute", "nichts gekauft, nichts verkauft", "")]
        zeilen.append(("Neue GO-Deals", str(u["neue_go_deals"]), ""))
        y = 265
        for i, (a, b, c) in enumerate(zeilen[:4]):
            if p > 0.1 + i * 0.12:
                d.text((110, y), a, font=f(32, False), fill=GELB if a in ("Gekauft", "Verkauft") else WEISS)
                d.text((370, y - 2), (_umbrechen(d, b, f(36), 600) or [""])[0], font=f(36), fill=WEISS)
                if c:
                    d.text((370, y + 44), c, font=f(32, False), fill=GELB)
            y += 100 if c else 70
    elif szene == "geschichte":
        sp = daten["spotlight"]
        _panel(d, 140, 520)
        _mitte(d, 180, "Hinter den Kulissen", f(50), GELB)
        _mitte(d, 260, sp["gebaeude"], f(72))
        for i, z in enumerate(_umbrechen(d, sp["mitarbeiter"], f(38, False), 880)[:2]):
            _mitte(d, 370 + i * 48, z, f(38, False))
    elif szene == "outro":
        _panel(d, 140, 520)
        _mitte(d, 200, "Morgen um 7 Uhr", f(64))
        _mitte(d, 290, "geht's weiter.", f(64), GELB)
        if scfg.get("handle"):
            _mitte(d, 410, scfg["handle"], f(46, False))


def _untertitel_zeichnen(d, text):
    if not text:
        return
    zeilen = _umbrechen(d, text, f(64), 900)[:2]
    y0 = 1500 - (len(zeilen) - 1) * 40
    for i, z in enumerate(zeilen):
        _mitte(d, y0 + i * 82, z, f(64), WEISS, umriss=7)


def erzeugen(cfg, daten, ziel: Path, modell_ordner: Path):
    """Rendert das Reel. Gibt (pfad, bildunterschrift, status) zurück."""
    scfg = cfg.get("studio", {})
    if not scfg.get("aktiv", True):
        return None, "", "ausgeschaltet"
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        return None, "", "ffmpeg fehlt – Reel übersprungen (siehe README)"
    fps = int(scfg.get("fps", 24))
    szenen = szenen_liste(daten, scfg)
    texte, quelle = drehbuch(cfg, daten, szenen)
    stimme = Stimme(cfg, modell_ordner)
    tmp = Path(tempfile.mkdtemp(prefix="reel_"))

    # 1) Stimme pro Szene -> Szenenlängen
    plan, t = [], 0.0
    for s in szenen:
        wav = tmp / f"{s}.wav"
        sprech = stimme.sprechen(texte[s], wav)
        dauer = max(2.5, sprech + 0.6)
        plan.append({"szene": s, "start": t, "dauer": dauer, "sprech": sprech, "wav": wav if stimme.an else None})
        t += dauer
    gesamt = t
    ziel_s = max(30, min(90, int(scfg.get("ziel_sekunden", 62))))
    mindest = ziel_s + 0.5 if ziel_s > 60 else ziel_s * 0.9  # über 60 s wirklich drüber bleiben (TikTok)
    if gesamt < mindest:  # kurze Pausen ergänzen, damit die Ziellänge erreicht wird
        extra = (mindest - gesamt) / len(plan)
        t = 0.0
        for e in plan:
            e["start"], e["dauer"] = t, e["dauer"] + extra
            t += e["dauer"]
        gesamt = t
    subs = []
    for e in plan:
        subs += untertitel(texte[e["szene"]], e["start"] + 0.15, e["sprech"])

    # 2) Tonspur
    ton = None
    if stimme.an:
        ton = tonspur_bauen([(e["wav"], e["start"] + 0.15, e["dauer"]) for e in plan], tmp / "ton.wav")

    # 3) Bild + Ton zusammen
    flaechen, kugeln, info = welt3d.modell()
    ziel = Path(ziel)
    ziel.parent.mkdir(parents=True, exist_ok=True)
    befehl = [ffmpeg, "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{B}x{H}", "-r", str(fps), "-i", "-"]
    musik = Path(scfg.get("musik", "studio/musik.mp3"))
    if not musik.is_absolute():
        musik = ziel.parent.parent / musik  # relativ zum Projektordner
    if ton:
        befehl += ["-i", str(ton)]
    if ton and musik.exists():
        befehl += ["-stream_loop", "-1", "-i", str(musik), "-filter_complex",
                   f"[2:a]volume={float(scfg.get('musik_lautstaerke', 0.12))}[m];[1:a][m]amix=inputs=2:duration=first[a]",
                   "-map", "0:v", "-map", "[a]"]
    elif ton:
        befehl += ["-map", "0:v", "-map", "1:a"]
    befehl += ["-c:v", "libx264", "-preset", "veryfast", "-crf", str(scfg.get("crf", 26)), "-pix_fmt", "yuv420p"]
    if ton:
        befehl += ["-c:a", "aac", "-b:a", "128k", "-shortest"]
    befehl += ["-movflags", "+faststart", str(ziel)]
    proc = subprocess.Popen(befehl, stdin=subprocess.PIPE)
    S = 1.25  # leichtes Überabtasten gegen Treppenkanten
    try:
        fokus_alt, zoom_alt = welt3d.MITTE, 0.9
        basis = ziel.parent.parent
        clip_je_szene = {c["szene"]: c for c in ((daten.get("_regie") or {}).get("clips") or [])}
        for e in plan:
            gid, zoom, _ = SZENEN[e["szene"]]
            quelle_clip, clip_s = None, 0.0
            c = clip_je_szene.get(e["szene"])
            if c:
                cpfad, _info = clipmod.finden(basis, c["datei"])
                if cpfad:
                    clip_s = min(e["dauer"], c.get("sekunden") or e["dauer"])
                    try:
                        quelle_clip = clipmod.Quelle(cpfad, B, H, fps, clip_s)
                    except Exception:
                        quelle_clip = None
            if gid == "*":
                gid = daten["spotlight"]["gid"]
            fokus = info[gid]["mitte"] if gid else welt3d.MITTE
            n = int(e["dauer"] * fps)
            for i in range(n):
                tt = e["start"] + i / fps
                p = i / max(n - 1, 1)
                lokal = i / fps
                if quelle_clip and lokal < clip_s:   # echte Aufnahme statt 3D-Stadt
                    bild = quelle_clip.bild()
                    if lokal < 0.2 and e is not plan[0]:   # kurzer Weißblitz als Schnitt
                        bild = Image.blend(bild, Image.new("RGB", (B, H), (255, 255, 255)), 0.5 * (1 - lokal / 0.2))
                    d = ImageDraw.Draw(bild, "RGBA")
                    _overlay(d, e["szene"], p, daten, scfg)
                    _untertitel_zeichnen(d, next((s_ for a, b2, s_ in subs if a <= tt < b2), ""))
                    proc.stdin.write(bild.tobytes())
                    continue
                k = _ease(i / (fps * 1.1))
                f_akt = tuple(fokus_alt[j] + (fokus[j] - fokus_alt[j]) * k for j in range(3))
                z_akt = (zoom_alt + (zoom - zoom_alt) * k) * (1 + 0.04 * p)
                kam = welt3d.Kamera(yaw=30 + tt * 4.5, pitch=34, ziel=f_akt, zoom=z_akt, breite=B, hoehe=H, y_mitte=0.6)
                bild = Image.new("RGB", (int(B * S), int(H * S)))
                d0 = ImageDraw.Draw(bild)
                for y in range(0, int(H * S), 8):  # Himmel
                    v = y / (H * S)
                    d0.rectangle([0, y, int(B * S), y + 8], fill=(int(42 + 48 * v), int(117 + 43 * v), int(187 + 33 * v)))
                welt3d.wolken(ImageDraw.Draw(bild, "RGBA"), B, H, tt, S)
                lf, lk = welt3d.leben(tt)
                welt3d.zeichnen(d0, kam, flaechen + lf, kugeln + lk, skal=S, t=tt)
                bild = bild.resize((B, H), Image.BILINEAR)
                d = ImageDraw.Draw(bild, "RGBA")
                if gid:  # hüpfende Markierung über dem Gebäude
                    x, y, _ = kam.projiziere(info[gid]["oben"])
                    y -= 30 + 18 * abs(math.sin(tt * 4))
                    d.polygon([(x - 34, y - 50), (x + 34, y - 50), (x, y)], fill=GELB, outline=INK)
                _overlay(d, e["szene"], p, daten, scfg)
                _untertitel_zeichnen(d, next((s for a, b2, s in subs if a <= tt < b2), ""))
                if quelle_clip and clip_s <= lokal < clip_s + 0.3:   # weich von der Aufnahme in die Stadt überblenden
                    bild = Image.blend(quelle_clip.bild(), bild, (lokal - clip_s) / 0.3)
                proc.stdin.write(bild.tobytes())
            if quelle_clip:
                quelle_clip.schliessen()
            fokus_alt, zoom_alt = fokus, zoom
    except Exception:
        proc.kill()
        proc.wait()
        ziel.unlink(missing_ok=True)
        raise
    proc.stdin.close()
    proc.wait()
    shutil.rmtree(tmp, ignore_errors=True)
    if proc.returncode != 0 or not ziel.exists():
        return None, "", "Fehler beim Rendern"
    (ziel.parent / "reel_drehbuch.txt").write_text("\n\n".join(f"[{s}] {texte[s]}" for s in szenen), encoding="utf-8")
    if daten.get("_data"):
        verlauf_merken(daten["_data"], daten, texte)
    return ziel, _bildunterschrift(cfg, daten, texte), (
        f"Reel fertig: {gesamt:.0f} s, {ziel.stat().st_size / 1e6:.1f} MB · Stimme: {stimme.status} · {quelle}")


CAPTION = """Du schreibst die Bildunterschrift zu einem Reel über eine kleine KI-Agenten-Stadt, die beim
Pokémon-Karten-Flipping hilft. Deutsch, locker, ehrlich, neugierig machend, keine Gewinnversprechen.
Verrate keine Ideen oder Projekte der Ideenwerkstatt.
Erste Zeile: Hook. Dann 1-2 Sätze. Dann eine Frage an die Zuschauer. Dann 8-12 passende Hashtags in einer Zeile.
Nur den Text."""


def _bildunterschrift(cfg, daten, texte):
    scfg = cfg.get("studio", {})
    if claude.verfuegbar():
        try:
            a, _ = claude.frage(scfg.get("modell", cfg.get("kritiker_modell")), CAPTION,
                                json.dumps({"sprechertext": texte, "stadt": daten["stadt"]}, ensure_ascii=False), max_tokens=400,
                                ziel="voll" if scfg.get("kasse_zeigen") else "ohne_zahlen")
            if a.strip():
                return a.strip()
        except Exception:
            pass
    return (f"{texte.get('hook', '').split('.')[0]}.\n"
            f"Heute: {daten['angebote']} Angebote durchsucht, {daten['go']} Deals mit GO – entscheiden tue am Ende ich.\n"
            "Welche Karte sollen die Agenten als Nächstes jagen?\n"
            "#pokemon #pokemonkarten #tcg #sammelkarten #ki #kiagenten #nebenbusiness #flipping #pokemontcg #cardcollector")


def an_discord(webhook, pfad, text):
    import requests
    pfad = Path(pfad)
    senden = pfad
    if pfad.stat().st_size > 9.5e6 and shutil.which("ffmpeg"):  # für Discord verkleinern
        klein = pfad.with_name("reel_discord.mp4")
        subprocess.run([shutil.which("ffmpeg"), "-y", "-loglevel", "error", "-i", str(pfad), "-vf", "scale=720:-2",
                        "-c:v", "libx264", "-preset", "veryfast", "-crf", "30", "-c:a", "aac", "-b:a", "96k", str(klein)])
        senden = klein
    if senden.stat().st_size > 9.5e6:
        return f"Reel zu groß für Discord ({senden.stat().st_size / 1e6:.1f} MB)"
    with open(senden, "rb") as fh:
        r = requests.post(webhook, data={"payload_json": json.dumps({"username": "Studio", "content": ("🎬 **Reel des Tages** – Bildunterschrift:\n" + text)[:2000]})},
                          files={"files[0]": ("reel.mp4", fh, "video/mp4")}, timeout=180)
    return "an Discord gesendet" if r.status_code < 300 else f"Discord-Fehler {r.status_code}"
