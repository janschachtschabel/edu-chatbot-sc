# CI: Zwischenspeicher für die Helm-Abhängigkeit (25.12.2026)

Der Helm-Server von edu-sharing (`artifacts.edu-sharing.com`) war von GitHub aus am 25.12. mehrfach minutenlang
nicht erreichbar, von anderswo schon. Die CI wurde ohne Fehler im Code rot, am Tag 0.9.2 fehlte deshalb zunächst
das Image.

- `ci.yml` (Jobs `backend` und `helm`) legt `deploy/helm/boerdi-chat/charts` mit `actions/cache` ab, Schlüssel ist
  `Chart.lock`.
- `deploy/helm/abhaengigkeiten.sh` fragt den Server nur noch, wenn die Pakete aus `Chart.lock` dort nicht in genau
  dieser Version lesbar liegen.

**Grenzen:** Nach einer Änderung an `Chart.lock` oder wenn GitHub den Speicher verworfen hat (etwa 7 Tage ohne
Nutzung), wird wieder geladen. PRs und Tags nutzen den Speicher von `main`, er muss dort einmal gefüllt sein.
Die GitLab-CI ist unverändert.

**Deploy:** kein Schritt.
