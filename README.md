# Kartenhausen – deine Agenten-Stadt (Stadtteil 1: Flipping)

Jeden Morgen um 7 Uhr wacht die Stadt auf:

| Gebäude | Agent | Was er tut | Kostet |
|---|---|---|---|
| Bibliothek | Researcher | schlägt dir konkrete Singles vor (Merkliste + selbst entdeckt), mit Bildern, letzten Verkaufspreisen, Einstellpreis und sicherem Gewinn | nichts |
| Kiosk | News | jeden Morgen kurz gebündelte Pokémon-TCG-News: neue Sets, Reprints, Promos, Termine, Markt – mit Quelle und „Was heißt das für dich?“ | ca. 4–6 Cent/Tag |
| Studio | Studio | macht aus dem Tag ein Hochkant-Video (ca. 62 s) mit 3D-Stadt, Stimme, Untertiteln, Hook und Call to Action | ca. 1–2 Cent/Tag |
| Laden | Verkäufer | bereitet nach jedem Kauf das Angebot vor: beste Plattform, Preis, Untergrenze, Titel, Beschreibung, Versand | ca. 0,1 Cent pro Angebot |
| Markthalle | Sealed-Scout + Sealed-Kritiker | sucht Displays, Top-Trainer-Boxen & Co. zur UVP, Amazon-Einladungen und Vorbestellungen; prüft: flippen, halten oder liegen lassen; warnt vor Fake-Shops | ca. 5–10 Cent/Tag |
| Gericht | Kritiker | prüft jeden Deal (Fälschung, Sprache, Verkäufer, Schäden) mit Claude | wenige Cent/Tag |
| Bank | Finanzchef | macht eine Prognose für den nächsten Monat, kennt dein Startkapital, bucht automatisch die Ausgaben der Stadt (Claude, Websuche, Fixkosten) und fragt bei gemeldeten Deals nach, ob du gekauft hast | fast nichts |
| Rathaus | Bürgermeister | schickt dir das Briefing per Discord | nichts |
| Observatorium | Analyst | schlägt sonntags neue Regeln vor | wenige Cent/Woche |

| Ideenwerkstatt | Ideengeber, Kritiker, Redakteur | brainstormt sehr kreativ und frei, denkt jeden Tag an deiner Geschäftsidee weiter, an 2 Tagen pro Woche an ganz neuen Ideen (Amateurfußball – Print on Demand) und legt dir alle 3 Tage einen Bericht mit Ja/Nein-Fragen vor | ca. 5–15 Cent/Tag |

**Die Stadt kauft nie selbst.** Dein Go ist: Deal öffnen, selbst kaufen, ins Kassenbuch eintragen.

---

## Variante A: Die Stadt läuft auf GitHub (PC darf aus sein)

Einmalig, ca. 30 Minuten am PC.

### 1. GitHub-Konto und Projekt anlegen
1. Auf https://github.com kostenlos registrieren.
2. Oben rechts **+ → New repository**. Name: `agenten-stadt`. Sichtbarkeit: **Public**
   (nötig, damit die Stadtansicht kostenlos online ist – siehe Hinweis unten). **Create repository**.
3. Auf der leeren Seite auf **uploading an existing file** klicken und **alle Dateien und Ordner
   aus diesem ZIP** hineinziehen (auch den Ordner `.github` – auf dem Mac mit `Cmd+Shift+.`
   sichtbar machen). **Commit changes**.

### 2. Die vier Schlüssel eintragen
Im Projekt: **Settings → Secrets and variables → Actions → New repository secret**

| Name | Woher |
|---|---|
| `EBAY_CLIENT_ID` | developer.ebay.com → Application Keys → **Production** → App ID |
| `EBAY_CLIENT_SECRET` | dort → Cert ID |
| `ANTHROPIC_API_KEY` | console.anthropic.com → API Keys (vorher unter Billing ein Ausgabenlimit setzen, z. B. 10 €) |
| `DISCORD_WEBHOOK_URL` | Discord-Kanal → Kanal bearbeiten → Integrationen → Webhooks → Neuer Webhook → URL kopieren |

Ohne `ANTHROPIC_API_KEY` läuft die Stadt trotzdem – der Kritiker prüft dann nur nach festen Regeln.

### 3. Stadtansicht einschalten
**Settings → Pages → Source: GitHub Actions** auswählen.

### 4. Erster Start
**Actions → Agenten-Stadt Tageslauf → Run workflow**. Nach 1–2 Minuten kommt das Briefing in Discord,
und die Stadt steht unter `https://DEIN-NAME.github.io/agenten-stadt/`.

---

## Variante B: Die Stadt läuft auf deinem PC (Windows)

1. Python installieren: https://www.python.org/downloads/ – beim Installieren **„Add python.exe to PATH“** anhaken.
2. ZIP entpacken, z. B. nach `C:\agenten-stadt`.
3. Im Ordner einmal die Eingabeaufforderung öffnen (Adressleiste anklicken, `cmd` tippen, Enter) und eingeben:
   `pip install -r requirements.txt`
4. `.env.beispiel` in `.env` umbenennen und deine Schlüssel eintragen.
5. Doppelklick auf **start.bat** → die Stadt läuft einmal durch und öffnet die Stadtansicht.
6. Täglich automatisch: Windows-Suche → **Aufgabenplanung** → „Einfache Aufgabe erstellen“ →
   täglich, z. B. 7:00 Uhr → „Programm starten“ → `start.bat` auswählen.

Unterschied zu GitHub: Der PC muss zur Startzeit an sein. Die Ideenberichte liegen dann in
`ideen/letzter_bericht.md`, und du antwortest in `ideen/antwort.md`.

---

## Ideenwerkstatt – so arbeitest du mit ihr

