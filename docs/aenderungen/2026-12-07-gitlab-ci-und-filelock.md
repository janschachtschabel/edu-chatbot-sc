# 2026-12-07 – Tests auch auf GitLab, filelock 4.3.3

## Was sich ändert

- **`.gitlab-ci.yml` in der Wurzel**: dieselben Prüfungen wie `.github/workflows/ci.yml` und `image.yml`.
  - **Jobs:** `backend` (Postgres-Dienst), `lizenzen-backend`, `frontend` (inklusive E2E), `beispiel-plugin`, `chart`, `image-bauen` (Smoke-Test).
  - **Push** nur auf `main` (`:main`) und bei Release-Tags (`:<version>`), in die edu-sharing-Registry.
  - **Grundlage** ist Manuels Datei. GitHub ignoriert sie.
  - Damit ist der GitLab-Spiegel künftig genau der GitHub-Stand.
- **Test-Postgres einstellbar**: `BOERDI_TEST_PG_HOST` (Vorgabe `127.0.0.1:5432`). Auf GitLab heißt der Dienst `postgres`. Ohne die Einstellung würden die Datenbank-Tests still übersprungen.
- **Wächter** in `test_helm_values.py`:
  - Image-Pfad und Chart passen zur GitLab-CI.
  - Kein Job trägt ein reserviertes Wort als Namen.
  - Jeder Frontend-Schritt der GitHub-CI steht auch in der GitLab-CI.
- **Umwandlung auf Rechnern mit vielen Kernen**: Jede Umwandlung (Word, PDF, PowerPoint, Excel, CSV) endete auf dem GitLab-Runner als „braucht zu viel Speicher“.
  - **Ursache:** numpy/OpenBLAS reserviert beim Import im Kindprozess rund 40 MB je Kern (gemessen: 2 Kerne 90 MB, 16 Kerne 650 MB). Auf vielen Kernen sprengte schon der Import die Grenze `RAG_CONVERSION_MAX_MB` (1024).
  - **Fix:** Der Kindprozess setzt `OPENBLAS_NUM_THREADS`, `OMP_NUM_THREADS` und `MKL_NUM_THREADS` auf 1, bevor er umwandelt. Geprüft unter Linux mit 16 Kernen: Mit dem Fix reichen sogar 300 MB, vorher scheiterten 600 MB.
  - **Betrifft auch den Betrieb:** Ein Pod auf einem Knoten mit vielen Kernen hätte denselben Fehler gezeigt (Dokument-Upload, RAG-Import).
- **`filelock` 4.2.4 → 4.3.3**: pip-audit meldete 30 CVEs (erst auf GitLab aufgefallen, GitHub wäre beim nächsten Lauf ebenso rot geworden).

## Übergang

- **Image und Tests:** Auf GitLab hängt das Image noch nicht an den Tests. Sobald sie dort verlässlich grün sind, wird in `image-bauen` `needs` ergänzt.
- **delete-pod und Chart-Upload** folgen nach Klärung der IT-Punkte 7, 8 und 10 (Block in `deploy/gitlab-ci.yml`).

## Deploy

Kein Deploy-Schritt nötig, keine Migration.
