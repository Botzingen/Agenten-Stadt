"""Qualität: Damit der Researcher nur gute Vorschläge macht, ohne zu viel auszuschließen.

Statt vieler harter Ja/Nein-Filter bekommt jedes Angebot einen Qualitäts-Score von 0 bis 100:
  - Erkennung   (30): Ist es sicher genau diese Karte? (Set im Titel, eindeutige Nummer)
  - Preisbasis  (30): Wie belastbar ist der Verkaufspreis? (Zahl und Streuung deutscher eBay-Vergleiche,
                      passen Cardmarket und eBay zusammen?)
  - Angebot     (20): Verkäufer, Sprache klar, Zustand im Titel, Versand bekannt
  - Markt       (20): Wird die Karte regelmäßig verkauft? Ist der Preis stabil?
GO ab 80 (und nur mit mindestens 5 deutschen eBay-Vergleichen und bestätigtem Set), PRÜFEN ab 55, darunter nicht gezeigt.

Dazu:
  - Unsicherheit kostet Marge: wenige/streuende Vergleiche oder unklare Sprache = größerer Sicherheitsabschlag.
  - Sprachfaktor: Die Stadt lernt je Set, wie deutsche Preise im Vergleich zum (sprachgemischten)
    Cardmarket-Schnitt liegen, und korrigiert Cardmarket damit nach unten.
  - Feedback: 👍/👎 mit Code (z. B. „👎 K1234 falsches Set“) im Feedback-Issue verschiebt die Gewichte.
  - Kalibrierung: Echte Verkaufspreise aus dem Kassenbuch zeigen, ob die Schätzung zu optimistisch war.
  - Knapp verpasst: Die besten Angebote unter der Schwelle stehen im Briefing – mit Grund.
Alles ohne KI – kostet nichts.
"""
import csv
import json
import re
import statistics
from datetime import date, timedelta
from pathlib import Path

MAX = {"erkennung": 30, "preisbasis": 30, "angebot": 20, "markt": 20}
NAMEN = {"erkennung": "Kartenerkennung", "preisbasis": "Preisbasis", "angebot": "Angebot", "markt": "Markt"}
GRUND_TEXT = {"Kartenerkennung": "Set nicht sicher erkannt", "Preisbasis": "zu wenige oder schwankende Vergleichspreise",
              "Angebot": "Verkäufer oder Zustand unklar", "Markt": "verkauft sich selten"}
ZUSTAND_GUT = ("nm", "near mint", "mint", "neuwertig", "top zustand", "sehr gut", "pack fresh", "frisch gezogen",
               "direkt aus", "ungespielt", "sleeve")
# Stichworte im Feedback -> welcher Bereich zu nachsichtig war
FEEDBACK_BEREICHE = {
    "erkennung": ("set", "version", "falsche karte", "nachdruck", "reprint", "nummer", "sprache", "japan", "englisch"),
    "preisbasis": ("preis", "teuer", "vergleich", "verkauft", "wert", "zu hoch", "gewinn"),
    "angebot": ("zustand", "knick", "kratzer", "foto", "bild", "verkäufer", "verkaeufer", "fake", "versand", "beschädigt"),
    "markt": ("langsam", "verkauft sich nicht", "keiner", "nachfrage", "liegt", "trend"),
}


# Zusätzliche breite Suchen (mehr Angebote = mehr Chancen auf kleine Deals). In der config unter
# qualitaet.zusatz_suchen änderbar; [] schaltet sie aus.
ZUSATZ_SUCHEN = [
    "pokemon full art deutsch", "pokemon special illustration rare deutsch", "pokemon secret rare deutsch",
    "pokemon vmax deutsch", "pokemon v karte deutsch", "pokemon trainer full art deutsch",
    "pokemon gold karte deutsch", "pokemon karmesin purpur karte", "pokemon schwert schild karte",
    "pokemon alternate art deutsch", "pokemon karte nm", "pokemon einzelkarte",
]


def _laden(pfad, standard):
    try:
        return json.loads(Path(pfad).read_text(encoding="utf-8"))
    except (FileNotFoundError, json.JSONDecodeError):
        return standard


def _speichern(pfad, daten):
    Path(pfad).write_text(json.dumps(daten, ensure_ascii=False, indent=1), encoding="utf-8")


