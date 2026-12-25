#!/usr/bin/env bash
# Holt die Chart-Abhängigkeiten nach Chart.lock. Der Helm-Server von edu-sharing antwortet
# manchmal nicht rechtzeitig; dann bis zu vier Versuche, bevor die CI rot wird.
# Aufruf: abhaengigkeiten.sh <Chart-Ordner>
set -euo pipefail

chart="$1"
pause="${HELM_PAUSE:-15}"
versuche=4

holen() {
  helm repo add edu-sharing https://artifacts.edu-sharing.com/repository/helm/ --timeout 60s &&
    timeout 90 helm dependency build "$chart"
}

for ((n = 1; n <= versuche; n++)); do
  if holen; then
    exit 0
  fi
  echo "Versuch $n von $versuche gescheitert."
  if ((n < versuche)); then sleep "$pause"; fi
done
echo "::error::Chart-Abhängigkeiten nicht geladen (Ausgabe der Versuche oben)."
exit 1
