# Konzept: Erinnerungskarten für den Amateurfußball

## Kurzfassung
Wir verkaufen Erinnerungskarten für einen konkreten Anlass im Amateurfußball (Debüt, erstes Tor, Hattrick, 100. Spiel, Abschied). Gedruckt wird per Print on Demand, also ohne Lager. Einstieg ist die **Meilenstein-Karte**. Mannschafts-Sets und eine Gegner-Karte folgen später. Die Spieldaten liefert der Besteller selbst, wir greifen nichts von fussball.de ab. Der erste Test läuft **ohne Foto und ohne Automatisierung**: Wir tippen die ersten 5–10 Karten von Hand und messen die Zeit pro Karte. Bevor wir Preise festlegen, klären wir Stück- und Versandkosten, denn bei Einzelstücken entscheidet oft der Versand über die Marge.

## Produkt
**1. Einstieg: Meilenstein-Karte (eine Karte, ein Anlass)**
- Anlässe: Debüt, erstes Tor, Hattrick, 100. Spiel, Abschied.
- Inhalt: Name, Datum, Ort, Ergebnis, Tore und ein kurzer Text zum besonderen Moment.
- Design: neutral, frei wählbare Vereinsfarben, ohne Wappen, im Test ohne Foto.
- Zwei Stufen im Test:
  - **Digitaler Entwurf** mit Wasserzeichen und niedriger Auflösung, kostenlos.
  - **Gedruckte Karte.**
- Gezählt wird, wer vom Entwurf zur gedruckten Karte wechselt.
- Ein Geschenkset kommt erst, wenn jemand danach fragt oder der Kartenverkauf läuft.

**2. Ausbau: Mannschafts-Kartenset**
- Kader plus Trainer, Betreuer und Platzwart, mit Rollen wie "Kapitän" oder "Dauerbrenner".
- Trainer oder Kassenwart bestellen vorab für das Team. Das bedeutet kein Lagerrisiko und voraussichtlich mehr Umsatz pro Bestellung (Annahme, der Test muss sie prüfen).

**3. Zusatz: Gegner-Karte**
- Optionale Karte für den besten Gegenspieler, zunächst nur als Test, ob die Geste ankommt.

## Zielgruppe
Käufer und Entscheider sind oft verschiedene Personen.
- **Eltern, Partner, Großeltern:** Sie zahlen die Einzelkarte. Das ist unser Startpunkt.
- **Trainer, Kassenwart, Jugendleiter, Vorstand:** Sie bestellen Sets oder müssen etwas erlauben (z. B. Weiterleitung im Mannschaftschat, Wappen). Wer was entscheidet, ist noch eine Vermutung, die wir prüfen.
- Start mit einem kleinen, persönlich bekannten Umfeld.

## Preise & Kosten
- Es gibt noch keine belastbaren Zahlen. Preise legen wir erst fest, wenn die echten Stückkosten feststehen.
- Regel: Verkaufspreis minus Druck, Versand, Gebühren und Steuern ergibt den Gewinn pro Karte. Daraus rechnen wir aus, wie viele Verkäufe das Stadtziel (1000 € Gewinn im Monat) braucht.
- **Zeit zählt als Kostenfaktor:** Wir stoppen die Minuten pro Karte (Daten prüfen, Text, Vorlage befüllen, Export). Jede Minute Handarbeit frisst die Marge.
- **Versand zuerst klären:** Bei 2–3 Anbietern fragen wir Druck- und Versandkosten pro Karte, Sammellieferung und Datenschutz/Qualität an.
- **Versandmodell:** Einzelversand an den Käufer ist der Standard. Sammelversand an Trainer oder Kassenwart nur, wenn die Anbieter ihn erlauben und er wirklich spart.
- **Preismodell:** Zuerst nur Einzelkarten. Pakete und Abos erst, wenn Einzelkäufe laufen.
- Kosten bis zum Test (Schätzung): niedrig, im Wesentlichen ein paar Musterdrucke plus Zeit.

## Umsetzung
**Stufe 1 (Test, ohne Programmieren):**
- Ein einfaches Online-Formular mit Tabelle als Ablage. Felder: Anlass, Vorname, Datum, Ort, Ergebnis, Tore, **"Was ist passiert? 1–2 Stichworte"** (mit Beispiel, z. B. "Elfmeter in der 89. Minute") und E-Mail-Adresse. Kein Foto-Upload.
- Aus den Stichworten macht Claude 2–3 Textvorschläge, vom nüchternen bis zum humorvollen Ton. Der Besteller wählt einen. In Claude geben wir nur Stichworte ein, möglichst keine Nachnamen oder Details von Kindern.
- Eine Design-Vorlage pro Anlass, mit Claude als Hilfe beim Bauen. Die ersten 5–10 Karten tippst du von Hand in die Vorlage und notierst, wo es hakt.
- Vor dem Tool-Einsatz prüfen: Wo liegen die Daten (Anbieter, Serverstandort, Auftragsverarbeitung)?
- 2–3 Musterdrucke bestellen und Qualität prüfen, bevor etwas verkauft wird.
- Bei Übergabe über den Trainer wird jede Karte einzeln im Umschlag verpackt.

