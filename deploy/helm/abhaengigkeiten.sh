#!/usr/bin/env bash
# Holt die Chart-Abhängigkeiten nach Chart.lock. Der Helm-Server von edu-sharing antwortet
# manchmal nicht rechtzeitig; dann bis zu vier Versuche, bevor die CI rot wird. Liegen sie in genau
# diesen Versionen schon in charts/ (Zwischenspeicher der CI), wird der Server nicht gefragt.
# Aufruf: abhaengigkeiten.sh <Chart-Ordner>
set -euo pipefail

chart="$1"
pause="${HELM_PAUSE:-15}"
versuche=4

vorhanden() {
  local name version eintraege
  eintraege="$(tr -d '\r' < "$chart/Chart.lock" | awk '$1 == "-" && $2 == "name:" { n = $3 } $1 == "version:" { print n, $2 }')"
  [[ -n "$eintraege" ]] || return 1
  while read -r name version; do
    helm show chart "$chart/charts/$name-$version.tgz" 2>/dev/null | tr -d '\r' | grep -x "version: $version" > /dev/null || return 1
  done <<< "$eintraege"
}

if vorhanden; then
  echo "Chart-Abhängigkeiten liegen schon in charts/ (nach Chart.lock)."
  exit 0
fi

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
