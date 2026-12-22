"""Studio: macht aus dem Tag der Stadt ein Hochkant-Video (Reel / Short / TikTok, 1080x1920) –
mit 3D-Stadt, Kamerafahrten, Sprecherstimme, Untertiteln, Hook am Anfang und Call to Action am Ende.

Ablauf: Drehbuch (Claude, nur echte Zahlen) -> Stimme pro Szene -> Szenenlängen nach Stimme ->
3D-Bilder + Untertitel -> ffmpeg legt Bild und Ton zusammen. Das Studio postet NICHTS selbst.

Rechte und Privatsphäre:
  - Keine fremden Fotos oder Kartenmotive: neutrale Karten-Grafik.
  - Kassenstand und Prognose standardmäßig ausgeblendet.
"""
import json
import re
import math
import shutil
import subprocess
import tempfile
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

from . import claude, clips as clipmod, regisseur, reelgrafik as rg, sfx, welt3d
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
- "verpasst": Heute gab es keinen Deal – stattdessen die spannendste Karte, die KNAPP durchgefallen ist (FAKTEN "verpasst":
  Name, Qualitäts-Punkte, schwächster Punkt). Ehrlich erzählen, warum die Stadt sie nicht genommen hat
  (z. B. Set nicht sicher erkannt, zu wenige Vergleichspreise). Spannend, aber ohne zu behaupten, es wäre ein Deal gewesen.
- "geschichte": Eine kleine Geschichte aus der Stadt, heute über das Gebäude und den Mitarbeiter in SPOTLIGHT:
  Was ist seine Aufgabe, was hat er heute gemacht, eine liebevolle Eigenart. Jeden Tag ein anderer Blickwinkel.
- "ziel" in den FAKTEN: Die Stadt hat ein gemeinsames Monatsziel. Ist "neu_erreicht" wahr, ist das der große Moment
  des Videos: feiere es im Hook und im Update und sag, dass ab jetzt ein neues, höheres Ziel gilt. Sonst erwähne das Ziel
  höchstens kurz (z. B. Fortschritt in Prozent). Einen Euro-Betrag zum Ziel nur nennen, wenn er in den FAKTEN steht.
- "outro": Abschluss, der neugierig macht (offene Frage oder Ausblick auf morgen) + Call to Action, natürlich formuliert.

SPRECHER: Zwei Hosts moderieren im Wechsel – SPRECHER JE SZENE sagt, wer welche Szene spricht. Jede Szene spricht nur
diese eine Person. Sie dürfen sich locker den Ball zuspielen ("Ben, was sagt der Kritiker?" – "Mia, du glaubst es nicht…"),
wie zwei befreundete Creator. Schreib so, dass man den Wechsel spürt, aber ohne Begrüßungsfloskeln.
Charaktere (in jeder Folge gleich, das macht die Serie): MIA ist die Optimistin – begeistert, sieht überall Chancen,
feiert kleine Erfolge. BEN ist der Skeptiker – trocken, hinterfragt alles, freut sich heimlich doch; sein Running Gag:
"Ich glaub's erst, wenn's im Kassenbuch steht." Ihre freundliche Reibung (nie gemein) trägt die Folge.

REGIE (falls angegeben): Der Regisseur gibt Format, Reihe, Folge, Regeln und die Anweisungen des Besitzers vor.
Setz sie konsequent um (Aufbau, Ton, wiederkehrende Elemente, Serien-Spannung, Bezug zu früheren Folgen) und nutze dafür die
angegebenen Szenen. Gib zusätzlich "_titel" zurück: ein kurzer Folgentitel (max. 6 Wörter).

Gib IMMER "_hooktext" zurück: 3 bis 6 Wörter, die in der ersten Sekunde riesig im Bild stehen und neugierig machen
(z. B. "Meine KI-Stadt hat heute zugeschlagen"). Keine Zahlen, die nicht in den FAKTEN stehen.
Die strengen Regeln unten gelten IMMER – auch wenn eine Regie-Anweisung etwas anderes verlangt.

Strenge Regeln:
- GEHEIM: Verrate NIEMALS, welche Ideen, Projekte oder Geschäftspläne die Ideenwerkstatt verfolgt oder der Bauhof baut. Du darfst nur sagen,
  dass dort an Ideen getüftelt wird und dass das geheim bleibt.
