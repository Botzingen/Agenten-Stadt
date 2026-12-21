"""Bürgermeister: bündelt alles und legt es dir per Discord auf den Tisch."""
import os

import requests

FARBEN = {"GO": 0x2E9E5B, "PRÜFEN": 0xE0A526, "NOGO": 0xC0392B}
SYMBOL = {"GO": "🟢", "PRÜFEN": "🟡", "NOGO": "🔴"}


def briefing_text(cfg, deals, finanzen, bericht, dashboard_url, werkstatt=None, sealed=None, verkauf=None, news=None):
    go = sum(1 for d in deals if d.get("urteil") == "GO")
    pruefen = sum(1 for d in deals if d.get("urteil") == "PRÜFEN")
    gewinn = sum(d["gewinn_erwartet"] for d in deals if d.get("urteil") in ("GO", "PRÜFEN"))
    fehler = [b for b in bericht if b.get("fehler")]
    zeilen = [
        f"🏛️ **Tagesbriefing aus {cfg['stadt_name']}**",
        f"🔎 Researcher: {len(cfg['merkliste'])} Karten beobachtet, {len(deals)} neue Deals gefunden",
        f"⚖️ Kritiker: {go}× GO · {pruefen}× PRÜFEN · {len(deals) - go - pruefen}× NOGO",
        f"💶 Kasse: {finanzen['kasse']:.2f} € (Startkapital {finanzen['startbudget']:.2f} €) · Lager: {finanzen['karten_im_lager']} Karten",
        f"🧾 Ausgaben der Stadt: heute {finanzen.get('stadtkosten_heute', 0):.2f} € · diesen Monat {finanzen['stadtkosten_monat']:.2f} €",
    ]
    if news and news.get("meldungen"):
        wichtig = [m for m in news["meldungen"] if m.get("wichtig")]
        zeilen.append(f"📰 Kiosk: {len(news['meldungen'])} neue Pokémon-News" + (f" – wichtig: {wichtig[0]['titel']}" if wichtig else ""))
    ch = [c for c in ((news or {}).get("chancen_info") or {}).get("chancen", []) if c["urteil"] != "NOGO"]
    if ch:
        zeilen.append(f"🔭 **Chancen aus den News:** " + " · ".join(f"{c['titel']} ({c['urteil']})" for c in ch) + " – Details unten")
    if finanzen.get("ziel"):
        from .ziel import feier_text, kurzzeile as ziel_zeile
        feier = feier_text(finanzen["ziel"], cfg["stadt_name"])
        if feier:
            zeilen.insert(1, feier)
        zeilen.append(ziel_zeile(finanzen["ziel"]))
    if finanzen.get("prognose"):
        from .prognose import kurzzeile
        zeilen.append(kurzzeile(finanzen["prognose"]))
    if sealed:
        gut = [o for o in sealed if o["urteil"] in ("GO", "PRÜFEN") and o["strategie"] != "liegen lassen"]
        einl = sum(1 for o in gut if o["art"] == "einladung")
        zeilen.append(f"📦 Markthalle: {len(sealed)} Sealed-Angebote geprüft, {len(gut)} interessant" + (f" (davon {einl} Amazon-Einladung)" if einl else ""))
    if verkauf:
        for a in verkauf.get("neu", []):
            e = a.get("empfehlung") or {}
            if a["status"] == "halten":
                zeilen.append(f"🏷️ Verkäufer: {a['karte']} → halten (Sealed-Portfolio), kein Angebot")
            elif e:
                zeilen.append(f"🏷️ **Verkäufer: {a['karte']} → {e['plattform']} für {e['preis']:.2f} €** (nicht unter {e['nicht_unter']:.2f} €, Gewinn ca. {e['gewinn']:.2f} €) – Texte liegen bereit")
        for r in verkauf.get("erinnerungen", []):
            zeilen.append(f"⏰ {r['karte']} noch nicht verkauft – neuer Preis auf {r['plattform']}: {r['neu']:.2f} € statt {r['alt']:.2f} € (nicht unter {r['nicht_unter']:.2f} €)")
        if verkauf.get("verkauft"):
            zeilen.append(f"🎉 Verkauft: {', '.join(verkauf['verkauft'])}")
    rf = finanzen.get("rueckfragen") or {}
    if rf.get("eingetragen"):
        zeilen.append(f"✍️ Finanzchef hat {len(rf['eingetragen'])} Buchung(en) aus deiner Antwort eingetragen")
    if rf.get("unklar"):
        zeilen.append("❓ Finanzchef hat etwas nicht verstanden – bitte mit Betrag nochmal schreiben")
    if rf.get("offen"):
        liste = ", ".join(f"{f['nr']} {f['karte']} ({f['preis']:.2f} €)" for f in rf["offen"][:5])
        zeilen.append(f"🏦 **Finanzchef fragt: Hast du gekauft?** {liste}" + (f" → antworten: {rf['link']}" if rf.get("link") else ""))
    if go or pruefen:
        zeilen.append(f"📈 Möglicher Gewinn der guten Deals: ~{gewinn:.2f} €")
    if fehler:
        zeilen.append(f"⚠️ {len(fehler)} Suche(n) fehlgeschlagen – siehe Stadtansicht")
    if werkstatt and werkstatt.get("status"):
        zeilen.append(f"💡 Ideenwerkstatt: {werkstatt['status']}")
        if werkstatt.get("neue_ideen"):
            zeilen.append("📬 Neu im Ideen-Briefkasten: " + ", ".join(werkstatt["neue_ideen"]))
        for m in werkstatt.get("befehle", []):
            zeilen.append(f"📬 {m}")
    if werkstatt and werkstatt.get("bauhof"):
        from .bauhof import briefing_zeilen
        zeilen += briefing_zeilen(werkstatt["bauhof"])
        if werkstatt.get("neue_antworten"):
            zeilen.append("✍️ Deine Antwort wurde übernommen – danke!")
        if werkstatt.get("bericht_url"):
            zeilen.append(f"📋 **Neuer Ideenbericht – deine Meinung ist gefragt:** {werkstatt['bericht_url']}")
        elif werkstatt.get("offener_bericht"):
            zeilen.append(f"⏳ Ein Ideenbericht wartet noch auf deine Antwort: {werkstatt['offener_bericht']}")
    if dashboard_url:
        zeilen.append(f"🗺️ Stadtansicht: {dashboard_url}")
    zeilen.append("👉 Dein Go: Deal öffnen und selbst kaufen. Gekauft? Ins Kassenbuch eintragen.")
    return "\n".join(zeilen)


