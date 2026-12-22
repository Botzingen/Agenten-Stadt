"""Kritiker-Agent: hinterfragt jeden Deal, bevor er bei dir landet."""
import json

from . import claude

SYSTEM = """Du bist der Kritiker einer kleinen KI-Agenten-Stadt, die mit Pokémon-Einzelkarten auf eBay.de handelt.
Deine Aufgabe: Deals des Researchers kritisch prüfen. Du bist vorsichtig und ehrlich.
Der Besitzer will sicheren Gewinn mit wenig Risiko – lieber weniger, dafür sichere Deals.

Bewerte jeden Deal mit:
- urteil: "GO" (sicher und lohnend), "PRÜFEN" (könnte gut sein, aber selbst ansehen) oder "NOGO"
- risiko: 1 (sehr sicher) bis 5 (sehr riskant)
- begruendung: ein kurzer deutscher Satz

Achte auf: Fälschungen/Proxys, falsche Sprache, falsche Karte (Nummer/Set), Schäden,
schwache Verkäufer, verdächtig niedrige Preise, unrealistische Vergleichspreise.

Set-Prüfung (sehr wichtig): Vergleiche den Angebotstitel mit "erkannt_als" (Name, Set, Nummer).
- Nachdrucke und Jubiläums-Sets (z. B. Celebrations / Classic Collection, 25th/30th Anniversary, Promos) tragen oft
  dieselbe Nummer wie das Original, kosten aber nur einen Bruchteil. Deutet der Titel auf so ein Set hin und das
  erkannte Set ist ein anderes -> NOGO.
- Prüfe die beispiele_vergleichsangebote: Gehören sie zu einem anderen Set, sind gegradet (PSA, BGS, CGC …) oder
  ein Konvolut, dann stimmt der Vergleichspreis nicht -> NOGO.
- set_im_titel_bestaetigt = false: höchstens "PRÜFEN", nie "GO".

"Warum ist das so billig?" – Nenne für jeden Deal in "grund_billig" einen plausiblen Grund, warum das Angebot
unter Marktwert liegt (z. B. Tippfehler oder fehlende Nummer im Titel, Privatverkäufer räumt Sammlung aus,
neuer Verkäufer, schlechtes Foto, ungünstige Kategorie, Sofortkauf zu früh eingestellt). Findest du KEINEN
plausiblen Grund, schreibe "" und gib höchstens "PRÜFEN" – dann ist oft etwas faul (falsche Version, Schaden, Fake).
"qualitaet" ist der Qualitäts-Score der Stadt (0–100); unter 75 nie "GO".
Kleine Gewinne ab 2 € sind ausdrücklich erwünscht (viele kleine sichere Flips) – kleiner Gewinn allein ist KEIN
Grund für NOGO. NOGO nur bei echten Risiken (falsche Karte/Version, Fälschung, Schaden, unseriöser Verkäufer).

Wichtig: Der Besitzer will nur Deals, bei denen der Flip SICHER Gewinn macht. "GO" nur, wenn auch der
sichere Verkaufspreis noch Gewinn bringt und nichts auf eine falsche Karte, Sprache oder Schäden hindeutet.

Antworte NUR mit einem JSON-Array: [{"id": "...", "urteil": "...", "risiko": 1, "begruendung": "...", "grund_billig": "...", "bild_befund": "..."}]"""


