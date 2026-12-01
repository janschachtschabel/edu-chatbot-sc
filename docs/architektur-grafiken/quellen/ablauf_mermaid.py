"""Ist-Stand eines Ablaufs als Markdown mit Mermaid + Schritt-Tabelle, erzeugt aus dem Seed-YAML.

Aufruf: <backend-venv>/python ablauf_mermaid.py <ablauf.yaml> <ziel.md>
"""
import re
import sys

import yaml

QUELLE, ZIEL = sys.argv[1], sys.argv[2]
d = yaml.safe_load(open(QUELLE, encoding="utf-8"))
S = d["schritte"]
IDS = [s["id"] for s in S]


def de(x):
    if isinstance(x, dict):
        return x.get("de") or next(iter(x.values()), "")
    return x or ""


def esc(t, n=60):
    t = " ".join(str(t).split())
    if len(t) > n:
        t = t[: n - 1] + "…"
    return t.replace('"', "#quot;")


def bedingung(r):
    if "wenn_teil" in r:
        return f"Teil {r['wenn_teil']} da"
    if "wenn_gewaehlt" in r:
        return f"gewählt {r['wenn_gewaehlt']}"
    if "wenn_wert" in r:
        w = r["wenn_wert"]
        q = w["quelle"].removeprefix("teil.")
        v = w.get("vergleich")
        wert = w.get("wert")
        zeichen = {"gleich": "=", "groesser": ">", "kleiner": "<", "enthaelt": "enthält"}.get(v, v)
        return f"{q} {zeichen}{' ' + esc(wert, 30) if wert is not None else ''}"
    if "wenn_seite" in r:
        return "Seite passt"
    return "?"


def verweise(obj, aus):
    """Alle $teil-Namen in daten/argumente."""
    if isinstance(obj, dict):
        if "$teil" in obj:
            extra = obj.get("pfad") or (f"{obj.get('liste')}[{obj.get('wo', '')}].{obj.get('feld')}"
                                         if obj.get("liste") else "")
            aus.append(obj["$teil"] + (f" ({extra})" if extra else ""))
        for v in obj.values():
            verweise(v, aus)
    elif isinstance(obj, list):
        for v in obj:
            verweise(v, aus)
    return aus


def bedingungsteile(s):
    aus = []
    for r in s.get("weiter", []) if isinstance(s.get("weiter"), list) else []:
        if "wenn_teil" in r:
            aus.append(r["wenn_teil"])
        if "wenn_wert" in r:
            aus.append(r["wenn_wert"]["quelle"].removeprefix("teil.").split(".")[0])
            wert = str(r["wenn_wert"].get("wert", ""))
            aus += [m.split(".")[0] for m in re.findall(r"\{teil\.([^}]+)\}", wert)]
    txt = de(s.get("text"))
    aus += [m.split(".")[0] for m in re.findall(r"\{teil\.([^}]+)\}", txt or "")]
    return aus


def kurz(s):
    t = s["typ"]
    if t == "modul":
        z = s.get("daten", {})
        zus = f" · Rolle {z.get('rolle_vorgabe')}" if isinstance(z, dict) and z.get("rolle_vorgabe") else ""
        return f"Modul {s['modul']}{zus}"
    if t == "werkzeug":
        return f"Werkzeug {s['werkzeug']}"
    if t == "auftrag":
        return f"Kestra {s['flow'].split('/')[-1]}"
    if t == "agent":
        fa = (s["agent"].get("feste_argumente") or {}).get("ui_strukturentwurf") or {}
        art = ", ".join(f"{k}={v}" for k, v in fa.items()) or "Thema"
        return f"KI-Schritt Entwurf ({art})"
    if t == "nachricht":
        return "Frage: " + esc(de(s.get("text")), 42) if s.get("optionen") or s.get("freitext") else "Nachricht"
    if t == "verzweigung":
        return "Verzweigung"
    if t == "ende":
        return "Ende (Ausstieg frei)" if s.get("ausstieg") else "Ende"
    return t


FORM = {"nachricht": ('("', '")'), "modul": ('[["', '"]]'), "werkzeug": ('["', '"]'),
        "auftrag": ('[/"', '"/]'), "verzweigung": ('{"', '"}'), "agent": ('{{"', '"}}'),
        "ende": ('(["', '"])')}


