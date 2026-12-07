# 2026-12-07 – GitLab: Image erst nach grünen Tests

## Was sich ändert

- **`image-bauen`** in `.gitlab-ci.yml` wartet jetzt auf alle Test-Jobs: `backend`, `lizenzen-backend`, `frontend`, `beispiel-plugin`, `chart`. Bisher hing das Image nur an `chart`.
- **Folge:** Ein roter Test verhindert, dass ein neues `:main`- oder Versions-Image in die Registry kommt.
- **Wächter** in `test_helm_values.py`: `needs` von `image-bauen` umfasst genau die Test-Jobs.
- **Voraussetzung erfüllt:** Die erste Pipeline mit allen Tests auf GitLab-`main` (`bd49e62d`) war grün.

## Deploy

Kein Deploy-Schritt nötig, keine Migration.