**Stufe 2 (erst nach den ersten Bestellungen):**
- Nur wenn die Zeit pro Karte zu hoch ist, prüfen wir eine Serienfunktion, die Tabellendaten in die Vorlage zieht (z. B. Canva Bulk Create, meines Wissens kostenpflichtig, bitte aktuell nachsehen). So automatisieren wir nur, was sich wirklich lohnt.
- Foto-Upload bei Erwachsenen kann dann geprüft werden. Bei Jugendlichen bleibt er geparkt.

**Warum so?** Wer vor dem ersten Verkauf Technik baut, zahlt für eine Nachfrage, die noch niemand bestätigt hat. Die Handarbeit im Test zeigt dir, was sich wirklich automatisieren lässt.

## Recht
- Keine Daten von fussball.de und keine Logos von DFB oder Ligen.
- Vereinswappen nur mit schriftlicher Zustimmung des Vereins.
- **Jugendliche:** Die Einwilligung der Eltern brauchen wir schon für Name und Spieldaten, nicht erst für ein Foto. Ein Pflicht-Haken im Formular beweist nicht, dass ein Elternteil ihn gesetzt hat. Deshalb bekommen die Eltern für jede Karte mit einem Jugendlichen eine kurze Bestätigungsmail (Textvorlage, zunächst manuell versendet). Die Antwort vermerken wir in der Tabelle. Ohne Bestätigung gibt es keine Karte, auch keine Gegner-Karte.
- Der Text enthält auch Hinweise zu Widerruf und Löschung. Die Formulierung vor dem ersten Einsatz fachlich prüfen lassen (Kosten unbekannt).
- Namen und Angaben werden nur für den Auftrag genutzt und danach gelöscht, soweit möglich. Datenschutzerklärung und Impressum sind nötig.
- Beim Sammelversand sieht der Trainer sonst, wer was bestellt hat. Daher die Einzelverpackung.
- Offen vor dem ersten Verkauf: Gewerbeanmeldung, Steuern, Widerrufsrecht bei personalisierter Ware. Ich bin kein Rechtsberater, bitte fachlich prüfen lassen.

## Marketing
- Der Anlass steht im Mittelpunkt der Ansprache, nicht das Produkt.
- **Weg über den Mannschaftschat:** ein kurzer, teilbarer Text mit Bild, z. B. "Wann war das erste Tor deines Kindes?". Ein Trainer oder Elternteil leitet ihn freiwillig weiter. Wer antwortet, bekommt einen kostenlosen digitalen Entwurf mit Wasserzeichen. Wir schreiben niemanden ungefragt an. Antworten mit Kindernamen gehen privat an uns, nicht in die Gruppe. Entwürfe für Jugendliche gibt es nur mit Zustimmung der Eltern.
- Die Gegner-Karte kann als Gesprächsanlass zwischen Vereinen dienen.
- Social-Media-Grafiken kommen erst später.

## Nächster Test
1. **Anbieteranfrage** (0 €): 2–3 Print-on-Demand-Anbieter nach Stückpreis, Versand und Sammellieferung fragen, Ergebnisse in eine Tabelle.
2. **Mini-Umfrage** mit 5–8 Personen aus dem Bekanntenkreis (0 €): Wer entscheidet, wer zahlt, wer müsste erlauben?
3. Vorlage "Erstes Tor" bauen, neutral, ohne Wappen und ohne Foto. Einfaches Formular mit Tabelle dazu, inklusive Stichwortfeld.
4. 2–3 Musterdrucke bestellen, Qualität und echte Kosten notieren.
5. Mannschaftschat-Aufruf über einen bekannten Trainer oder ein Elternteil testen. Die ersten 5–10 Karten von Hand bauen und Minuten pro Karte notieren. Gezählt wird, wie viele antworten, wie viele vom Entwurf zur gedruckten Karte wechseln und ob jemand einen Preis nennt.
6. Erst danach über Preise, Sets, Automatisierung und Geschenkset entscheiden. Eine Kaufzusage zählt mehr als freundliches Lob.

## Offene Punkte
- Echte Druck- und Versandkosten, Sammellieferung ja oder nein, danach ein Preisrahmen.
- Auswahl des Print-on-Demand-Anbieters (Qualität, Versand, Datenschutz).
- Formular-Tool: Datenschutz, Standort der Daten, Kosten.
- Elternbestätigung: Textvorlage und rechtliche Prüfung.
- Foto: im Test entfällt es. Später höchstens für Erwachsene, bei Jugendlichen geparkt.
- Gewerbeanmeldung und Steuerfragen.
- Vereinsprovision für die Mannschaftskasse: erst prüfen, wenn die echten Kosten bekannt sind. Die Marge muss danach noch positiv sein, steuerliche und vereinsrechtliche Fragen sind vorher zu klären.