def pruefen(deals, cfg, regeln_text):
    """Ergänzt jeden Deal um urteil/risiko/begruendung. Gibt (deals, info) zurück."""
    if not deals:
        return deals, {"status": "nichts zu prüfen"}

    if not (cfg.get("kritiker_aktiv") and claude.verfuegbar()):
        for d in deals:
            d.update(_regel_pruefung(d))
            _set_regel(d)
        return deals, {"status": "nur Regelprüfung (kein Claude-Schlüssel)"}

    eingabe = [
        {
            "id": d["id"],
            "karte": d["karte"],
            "erkannt_als": {"name": d.get("karte"), "set": d.get("set"), "karten_id": d.get("karten_id")},
            "set_im_titel_bestaetigt": d.get("set_bestaetigt"),
            "qualitaet": d.get("qualitaet"),
            "deutsche_ebay_vergleiche": d.get("vergleich_anzahl"),
            "titel": d["titel"],
            "preis_inkl_versand": d["gesamt"],
            "sicherer_verkaufspreis": d.get("verkauf_sicher"),
            "gewinn_sicher": d.get("gewinn_sicher"),
            "einstellen_fuer": d.get("einstellen_fuer"),
            "cardmarket_verkaufsschnitt_sprachuebergreifend": d.get("cardmarket"),
            "vergleich_ebay_angebote": d.get("vergleich_ebay"),
            "warnungen": d.get("warnungen"),
            "sprache_erkannt": d["sprache_erkannt"],
            "zustand": d["zustand"],
            "verkaeufer_bewertung_prozent": d["bewertung_prozent"],
            "verkaeufer_bewertungen": d["bewertung_anzahl"],
            "beispiele_vergleichsangebote": d["vergleichstitel"],
        }
        for d in deals
    ]
    text = f"REGELN DER STADT:\n{regeln_text}\n\nDEALS:\n{json.dumps(eingabe, ensure_ascii=False, indent=1)}"
    inhalt = text
    if cfg.get("bilder_pruefen"):
        mit_bild = [d for d in deals if d.get("bild", "").startswith("https://")][:8]
        if mit_bild:
            inhalt = [{"type": "text", "text": text + "\n\nBILDER: Zu den folgenden Deals siehst du das erste Angebotsbild. "
                       "Prüfe: richtige Karte? Sprache? sichtbare Schäden (Knicke, Kratzer, Weißstellen)? Fälschungsmerkmale? "
                       "Stockfoto statt echtem Foto? Wenn eine REFERENZKARTE mitkommt: Stimmen Set-Symbol, Nummer und Artwork "
                       "mit dem Angebot überein? Abweichung (z. B. Jubiläums-Stempel, anderes Set-Symbol) -> NOGO. "
                       "Schreibe das Ergebnis in 'bild_befund'."}]
            for d in mit_bild:
                inhalt.append({"type": "text", "text": f"Angebotsbild zu Deal {d['id']}:"})
                inhalt.append({"type": "image", "source": {"type": "url", "url": d["bild"]}})
                if (d.get("bild_referenz") or "").startswith("https://"):
                    inhalt.append({"type": "text", "text": f"Referenzkarte (erkannte Karte) zu Deal {d['id']}:"})
                    inhalt.append({"type": "image", "source": {"type": "url", "url": d["bild_referenz"]}})
    try:
        antwort, nutzung = claude.frage(cfg["kritiker_modell"], SYSTEM, inhalt)
        urteile = {u["id"]: u for u in claude.json_aus(antwort)}
    except Exception as e:
        for d in deals:
            d.update(_regel_pruefung(d))
            _set_regel(d)
        return deals, {"status": f"Claude-Fehler, nur Regelprüfung: {e}"}

    for d in deals:
        u = urteile.get(d["id"]) or _regel_pruefung(d)
        d["urteil"] = u.get("urteil", "PRÜFEN")
        d["risiko"] = int(u.get("risiko", 3))
        d["begruendung"] = u.get("begruendung", "")
        d["bild_befund"] = u.get("bild_befund", "")
        d["grund_billig"] = (u.get("grund_billig") or "").strip()
        if not d["grund_billig"] and d["urteil"] == "GO" and d["id"] in urteile:
            d["urteil"] = "PRÜFEN"
            d["begruendung"] = (d["begruendung"] + " Kein plausibler Grund, warum es so billig ist.").strip()
        _set_regel(d)
    return deals, {"status": "Claude hat geprüft", "tokens": nutzung}


def _set_regel(d):
    """Ohne bestätigtes Set nie GO – nur PRÜFEN (Bild mit Referenzkarte vergleichen).
    Der Qualitäts-Score deckelt das Urteil: sagt er PRÜFEN, wird aus GO ein PRÜFEN."""
    if d.get("urteil") == "GO" and d.get("urteil_score") == "PRÜFEN":
        d["urteil"] = "PRÜFEN"
        d["begruendung"] = (d.get("begruendung", "") + f" Qualität {d.get('qualitaet')}/100 – schwächster Punkt: {d.get('qualitaet_schwach')}.").strip()
    if d.get("urteil") == "GO" and d.get("set_bestaetigt") is False:
        d["urteil"] = "PRÜFEN"
        d["begruendung"] = (d.get("begruendung", "") + " Set nicht im Titel bestätigt – Bild mit Referenz vergleichen.").strip()


def _regel_pruefung(d):
    """Einfache Prüfung ohne KI."""
    gruende, risiko = [], 2
    titel = d["titel"].lower()
    if any(w in titel for w in ("beschädigt", "damaged", "knick", "played", "kratzer", "defekt")):
        gruende.append("Schaden im Titel – eher Restaurations-Kandidat")
        risiko += 1
    if d["bewertung_prozent"] < 98 or d["bewertung_anzahl"] < 20:
        gruende.append("schwacher Verkäufer")
        risiko += 2
    for w in d.get("warnungen") or []:
        gruende.append(w)
        risiko += 1
    if d["sprache_erkannt"] == "unbekannt":
        gruende.append("Sprache unklar")
        risiko += 1
    if d["rabatt_prozent"] > 70:
        gruende.append("verdächtig günstig")
        risiko += 2
    risiko = min(risiko, 5)
    urteil = "GO" if risiko <= 2 else ("PRÜFEN" if risiko <= 3 else "NOGO")
    if d.get("urteil_score"):   # Qualitäts-Score hat Erkennung, Verkäufer und Sprache schon eingepreist
        schaden = any("Schaden" in g for g in gruende)
        urteil = "NOGO" if schaden else d["urteil_score"]
        gruende.insert(0, f"Qualität {d.get('qualitaet')}/100")
    return {
        "urteil": urteil,
        "risiko": risiko,
        "begruendung": ", ".join(gruende) or "keine Auffälligkeiten nach Regeln",
    }
