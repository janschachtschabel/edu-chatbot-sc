# 2026-12-26 — Vier Ebenen im Themenbaum, Studio-Fassungen verständlicher, Themenbaum-Demo verlinkt

## Vier Ebenen
- Ablauf „Themenbaum erstellen“, Frage „Wie fein?“: neue Wahl **„Sehr ausführlich (4 Ebenen, etwa 6 oben)“**.
  Auch getippt: „sehr ausführlich“, „4 Ebenen“; Verneintes zählt nicht.
- Je Knoten 2–3 Unterpunkte, damit der Baum höchstens 240 Knoten hat (Grenze 250). Gilt nur für einen
  neuen Baum aus einem Thema; aus Dokumenten, Ordnern und Dateien bestimmt die Quelle die Breite.
- Gemessen mit gpt-6-luna, je zwei Themen: 4 Ebenen 15 und 19 s, je 90 Knoten; 3 Ebenen 14 und 35 s,
  78 und 91 Knoten. Im echten Ablauf 21 s.
- `ui_strukturentwurf`: `tiefe` 1–4. Der Hinweis „flacher ist übersichtlicher“ entfällt, vier Ebenen sind
  jetzt eine bewusste Wahl und zugleich die Höchsttiefe.

## Studio „Werk und eigene Fassung“
- Neue Texte (de/en, Sie-Form): „Gilt jetzt“, „abgelegt“ statt „Aktiv“, „liegt still“.
- Zwei eigene Fassungen: Der alte Hinweis („erst nach dem Tausch“) war falsch, der Tausch half nicht.
  Neu: **„Abgelegte Fassung löschen“** mit Rückfrage, danach ist die Werksfassung wählbar.
- API: `POST /api/config/fassungen/umschalten` kennt `ziel: verwerfen` (bedingt auf die Version).

## Demo-Startseite `/widget/`
- Neuer Abschnitt mit Links zu `redaktion-baum-demo.html` und `redaktion-demo.html`, dort ein Rücklink.
- Überschriften im dunklen Modus lesbar.

## Deploy
Neues Image; der Werksabgleich beim Start übernimmt den Ablauf. Wer `06-ablaeufe/themenbaum` angepasst
hat, wechselt im Studio auf die Werksfassung, sonst fehlt die neue Wahl.