- **Die Idee steht in `ideen/auftrag.md`.** Ändere sie dort, wann immer du willst – die Werkstatt hält sich daran.
- **Jeden Tag** nimmt sie sich ein Thema vor (Produkte, Zielgruppe, Preise, Umsetzung, Recht, Marketing,
  Testplan, Wettbewerb): Der Ideengeber recherchiert und schlägt vor, der Kritiker nimmt alles auseinander,
  der Redakteur schreibt das Konzept in `ideen/konzept.md` weiter.
- **Alle 3 Tage** bekommst du einen Bericht mit bis zu 5 Ja/Nein-Fragen:
  - Mit GitHub: als „Issue“ (Link kommt per Discord). Unten einen Kommentar schreiben, z. B.
    `1 ja, 2 nein, 3 ja aber nur Herrenteams – und ich will lieber Poster als Karten`. Geht auch in der GitHub-App am Handy.
  - Auf dem PC: Antwort in `ideen/antwort.md` schreiben und speichern.
- Deine Antworten landen in `ideen/entscheidungen.md` und gelten ab dann für alle weiteren Ideen.
- Solange ein Bericht unbeantwortet ist, kommt kein neuer – die Werkstatt denkt aber weiter.
- **Sicherheit:** Bei GitHub zählen nur Kommentare von dir als Besitzer. Fremde Kommentare werden ignoriert.
- Einstellungen (Modell, Websuche, Berichtsrhythmus) unter `ideenwerkstatt:` in `config.yaml`.

---


### Freie Tage – neue Ideen finden und erfinden
An 3 Tagen pro Woche (`freie_tage_pro_woche`) ist die Werkstatt völlig losgelöst: kein Thema, keine Branche, und fehlende
Technik oder Infrastruktur ist kein Grund, eine Idee nicht zu denken. Jeder freie Tag hat einen anderen Blickwinkel
(Trends, was Leute nervt, was es im Ausland schon gibt, was durch KI jetzt möglich wird, Nischen, lokal, digitale Produkte,
verrückte Kombinationen). Der Ideengeber recherchiert im Web und liefert 4–5 Ideen – mindestens eine echt gefundene mit Beleg-Link
und eine wilde. Der Kritiker bewertet das Potenzial (1–10), nicht die Infrastruktur.
**Die stärkste Idee (Potenzial ab 7) wird automatisch ein Projekt**: Erstanalyse am nächsten Tag, danach Weiterentwicklung im Wechsel
mit den anderen Projekten. Alles andere Gute landet auf dem Parkplatz. Höchstens 5 Projekte gleichzeitig (`max_aktive_projekte`);
stoppen kannst du jedes mit einem Tipp. Umgesetzt wird nichts, solange du nicht „Umsetzen“ drückst.

### Ideen-Briefkasten – deine eigenen Ideen
- **Einwerfen:** Stadtansicht → Ideenwerkstatt → „💡 Idee einwerfen“ (oder als Kommentar im GitHub-Issue „💡 Ideen-Briefkasten“,
  am PC ohne GitHub in `ideen/briefkasten.md`). Ein Kommentar = eine Idee, gern ausführlich.
- **Erstanalyse (Vorrang vor allem anderen):** Der Analyst recherchiert im Web Markt und Nachfrage, Wettbewerb, was man braucht
  (Werkzeuge, Anbieter, Plattformen) mit Kosten, Zeitaufwand, Recht und Risiken, mit Quellen. Er bewertet die **Umsetzbarkeit 1–10**,
  schätzt den Beitrag zum Monatsziel und schlägt einen ersten Mini-Test vor. Der Kritiker prüft das hart.
  Ergebnis: Steckbrief `ideen/projekte/P1.md` und eine Ja/Nein-Frage im nächsten Bericht.
- **Danach:** Das Projekt läuft im Wechsel mit dem Hauptprojekt (und weiteren eigenen Ideen) durch die Themen Recherche,
  Was man braucht, Umsetzung, Kosten, Kunden, Recht, Testplan, Wettbewerb. Der Steckbrief wird jedes Mal besser.
- **Steuern:** Buttons „Pausieren / Weiter / Stoppen“ in der Stadtansicht oder eine eigene Zeile `pause: Titel` · `weiter: Titel` · `stopp: Titel`.
- Kosten: Erstanalyse ca. 10–20 Cent pro Idee, danach wie ein normaler Werkstatt-Tag. Deine Ideen kommen nie ins Video.
## Finanzchef – so redest du mit ihm

- Er kennt dein **Startkapital** aus `config.yaml` (`startbudget_eur`). Ändern geht auch per Nachricht: `Startkapital 600`.
- **Ausgaben der Stadt** bucht er selbst: jeden Claude-Aufruf und jede Websuche (umgerechnet in Euro)
  plus feste Monatskosten aus `config.yaml` → `data/stadtkosten.csv`. Die Preise stehen unter `kosten:` in
  der `config.yaml` – bei Preisänderungen dort anpassen. Die Zahlen sind eine Hochrechnung; die genaue
  Rechnung steht in deiner Anthropic-Konsole.
- Zu jedem GO-/PRÜFEN-Deal stellt er eine **Rückfrage** (K1, K2, …). Du antwortest ganz normal:
  `K2 ja` · `K3 ja 17,50` · `K4 nein` · `verkauft Glurak ex 199/165 für 42 €` · `Versand 1,80`
  - Mit GitHub: als Kommentar im Issue **„Kasse: Rückfragen vom Finanzchef“** (Link kommt per Discord). Er antwortet mit einer Bestätigung.
  - Auf dem PC: in `data/kasse_antwort.md` schreiben und speichern. Bestätigung steht danach in `data/kasse_letzte_buchung.md`.