def kanten():
    aus = []
    for i, s in enumerate(S):
        nxt = IDS[i + 1] if i + 1 < len(IDS) else None
        t = s["typ"]
        w = s.get("weiter")
        if t == "ende":
            continue
        if t == "verzweigung":
            for n, r in enumerate(w, 1):
                if "sonst" in r:
                    aus.append((s["id"], r["sonst"], f"{n}: sonst", "-.->"))
                else:
                    aus.append((s["id"], r["dann"], f"{n}: {bedingung(r)}", "-->"))
            continue
        if t == "nachricht" and (s.get("optionen") or s.get("freitext")):
            for o in s.get("optionen", []):
                aus.append((s["id"], o["ziel"], esc(de(o["label"]), 40), "-->"))
            if s.get("freitext"):
                aus.append((s["id"], s["freitext"]["ziel"], "Freitext", "-->"))
        else:
            ziel = w if isinstance(w, str) else nxt
            if ziel:
                aus.append((s["id"], ziel, "", "-->"))
        if s.get("bei_fehler"):
            aus.append((s["id"], s["bei_fehler"], "Fehler", "-.->"))
    return aus


def mermaid():
    z = ["flowchart TD"]
    for s in S:
        a, b = FORM.get(s["typ"], ('["', '"]'))
        z.append(f'  {s["id"]}{a}{s["id"]}<br/>{esc(kurz(s), 70)}{b}:::{s["typ"]}')
    for von, nach, lab, pf in kanten():
        z.append(f'  {von} {pf}|"{esc(lab, 48)}"| {nach}' if lab else f"  {von} {pf} {nach}")
    z += ["  classDef nachricht fill:#fff6a6,stroke:#c9b34a",
          "  classDef modul fill:#cfe0fb,stroke:#6f9be0",
          "  classDef werkzeug fill:#e7e7e7,stroke:#888",
          "  classDef auftrag fill:#c8dbfb,stroke:#3d6fc4,stroke-width:2px",
          "  classDef verzweigung fill:#ffffff,stroke:#888",
          "  classDef agent fill:#d9cdfa,stroke:#8b72e0",
          "  classDef ende fill:#cdf29a,stroke:#7fb33f"]
    return "\n".join(z)


def tabelle():
    z = ["| # | Schritt | Typ | Was | liest Teile | schreibt Teil | Text an die Person (gekürzt) |",
         "|---|---|---|---|---|---|---|"]
    for i, s in enumerate(S, 1):
        liest = sorted(set(verweise({k: s.get(k) for k in ("daten", "argumente")}, []) + bedingungsteile(s)))
        schreibt = s.get("schreibt") or (s.get("freitext") or {}).get("schreibt") or ""
        txt = esc(de(s.get("text")), 110).replace("|", "/").replace("#quot;", '"')
        z.append(f"| {i} | `{s['id']}` | {s['typ']} | {esc(kurz(s), 70).replace('|', '/').replace('#quot;', chr(34))} "
                 f"| {', '.join(liest)} | {schreibt} | {txt} |")
    return "\n".join(z)


