# Plan: Themenbaum – Thema ausdrücklich und kombinierbar (2026-12-01)

Auftrag (Nutzer, 01.12.): „verbessere den ablauf für die themenbaumgenerierung“ — nach der
Rückmeldung, dass es keine ausdrückliche Frage nach dem Thema gibt, und mit dem Hinweis auf den
Klick-Prototyp v4-1 („Was bringst du schon mit? … Du kannst mehreres wählen.“, eigener Schritt
„Thema beschreiben“): Der Generator soll die vier Fälle Thema, unstrukturierte Inhalte,
Gliederungsdokument und Ordnerstruktur **und ihre Kombinationen** tragen.

## Stand vorher (0.8.2)

- Ein Thema entsteht nur still: getippter Text in `grundlage`, der keinen Knopf trifft. Wer einen
  Knopf drückt, wird nie gefragt; die Vorbelegung nimmt dann Dokumenttitel bzw. Ordnernamen.
- Ordner, Gliederung und Material lassen sich in EINEM Upload mischen (Rolle je Datei), der Ablauf
  entscheidet danach nach dem Inhalt (0.8.1) — der Einstieg zeigt aber nur Einzelknöpfe.
- Thema + Unterlagen: nicht möglich.

## Entscheide

- **TK-1 Knopf „Ein Thema“** (erster Knopf in `grundlage`) → neuer Schritt `thema`: „Zu welchem
  Thema soll der Themenbaum entstehen?“ (Freitext → Teil `thema`). Direkt tippen bleibt möglich.
- **TK-2 Thema auch mit Unterlagen:** nach jedem Upload-Weg, vor den Fragen, der Schritt
  `thema_frage` („Gibt es ein Thema oder einen Schwerpunkt? … sonst leite ich es aus deinen
  Unterlagen ab“) mit „Aus meinen Unterlagen ableiten“ und Freitext → Teil `thema`.
- **TK-3 Knopf „Mehreres davon“** → neuer Upload-Schritt `alles_laden` (`rolle_vorgabe: auto`):
  Ordner, Gliederung und Dateien zusammen; danach entscheidet `nach_upload` wie bisher nach dem
  Inhalt. Das ist die Mehrfachauswahl des Prototyps ohne Engine-Änderung.
- **TK-4 Vorbelegung:** der Teil `thema` (in diesem Lauf) geht vor getippter Grundlage,
  Dokumenttitel und Daten. Der Generator nimmt `thema` neben `aus_dokument`, `aus_inhalten` und der
  Ordner-Vorlage schon an (`strukturentwurf_dokument`, `strukturentwurf_prompt`).
- **TK-5** „Neue Struktur“, „Anderes wählen“ und „Andere Grundlage“ verwerfen auch `thema`;
  „Nochmal auswählen“ und „Ohne Dokument weiter“ (zweites Review, MINOR 5) behalten es.

## Nicht in diesem Paket

- Eine echte Mehrfachauswahl (Chips mit `mehrfach`) am Einstieg: dafür müsste die Engine die
  Antwort eines fragenden Moduls als Teil speichern (heute nur die letzte Wahl). Mit TK-3 nicht
  nötig; später, falls Moodle-Kurs, Sammlungsbaum kopieren oder Inhalte anderer Redaktionen dazukommen.
- Aus dem Prototyp: Ort und Sichtbarkeit im Sammlungsbaum, Rechte, Befüllen, Nacharbeiten.

## Aufgaben

1. Seed `themenbaum.yaml` (54 Schritte von 60), Kopf-Kommentar, Testfälle im Seed nachziehen.
2. `services/ablauf/vorbelegung.py`: Teil `thema` zuerst.
3. Tests: neue Datei `tests/test_themenbaum_thema.py` (Thema-Knopf, Thema mit Unterlagen,
   ableiten, gemischter Upload, Vorbelegung); betroffene Wege in den bestehenden Tests nachziehen.
4. Doku: `docs/ablaeufe.md`, `docs/themenbaum-ablauf-ist-stand.md` (Mermaid neu erzeugen),
   Änderungsnotiz; Review, Suite, PR.
