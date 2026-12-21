# BusPro-Dateiformat (Version 9.x)

**Nicht mit der BusPro AG verbunden.** BusPro, Banana, CashCtrl und bexio sind Marken ihrer Inhaber und werden nur zur
Beschreibung der Kompatibilität genannt.

**Kontenplan und Adressen gleich im Browser umwandeln:** der kostenlose Konverter unter
[wechselkit.netlify.app/konverter.html](https://wechselkit.netlify.app/konverter.html?utm_source=github-own&utm_medium=content&utm_campaign=007-buspro-exit)
liest die `*.DAT`-Dateien direkt im Browser (nichts wird hochgeladen) und gibt Importdateien für Banana, CashCtrl und bexio aus.
Der Quellcode dazu liegt in [mlaass/buspro-export](https://github.com/mlaass/buspro-export).

Wer von der Buchhaltung BusPro auf ein anderes Programm wechselt, hat seine Daten in einem Ordner voller `*.DAT`-Dateien
liegen, für die es keine offene Beschreibung gibt. Diese Seite hält fest, was wir über das Format herausgefunden haben, und
enthält ein kleines Python-Skript, das Kontenplan, Kontengruppen und Adressen nur lesend als CSV ausgibt.

Ermittelt an der Beispielfirma «Muster GmbH», die dem kostenlosen BusPro-Installationsprogramm beiliegt. Die Dateien wurden
als Daten gelesen; BusPro selbst wurde dafür nicht ausgeführt. Mit echten Mandantendaten ist das noch nicht überprüft:
Rückmeldungen und Korrekturen bitte als Issue.

## Zuerst: was BusPro selbst exportieren kann

Für viele kleine Firmen braucht es kein Skript:

- **Adressen:** BusPro hat eine mitgelieferte Liste, die Adressen strichpunktgetrennt in eine Textdatei schreibt
  (Nummer;Anrede;Name;Zuständig;Strasse;Postfach;PLZOrt;…). Ob eine Adresse Kunde oder Lieferant ist, steht dort nicht drin.
- **Listen in eine Datei drucken:** Saldenliste, Kontenplan und Offene-Posten-Listen lassen sich statt auf Papier in eine
  Textdatei drucken. Die **Saldenliste per Stichtag** sollten Sie in jedem Fall ausdrucken, bevor Sie BusPro abschalten.
- **Kontenplan:** Die mitgelieferte Liste «Kontenplan exportieren in Makrodatei» erzeugt eine Datei, die nur BusPro wieder
  einlesen kann.
- **ODBC-Treiber:** BusPro bietet einen ODBC-Treiber für Windows an, mit dem Excel oder Access alle Tabellen lesen kann.

Ausführlicher, mit den Schritten für Banana, CashCtrl und bexio:
[BusPro-Daten exportieren: was geht, was nicht](https://wechselkit.netlify.app/buspro-daten-exportieren.html?utm_source=github-own&utm_medium=content&utm_campaign=007-buspro-exit)

## Das Skript

```
python3 buspro_dump.py <Firmenordner> <Ausgabeordner>
```

- Nur Python-Standardbibliothek (ab 3.8), keine Installation.
- Liest nur; arbeiten Sie trotzdem mit einer Kopie der Datensicherung.
- Schreibt `kontenplan.csv`, `kontengruppen.csv` und `adressen.csv` (UTF-8, Strichpunkt, öffnet direkt in Excel).
- Bei `adressen.csv` ist die Rolle (Kunde, Lieferant, beides) aus den Kunden- und Lieferantendateien schon eingetragen,
  das fehlt im eingebauten Adressexport.

Ausgabe für die Beispielfirma:

```
Firma: Muster GmbH | Gruppen: 73 | Konten: 128 | Adressen: 15 | Währungen: CHF, EUR, USD, GBP
```

```
konto;bezeichnung;gruppe;waehrung;mwst_code_index;mwst_anteil_prozent
1000;Kasse;1A1;CHF;0;0
1010;Postcheck...;1A1;CHF;0;0
```

**Nicht enthalten:** Salden, Buchungen und offene Posten. Die Beispielfirma hat keine Buchungen, deshalb sind diese Felder
noch nicht entschlüsselt. Nehmen Sie dafür die ausgedruckte Saldenliste und Offene-Posten-Liste.

## Feldbelegung

### Gemeinsamer Aufbau aller `*.DAT`-Dateien

- 16 Byte Kopf: 8 Nullbytes, **Satzlänge als uint16 little-endian an Offset 8**, 4 Byte unbekannt (Prüfsumme?), 2 Nullbytes.
- Danach Sätze fester Länge. Text ist Latin-1 (ISO 8859-1), mit Nullbytes aufgefüllt. Ganzzahlen little-endian,
  Kommazahlen IEEE float64.
- Byte 0 eines Satzes ist 0 bei gültigen Sätzen. Bytes 1–4: zwei uint16-Tageszähler (angelegt / geändert).
  Das Schlüsselfeld beginnt bei Byte 5.

### `-ACCT.DAT` Konten (Satzlänge 156)

| Offset | Länge | Feld |
|---|---|---|
| 5 | 10 | Kontonummer |
| 15 | 60 | Bezeichnung |
| 75 | 8 | Gruppencode (→ `-ACCTGRP.DAT`) |
| 83 | 1 | Währung, Index in `-CURRNCY.DAT` (Beispielfirma: 0 CHF, 1 EUR, 2 USD, 3 GBP) |
| 130 | 1 | MWST-Code, Index in `-TAXTABL.DAT` |
| 131 | 1 | MWST-Anteil in Prozent (100 / 50) |

### `-ACCTGRP.DAT` Kontengruppen (Satzlänge 69)

| Offset | Länge | Feld |
|---|---|---|
| 5 | 4 | Gruppencode |
| 9 | 60 | Bezeichnung |

Die Hierarchie ergibt sich aus dem Präfix (`1` → `1A` → `1A1`). Ein Code, der ein zweites Mal vorkommt, ist eine
Ergebniszeile (Bruttoergebnis, Betriebserfolg, Technisches Total). Das Skript markiert sie in der Spalte `art`.

### `-ADRS.DAT` Adressen (Satzlänge 536)

Die Reihenfolge entspricht dem eingebauten Adressexport.

| Offset | Länge | Feld |
|---|---|---|
| 5 | 8 | Nummer (z. B. BUER0001) |
| 13 | 40 | Anrede (Firma / Herr / Frau) |
| 53 | 40 | Name (bei Personen gemischt «Nachname Vorname» / «Vorname Nachname», nicht getrennt) |
| 93 | 40 | Zuständig |
| 133 | 40 | Strasse |
| 173 | 40 | Postfach |
| 213 | 40 | PLZ und Ort in einem Feld |
| 253 / 278 / 303 | je 25 | Telefon / Mobile / Fax |
| 328 | 40 | E-Mail |
| 368 | 40 | Webseite |
| 408 | 80 | Briefanrede, ohne «Sehr geehrt» gespeichert («e Frau X», «er Herr Y») |
| 488 | 2 | Sprache (D/F/I/E) |
| 504–511 | je 2 | Code1–Code4 |

### `-CUST.DAT` Kunden (Satzlänge 126) und `-VEND.DAT` Lieferanten (Satzlänge 229)

- Offset 5: uint32 LE = **1-basierte Satznummer in `-ADRS.DAT`**. Offset 9: Kategoriecode (4 Zeichen).
- Der Kundensatz enthält ausserdem Zahlungsfrist und Kreditlimite, der Lieferantensatz Bankname, BIC und IBAN.
  Diese Offsets sind noch nicht sicher bestimmt.

### Weitere Dateien

- `-CURRNCY.DAT` (Satzlänge 38): Offset 5 Kurzname («SFr», «Euro»), danach der Kurs als float64, Offset 29 ISO-Code.
- `-CONTROL.DAT`: ohne den üblichen Kopf; Firmenname ab Byte 26 (40 Zeichen), danach Adresse und MWST-Nummer.

## Offene Punkte

- Salden und Buchungen (`-ACCTDET.DAT` u. a.): mit einer Datensicherung mit Buchungen zu bestimmen.
- Zahlungsbedingungen und Bankverbindungen in `-CUST.DAT` / `-VEND.DAT`.
- Ältere BusPro-Versionen als 9.x: nicht geprüft.

## Wer das gemacht hat

Wir betreiben [Wechselkit](https://wechselkit.netlify.app/?utm_source=github-own&utm_medium=content&utm_campaign=007-buspro-exit),
einen Dienst, der aus einer BusPro-Datensicherung fertige Importdateien für Banana, CashCtrl und bexio macht, abgeglichen mit
der Saldenliste. Das Skript hier ist davon unabhängig und frei verwendbar. Text und Skript sind mit KI-Unterstützung
entstanden und an der Beispielfirma geprüft.

Lizenz: MIT (siehe `LICENSE`).
