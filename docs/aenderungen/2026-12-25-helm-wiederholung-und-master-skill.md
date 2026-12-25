# 2026-12-25 – Helm-Abruf mit Wiederholung, Master-Skill

## CI: Helm-Abhängigkeiten

Der Helm-Server von edu-sharing antwortete mehrfach nicht rechtzeitig, die CI wurde ohne Fehler im Code rot.
`deploy/helm/abhaengigkeiten.sh` holt die Abhängigkeiten jetzt mit bis zu vier Versuchen (je höchstens 60 s für
das Verzeichnis und 90 s für das Laden, 15 s Pause). Beide Stellen in `ci.yml` nutzen es. Bleibt der Server weg, wird der Job `helm` weiterhin
rot. `deploy/gitlab-ci.yml` ist unverändert.

## Master-Skill (`docs/skills/vorgehen-knapp.md`)

Neu unter „Immer gültig“: Skills nur laden, wenn ihre Beschreibung zum Anliegen passt oder die Person sie
ausdrücklich verlangt. Eine passende freigegebene Anleitung der Sammlung gilt als gebraucht, die Pflicht dazu
bleibt.

**Deploy:** Master-Skill neu hochladen, sonst wirkt die Regel nicht.