- Mit Claude-Schlüssel versteht er auch freie Sätze („hab den Mew doch für 11 € bekommen“). Ohne Schlüssel
  nur die Kurzform oben.
- Offene Rückfragen verfallen nach 14 Tagen. Alles landet in `data/kassenbuch.csv`.

---

## Singles-Vorschläge – was du bekommst

Für jede vorgeschlagene Karte:
- **Bilder** des Angebots (in Discord groß, in der Stadtansicht als Galerie) – du sichtest sie und entscheidest.
- **Zuletzt verkauft:** Cardmarket-Durchschnitt der Verkäufe der letzten 1, 7 und 30 Tage + Trend, dazu eBay-Vergleichsangebote.
  Mit einem Klick auf „eBay verkauft“ siehst du die echten eBay-Verkäufe selbst.
- **Einstellen für … € (nicht unter … €):** dein Verkaufspreis und die Untergrenze, unter der der Gewinn weg wäre.
- **Sicherer Gewinn:** gerechnet mit dem niedrigsten der Vergleichspreise, nach eBay-Gebühren und Versand.
  Nur wenn dieser Gewinn mindestens `min_gewinn_eur` beträgt, wird die Karte vorgeschlagen.
- **Bild-Check:** Der Kritiker schaut sich das erste Bild vorab an (richtige Karte, Sprache, sichtbare Schäden).
  Ersetzt nicht deinen eigenen Blick – dafür gibt es die Checkliste an jeder Karte.
- **Warnungen**, z. B. wenn der Preis gerade fällt oder kaum Verkäufe da sind.

„Sicher“ heißt: nach den Daten von heute bleibt auch im vorsichtigen Fall Gewinn. Eine Garantie ist das nicht –
Preise können fallen, und der Zustand auf Fotos täuscht manchmal.

Der Researcher sucht auf zwei Wegen: deine **Merkliste** und **Entdecken** (breite Suchen unter `entdecken:` in der
`config.yaml`; die Karte wird über die Nummer im Titel erkannt, z. B. „199/165“). Rückfragen vom Finanzchef
kommen nur zu GO-Karten und verfallen nach 4 Tagen, weil das Angebot dann meist weg ist.

## Verkäufer – nach dem Kauf

Sobald du dem Finanzchef einen Kauf meldest (z. B. `K3 ja`), liegt beim nächsten Lauf das Angebot bereit:
- **Wo und für wie viel:** eBay, Cardmarket und (bei Sealed) Kleinanzeigen im Vergleich – Preis, Untergrenze, Gewinn.
- **Texte zum Kopieren:** eBay-Titel (max. 80 Zeichen), Beschreibung, Cardmarket-Kommentar, Kleinanzeigen-Text, Versandart.
  Den Zustand trägst du selbst ein – der Verkäufer behauptet nichts, was er nicht weiß.
- Alles liegt in der Stadtansicht (Laden, mit Kopieren-Knöpfen) und als Datei im Ordner `angebote/`.
- Sealed mit Empfehlung „halten“ bekommt kein Angebot, sondern landet im Portfolio.
- Nach 14 Tagen ohne Verkauf schlägt er einen neuen Preis vor – nie unter der Untergrenze.
- Verkauft? Dem Finanzchef schreiben: `verkauft Glurak ex 199/165 für 42 €`.
- Gebühren der Plattformen stehen unter `verkauf: plattformen:` – bitte mit deinen echten Konditionen abgleichen.

## Researcher – woher die Preise kommen

- **eBay.de** (Sofort-Kaufen, Deutschland): Angebote und Vergleich mit ähnlichen Angeboten.
- **Cardmarket-Trend** über die kostenlose Schnittstelle TCGdex. Cardmarket selbst vergibt derzeit keinen neuen
  Schnittstellen-Zugang. Der Trendpreis gilt meist sprachübergreifend – deshalb zählt immer der **niedrigere**
  der beiden Vergleichspreise. Findet die Stadt eine Karte nicht automatisch, trag in der Merkliste `tcgdex_id` ein.
- **Kleinanzeigen, Vinted, Cardmarket-Angebote:** keine offene Schnittstelle, automatisches Auslesen ist dort
  verboten. Die Stadt legt dir in der Bibliothek fertige Suchlinks hin. Tipp: Bei Kleinanzeigen einen
  „Suchauftrag“ speichern – dann meldet sich Kleinanzeigen selbst bei dir.

## Markthalle – Sealed-Produkte

- Der Scout sucht täglich im Web nach Angeboten zur UVP, **Amazon-Einladungen** und Vorbestellungen.
- Der Kritiker schätzt den Marktpreis und empfiehlt **flippen**, **halten** oder **liegen lassen**.
- **Fake-Shop-Schutz:** Nur Shops aus `haendler_bekannt` in der `config.yaml` können „GO“ bekommen.
  Alles andere ist höchstens „PRÜFEN“ mit Warnung. Eigene vertrauenswürdige Shops kannst du ergänzen.
- Die Stadt kauft und fordert nichts selbst an. Amazon-Einladungen fragst du auf der Produktseite selbst an.
- Bei guten Angeboten fragt der Finanzchef nach (K-Nummer). Gekaufte Sealed-Produkte führt er als eigenen Bestand.
- Wichtig: Restocks sind oft in Minuten weg – die Stadt läuft einmal am Tag und ist dafür zu langsam.
  Gut geeignet ist sie für Einladungen und Vorbestellungen, die mehrere Tage offen sind.

## Das gemeinsame Ziel

