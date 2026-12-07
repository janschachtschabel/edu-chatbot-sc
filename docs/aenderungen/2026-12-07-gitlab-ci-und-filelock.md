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
- **`filelock` 4.2.4 → 4.3.3**: pip-audit meldete 30 CVEs (erst auf GitLab aufgefallen, GitHub wäre beim nächsten Lauf ebenso rot geworden).

## Übergang

- **Image und Tests:** Auf GitLab hängt das Image noch nicht an den Tests. Sobald sie dort verlässlich grün sind, wird in `image-bauen` `needs` ergänzt.
- **delete-pod und Chart-Upload** folgen nach Klärung der IT-Punkte 7, 8 und 10 (Block in `deploy/gitlab-ci.yml`).

## Deploy

Kein Deploy-Schritt nötig, keine Migration.