def code(angebot_id):
    """Kurzer Code für Feedback, z. B. F4821 (aus der eBay-Artikelnummer). F wie Feedback – K-Nummern gehören der Bank."""
    ziffern = re.sub(r"\D", "", str(angebot_id).split("|")[1] if "|" in str(angebot_id) else str(angebot_id))
    return f"F{(ziffern or '0000')[-4:].zfill(4)}"


def _aera(set_id):
    m = re.match(r"[a-z]+", set_id or "")
    return m.group(0) if m else ""


class Qualitaet:
    """Wird einmal pro Lauf erzeugt und als cfg["_q"] an Researcher, Jagd und Kritiker weitergegeben."""

    def __init__(self, data, cfg):
        self.data = Path(data)
        self.cfg = cfg
        self.q = cfg.get("qualitaet") or {}
        self.zustand = _laden(self.data / "qualitaet.json", {})
        self.zustand.setdefault("gewichte", {k: 1.0 for k in MAX})
        self.zustand.setdefault("abschlag_korrektur", 0.0)
        self.faktoren = _laden(self.data / "sprachfaktor.json", {})
        self.verpasst = []
        self.verkauft = {}   # echte Auktions-Endpreise je Karte (aus der Schnellsuche), siehe jagd.verkauft_ref

    # ---------------------------------------------------------------- Einstellungen
    @property
    def aktiv(self):
        return self.q.get("aktiv", True)

    def schwelle_go(self):
        return self.q.get("schwelle_go", 75)

    def schwelle_zeigen(self):
        return self.q.get("schwelle_pruefen", 45)

    def min_gewinn(self):
        return self.q.get("min_gewinn_eur", 2)

    def suchen(self, basis):
        extra = self.q.get("zusatz_suchen", ZUSATZ_SUCHEN) if self.aktiv else []
        return list(dict.fromkeys(list(basis) + list(extra or [])))

    def max_abrufe(self, basis):
        return max(basis, self.q.get("max_abrufe", 600)) if self.aktiv else basis

    # ---------------------------------------------------------------- Sprachfaktor
    def cm_faktor(self, set_id):
        """Cardmarket-Schnitt (alle Sprachen) -> realistischer deutscher Verkaufspreis. Nie über 1."""
        if not self.q.get("sprachfaktor", True):
            return 1.0
        f = self._faktor_roh(set_id)
        return round(min(1.0, max(0.5, f)), 3) if f else 1.0

    def _faktor_roh(self, set_id):
        for schluessel in (f"set:{set_id}", f"aera:{_aera(set_id)}", "alle"):
            werte = [w for _, w in self.faktoren.get(schluessel, [])][-60:]
            if len(werte) >= (3 if schluessel != "alle" else 5):
                return statistics.median(werte)
        return None

    def sprachfaktor_lernen(self, referenz, heute):
        """Aus den heutigen eBay-Vergleichen: deutscher Preis (Angebote −10 %) / Cardmarket-30-Tage-Schnitt."""
        abschlag = self.cfg.get("realismus_abschlag_prozent", 10) / 100
        neu = 0
        for kid, r in referenz.items():
            cm = r.get("cardmarket") or {}
            if not cm.get("avg30") or r.get("n", 0) < self.cfg.get("min_vergleiche", 5):
                continue
            verh = r["median"] * (1 - abschlag) / cm["avg30"]
            if not 0.3 < verh < 3:
                continue
            set_id = kid.rsplit("-", 1)[0]
            if (r.get("karte") or {}).get("set"):
                self.faktoren.setdefault("_namen", {})[set_id] = r["karte"]["set"]
            for schluessel in (f"set:{set_id}", f"aera:{_aera(set_id)}", "alle"):
                liste = self.faktoren.setdefault(schluessel, [])
                liste.append([heute.isoformat(), round(verh, 3)])
                self.faktoren[schluessel] = liste[-120:]
            neu += 1
        _speichern(self.data / "sprachfaktor.json", self.faktoren)
        return neu

    # ---------------------------------------------------------------- Sicherheitsabschlag
    def abschlag(self, n, streuung, sprache):
        """Prozent, die vom eBay-Angebotspreis abgezogen werden. Mehr Unsicherheit = mehr Abschlag."""
        basis = self.cfg.get("realismus_abschlag_prozent", 10)
        if not self.aktiv:
            return basis
        extra = 0.0
        if n < 3:
            extra += 8
        elif n < 5:
            extra += 5
        elif n < 8:
            extra += 2
        if streuung is not None:
            extra += 8 if streuung > 0.35 else 4 if streuung > 0.2 else 0
        if sprache == "unbekannt":
            extra += 5
        return min(40, basis + extra + float(self.zustand.get("abschlag_korrektur", 0)))

    # ---------------------------------------------------------------- Score
    def bewerten(self, d, karte, cm, ref_info):
        """Gibt (score 0–100, punkte je Bereich, schwächster Grund) zurück."""
        p = {}
        # Erkennung
        weg = (karte or {}).get("erkannt_ueber", "titel")
        p["erkennung"] = (30 if (karte or {}).get("set_bestaetigt") else 12) - {"titel": 0, "merkmale": 3, "name+set": 8}.get(weg.split("+unscharf")[0], 0) \
            - (6 if "unscharf" in weg else 0)
        p["erkennung"] = max(0, p["erkennung"])
        # Preisbasis
        n = (ref_info or {}).get("n", 0)
        pb = 0 if n == 0 else 6 if n < 3 else 12 if n < 5 else 17 if n < 8 else 20
        st = (ref_info or {}).get("streuung")
        if n >= 3 and st is not None:
            pb += 10 if st <= 0.15 else 6 if st <= 0.25 else 2 if st <= 0.35 else 0
        ref = (ref_info or {}).get("median")
        if cm and ref and cm.get("avg30"):
            cm_de = cm["avg30"] * self.cm_faktor((karte or {}).get("id", "").rsplit("-", 1)[0])
            verh = max(cm_de, ref) / min(cm_de, ref)
            pb -= 0 if verh <= 1.3 else 8 if verh <= 1.6 else 15
        if (ref_info or {}).get("verkauft_n", 0) >= 2:   # echte Verkaufspreise vorhanden
            pb += 6
        p["preisbasis"] = max(0, min(30, pb))
        # Angebot
        ang = 0
        proz, anz = d.get("bewertung_prozent", 0), d.get("bewertung_anzahl", 0)
        ang += 10 if (proz >= 99.5 and anz >= 100) else 8 if (proz >= 99 and anz >= 30) else 5 if proz >= 98 else 2
        ang += 5 if d.get("sprache_erkannt") in ("de", "en", "jp") else 0
        t = f" {d.get('titel', '').lower()} "
        ang += 3 if any(w in t for w in ZUSTAND_GUT) else 1
        ang += 2 if not d.get("versand_unbekannt") else 0
        p["angebot"] = min(20, ang)
        # Markt
        mk = 0
        if cm:
            mk += 5 if cm.get("avg1") else 0
            mk += 5 if cm.get("avg7") else 0
            if cm.get("trend") and cm.get("avg30"):
                r_ = cm["trend"] / cm["avg30"]
                mk += 10 if r_ >= 0.97 else 6 if r_ >= 0.9 else 2 if r_ >= 0.8 else 0
        p["markt"] = min(20, mk)

        g = self.zustand["gewichte"]
        # Gewicht > 1 heißt: dieser Bereich war zu nachsichtig -> fehlende Punkte zählen stärker
        verlust = sum((MAX[k] - p[k]) * g.get(k, 1.0) for k in MAX)
        score = max(0, round(100 - verlust))
        schwach = min(MAX, key=lambda k: p[k] / MAX[k])
        return score, p, NAMEN[schwach]

    def urteil(self, score, d, ref_info):
        sicher_erkannt = d.get("erkannt_ueber", "titel") in ("titel", "merkmale")
        if score >= self.schwelle_go() and (ref_info or {}).get("n", 0) >= self.q.get("go_min_vergleiche", 4) and d.get("set_bestaetigt") and sicher_erkannt:
            return "GO"
        return "PRÜFEN" if score >= self.schwelle_zeigen() else None

    def knapp_verpasst(self, d, score, grund):
        if score >= self.q.get("verpasst_ab", 30):
            self.verpasst.append({"karte": d.get("karte"), "titel": d.get("titel", "")[:80], "score": score, "grund": grund, "grund_text": GRUND_TEXT.get(grund, grund),
                                  "gewinn": d.get("gewinn_sicher"), "preis": d.get("gesamt"), "url": d.get("url"), "bild": d.get("bild")})

    def verpasst_top(self, n=3):
        seen, out = set(), []
        for v in sorted(self.verpasst, key=lambda x: -x["score"]):
            if v["karte"] in seen:
                continue
            seen.add(v["karte"])
            out.append(v)
        return out[:n]

    # ---------------------------------------------------------------- Feedback
    def feedback_einlesen(self, kommentare):
        """kommentare: [{"id","text"}] des Besitzers. Gibt eine kurze Zusammenfassung zurück."""
        g = self.zustand["gewichte"]
        log = self.zustand.setdefault("feedback", [])
        zusammen = []
        for k in kommentare:
            for zeile in k["text"].splitlines():
                m = re.search(r"(👍|👎|\+1|-1|\bgut\b|\bschlecht\b)\s*#?\s*([FK]\d{4})?\s*(.*)", zeile, re.I)
                if not m:
                    continue
                positiv = m.group(1) in ("👍", "+1") or m.group(1).lower() == "gut"
                grund = (m.group(3) or "").strip().lower()
                bereiche = [b for b, woerter in FEEDBACK_BEREICHE.items() if any(w in grund for w in woerter)]
                if positiv:
                    for b in MAX:   # sanft zurück Richtung 1,0
                        g[b] = round(max(0.8, g.get(b, 1.0) - 0.02), 3)
                else:
                    for b in bereiche or ["preisbasis"]:
                        g[b] = round(min(1.8, g.get(b, 1.0) + 0.08), 3)
                    if "preisbasis" in bereiche:
                        self.zustand["abschlag_korrektur"] = min(10.0, self.zustand.get("abschlag_korrektur", 0) + 0.5)
                log.append({"code": m.group(2), "positiv": positiv, "grund": grund, "bereiche": bereiche})
                zusammen.append(f"{'👍' if positiv else '👎'} {m.group(2) or ''} {grund}".strip())
        self.zustand["feedback"] = log[-300:]
        return zusammen

    # ---------------------------------------------------------------- Kalibrierung mit echten Verkäufen
    def kalibrieren(self, logbuch):
        """Echte Verkaufspreise (Kassenbuch) mit der damaligen sicheren Schätzung vergleichen."""
        pfad = self.data / "kassenbuch.csv"
        if not pfad.exists():
            return None
        schaetzung = {}
        for tag in logbuch:
            for d in tag.get("deals") or []:
                if d.get("verkauf_sicher") and d.get("karte"):
                    schaetzung[_schluessel(d["karte"])] = d["verkauf_sicher"]
        verh = []
        with pfad.open(encoding="utf-8") as f:
            for z in csv.DictReader(f):
                if (z.get("typ") or "").strip().lower() != "verkauf":
                    continue
                s = schaetzung.get(_schluessel(z.get("karte") or ""))
                try:
                    betrag = abs(float(str(z.get("betrag_eur")).replace(",", ".")))
                except ValueError:
                    continue
                if s and betrag:
                    verh.append(betrag / s)
        if len(verh) < 3:
            return None
        m = statistics.median(verh[-20:])
        # Unter der Schätzung verkauft -> Abschlag erhöhen; deutlich darüber -> vorsichtig senken
        korrektur = 0.0
        if m < 1:
            korrektur = min(15.0, (1 - m) * 100)
        elif m > 1.1:
            korrektur = -min(5.0, (m - 1.1) * 50)
        fb = sum(1 for f in self.zustand.get("feedback", []) if not f["positiv"] and "preisbasis" in f.get("bereiche", []))
        self.zustand["abschlag_korrektur"] = round(max(-5.0, min(15.0, korrektur + 0.5 * min(fb, 10))), 1)
        self.zustand["kalibrierung"] = {"verkaeufe": len(verh), "median_verhaeltnis": round(m, 3)}
        return self.zustand["kalibrierung"]

    # ---------------------------------------------------------------- Lernbericht (alle paar Tage)
    def zaehlen(self, deals):
        z = self.zustand.setdefault("zaehler", {"go": 0, "pruefen": 0, "verpasst": 0, "laeufe": 0})
        z["go"] += sum(1 for d in deals if d.get("urteil") == "GO")
        z["pruefen"] += sum(1 for d in deals if d.get("urteil") == "PRÜFEN")
        z["verpasst"] += len(self.verpasst)
        z["laeufe"] += 1

    def _schnappschuss(self, heute):
        return {"datum": heute.isoformat(), "gewichte": dict(self.zustand["gewichte"]),
                "abschlag": self.zustand.get("abschlag_korrektur", 0), "feedback_n": len(self.zustand.get("feedback", [])),
                "faktoren": {k[4:]: round(self._faktor_roh(k[4:]) or 0, 3) for k in self.faktoren if k.startswith("set:")}}

    def lernbericht(self, heute):
        """Alle paar Tage (qualitaet.lernbericht_tage): Was hat der Researcher gelernt, was ändert sich?"""
        alle = self.q.get("lernbericht_tage", 3)
        alt = self.zustand.get("letzter_bericht")
        if not alt:   # erster Lauf: nur Startpunkt merken
            self.zustand["letzter_bericht"] = self._schnappschuss(heute)
            return None
        if alle <= 0 or (heute - date.fromisoformat(alt["datum"])).days < alle:
            return None
        z = self.zustand.get("zaehler", {})
        zeilen = [f"🧠 **Was der Researcher seit {date.fromisoformat(alt['datum']):%d.%m.} gelernt hat**",
                  f"📊 {z.get('laeufe', 0)} Läufe · {z.get('go', 0)}× GO · {z.get('pruefen', 0)}× PRÜFEN · "
                  f"{z.get('verpasst', 0)}× knapp verpasst"]
        aenderungen = []
        # Feedback
        fb = self.zustand.get("feedback", [])[alt.get("feedback_n", 0):]
        if fb:
            plus, minus = sum(1 for f in fb if f["positiv"]), sum(1 for f in fb if not f["positiv"])
            gruende = {}
            for f in fb:
                for b in f.get("bereiche", []):
                    gruende[NAMEN[b]] = gruende.get(NAMEN[b], 0) + 1
            zeilen.append(f"👍👎 Dein Feedback: {plus}× 👍, {minus}× 👎"
                          + (" – Gründe: " + ", ".join(f"{k} ({v})" for k, v in sorted(gruende.items(), key=lambda x: -x[1])) if gruende else ""))
        # Gewichte
        for k in MAX:
            vorher, jetzt = alt["gewichte"].get(k, 1.0), self.zustand["gewichte"].get(k, 1.0)
            if abs(jetzt - vorher) >= 0.02:
                richtung = "strenger" if jetzt > vorher else "etwas lockerer"
                aenderungen.append(f"{NAMEN[k]} wird {richtung} bewertet (×{vorher:.2f} → ×{jetzt:.2f})")
        # Sicherheitsabschlag / echte Verkäufe
        kal = self.zustand.get("kalibrierung")
        a_vorher, a_jetzt = alt.get("abschlag", 0), self.zustand.get("abschlag_korrektur", 0)
        if kal:
            zeilen.append(f"💶 Echte Verkäufe: im Schnitt {kal['median_verhaeltnis'] * 100:.0f} % des geschätzten sicheren Preises "
                          f"({kal['verkaeufe']} Verkäufe)")
        if abs(a_jetzt - a_vorher) >= 0.5:
            aenderungen.append(f"Sicherheitsabschlag {'steigt' if a_jetzt > a_vorher else 'sinkt'} von {a_vorher:+.1f} % auf {a_jetzt:+.1f} % "
                               + ("– Schätzungen waren zu optimistisch" if a_jetzt > a_vorher else "– Schätzungen waren eher zu vorsichtig"))
        # Sprachfaktoren
        namen = self.faktoren.get("_namen", {})
        neu_f = []
        for k in self.faktoren:
            if not k.startswith("set:"):
                continue
            sid = k[4:]
            f = self._faktor_roh(sid)
            n = len(self.faktoren[k])
            if not f or n < 3:
                continue
            vorher = alt.get("faktoren", {}).get(sid)
            if not vorher or abs(f - vorher) >= 0.03:
                neu_f.append((namen.get(sid, sid), f, n, vorher))
        for name, f, n, vorher in sorted(neu_f, key=lambda x: -x[2])[:4]:
            teil = f"{name}: deutsch ≈ {min(f, 1.0) * 100:.0f} % vom Cardmarket-Schnitt ({n} Messungen)"
            if f > 1.0:
                teil += " – deutsch sogar teurer, Cardmarket wird nicht erhöht"
            if vorher:
                teil += f", vorher {min(vorher, 1.0) * 100:.0f} %"
            aenderungen.append(teil)
        if aenderungen:
            zeilen.append("🔧 **Was sich ändert:**")
            zeilen += [f"• {a}" for a in aenderungen]
        else:
            zeilen.append("🔧 Keine Änderungen – noch zu wenig Daten. Feedback mit 👍/👎 hilft am meisten.")
        if z.get("verpasst", 0) > 3 * max(1, z.get("go", 0) + z.get("pruefen", 0)):
            zeilen.append("💭 Viele Angebote knapp unter der Schwelle – falls dort gute dabei sind, kann die Schwelle runter.")
        self.zustand["letzter_bericht"] = self._schnappschuss(heute)
        self.zustand["zaehler"] = {"go": 0, "pruefen": 0, "verpasst": 0, "laeufe": 0}
        return "\n".join(zeilen)[:2000]

    def speichern(self):
        _speichern(self.data / "qualitaet.json", self.zustand)

    def status_text(self):
        g = self.zustand["gewichte"]
        teile = [f"{NAMEN[k]} ×{g[k]:.2f}" for k in MAX if abs(g.get(k, 1) - 1) > 0.01]
        k = self.zustand.get("abschlag_korrektur", 0)
        if k:
            teile.append(f"Sicherheitsabschlag {k:+.1f} %")
        kal = self.zustand.get("kalibrierung")
        if kal:
            teile.append(f"echte Verkäufe: {kal['median_verhaeltnis'] * 100:.0f} % der Schätzung ({kal['verkaeufe']})")
        return " · ".join(teile)