Die Stadt hat ein Monatsziel: **1.000 € Gewinn pro Monat nach allen Kosten** (Startwert, in `config.yaml` unter `ziel`).
- **Alle Agenten kennen es.** Jeder, der Claude fragt (Kritiker, Markthalle, Verkäufer, Ideenwerkstatt, Analyst, Kiosk, Studio),
  bekommt das Ziel und den aktuellen Stand mit. Ausdrücklich dazu: Das Ziel ist nie ein Grund, Risiken einzugehen oder Regeln zu lockern.
  Der Researcher rechnet weiter streng nach Zahlen.
- **Gezählt wird:** Flipping (Verkauf minus Einkaufspreis der verkauften Ware, minus Versand/Gebühren) + Kanal + Ideen − Stadtkosten.
  Einnahmen außerhalb von Karten meldest du dem Finanzchef: `Einnahme TikTok 12,40`, `Einnahme Print Trikotbild 30`.
- **Fortschritt:** Balken oben in der Stadtansicht, Zeile im Briefing, Details in der Bank.
- **Geschafft?** Am Monatsende prüft der Finanzchef. Ist das Ziel erreicht, feiern Briefing, Stadtansicht und Reel – und ab sofort
  gilt das nächste Ziel (`stufen: [1000, 1500, 2000, 3000]`, danach jeweils +50 %).
- **Im Video** steht nie der Betrag, nur der Fortschritt in Prozent – außer du stellst `kasse_zeigen: true` ein.

## Studio-Regisseur – deine Formate und Reel-Reihen

**Schreib dem Regisseur:** Stadtansicht → Studio → „🎬 An den Regisseur“ (oder Kommentar `regie: …` im Ideen-Briefkasten,
am PC in `studio/regie.md`). Einfach drauflos, z. B.:
- *„Neue Reihe ‚Deal oder kein Deal‘: jeden Freitag zerlegt der Kritiker einen Deal, 10 Folgen.“* → wird ein Format mit Folgen-Zähler
- *„Hook immer als Frage. Ton: trocken-witzig.“* → Daueranweisung für alle Videos
- *„Morgen bitte über den Kiosk.“* → Wunsch fürs nächste Video
- *„Reihe X pausieren“* · *„Vorschlag V2 übernehmen“* → Befehle (gibt es auch als Buttons)

**Jeden Tag** wählt der Regisseur: dein Wunsch → fällige Folge deiner Reihen → Pilotfolge einer eigenen Idee → Standard-Tagesvideo.
Der Autor bekommt Format, Folge, Regeln, frühere Folgentitel und deine Daueranweisungen; jede Folge bekommt einen Titel.
**Einmal pro Woche** entwickelt der Regisseur 2 eigene Format-Ideen; jede läuft einmal als Pilot, danach entscheidest du.
**Immer gilt:** deine Ideen/Projekte bleiben geheim, keine erfundenen Zahlen, keine Gewinnversprechen – auch wenn eine Anweisung
etwas anderes verlangt. Einstellungen: `config.yaml` → `studio` → `regisseur`.

**Echte Aufnahmen (Clips):** Fotos und kurze Videos in `studio/clips/` – hochladen in der Stadtansicht (Studio → Clip hochladen,
bis 25 MB) oder am PC einfach in den Ordner legen. Der Dateiname ist der Name für den Regisseur. Sag ihm dann z. B.:
*„Nimm hook_booster.mp4 die ersten 3 Sekunden im Hook vom nächsten Video“* oder *„In der Reihe Deal oder kein Deal immer
glurak_tisch.jpg bei der Deal-Szene“*. Er merkt sich das als Clip-Plan (einmalig, immer oder pro Reihe). Videos laufen ohne Ton,
Fotos mit langsamem Zoom; Untertitel und Einblendungen liegen darüber, danach wird weich in die 3D-Stadt übergeblendet.
Szenen ohne Inhalt fallen weg (z. B. „deal“, wenn es heute keinen Deal gibt) – dann auch der Clip dafür.
**Das Projekt ist öffentlich:** keine Adressen, Namen, Versandlabels oder Bestellungen im Bild.

**Qualitäts-Score (0–100) statt harter Filter (Einstellungen unter `qualitaet:`):** Erkennung (30), Preisbasis (30),
Angebot (20), Markt (20). GO ab 80 – nur mit Set im Titel und mind. 5 deutschen eBay-Vergleichen –, PRÜFEN ab 55.
Unsicherheit (wenige/streuende Vergleiche, unklare Sprache) erhöht den Sicherheitsabschlag statt auszuschließen.
Die Stadt lernt je Set einen Sprachfaktor (deutsche Preise vs. sprachgemischter Cardmarket-Schnitt), liest
👍/👎-Feedback mit Code (Issue „Researcher-Feedback“) und gleicht ihre Schätzung mit echten Verkäufen aus dem
Kassenbuch ab. „Knapp verpasst“ im Briefing zeigt die besten Angebote unter der Schwelle. Höchstens 5 Vorschläge
pro Tag. Der Kritiker nennt zusätzlich, warum ein Angebot so billig ist – ohne plausiblen Grund kein GO.

**Jagd – drei zusätzliche Wege zu Deals (ohne KI, kostenlos, Einstellungen unter `jagd:`):**
1. *Auktionshaus:* eBay-Auktionen, die in den nächsten 30 Stunden enden. Für jede erkannte Karte steht ein sicheres
   **Maximalgebot** im Briefing – höher nicht bieten, dann bleibt der Mindestgewinn nach Gebühren und Versand.
2. *Schnellsuche:* eigener Workflow `schnellsuche.yml`, tagsüber alle 30 Minuten. Prüft nur neu eingestellte
   Sofortkäufe und meldet Treffer sofort in Discord. Nutzt die eBay-Vergleichspreise des letzten Tageslaufs.
