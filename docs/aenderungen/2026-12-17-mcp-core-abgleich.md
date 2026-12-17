# 2026-12-17 – MCP-core-Abgleich: neue Werkzeuge des edu-sharing-MCP nutzen

Branch `mcp-core-abgleich`. Anlass: der edu-sharing-MCP (Linie `core`, Fork `b360678` = GitLab
core `fb77f3c`) bringt zehn neue Werkzeuge; der Chatbot kannte sie nicht. Plan
`docs/plans/2026-12-17-mcp-core-abgleich.md`.

**Was neu ist**

- Werkzeugnamen bei `core` per Regel statt Liste: `wlo_X` → `X`, `search_wlo_X` → `search_X`.
  Gelistet sind nur noch drei echte Umbenennungen (`domain/mcp_vertrag.ABWEICHEND`).
- Damit nutzt der Chatbot beim core jetzt auch: Sammlungsbaum anlegen, Stapel aufnehmen/
  herausnehmen/löschen/ändern/einreichen, Volltexte anhängen (einzeln und im Stapel), eigene
  Inhalte löschen (nur im Ablauf), Mehrfachsuche.
- Ob ein Werkzeug da ist, sagt die Werkzeugliste des Servers (die Liste `FEHLT` ist weg). Zieht der
  Server ein Werkzeug nach (etwa `move_collection`), wird es ohne Code-Änderung genutzt.
- Fehlercodes des core übersetzt: `confirm_invalid` mit `expired`/`mismatch` → die Freigabe wird
  wie beim heutigen Server neu vorgelegt; mit `unknown` (Schlüssel schon benutzt) nicht.
  `auth_required` → Bitte um Anmeldung.
- `write_unverified` (geschrieben, Rücklesen widerspricht) heißt „bitte nachsehen“, nie
  „abgelehnt, nichts geändert“.
- Nach dem Review: die Regel gilt nur für bekannte interne Namen; die Ablage-Werkzeuge haben einen
  Rückweg; Volltext-Ablehnungen (`rejected` + Grund) und `nothing_to_do` heißen wie bei wlo-1.8;
  eine schon benutzte Freigabe bekommt einen eigenen Satz („Diese Freigabe ist schon benutzt …“).
- Die Menge der internen Werkzeugnamen steht in `services/mcp/katalog_namen.py` (vorher in
  `tool_descriptions`).

**Gemessen** am lokalen core `b360678` (Profil `wlo`, Staging-Repository, Gast): alle Stapel-
Werkzeuge werden erkannt und hinausgesandt; ohne Anmeldung antworten sie `auth_required` mit
`outcomeOpen: false` (Rohform als Fixture `tests/fixtures/mcp_core/schreiben_ohne_anmeldung.json`).
Die Mehrfachsuche liefert Karten; ohne Anmeldung bekommt das Modell 29 Werkzeuge wie bisher.
Eine Probe mit Anmeldung (Vorschau der Stapel) steht aus.

**Nicht enthalten:** unbekannte neue Werkzeuge des Hauptservers generisch anbieten (Teil B, im
Plan geplant).

**Tests:** `test_mcp_vertrag` (Wächter in beide Richtungen, Fixture auf `b360678`),
`test_mcp_linie`, `test_mcp_vertrag_m1`.

**Deploy:** nur Backend-Image. Keine Migration, kein Widget-Bau.