- Nur Zahlen und Fakten aus den FAKTEN verwenden. Nichts erfinden. Keine Gewinnversprechen, keine Finanzberatung.
- Creator-Sprache wie ein gehypter TikTok-Creator, der seinen Followern etwas Krasses erzählt: kurze, knackige Sätze
  (meist unter 12 Wörtern), du-Form, locker und umgangssprachlich. Gern "Leute", Ausrufe ("Wahnsinn!", "Moment mal…",
  "Und dann: ZACK!"), rhetorische Fragen. Höchstens EINE Spannungspause "…" pro Szene – der Text muss durchgehend
  fließen, ohne Leerlauf. Höchstens EIN Wort pro Szene
  in GROSSBUCHSTABEN zur Betonung. Keine Emojis, keine Abkürzungen. Nicht übertreiben oder lügen: Die Begeisterung kommt
  aus dem Ton, die Fakten bleiben ehrlich (an Tagen ohne Deal kein Fake-Hype – dann ist eben das "Warum" spannend).
  Jede Szene endet mit einem kleinen Haken, der zum Weiterschauen zieht. Englische Begriffe wie Deal, Researcher, Sealed,
  Flip oder Hype sind erlaubt.
  Beispiel-Ton: "Leute, Tag zwölf in Botzingen – und heute ist was passiert! Der Researcher durchsucht 142 Angebote…
  und dann: ZACK, ein echter Deal! Aber Moment mal… der Kritiker ist skeptisch. Schlagen wir zu? Das erfährst du morgen!"