3. *Einkäufer:* Cardmarket-Einkaufsliste mit Karten, die auf eBay deutlich mehr bringen. „Kaufen bis“ ist der
   höchste Cardmarket-Preis (ohne Versand), bei dem sich der Flip noch lohnt. Auf Cardmarket nach Deutsch/NM filtern.
Die Stadt bietet, kauft und verkauft nie selbst.

**Kartenzuordnung (Sicherheit):** Der Researcher ordnet jede Karte über Nummer UND Set zu. Nachdrucke und
Jubiläums-Sets (Celebrations, 25th/30th, Classic Collection, Promos), gegradete Karten (PSA, BGS, CGC, …) und
Nummern, die es in mehreren Sets gibt, werden aussortiert. Angebote unter 40 % vom Marktpreis gelten als „zu gut,
um wahr zu sein“. Im Bericht stehen „Erkannt als“, ein Link zur Referenzkarte und die Vergleichsangebote;
was aussortiert wurde, steht unter „Aussortiert (Sicherheit)“. Ohne Set im Titel gibt es nie GO, nur PRÜFEN.

**Echte Verkaufspreise ohne Freigabe:** Die Schnellsuche notiert Auktionen erkannter Karten kurz vor Schluss
(mind. 2 Gebote) in `data/schnell_auktion_endpreise.json`. Ab 2 notierten Endpreisen fließen sie als echte
Verkaufsbasis in die Rechnung ein (und geben Pluspunkte bei der Preisbasis).
**Karten ohne Nummer im Titel:** Name + Set aus dem Titel (eindeutig), sonst bis zu 100 eBay-Artikelmerkmale pro Lauf
(Set, Kartennummer, Sprache, „professionell bewertet“). Kleine Tippfehler im Namen werden verziehen. Solche Treffer
bekommen Punktabzug; GO nur, wenn Nummer und Set eindeutig aus Titel oder Merkmalen stammen.
**Neustart:** `data/neustart.json` (oder der Knopf im Studio) legt Tag 1 fest. Am Tag 1 werden Kassenbuch, Stadtkosten,
Ziel, Logbuch und Verkaufs-Vorbereitungen archiviert (`data/archiv_probe_…`) und frisch begonnen. Ideen, Regiebuch und
Lernwissen bleiben.
**Ideen-Parkplatz:** In der Stadtansicht (Ideenwerkstatt) mit Nummern, Potenzial und Kritiker-Einwand; „🚀 Projekt“
(`projekt: I12`) macht eine Idee zum Projekt, 🗑️ (`parkplatz weg: I12`) nimmt sie runter.

**Videoplan, Reihen und Neustart (Studio in der Stadtansicht):** Dem Regisseur schreibst du Reihen, Daueranweisungen,
Wünsche und Termine („Freitag: Ben zerlegt den Deal der Woche“). Mit „🗓️ Plan für die nächsten 7 Tage“ plant er selbst.
Der Videoplan zeigt die nächsten 7 Tage. Bis zum „Neustart“ sind alle Reels Probe (Discord: 🧪 Probe-Reel). Ab dem
Neustart-Tag zählt die Serie ab Tag 1, alle Reihen beginnen wieder bei Folge 1.
Mia ist die Optimistin, Ben der Skeptiker („Ich glaub's erst, wenn's im Kassenbuch steht“). An Tagen ohne Deal zeigt
das Reel die spannendste Karte unter „Knapp verpasst“ – mit Grund, warum sie nicht gekauft wurde.

**Ideenwerkstatt mitsteuern:** Jede Idee hat eine Nummer (I12). In der Stadtansicht 👍/👎 tippen oder in den
Briefkasten `👍 I12` / `👎 I13 zu teuer` schreiben; `richtung P2: mehr Richtung Vereine` gibt dem Projekt eine Richtung.
Alles landet in `ideen/entscheidungen.md` und steuert die nächsten Tage.

**Reel 2.0:** Zwei Hosts im Wechsel (Mia = OpenAI „marin“, Ben = „ash“), Namensschild über den Untertiteln.
Stille am Anfang/Ende jeder Szene wird abgeschnitten, lange Pausen gekürzt, Sprechtempo +8 %. Ist der Text zu kurz,
lässt die Stadt ihn einmal verlängern, statt Stille einzufügen. Findet der Researcher einen Deal, springt das
Angebotsfoto mit „TREFFER!“ ins Bild. Jede Szene fährt in die Nahaufnahme der Person des Hauses (die sich zur
Kamera dreht); jede Figur hat Haare, Augen und ein eigenes Merkmal (Researcher: Brille, Schal, Lupe, Buch).
Cozy-Miniatur-Look: warmes Licht, weiche Schatten, Blumen an den Bäumen.

**Stimme und Look:** Standard ist eine OpenAI-Stimme (`studio.stimme.art: openai`, Secret `OPENAI_API_KEY`): energiegeladen,
warm, spricht englische Begriffe richtig, ca. 1–2 Cent pro Reel. Laut OpenAI-Nutzungsregeln muss erkennbar sein, dass die Stimme
KI ist – das Reel zeigt dezent „KI-Stimme“ und die Bildunterschrift endet mit „Stimme: KI-generiert.“ Ohne Schlüssel oder bei
einem Fehler spricht automatisch die kostenlose Piper-Stimme. Bild: 30 fps, geglättete Kanten, Miniatur-Look (Tilt-Shift),
mehrere Kamera-Einstellungen pro Szene, Wisch-Übergänge, animierte Karten, Wort-für-Wort-Untertitel (Schrift Montserrat, OFL)
und selbst erzeugte Soundeffekte (`effekte`).