def _schluessel(karte):
    t = re.sub(r"\(.*?\)", "", karte.lower())
    nr = re.search(r"\d{1,3}/\d{1,3}", t)
    name = re.sub(r"[^a-zäöüß ]", " ", t).split()
    return f"{' '.join(name[:2])}|{nr.group(0) if nr else ''}"


def kontext(data, cfg):
    return Qualitaet(data, cfg)


def feedback_verarbeiten(q, data):
    """Liest neue 👍/👎-Kommentare im Issue „Researcher-Feedback“. Legt das Issue bei Bedarf an."""
    from . import github_issues as gh
    if not gh.verfuegbar():
        return {"link": "", "neu": []}
    stand = _laden(Path(data) / "feedback_stand.json", {})
    try:
        issue = gh.offenes_issue("researcher-feedback")
        if not issue:
            issue = gh.issue_anlegen(
                "👍👎 Researcher-Feedback",
                "Hier bewertest du Vorschläge des Researchers – ein Kommentar, gern mehrere Zeilen:\n\n"
                "```\n👎 F4821 falsches Set\n👎 F1093 Zustand schlechter als beschrieben\n👍 F5510\n```\n"
                "Der Code steht bei jedem Vorschlag in Discord. 👎 mit Grund macht den Researcher in diesem Bereich "
                "strenger, 👍 bestätigt ihn. Dieses Issue bitte offen lassen.", "researcher-feedback")
        neu = gh.kommentare_besitzer(issue["number"], stand.get("letzte_id", 0))
        zusammen = q.feedback_einlesen(neu) if neu else []
        if neu:
            stand["letzte_id"] = max(k["id"] for k in neu)
            _speichern(Path(data) / "feedback_stand.json", stand)
            if zusammen:
                gh.kommentieren(issue["number"], "✅ Verstanden: " + " · ".join(zusammen)
                                + (f"\n\nAktuelle Strenge: {q.status_text()}" if q.status_text() else ""))
        return {"link": issue.get("html_url", ""), "neu": zusammen}
    except Exception as e:
        return {"link": "", "neu": [], "fehler": str(e)}