- Zahlen als Ziffern mit Komma, Euro ausgeschrieben (z. B. "12,30 Euro", "348 Angebote") – das liest sich gut im Untertitel.
- Halte dich an die Wortzahl je Szene (ungefähr).
Antworte NUR mit JSON: {"<szene>": "Sprechertext", ..., "_titel": "...", "_hooktext": "..."} mit genau den angegebenen Szenen."""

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
    "verpasst": ("kritiker", 2.4, 1.1),   # Tage ohne Deal: die spannendste Karte, die knapp durchgefallen ist
    "outro": (None, 1.15, 1.0),
}

# Wer im Spotlight steht: Gebäude, Mitarbeiter, Aufgabe (keine Ideen-Inhalte!)
# Duo: zwei Hosts im Wechsel (OpenAI-Stimmen). In der config unter studio.stimme.duo änderbar.
DUO_STANDARD = [{"name": "Mia", "stimme": "marin"}, {"name": "Ben", "stimme": "ash"}]


def sprecher_je_szene(szenen, scfg):
    """Abwechselnd Mia und Ben (Hook und Outro gehören Mia). Ohne Duo: alle Szenen eine Stimme."""
    st = scfg.get("stimme", {}) or {}
    duo = st.get("duo", DUO_STANDARD)
    if not duo or st.get("duo_aktiv", True) is False:
        return {s_: {"name": "", "stimme": st.get("stimme_openai", "marin")} for s_ in szenen}
    out, i = {}, 0
    for s_ in szenen:
        if s_ in ("hook", "outro"):
            out[s_] = duo[0]
        else:
            i += 1
            out[s_] = duo[i % len(duo)]
    return out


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
    return rg.schrift(groesse, 800 if fett else 500)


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
    rg.panel(d, y0, y1)


def _foto_laden(url):
    """Angebotsfoto vom eBay-Deal laden (in hoher Auflösung). None, wenn es nicht klappt."""
    if not url or not str(url).startswith("https://"):
        return None
    try:
        import io
        import requests
        url = re.sub(r"s-l\d+\.", "s-l1600.", url)
        r = requests.get(url, timeout=15)
        r.raise_for_status()
        return Image.open(io.BytesIO(r.content)).convert("RGB")
    except Exception:
        return None


def _foto(d, foto, x, y, w, p, drehung=-4):
    """Kartenfoto mit weißem Rahmen und Schatten, springt mit kleiner Drehung ins Bild."""
    bild = d._image
    k = _ease(min(1.0, p))
    h = int(w * foto.height / max(foto.width, 1))
    h = min(h, int(w * 1.5))
    f_ = foto.copy()
    f_.thumbnail((w, h))
    w2, h2 = f_.size
    rahmen = Image.new("RGBA", (w2 + 28, h2 + 28), (255, 255, 255, 255))
    rahmen.paste(f_, (14, 14))
    skal = 0.6 + 0.4 * k
    rahmen = rahmen.resize((max(1, int(rahmen.width * skal)), max(1, int(rahmen.height * skal))), Image.LANCZOS)
    rahmen = rahmen.rotate(drehung * k, expand=True, resample=Image.BICUBIC)
    schatten = Image.new("RGBA", rahmen.size, (0, 0, 0, 0))
    schatten.paste((0, 0, 0, 110), (0, 0), rahmen.split()[3])
    schatten = schatten.filter(ImageFilter.GaussianBlur(10))
    cx, cy = x + w // 2, y + h // 2
    bild.alpha_composite(schatten, (int(cx - rahmen.width / 2 + 10), int(cy - rahmen.height / 2 + 14)))
    bild.alpha_composite(rahmen, (int(cx - rahmen.width / 2), int(cy - rahmen.height / 2)))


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
                  kasse_info=None, data=None, tage_in_betrieb=1, verpasst=None, tag_eins=None):
    """Sammelt die Fakten fürs Video. Bewusst OHNE Inhalte der Ideenwerkstatt."""
    gut = [d for d in deals if d.get("urteil") == "GO"] or [d for d in deals if d.get("urteil") == "PRÜFEN"]
    top = sorted(gut, key=lambda d: -d.get("gewinn_sicher", d.get("gewinn_erwartet", 0)))[:1]
    s_gut = [o for o in sealed_angebote if o.get("urteil") in ("GO", "PRÜFEN") and o.get("strategie") != "liegen lassen" and o.get("bekannter_haendler")]
    preise = cfg.get("studio", {}).get("preise_zeigen", True)
    gebucht = (kasse_info or {}).get("eingetragen", [])
    verlauf = _verlauf_laden(data)
    if tag_eins:   # nach dem Neustart zählen nur die echten Folgen
        verlauf = [v for v in verlauf if str(v.get("iso", "")) >= tag_eins]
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
    try:
        from datetime import datetime as _dt
        iso = _dt.strptime(datum, "%d.%m.%Y").date().isoformat()
    except (ValueError, TypeError):
        iso = ""
    return {
        "_iso": iso,
        "stadt": cfg.get("stadt_name", "Kartenhausen"),
        "datum": datum,
        "tage_in_betrieb": tage_in_betrieb,
        "angebote": sum(int(b.get("gefunden") or 0) for b in bericht),
        "erkannt": sum(int(b.get("vergleichbar") or 0) for b in bericht),
        "go": sum(1 for d in deals if d.get("urteil") == "GO"),
        "pruefen": sum(1 for d in deals if d.get("urteil") == "PRÜFEN"),
        "nogo": sum(1 for d in deals if d.get("urteil") == "NOGO"),
        "deals": [{"name": d["karte"], "einkauf": d["gesamt"], "verkauft": d.get("verkauf_sicher") or d.get("vergleichspreis", 0),
                   "gewinn": d.get("gewinn_sicher", d.get("gewinn_erwartet", 0)), "bild": d.get("bild"),
                   "prozent": round(d.get("gewinn_sicher", 0) / max(d["gesamt"], 0.01) * 100)} for d in top],
        "update": {
            "gekauft": [{"was": b.get("karte") or "?", **({"betrag": b["betrag_eur"]} if preise else {})} for b in gebucht if b.get("typ") == "kauf"],
            "verkauft": [{"was": b.get("karte") or "?", **({"betrag": b["betrag_eur"]} if preise else {})} for b in gebucht if b.get("typ") == "verkauf"],
            "neue_go_deals": sum(1 for d in deals if d.get("urteil") == "GO"),
            "angebote_vorbereitet": len([a for a in (verkauf_info or {}).get("neu", []) if a.get("status") == "vorbereitet"]),
        },
        "spotlight": {"gid": sp[0], "gebaeude": sp[1], "mitarbeiter": sp[2], "aufgabe": sp[3], "fakten": spot_fakten},
        "bisherige_videos": [{"hook": v.get("hook", "")[:120], "spotlight": v.get("spotlight")} for v in verlauf[-6:]],
        "verpasst": ({"name": verpasst.get("karte"), "grund": verpasst.get("grund_text") or verpasst.get("grund"), "score": verpasst.get("score"),
                      "preis": verpasst.get("preis"), "bild": verpasst.get("bild")} if verpasst and not top else None),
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
    v.append({"datum": daten.get("datum"), "iso": daten.get("_iso", ""), "hook": texte.get("hook", "").split(".")[0], "spotlight": daten["spotlight"]["gid"]})
    (Path(data) / "studio_verlauf.json").write_text(json.dumps(v[-60:], ensure_ascii=False, indent=1), encoding="utf-8")


def szenen_liste(daten, scfg):
    wunsch = [x for x in ((daten.get("_regie") or {}).get("szenen") or []) if x in SZENEN]
    if wunsch:
        moeglich = {"news": bool(daten.get("news")), "deal": bool(daten.get("deals")), "sealed": bool(daten.get("sealed")),
                    "verpasst": bool(daten.get("verpasst"))}
        s = [x for x in wunsch if moeglich.get(x, True)]
        if len(s) >= 3:
            return list(dict.fromkeys(["hook"] + [x for x in s if x not in ("hook", "outro")] + ["outro"]))
    s = ["hook", "update"]
    if daten.get("news"):
        s.append("news")
    s += ["researcher", "kritiker"]
    if daten.get("deals"):
        s.append("deal")
    elif daten.get("verpasst"):
        s.append("verpasst")
    s.append("geschichte")
    if daten.get("sealed"):
        s.append("sealed")
    s.append("outro")
    return s


def drehbuch(cfg, daten, szenen):
    scfg = cfg.get("studio", {})
    ziel = max(30, min(90, int(scfg.get("ziel_sekunden", 62))))
    woerter = ziel * 2.9   # flott gesprochen, ohne Leerlauf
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
                                f"SPRECHER JE SZENE: {json.dumps({k: v['name'] for k, v in sprecher_je_szene(szenen, scfg).items()}, ensure_ascii=False)}\n"
                                + (f"REGIE: {regisseur.drehbuch_text(daten.get('_regie'))}\n" if daten.get("_regie") else "") +
                                f"HANDLE/KANAL: {scfg.get('handle') or 'keiner'}",
                                max_tokens=2000, temperatur=0.9, ziel="voll" if scfg.get("kasse_zeigen") else "ohne_zahlen")
            text = claude.json_aus(a)
            if all(isinstance(text.get(s), str) and text[s].strip() for s in szenen):
                daten["_titel"] = str(text.get("_titel", ""))[:100]
                daten["_hooktext"] = " ".join(str(text.get("_hooktext", "")).split()[:7])
                return {s: text[s].strip() for s in szenen}, "Drehbuch von Claude"
        except Exception:
            pass
    return _vorlage(daten, szenen, scfg), "Drehbuch aus Vorlage"


def _verlaengern(cfg, texte, szenen, mehr_woerter, sprecher):
    """Text ist zu kurz für die Ziellänge: Claude ergänzt Inhalt (keine Füllwörter, keine erfundenen Fakten)."""
    scfg = cfg.get("studio", {})
    try:
        erg = claude.frage_json(
            scfg.get("autor_modell", "claude-sonnet-5-5"), DREHBUCH,
            f"Dieses Drehbuch ist etwa {mehr_woerter} Wörter zu kurz. Verlängere es um ungefähr so viele Wörter, verteilt "
            f"auf die Szenen – mit echtem Inhalt (mehr Details aus den Fakten, kleine Story-Momente, Hin und Her der Hosts), "
            f"ohne neue Zahlen zu erfinden. Gleiche Szenen, gleiche Sprecher: "
            f"{json.dumps({k: v['name'] for k, v in sprecher.items()}, ensure_ascii=False)}\n\n"
            f"DREHBUCH: {json.dumps(texte, ensure_ascii=False)}", None, max_tokens=2500, temperatur=0.8, ziel=None)
        if isinstance(erg, dict) and all(isinstance(erg.get(x), str) and erg[x].strip() for x in szenen):
            return {x: erg[x].strip() for x in szenen}
    except Exception:
        pass
    return None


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
        "verpasst": (f"Heute kein Deal – aber knapp verpasst: {(daten.get('verpasst') or {}).get('name', 'eine Karte')}. "
                     f"Nur {(daten.get('verpasst') or {}).get('score', 0)} von 100 Punkten, Schwachpunkt: {(daten.get('verpasst') or {}).get('grund', '')}. "
                     "Lieber verzichten als falsch kaufen."),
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
        text = f"Tag {daten.get('tage_in_betrieb', 1)} · {daten['stadt']}"
        ft = f(40)
        w = d.textlength(text, font=ft)
        d.rounded_rectangle([(B - w) / 2 - 34, 250, (B + w) / 2 + 34, 322], radius=36, fill=(13, 22, 41, 220))
        d.text(((B - w) / 2, 262), text, font=ft, fill=GELB)
    elif szene == "news":
        _panel(d, 140, 640)
        _mitte(d, 180, "Kiosk · News", f(52), GELB)
        for j, m in enumerate(daten["news"][:2]):
            if p > j * 0.45:
                y = 270 + j * 185
                _mitte(d, y, m["kategorie"], f(38, False), GELB)
                for i, z in enumerate(_umbrechen(d, m["titel"], f(50), 880)[:2]):
                    _mitte(d, y + 48 + i * 60, z, f(50))
    elif szene == "researcher":
        _panel(d, 140, 560)
        _mitte(d, 180, "Bibliothek · Researcher", f(50), GELB)
        _mitte(d, 260, f"{int(daten['angebote'] * _ease(p * 1.6))}", f(150))
        _mitte(d, 430, "Angebote durchsucht", f(44, False))
        if p > 0.5:
            _mitte(d, 490, f"{daten['erkannt']} Karten erkannt", f(44))
        if daten.get("_deal_foto") and p > 0.62:   # Treffer! Foto der Karte springt rein
            _foto(d, daten["_deal_foto"], B // 2 - 170, 620, 340, (p - 0.62) * 5, drehung=5)
            q = _ease(min(1, (p - 0.62) * 5))
            d.rounded_rectangle([B // 2 - 150, 560, B // 2 + 150, 620], radius=30, fill=(46, 204, 113, int(235 * q)))
            _mitte(d, 566, "TREFFER!", f(44), WEISS)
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
        if daten.get("_deal_foto"):
            _foto(d, daten["_deal_foto"], 90, 250, 290, p * 3)
        else:
            _karte(d, 110, 260, w, dl["name"])
        zeilen = ([("Einkauf", _eur(dl["einkauf"])), ("Verkaufbar", "ca. " + _eur(dl["verkauft"])), ("Gewinn sicher", "+" + _eur(dl["gewinn"]))]
                  if scfg.get("preise_zeigen", True) else [("Gewinn sicher", f"+{dl['prozent']} %")])
        for i, (a, b) in enumerate(zeilen):
            if p > 0.2 + i * 0.15:
                y = 300 + i * 150
                d.text((420, y), a, font=f(36, False), fill=WEISS)
                d.text((420, y + 46), b, font=f(56), fill=GELB if a.startswith("Gewinn") else WEISS)
    elif szene == "verpasst":
        v = daten["verpasst"]
        _panel(d, 140, 760)
        _mitte(d, 175, "Knapp verpasst", f(52), GELB)
        if daten.get("_verpasst_foto"):
            _foto(d, daten["_verpasst_foto"], 90, 250, 270, p * 3, drehung=3)
        else:
            _karte(d, 110, 260, 230, v.get("name") or "?")
        d.text((420, 290), "Qualität", font=f(36, False), fill=WEISS)
        punkte = int((v.get("score") or 0) * _ease(min(1, p * 2)))
        d.text((420, 336), f"{punkte}/100", font=f(64), fill=GELB)
        if p > 0.35:
            d.text((420, 440), "Schwachpunkt", font=f(36, False), fill=WEISS)
            for i, z in enumerate(_umbrechen(d, v.get("grund") or "", f(44), 560)[:2]):
                d.text((420, 486 + i * 52), z, font=f(44), fill=WEISS)
        if p > 0.55:
            d.rounded_rectangle([420, 620, 760, 680], radius=30, fill=(192, 57, 43, 235))
            d.text((444, 628), "nicht gekauft", font=f(40), fill=WEISS)
    elif szene == "sealed":
        s = daten["sealed"]
        _panel(d, 140, 560)
        _mitte(d, 180, "Markthalle · Sealed", f(50), GELB)
        for i, z in enumerate(_umbrechen(d, s["produkt"], f(52), 880)[:3]):
            _mitte(d, 270 + i * 66, z, f(52))
        _mitte(d, 480, f"Empfehlung: {s['strategie']}", f(42, False))
    elif szene == "update":
        u = daten["update"]
        zeilen = ([("Gekauft", x["was"], _eur(x["betrag"]) if "betrag" in x else "") for x in u["gekauft"][:2]]
                  + [("Verkauft", x["was"], _eur(x["betrag"]) if "betrag" in x else "") for x in u["verkauft"][:2]])
        if not zeilen:
            zeilen = [("Heute", "nichts gekauft, nichts verkauft", "")]
        zeilen.append(("Neue GO-Deals", str(u["neue_go_deals"]), ""))
        zeilen = zeilen[:4]
        hoehe = sum(120 if c else 96 for _, _, c in zeilen)
        _panel(d, 140, 270 + hoehe)
        _mitte(d, 175, "Rathaus · Tagesupdate", f(52), GELB)
        y = 262
        for i, (a, b, c) in enumerate(zeilen):
            if p > 0.08 + i * 0.1:
                d.text((110, y), a, font=f(38, False), fill=GELB if a in ("Gekauft", "Verkauft") else (200, 210, 230))
                d.text((110, y + 44), (_umbrechen(d, b, f(46), 860) or [""])[0], font=f(46), fill=WEISS)
                if c:
                    d.text((B - 110 - d.textlength(c, font=f(44)), y), c, font=f(44), fill=GELB)
            y += 120 if c else 96
    elif szene == "geschichte":
        sp = daten["spotlight"]
        _panel(d, 140, 520)
        _mitte(d, 180, "Hinter den Kulissen", f(50), GELB)
        _mitte(d, 255, sp["gebaeude"], f(80))
        for i, z in enumerate(_umbrechen(d, sp["mitarbeiter"], f(44, False), 880)[:2]):
            _mitte(d, 372 + i * 54, z, f(44, False))
    elif szene == "outro":
        _panel(d, 140, 600)
        _mitte(d, 200, "Morgen geht's weiter", f(64))
        _mitte(d, 300, "Folg der Stadt", f(72), GELB)
        if scfg.get("handle"):
            _mitte(d, 410, scfg["handle"], f(46, False))
        # pulsierender Folgen-Knopf
        puls = 1 + 0.05 * math.sin(p * 18)
        bw, bh = 360 * puls, 84 * puls
        d.rounded_rectangle([(B - bw) / 2, 490 - bh / 2, (B + bw) / 2, 490 + bh / 2], radius=42, fill=(227, 53, 13))
        _mitte(d, 490 - 28, "+ Folgen", f(46))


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
    fps = int(scfg.get("fps", 30))
    szenen = szenen_liste(daten, scfg)
    texte, quelle = drehbuch(cfg, daten, szenen)
    stimme = Stimme(cfg, modell_ordner)
    tmp = Path(tempfile.mkdtemp(prefix="reel_"))
    VOR = 0.08    # kaum Luft vor dem ersten Wort – kein Leerlauf
    NACH = 0.12
    sprecher = sprecher_je_szene(szenen, scfg)
    ziel_s = max(30, min(90, int(scfg.get("ziel_sekunden", 62))))
    mindest = ziel_s + 0.5 if ziel_s > 60 else ziel_s * 0.9  # über 60 s wirklich drüber bleiben (TikTok)
    # Vorab schätzen (ca. 3 Wörter/s): zu kurz -> Text einmal verlängern lassen statt später Stille einzufügen
    woerter = sum(len(texte[x].split()) for x in szenen)
    if woerter / 3.0 < mindest * 0.95 and quelle.startswith("Drehbuch von Claude"):
        texte = _verlaengern(cfg, texte, szenen, int(mindest * 3.0 - woerter) + 8, sprecher) or texte

    # 1) Stimme pro Szene -> Szenenlängen
    plan, t = [], 0.0
    for s in szenen:
        wav = tmp / f"{s}.wav"
        sprech = stimme.sprechen(texte[s], wav, sprecher[s]["stimme"])
        gesagt = stimme.transkript.get(str(wav)) or texte[s]
        dauer = max(1.8, sprech + VOR + NACH)
        plan.append({"szene": s, "start": t, "dauer": dauer, "sprech": sprech, "wav": wav if stimme.an else None,
                     "text": gesagt, "sprecher": sprecher[s]["name"]})
        t += dauer
    gesamt = t
    if gesamt < mindest:  # nur kleine Lücken: höchstens 0,25 s je Szene, Rest (max. 3 s) ans Ende hinter den Call to Action
        fehlt = mindest - gesamt
        je = min(0.25, fehlt / len(plan))
        rest = min(3.0, fehlt - je * len(plan))
        t = 0.0
        for e in plan:
            e["start"], e["dauer"] = t, e["dauer"] + je + (rest if e is plan[-1] else 0)
            t += e["dauer"]
        gesamt = t
    worte = []
    for e in plan:
        worte += rg.woerter(e["text"], e["start"] + VOR, e["sprech"])
    gruppen = rg.gruppen(worte)

    # 2) Tonspur: Stimme + Soundeffekte
    stimme_wav = None
    if stimme.an:
        stimme_wav = tonspur_bauen([(e["wav"], e["start"] + VOR, e["dauer"]) for e in plan], tmp / "stimme.wav")
    ereignisse = []
    if scfg.get("effekte", True):
        for nr, e in enumerate(plan):
            if nr:
                ereignisse.append((e["start"] - 0.2, "wusch"))
            if e["szene"] not in ("hook",):
                ereignisse.append((e["start"] + 0.12, "pop"))
            if e["szene"] == "deal" or (e["szene"] == "update" and (daten["update"]["gekauft"] or daten["update"]["verkauft"])):
                ereignisse.append((e["start"] + e["dauer"] * 0.55, "ding"))
            if e["szene"] == "researcher":
                ereignisse += [(e["start"] + 0.2 + k * 0.09, "tick") for k in range(10)]
        if (daten.get("ziel") or {}).get("neu_erreicht"):
            ereignisse.append((0.3, "ding"))
    ton = None
    if stimme_wav or ereignisse:
        ton = sfx.mischen(stimme_wav, ereignisse, tmp / "ton.wav", gesamt, lautstaerke=float(scfg.get("effekte_lautstaerke", 0.55)))

    # Kartenfoto für Deal- und Researcher-Szene (einmal laden)
    if daten.get("deals"):
        daten["_deal_foto"] = _foto_laden(daten["deals"][0].get("bild"))
    if daten.get("verpasst"):
        daten["_verpasst_foto"] = _foto_laden(daten["verpasst"].get("bild"))

    # 3) Bild + Ton zusammen
    flaechen, kugeln, info = welt3d.modell()
    finish = rg.Finish(B, H, welt3d.schattierung((132, 178, 96), (0, 1, 0), "boden"))
    S = float(scfg.get("kantenglaettung", 2.0))   # intern größer rendern, dann verkleinern = glatte Kanten
    himmel_gross = finish.himmel.resize((int(B * S), int(H * S)), Image.BILINEAR)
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
                   f"[2:a]volume={float(scfg.get('musik_lautstaerke', 0.12))}[m];[1:a][m]amix=inputs=2:duration=first:normalize=0[a]",
                   "-map", "0:v", "-map", "[a]"]
    elif ton:
        befehl += ["-map", "0:v", "-map", "1:a"]
    befehl += ["-c:v", "libx264", "-preset", "veryfast", "-crf", str(scfg.get("crf", 20)), "-pix_fmt", "yuv420p"]
    if ton:
        befehl += ["-c:a", "aac", "-b:a", "160k", "-shortest"]
    befehl += ["-movflags", "+faststart", str(ziel)]
    proc = subprocess.Popen(befehl, stdin=subprocess.PIPE)
    WHIP = float(scfg.get("uebergang_sekunden", 0.45))   # weicher Wisch-Übergang zwischen Szenen
    GLEIT = 1.0   # innerhalb einer Szene: Kamera gleitet in die nächste Einstellung statt hart zu schneiden
    schnitt_s = float(scfg.get("schnitt_sekunden", 5.0))
    try:
        basis = ziel.parent.parent
        clip_je_szene = {c["szene"]: c for c in ((daten.get("_regie") or {}).get("clips") or [])}
        voriges = None
        einst_nr = 0
        for nr, e in enumerate(plan):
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
            shots = rg.schnitte(e["dauer"], einst_nr, schnitt_s) if e["szene"] != "hook" else [(0, e["dauer"], ("anflug", 0, 10, 40, 0.55, 1.0))]
            einst_nr += len(shots)
            n = int(e["dauer"] * fps)
            letzte = nr == len(plan) - 1
            for i in range(n):
                tt = e["start"] + i / fps
                p = i / max(n - 1, 1)
                lokal = i / fps
                if quelle_clip and lokal < clip_s:   # echte Aufnahme statt 3D-Stadt
                    bild = quelle_clip.bild()
                else:
                    si = next((j for j, sh in enumerate(shots) if sh[0] <= lokal < sh[1] + 1e-6), len(shots) - 1)

                    def kamera_werte(j, zeit):
                        a_, b2, (_n, yaw0, yaw_v, pit, z0, z1) = shots[j]
                        k_ = rg.ease(min(max((zeit - a_) / max(b2 - a_, 0.1), 0), 1))
                        return 30 + yaw0 + yaw_v * (zeit - a_) + nr * 47, pit, zoom * (z0 + (z1 - z0) * k_)

                    yaw, pitch, z_akt = kamera_werte(si, lokal)
                    if si and lokal - shots[si][0] < GLEIT:   # sanft von der vorigen Einstellung herübergleiten
                        y0, p0, z0_ = kamera_werte(si - 1, lokal)
                        g = rg.ease((lokal - shots[si][0]) / GLEIT)
                        yaw, pitch, z_akt = y0 + (yaw - y0) * g, p0 + (pitch - p0) * g, z0_ + (z_akt - z0_) * g
                    # Wisch-Übergang: am Szenenende schnell wegdrehen, am Anfang reindrehen
                    if not letzte and lokal > e["dauer"] - WHIP:
                        w_ = (lokal - (e["dauer"] - WHIP)) / WHIP
                        yaw += 35 * w_ * w_
                        z_akt *= 1 + 0.12 * w_ * w_
                    if nr and lokal < WHIP:
                        w_ = 1 - lokal / WHIP
                        yaw -= 35 * w_ * w_
                        z_akt *= 1 + 0.12 * w_ * w_
                    # Nahaufnahme: Mitte der Szene fährt die Kamera an die Person des Hauses heran
                    nah = 0.0
                    fokus_akt = fokus
                    blick = None
                    if gid and e["szene"] not in ("hook", "outro") and scfg.get("nahaufnahmen", True) and e["dauer"] > 3.5:
                        a_, b_ = e["dauer"] * 0.36, e["dauer"] * 0.86
                        if a_ < lokal < b_:
                            nah = rg.ease(min(1.0, (lokal - a_) / 0.9)) * rg.ease(min(1.0, (b_ - lokal) / 0.7))
                        if nah > 0:
                            pp, _w = welt3d.person_pos(gid, tt)
                            if pp:
                                fokus_akt = tuple(fokus[j] + (pp[j] - fokus[j]) * nah for j in range(3))
                                z_akt += (float(scfg.get("nah_zoom", 14.0)) - z_akt) * nah
                                pitch += (40 - pitch) * nah
                                # Kamera auf die Straßenseite der Person drehen, damit das Haus sie nicht verdeckt
                                dx, dz = pp[0] - fokus[0], pp[2] - fokus[2]
                                if abs(dx) + abs(dz) > 0.3:
                                    soll = math.degrees(math.atan2(dx, dz))
                                    yaw += (((soll - yaw + 180) % 360) - 180) * nah
                                if nah > 0.35:
                                    blick = {gid: -yaw}   # Person schaut in die Kamera
                            else:
                                nah = 0.0
                    wackeln = (0.15 * math.sin(tt * 0.9), 0.0, 0.15 * math.sin(tt * 0.7 + 1))   # leichte Handkamera
                    f_akt = tuple(fokus_akt[j] + wackeln[j] * (1 - 0.8 * nah) for j in range(3))
                    kam = welt3d.Kamera(yaw=yaw, pitch=pitch, ziel=f_akt, zoom=z_akt, breite=B, hoehe=H, y_mitte=0.58 - 0.1 * nah)
                    if nah > 0.2:   # was zwischen Kamera und Person steht, ausblenden
                        kam.vorn_grenze = kam.projiziere(f_akt)[2] + 1.3 + 30 * (1 - nah)
                    elif gid and e["szene"] not in ("hook", "outro"):   # nichts Großes vor dem Gebäude der Szene
                        kam.vorn_grenze = kam.projiziere(f_akt)[2] + 9.0
                    gross = himmel_gross.copy()
                    lf, lk = welt3d.leben(tt, blick)
                    welt3d.zeichnen(ImageDraw.Draw(gross), kam, flaechen + lf, kugeln + lk, skal=S, t=tt)
                    bild = gross.resize((B, H), Image.LANCZOS) if S != 1 else gross
                    bild = finish.anwenden(bild)
                    if gid and e["szene"] != "hook" and nah < 0.3:  # hüpfende Markierung über dem Gebäude
                        d = ImageDraw.Draw(bild, "RGBA")
                        x, y, _ = kam.projiziere(info[gid]["oben"])
                        y -= 30 + 18 * abs(math.sin(tt * 4))
                        if 0 < x < B and 0 < y < H:
                            d.polygon([(x - 30, y - 46), (x + 30, y - 46), (x, y)], fill=GELB, outline=INK)
                    if quelle_clip and clip_s <= lokal < clip_s + 0.3:   # weich von der Aufnahme in die Stadt überblenden
                        bild = Image.blend(quelle_clip.bild(), bild, (lokal - clip_s) / 0.3)
                    # Bewegungsunschärfe im Wisch
                    im_wisch = (not letzte and lokal > e["dauer"] - WHIP) or (nr and lokal < WHIP)
                    if im_wisch and voriges is not None:
                        bild = Image.blend(bild, voriges, 0.2)
                # Einblendungen als eigene Ebene: fliegen rein, blenden am Ende aus
                ebene = Image.new("RGBA", (B, H))
                _overlay(ImageDraw.Draw(ebene, "RGBA"), e["szene"], p, daten, scfg)
                rg.ebene_einblenden(bild, ebene, lokal, e["dauer"] if not letzte else None)
                hook_dauer = min(2.6, e["dauer"] * 0.6)
                if e["szene"] == "hook" and lokal < hook_dauer:
                    rg.hook_text(bild, daten.get("_hooktext") or f"Tag {daten.get('tage_in_betrieb', 1)} in {daten['stadt']}", lokal)
                else:
                    rg.untertitel(bild, tt, gruppen)
                    if e.get("sprecher"):
                        rg.sprecher_chip(bild, e["sprecher"], lokal)
                d = ImageDraw.Draw(bild, "RGBA")
                rg.fortschritt(d, tt / gesamt)
                if stimme.ki:
                    rg.ki_hinweis(d)
                voriges = bild
                proc.stdin.write(bild.tobytes())
            if quelle_clip:
                quelle_clip.schliessen()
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
    (ziel.parent / "reel_drehbuch.txt").write_text("\n\n".join(f"[{e['szene']}] {e['text']}" for e in plan), encoding="utf-8")
    if daten.get("_data"):
        verlauf_merken(daten["_data"], daten, texte)
    text = _bildunterschrift(cfg, daten, texte)
    if stimme.ki:
        text += "\n\nStimme: KI-generiert."
    return ziel, text, (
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


def an_discord(webhook, pfad, text, probe=False):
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
        r = requests.post(webhook, data={"payload_json": json.dumps({"username": "Studio", "content": (
            ("🧪 **Probe-Reel** – noch nicht posten. Die Serie startet erst mit deinem Neustart (Studio → „Neustart“).\n\n" if probe else
             "🎬 **Reel des Tages** – Bildunterschrift:\n") + ("Bildunterschrift:\n" if probe else "") + text)[:2000]})},
                          files={"files[0]": ("reel.mp4", fh, "video/mp4")}, timeout=180)
    return "an Discord gesendet" if r.status_code < 300 else f"Discord-Fehler {r.status_code}"