**KI-Kennzeichnung:** Die Reels sind gezeichnete 3D-Animation aus eigenem Code ohne KI-Herkunftsdaten (C2PA). TikTok, YouTube
und Instagram verlangen ein Label vor allem für realistisch wirkende KI-Inhalte. Instagram nennt ausdrücklich auch realistisch
klingende künstliche Stimmen – im Zweifel kennzeichnen. Bestraft wird das Weglassen eines nötigen Labels, nicht das Kennzeichnen.

## Bauhof – Projekte umsetzen

**Start:** In der Ideenwerkstatt bei einem Projekt auf **🏗️ Umsetzen** tippen (oder `umsetzen: P1` in den Briefkasten). Ohne dieses Go baut der Bauhof nichts.
1. **Projektleiter** macht aus dem Steckbrief einen Bauplan: Etappen mit kleinen Aufgaben, Kostenschätzung und was nur du tun kannst.
2. **Macher** bauen jeden Tag 1–2 Aufgaben (`config.yaml` → `bauhof` → `aufgaben_pro_tag`):
   🌐 komplette Internetseiten (z. B. Verkaufsseite mit Paketen, Preisen, FAQ, Bestellknopf) · ✍️ Texte · 🎨 Grafiken/Druckvorlagen (SVG) ·
   📊 Kalkulationen (CSV) · 📨 Anschreiben-Entwürfe · 🔎 Recherche.
3. **Abnahme:** Der Kritiker prüft jedes Ergebnis (auch: keine erfundenen Bewertungen, Siegel oder Druckmache) und lässt bei Mängeln einmal nachbauen.
4. **Du entscheidest:** in der Stadtansicht → Bauhof **Passt** oder **Ändern lassen** (mit deinem Wunsch). Die nächste Etappe startet erst,
   wenn du die aktuelle abgenommen hast.
5. **Veröffentlichen:** Webseiten liegen zuerst als **Entwurf** (gelbes Banner, nicht für Suchmaschinen) unter `…/bauhof/p1/a2/`.
   Mit **🚀 Veröffentlichen** gehen sie unter `…/shop/p1/` live – aber nur, wenn alles ausgefüllt ist:
   - `config.yaml` → `bauhof` → `angaben` (Name, Adresse, E-Mail, Bestell-Link, Preise …)
   - Rechtstexte in `bauhof/rechtstexte/impressum.html`, `datenschutz.html`, `widerruf.html` (z. B. mit einem Rechtstext-Generator erstellen –
     die Stadt schreibt keine Rechtstexte selbst; ich bin kein Anwalt, lass das im Zweifel prüfen).
   Das Projekt ist öffentlich: Trag in `angaben` nur ein, was ohnehin im Impressum stünde.
- **Sicherheit:** Gebaute Seiten und Grafiken enthalten kein JavaScript (wird entfernt und per Sicherheitsregel gesperrt), weil sie auf derselben
  Adresse liegen wie deine Stadtansicht mit dem gespeicherten GitHub-Schlüssel.
- **Was du selbst machst:** Konten anlegen (z. B. PayPal/Stripe für den Bestell-Link), bezahlen, Druck bestellen, Nachrichten abschicken.
- Kosten: Webseite ca. 15–30 Cent inkl. Abnahme, andere Aufgaben ca. 3–10 Cent. Projekte des Bauhofs kommen nie ins Video.

## Prognose des Finanzchefs

Jeden Tag rechnet er hoch, wie der **nächste Monat** aussehen könnte, wenn alles so weiterläuft – in drei
Fällen (vorsichtig, wie bisher, gut): Handelsgewinn, Stadtkosten, Ergebnis und Kassenstand am Monatsende.
Er sagt dazu, auf welchen Annahmen das beruht, und warnt, wenn die Daten noch dünn sind oder das Geld in
der Kasse für die erwarteten Käufe nicht reicht. Es ist eine Hochrechnung, keine Garantie.

---

## Studio – das Reel des Tages

- Jeden Tag entsteht ein Hochkant-Video (1080×1920), standardmäßig **ca. 62 Sekunden** (`ziel_sekunden`, 30–90).
  TikToks Creator Rewards zählt nur Videos über einer Minute – deshalb knapp darüber.
- **3D-Stadt mit Kamerafahrt:** Die Kamera fliegt von Gebäude zu Gebäude, passend zum Text.
- **Ablauf jedes Videos:** Hook → **Tagesupdate** (was gekauft/verkauft wurde, neue Funde des Researchers) →
  News → Researcher → Kritiker → Deal des Tages → **Hinter den Kulissen** → ggf. Markthalle → Call to Action.
- **Hinter den Kulissen:** Jeden Tag steht ein anderes Gebäude mit seinem Mitarbeiter im Mittelpunkt
  (Bibliothek, Gericht, Rathaus, Bank, …). Die Stadt merkt sich die letzten Videos, damit sich Hooks und
  Geschichten nicht wiederholen (`data/studio_verlauf.json`).
- **Deine Ideen bleiben privat:** Inhalte der Ideenwerkstatt kommen nie ins Video, ins Drehbuch oder in die
  Bildunterschrift. Erzählt wird nur, dass dort getüftelt wird – woran, bleibt geheim.
- **Drehbuch:** Claude schreibt Hook, Story und Abschluss. Nur echte Zahlen aus den Daten, keine Gewinnversprechen.
  Das Drehbuch liegt zum Nachlesen in `docs/reel_drehbuch.txt`.
- **Stimme:** Piper mit der deutschen Stimme „Thorsten“ – kostenlos, offline, Stimme unter CC0-Lizenz.
  Beim ersten Lauf wird das Stimmmodell (~110 MB) einmal geladen. Ersatz: espeak (robotisch) oder nur Untertitel.