def senden(cfg, deals, finanzen, bericht, dashboard_url, lernrunde=None, werkstatt=None, sealed=None, verkauf=None, news=None):
    text = briefing_text(cfg, deals, finanzen, bericht, dashboard_url, werkstatt, sealed, verkauf, news)
    webhook = os.environ.get("DISCORD_WEBHOOK_URL")
    if not webhook:
        print("\n(Kein DISCORD_WEBHOOK_URL – Briefing nur hier ausgegeben)\n" + text)
        return text

    zeigen = [d for d in deals if d.get("urteil") in ("GO", "PRÜFEN")][: cfg["max_deals_pro_tag"]]
    zeigen += [o for o in (sealed or []) if o["urteil"] in ("GO", "PRÜFEN") and o["strategie"] != "liegen lassen"]
    embeds = []
    for d in zeigen[:12]:
        sealed_text = ""
        if str(d["id"]).startswith("S-"):
            art = {"einladung": "Amazon-Einladung", "vorbestellung": "Vorbestellung", "uvp": "zur UVP"}.get(d["art"], "Angebot")
            sealed_text = f"📦 {art} bei {d['haendler']} · Empfehlung: **{d['strategie']}**\n"
        if sealed_text:
            text_preis = (f"**{d['gesamt']:.2f} €** · Markt ca. {d.get('vergleichspreis') or 0:.2f} €\n"
                          f"Gewinn ca. **{d['gewinn_erwartet']:.2f} €** · Risiko {d.get('risiko', '?')}/5")
        else:
            cm = d.get("cardmarket") or {}
            verkauft = " · ".join(f"{n} {cm[k]:.2f} €" for k, n in (("avg1", "Ø1T"), ("avg7", "Ø7T"), ("avg30", "Ø30T"), ("trend", "Trend")) if cm.get(k))
            vk = d.get("vk_rechnung") or {}
            erkannt = (f"🃏 Erkannt als: **{d['karte']}**"
                       + (" · Set im Titel ✅" if d.get("set_bestaetigt") else " · Set NICHT im Titel ⚠️")
                       + (f" · [Referenzkarte]({d['bild_referenz']})" if d.get("bild_referenz") else "") + "\n")
            beispiele = [t[:70] for t in (d.get("vergleichstitel") or [])[:3]]
            text_preis = (erkannt + f"Einkauf **{d['gesamt']:.2f} €** = {d.get('preis', d['gesamt']):.2f} € + {d.get('versand', 0):.2f} € Versand"
                          + (" (Versand geschätzt)" if d.get("versand_unbekannt") else "") + "\n"
                          f"Zuletzt verkauft (Cardmarket): {verkauft or 'keine Daten'}\n"
                          + (f"eBay-Vergleichsangebote (ohne Slabs/Ausreißer): {d['vergleich_ebay']:.2f} €\n" if d.get("vergleich_ebay") else "")
                          + ("Verglichen mit: " + " | ".join(beispiele) + "\n" if beispiele else "")
                          + f"➡️ Einstellen für **{d['einstellen_fuer']:.2f} €** (nicht unter {d['nicht_unter']:.2f} €)\n"
                          + (f"Verkauf: {vk['preis']:.2f} € + {vk['versand_kaeufer']:.2f} € Versand Käufer − {vk['gebuehren']:.2f} € Gebühren − {vk['porto']:.2f} € Porto = **{vk['netto']:.2f} €**\n" if vk else "")
                          + f"Gewinn sicher **{d['gewinn_sicher']:.2f} €** · beim Einstellpreis {d['gewinn_bei_einstellpreis']:.2f} € · Risiko {d.get('risiko', '?')}/5"
                          + (f"\n⚠️ {'; '.join(d['warnungen'])}" if d.get("warnungen") else "")
                          + (f"\n🔍 Bild-Check: {d['bild_befund']}" if d.get("bild_befund") else "")
                          + (f"\n[eBay verkauft prüfen]({d['links']['eBay verkauft']})" if (d.get("links") or {}).get("eBay verkauft") else ""))
        embed = {
            "title": f"{SYMBOL.get(d['urteil'], '')} {d['karte']}"[:256],
            "url": d["url"],
            "color": FARBEN.get(d["urteil"], 0x888888),
            "description": (f"{sealed_text}{d['titel'][:150]}\n\n{text_preis}\n_{d.get('begruendung', '')}_")[:4000],
        }
        if d.get("bild"):
            embed["image"] = {"url": d["bild"]}
        embeds.append(embed)

    # Discord erlaubt pro Nachricht max. 6000 Zeichen in Karten -> in kleinen Paketen senden
    _post(webhook, {"username": "Bürgermeister", "content": text[:2000]})
    from .news import discord_text
    if news and discord_text(news):
        _post(webhook, {"username": "Kiosk", "content": discord_text(news), "flags": 4})  # 4 = keine Link-Vorschauen
    from .chancen import discord_text as chancen_text
    if news and chancen_text(news.get("chancen_info") or {}):
        _post(webhook, {"username": "Kiosk", "content": chancen_text(news["chancen_info"]), "flags": 4})
    for i in range(0, len(embeds), 3):
        _post(webhook, {"username": "Researcher", "embeds": embeds[i:i + 3]})
    if lernrunde:
        _post(webhook, {"username": "Analyst", "content": ("🧠 **Lernrunde der Woche**\n" + lernrunde)[:2000]})
    return text


def _post(webhook, payload):
    r = requests.post(webhook, json=payload, timeout=30)
    if r.status_code >= 300:
        print(f"Discord-Fehler {r.status_code}: {r.text[:300]}")
