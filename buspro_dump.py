#!/usr/bin/env python3
"""Liest einen BusPro-9.x-Firmenordner (feste Satzlängen, *.DAT) und schreibt CSV-Dateien.

Nur lesend: die BusPro-Dateien werden nie verändert. Arbeiten Sie trotzdem mit einer Kopie
der Datensicherung, nie mit dem Live-Ordner.

Aufruf:  python3 buspro_dump.py <Firmenordner> <Ausgabeordner>

Liest    -ACCT.DAT (Konten), -ACCTGRP.DAT (Kontengruppen), -CURRNCY.DAT (Währungen),
         -ADRS.DAT (Adressen), -CUST.DAT / -VEND.DAT (Kunden / Lieferanten), -CONTROL.DAT (Firmenname)
Schreibt kontenplan.csv, kontengruppen.csv, adressen.csv (UTF-8, Strichpunkt)

Feldbelegung: siehe README.md. Salden und offene Posten werden NICHT gelesen
(im Feldplan noch nicht entschlüsselt).
Nur Python-Standardbibliothek, ab Python 3.8.
"""
import csv
import struct
import sys
from pathlib import Path

HEADER = 16  # 8 Nullbytes, uint16 LE Satzlänge an Offset 8, Rest unbekannt


def records(path: Path):
    if not path.exists():
        return []
    d = path.read_bytes()
    if len(d) < HEADER:
        return []
    reclen = struct.unpack_from("<H", d, 8)[0]
    if reclen == 0:
        return []
    n = (len(d) - HEADER) // reclen
    return [d[HEADER + i * reclen: HEADER + (i + 1) * reclen] for i in range(n)]


def s(r: bytes, off: int, length: int) -> str:
    return r[off:off + length].split(b"\0")[0].decode("latin-1").strip()


def is_live(r: bytes) -> bool:
    # Byte 0 = 0 bei gültigen Sätzen; leere/gelöschte Plätze haben keinen Schlüssel
    return r[0] == 0 and any(r[5:13])


def groups(p: Path):
    out, seen = [], set()
    for r in records(p / "-ACCTGRP.DAT"):
        if not is_live(r):
            continue
        code, name = s(r, 5, 4), s(r, 9, 60)
        # ein Code, der ein zweites Mal vorkommt, ist eine Ergebniszeile (Bruttoergebnis, Betriebserfolg …)
        out.append({"gruppe": code, "bezeichnung": name, "art": "Ergebniszeile" if code in seen else "Gruppe"})
        seen.add(code)
    return out


def currencies(p: Path):
    cur = [s(r, 29, 4) or s(r, 5, 4) for r in records(p / "-CURRNCY.DAT")]
    return cur or ["CHF"]


def accounts(p: Path, cur):
    out = []
    for r in records(p / "-ACCT.DAT"):
        if not is_live(r):
            continue
        ci = r[83]
        out.append({
            "konto": s(r, 5, 10),
            "bezeichnung": s(r, 15, 60),
            "gruppe": s(r, 75, 8),
            "waehrung": cur[ci] if ci < len(cur) else f"#{ci}",
            "mwst_code_index": r[130],
            "mwst_anteil_prozent": r[131],
        })
    return out


def addresses(p: Path):
    out = []
    for i, r in enumerate(records(p / "-ADRS.DAT"), start=1):
        if not is_live(r):
            continue
        out.append({
            "satz": i,
            "nummer": s(r, 5, 8),
            "anrede": s(r, 13, 40),
            "name": s(r, 53, 40),
            "zustaendig": s(r, 93, 40),
            "strasse": s(r, 133, 40),
            "postfach": s(r, 173, 40),
            "plz_ort": s(r, 213, 40),
            "telefon": s(r, 253, 25),
            "mobile": s(r, 278, 25),
            "fax": s(r, 303, 25),
            "email": s(r, 328, 40),
            "webseite": s(r, 368, 40),
            "briefanrede": ("Sehr geehrt" + s(r, 408, 80)) if s(r, 408, 80) else "",
            "sprache": s(r, 488, 2),
            "code1": s(r, 504, 2), "code2": s(r, 506, 2), "code3": s(r, 508, 2), "code4": s(r, 510, 2),
            "rolle": "",
            "kategorie": "",
        })
    by_rec = {a["satz"]: a for a in out}
    for fname, role in (("-CUST.DAT", "Kunde"), ("-VEND.DAT", "Lieferant")):
        for r in records(p / fname):
            if r[0] != 0:
                continue
            a = by_rec.get(struct.unpack_from("<I", r, 5)[0])  # 1-basierte Satznummer in -ADRS.DAT
            if a:
                a["rolle"] = f"{a['rolle']}+{role}" if a["rolle"] else role
                a["kategorie"] = s(r, 9, 4)
    return out


def write(path: Path, rows):
    if not rows:
        return
    with path.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, list(rows[0].keys()), delimiter=";")
        w.writeheader()
        w.writerows(rows)


def main():
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    src, dst = Path(sys.argv[1]), Path(sys.argv[2])
    if not (src / "-ACCT.DAT").exists():
        sys.exit(f"{src}: keine -ACCT.DAT gefunden. Ist das der Firmenordner?")
    dst.mkdir(parents=True, exist_ok=True)
    cur = currencies(src)
    g, a, adr = groups(src), accounts(src, cur), addresses(src)
    write(dst / "kontengruppen.csv", g)
    write(dst / "kontenplan.csv", a)
    write(dst / "adressen.csv", adr)
    ctrl = src / "-CONTROL.DAT"
    firma = s(ctrl.read_bytes(), 26, 40) if ctrl.exists() else "?"
    print(f"Firma: {firma} | Gruppen: {len(g)} | Konten: {len(a)} | Adressen: {len(adr)} | Währungen: {', '.join(cur)}")
    unknown = sorted({x["gruppe"] for x in a} - {x["gruppe"] for x in g})
    if unknown:
        print("Hinweis: Konten mit unbekannter Gruppe:", ", ".join(unknown))


if __name__ == "__main__":
    main()