- **Untertitel** laufen synchron zur Stimme mit (groß, mit Rand, gut lesbar ohne Ton).
- **Musik (optional):** eigene, lizenzfreie Musik als `studio/musik.mp3` ablegen – sie läuft leise darunter.
- Du bekommst es per Discord, in der Stadtansicht (Studio) und auf dem PC im Ordner `studio/`.
- **Hochladen tust du selbst.** Tipp: Mit eigener Stimme oder einem kurzen Clip von dir wirkt es persönlicher.
  Kennzeichne es als KI-unterstützt, wenn die Plattform das verlangt (die Stimme ist synthetisch).
- **Datenschutz und Rechte:** Kassenstand standardmäßig aus (`kasse_zeigen`), keine fremden Fotos oder Kartenmotive.
- **Auf dem PC** einmalig: `winget install Gyan.FFmpeg` und `pip install piper-tts` (in der Eingabeaufforderung).
  Ohne ffmpeg wird das Reel übersprungen, ohne Piper gibt es nur Untertitel. Auf GitHub ist alles automatisch dabei.

## Kiosk – Pokémon-News

- Jeden Morgen sucht der News-Agent im Web nach **neuen Sets, Reprints, Promos, Terminen und Marktbewegungen**
  (Blick auf Deutschland/Europa) und bündelt sie kurz: höchstens 5 Meldungen, je 1–2 Sätze, mit Quelle und
  einem Satz, was das fürs Flipping oder Sealed bedeutet. Wichtiges ist mit ❗ markiert, Gerüchte als Gerücht.
- Schon gemeldete News kommen nicht doppelt.
- Die News gehen an **beide Kritiker** – wird z. B. ein Reprint angekündigt, wird bei teuren Sealed-Käufen gewarnt.
- Du bekommst sie als eigene Discord-Nachricht, in der Stadtansicht (Kiosk) und – wenn es etwas gibt – als
  kurze Szene im Reel.
- Einstellungen unter `news:` in der `config.yaml`.


### Chancen aus den News
An Tagen mit neuen News liest der **Chancen-Scout** sie zusammen mit deinem Lager, Sealed-Bestand und der Merkliste und leitet
höchstens 3 konkrete Chancen ab: 🛒 kaufen · 🏦 halten/investieren · 🏷️ verkaufen (aus dem Bestand, z. B. vor einem Reprint) ·
👀 beobachten (Vorschlag für die Merkliste) · 💡 Idee.
Danach hinterfragt der **Chancen-Kritiker** jede Chance (darf die News kurz im Web gegenprüfen): stärkster Einwand, was stimmen muss,
nächster Schritt, Urteil GO/PRÜFEN/NOGO und ein **Lernpunkt** für dich. Was durchfällt, wird nur kurz als verworfen genannt.
Du siehst alles im Briefing, in Discord und im Kiosk der Stadtansicht. Gute Ideen landen zusätzlich auf dem Ideen-Parkplatz.
Die Stadt kauft und verkauft nie selbst. Chancen kommen nicht ins Video. Kosten: ca. 3–6 Cent an Tagen mit News.
Einstellungen: `config.yaml` → `chancen`.
## Die Gebäude

Jedes Gebäude sieht aus wie das, was es ist, und hat ein schwebendes Symbol, das sich immer zur Kamera dreht:

| Gebäude | Bauform | Symbol |
|---|---|---|
| Bibliothek | Säulen, Treppe, Flachdach | aufgeschlagenes Buch |
| Gericht | Tempel mit 6 Säulen, Giebel, Freitreppe | Waage |
| Rathaus | Uhrturm mit Turmspitze, Balkon, Platz mit Brunnen | Stadtfahne |
| Bank | Goldgesims, Säulen, Tresortür | Münzstapel |
| Markthalle | lange Halle mit Satteldach, Marktstände davor | Booster-Display |
| Laden | Schaufenster, gestreifte Markise, Ladenschild | Preisschild |
| Studio | Leuchtband, Antenne, Satellitenschüssel | Play-Taste |
| Observatorium | runder Turm, Kuppel, Teleskop, Bullaugen | Balkendiagramm mit Pfeil |
| Ideenwerkstatt | Sägezahndach mit Glas, Schornstein | Glühbirne |
| Kiosk | Markise, Zeitungsständer | Zeitung |

Straßen mit Gehwegen, Mittelstreifen und Zebrastreifen; jede Tür zeigt zur Straße und hat einen Weg bis zum Gehweg.

## Leben in der Stadt

Vor jedem Gebäude arbeitet ein Mitarbeiter mit seinem Job-Merkmal – im Reel und in der Stadtansicht:
Researcher mit Lupe und Buch · Richter mit Hammer und Barett · Bürgermeister mit Amtskette, der winkt ·
Finanzchef mit Geldsack auf dem Weg zum Laden · Sealed-Scout mit Kisten · Verkäuferin mit Schürze und Preisschild ·
Kamerafrau mit Stativ vor dem Studio · Analyst mit Klemmbrett · Zeitungsjunge mit Schiebermütze vor dem Kiosk · Ideengeber mit leuchtender Glühbirne über dem Kopf.
Dazu Passanten, zwei Autos, Laternen, ein Brunnen auf dem Rathausplatz und ziehende Wolken.
Wer wo läuft, steht in `stadt/welt3d.py` (LEUTE, AUTOS) – dort lässt sich alles anpassen.

## Arbeitsbereich – direkt in der Stadt arbeiten

Die Stadt läuft über **GitHub und Discord**. Die Stadtansicht (`https://DEIN-NAME.github.io/agenten-stadt/`)
ist zusätzlich dein **Arbeitsbereich** – am Handy am besten „Zum Home-Bildschirm“ hinzufügen.