KOPF = f"""# Ablauf „{de(d['titel'])}“ – Ist-Stand (maschinenlesbar)

Erzeugt aus `backend/seeds/06-ablaeufe/themenbaum.yaml` (Werksfassung, Stand Plan 2026-12-01 „Thema ausdrücklich und kombinierbar“)
mit `ablauf_mermaid.py`. {len(S)} Schritte. Die Engine führt Schritte in Listenreihenfolge aus, außer ein
Schritt nennt `weiter`, `bei_fehler` oder das Ziel einer Antwort. In einer Verzweigung gilt die **erste**
passende Regel (Nummer an der Kante), `sonst` zuletzt.

## Kurzbeschreibung

{de(d['beschreibung'])}

**Phasen:**
1. **Einstieg:** schon bereitgestellte Dateien/Ordner übernehmen (`bereit`) oder neu beginnen; Ausstieg „frei im Chat“ jederzeit.
2. **Grundlage wählen** (`grundlage`): „Ein Thema“ (eigene Frage `thema`), Dokument mit Gliederung, eigene Ordner,
   eigene Dateien oder „Mehreres davon“ (ein Upload für alles, `alles_laden`); getippt ist es gleich das Thema.
3. **Daten laden:** Modul `ui_upload` (Rolle je Datei: Gliederung / Material / beides; Ort: hier im Chat oder in WLO).
   - In WLO: Ablage über den WLO-MCP; optional Kestra-Flow `node-metadata-write` (Zustimmung = Upload-Klick,
     Eingabe gesperrt, Aufteilen in Aufträge zu höchstens 50 Dateien); danach `metadaten_lesen`.
   - Hier im Chat: Umwandlung, Texterkennung, Kurzangaben im Chatbot (`inhalte_aus_dateien`).
   - Ordner: `strukturentwurf_aus_ordnern` → Entwurf aus der Ordnerstruktur, Prüfung im Modul `ui_strukturentwurf`.
4. **Rückfragen:** vor Zweck, Stufe und Umfang `thema_frage` (Thema oder Schwerpunkt, sonst aus den Unterlagen
   ableiten — so ist ein Thema mit jeder Grundlage kombinierbar; nur ohne Thema und Umfang); Ordner + Gliederung → `ordnung_frage` (beides / Ordner / Gliederung); nur Ordner + Material →
   `ordner_weiter` (übernehmen / verbessern / neu); viele oder wenige Materialien → Soll oder Ist; dann Zweck,
   Stufe, Umfang, Hinweise (je Wahl oder Freitext).
5. **Entwurf** (`zum_entwurf` wählt einen von fünf KI-Schritten): Thema, Dokument (`aus_dokument`), Inhalte
   (`aus_inhalten`), Ordner (`vorlage`, `ordnung=ordner`), Dokument + Ordner (`ordnung=beides`). Jeder ruft das
   Modul `ui_strukturentwurf` einmal; Ergebnis ist der Teil `draft` (JSON `wlo.sammlungsstruktur@1`).
   Scheitert der Entwurf: Auswege `ohne_entwurf`, `dokument_fehlt` → `ohne_dokumenttext*`.
6. **Abschluss:** Hat dieser Lauf reine Gliederungsdateien frisch in WLO abgelegt, fragt `gliederung_frage`:
   behalten oder löschen (Löschen nur nach Freigabe der Person). Sonst liefert `gliederung_wlo` nichts, und der
   Fehlerweg führt direkt zu `ende`. Sammlungen werden in diesem Ablauf **nicht** angelegt.

**Datenteile** (Vorgang des Laufs, Name → Inhalt): `bereit` (schon Bereitgestelltes), `grundlage`, `thema`
(ausdrücklich genanntes Thema, geht in der Vorbelegung vor), `vorhaben`,
`structure` (Ordnerbaum), `struktur` (Auswahl mit Zahlen, `block_id`, `material`), `strukturdokument`
(Gliederungstext), `ablage` (abgelegte Dateien mit `node_id`, `stand`, `erschliessen`), `metadatenlauf`
(Kestra-Bericht), `metadaten` (Angaben je Material), `ordnung`, `ordnerweg`, `ohne_gliederung`, `soll_ist`,
`zweck`, `stufe`, `umfang`, `hinweise`, `draft` (Entwurf), `gliederung_wlo`, `gliederung_geloescht`,
`gliederung_bericht`.

**Legende Formen:** Frage/Nachricht = abgerundet · Modul = Doppelrahmen · Werkzeug (ohne LLM, oder WLO-Werkzeug) =
Rechteck · Kestra-Auftrag = Parallelogramm · Verzweigung = Raute · KI-Schritt = Sechseck · Ende = Stadion.
Gestrichelt: Fehlerweg oder `sonst`.

## Ablauf (Mermaid)

```mermaid
"""


def main():
    md = KOPF + mermaid() + "\n```\n\n## Schritte\n\n" + tabelle() + "\n"
    open(ZIEL, "w", encoding="utf-8", newline="\n").write(md)
    print("ok", len(S), "Schritte,", len(kanten()), "Kanten")


main()
