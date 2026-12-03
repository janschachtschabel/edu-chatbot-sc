# 2026-12-03 – Helm-Chart nach den Deployment-Vorgaben der IT

Plan: `docs/plans/2026-12-03-helm-chart-nach-it-vorgaben.md` · Grundlage: Leitfaden „Dienste
übergeben“ und „Deployment-Vorgaben der IT“ (02.12.2026, Muster-Chart und Muster-CI).

## Was neu ist

- **Chart `deploy/helm/boerdi-chat`** nach dem Muster-Chart:
  - mit der Common Lib `edu_sharing-community-common-lib` 1.x;
  - Values erst global, dann lokal, jeder Wert mit `## @param`;
  - ohne eigene Values ausrollbar;
  - Service `ClusterIP`, Ingress aus;
  - NetworkPolicy aus der Lib;
  - ServiceMonitor und PrometheusRule nur, wenn der Cluster sie kennt und der Schalter an ist;
  - `pullPolicy: Always`, `image.tag: ""` → `appVersion`;
  - Migrationen als Hook-Job;
  - Valkey, Modell-Volume und PDB abschaltbar.
- **Dienst-ID `boerdi-chat`:** neues Feld `service` in jeder JSON-Logzeile. Der OpenTelemetry-`service.name` heißt jetzt `boerdi-chat` statt `boerdi-backend`.
- **CI:** Der neue Job `helm` in `ci.yml` prüft das Chart:
  - `helm repo add` und `dependency build` (hält `Chart.lock`), `lint --strict`;
  - Rendern ohne Values und mit allen Schaltern;
  - zusätzlich `lint` des Session-Ingress-Charts;
  - der Backend-Job holt die Common Lib vorher, damit die Rendertests in `test_helm_values.py` laufen.
- **Vorschlag `deploy/gitlab-ci.yml`** nach Anhang B. Er baut Branch-Slug-Images und Branch-Charts `0.0.0-<slug>` und deployt per delete-pod auf Staging. Manuels `.gitlab-ci.yml` auf GitLab bleibt, bis Agent, Namespace und Chart-Ablage geklärt sind.
- **Entfallen:** `deploy/helm/values.example.yaml`. Das Chart ist jetzt die einzige Quelle; der Wächter `test_helm_values.py` prüft die Vollständigkeit am Chart.
- **Doku:**
  - `uebergabe-betrieb.md` §1a (Chart, Schalter, Autodeploy);
  - Steckbrief mit den Abweichungen von den IT-Vorgaben und den übernommenen Annahmen zu den offenen Punkten 1–14;
  - `deploy/README.md`, Cluster-Checkliste.

## Deploy

- Compose ändert sich nicht. Neu ist nur das Feld `service` in den Logs.
- Wer Traces nach `service.name` filtert: ab jetzt `boerdi-chat`.
- Kubernetes:
  - `helm dependency update deploy/helm/boerdi-chat`;
  - Secret mit `DATABASE_URL` u. a. anlegen (Schlüssel: `config.secretKeys`);
  - `helm upgrade --install boerdi-chat deploy/helm/boerdi-chat --set config.existingSecret=<secret>`.
  - Im Cluster noch nicht ausgerollt.

## Prüfung

- `helm lint --strict` (Helm 3.20.0, Common Lib 1.3.1): ohne Fehler.
- `helm template` ohne Values: ConfigMap, Deployment, Service.
- `helm template` mit allen Schaltern: dazu Ingress, zwei NetworkPolicies, ServiceMonitor, PrometheusRule mit neun Regeln (auf den Namespace begrenzt), Job, PVC, PDB und Valkey.
- Das Pod-Muster für delete-pod trifft weder Valkey noch den Job.
- Tests: `test_helm_values.py` (neu gefasst, rendert echt, wo `helm` da ist), `test_review_gesamt_d.py`, `test_trace_id.py`, `test_otel.py`.