**Einmal verbinden:** In der gelben Leiste auf „Verbinden“ tippen und einen GitHub-Schlüssel eintragen:
1. GitHub → Settings → Developer settings → **Fine-grained tokens** → Generate new token
2. Repository access: **Only select repositories** → dein Stadt-Projekt
3. Permissions: **Issues**, **Contents** und **Actions** je auf „Read and write“ · Ablauf z. B. 1 Jahr
4. Token kopieren und in der Stadt einfügen

Der Schlüssel wird **nur in deinem Browser** gespeichert, nie in der Stadt oder auf GitHub Pages.
„Trennen“ löscht ihn wieder. Auf jedem Gerät verbindest du einmal neu.

**Was du dann in der Stadt tun kannst:**
- **Bank:** Rückfragen mit „Gekauft“ (Preis anpassbar) oder „Nicht gekauft“ beantworten;
  Verkäufe, Käufe und Ausgaben in normalen Worten melden.
- **Laden:** einen vorbereiteten Artikel mit Verkaufspreis als „Verkauft“ melden.
- **Ideenwerkstatt:** den offenen Ideenbericht mit Ja/Nein und deiner Meinung beantworten.
- **Bibliothek:** Karten zur Merkliste hinzufügen oder entfernen (landet in `data/merkliste_extra.json`).
- **⚡ Antworten jetzt einarbeiten:** startet einen **Kurzlauf** (1–2 Minuten): Kasse, Verkäufer, Ideen-Antworten,
  Finanzen und Stadtansicht werden aktualisiert – ohne Suche, News und Reel. Danach die Seite neu laden.
- **▶ Ganzen Tag neu starten:** der komplette Tageslauf wie morgens um 7.

Technisch landet alles als Kommentar in den GitHub-Issues bzw. als Datei im Projekt – genau wie wenn du es
dort selbst machst. Ohne Verbindung funktioniert alles weiter wie bisher über Discord und GitHub.

## Stadtansicht in 3D

Die Stadt oben in der Stadtansicht ist jetzt dreidimensional: mit dem Finger drehen, mit zwei Fingern zoomen,
Gebäude antippen öffnet den Bericht. Ein rotes **!** heißt: Hier wartet etwas auf dich. Darunter liegt eine
Leiste mit allen Gebäuden zum schnellen Wechseln. Läuft ohne Zusatz-Bibliothek, auch auf dem Handy.

## Ideenwerkstatt – kreativ und frei

- Der Ideengeber darf sehr kreativ sein (`kreativitaet: 1.0`) und liefert jeden Tag mindestens eine „wilde Idee“ 🌀.
- Der Kritiker tötet nichts vorschnell: Spannende Ideen, die noch nicht passen, landen auf dem **Ideen-Parkplatz**
  (`ideen/parkplatz.md`) statt im Papierkorb.
- An **2 freien Tagen pro Woche** (`freie_tage_pro_woche`) brainstormt die Werkstatt völlig frei neue Geschäftsideen,
  unabhängig vom aktuellen Projekt. Im Bericht fragt sie dich, ob eine davon ein eigenes Projekt werden soll.

## Bedienung im Alltag (geht auch am Handy im Browser)

- **Karten beobachten:** `config.yaml` öffnen → Stift-Symbol → unter `merkliste` Einträge ändern.
  Wichtig ist `muss_enthalten` mit der **Kartennummer** (z. B. `199/165`) – nur so vergleicht die Stadt
  wirklich dieselbe Karte.
- **Gekauft/verkauft:** `data/kassenbuch.csv` öffnen → Stift → neue Zeile, z. B.
  `2026-12-21,kauf,Glurak ex 199/165,18.50,von haendler33`
  Typen: `kauf`, `verkauf`, `kosten`.
- **Neue Regel übernehmen:** Vorschlag aus Discord kopieren und in `regeln.md` unter „Gelernte Regeln“ einfügen.
- **Strenger/lockerer:** in `config.yaml` `min_rabatt_prozent` und `min_gewinn_eur` anpassen.

## Wichtig zu wissen
- **Vergleichspreis = aktuelle Angebotspreise, keine Verkaufspreise.** Echte „Verkauft“-Preise gibt die
  eBay-API nur mit Sonderfreigabe (Marketplace Insights API). Deshalb zieht die Stadt 10 % ab
  (`realismus_abschlag_prozent`). Prüfe vor dem Kauf kurz die verkauften Angebote auf eBay.
- **Public-Projekt:** Code, Logbuch und Kassenbuch sind öffentlich einsehbar, deine Schlüssel nicht.
  Wenn dich das stört: Projekt auf Private stellen – dann geht die Stadtansicht nur mit GitHub Pro.
- **Versand auf beiden Seiten** (`config.yaml` → `versand`): Einkauf = Preis + Versand des Verkäufers (fehlt die Angabe,
  wird vorsichtig mit 4,99 € gerechnet und gewarnt). Verkauf = Preis + Versand, den der Käufer zahlt − eBay-Gebühren
  (eBay rechnet sie auf den Betrag inkl. Versand) − dein Porto + Material; Karten ab 25 € mit Sendungsverfolgung.
  Briefing und Deal-Karten zeigen die ganze Rechnung. Trag dort deine echten Versandpreise aus deinem Shop ein.
- **Gebühren und Verkäuferstatus:** voreingestellt ist `verkaeufer_status: "gewerblich"` mit den eBay-Gebühren für Trading Cards
  (11 % + 0,35 € pro Bestellung, 0,45 € über 10 €). Die Verkaufstexte enthalten dann nie „Privatverkauf“ oder „keine Rücknahme“
  (für Gewerbliche unzulässig); Widerruf und Impressum kommen aus deinem eBay-Konto. Ändert eBay die Gebühren, passt du sie in
  `config.yaml` an.
- **Testmodus ohne Schlüssel** (für Bastler): `STADT_DEMO=1 python run.py`
