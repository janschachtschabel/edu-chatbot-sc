# Plan: Helm-Chart und CI nach den Deployment-Vorgaben der IT (2026-12-03)

Auftrag (Nutzer, 02./03.12.): „bitte überarbeite den dienst um ihn besser kompatibel zu machen“,
mit dem Leitfaden „Dienste übergeben“ und den „Deployment-Vorgaben der IT“ vom 02.12.2026
(Kurzfassung, Kapitel 1–10, Anhang A Muster-Chart, Anhang B Muster `.gitlab-ci.yml`).

## Stand vorher (0.8.3)

- Kein Chart des Dienstes; nur `deploy/helm/values.example.yaml` als Mapping für Team 6
  (Nutzer-Entscheid 2026-10-20: „T6 baut das Chart“) und das kleine Chart
  `deploy/helm/boerdi-session-ingress` für den Tauschpfad am Repository-Host.
- Schon erfüllt aus dem Leitfaden: zwei Ports (8100 öffentlich, 8101 intern mit `/health`,
  `/ready`, `/metrics`), JSON-Logs mit Trace-ID, B3 und `x-client-trace-id`, Delegations-Token
  (Paket D), nicht root, Compose als Referenz, Env vollständig mit Wächter.
- GitLab (`projects/wlo/wlo-chatbot-platform-v2`): Manuels `.gitlab-ci.yml` auf `main` baut
  `docker.edu-sharing.com/projects/wlo/wlo-chatbot-platform-v2:<slug|tag>`.

## Entscheide

- **H-1 Dienst-ID `boerdi-chat`**: Chart-Ordner `deploy/helm/boerdi-chat`, `nameOverride`,
  OpenTelemetry-`service.name` und das neue Feld `service` jeder JSON-Logzeile. Abweichungen,
  die nicht in diesem Repository liegen: Proxy-Eintrag der b-api heißt `badboerdichat`, das
  GitLab-Image `wlo-chatbot-platform-v2` — Umbenennung als Empfehlung im Steckbrief.
- **H-2 Image**: global wie die IT (`docker.edu-sharing.com`, `community`), lokal überschrieben
  auf den Pfad, den es heute gibt: `image.repository: projects/wlo`,
  `image.name: wlo-chatbot-platform-v2` (offener Punkt 11 damit für diesen Dienst beantwortet).
  `image.tag: ""` → `appVersion`; `global.image.pullPolicy: Always`. GHCR per Values umstellbar.
- **H-3 Version**: `version` = `appVersion` = Release (jetzt `0.8.3`); ein Test hält beide gleich.
- **H-4 Konfiguration** als Map `config.env` (Name → Wert, leer = Vorgabe im Code) statt eines
  Schlüssels je Variable: über 100 Einstellungen, der Wächter `test_helm_values.py` prüft die
  Vollständigkeit jetzt am Chart. `values.example.yaml` entfällt (eine Quelle).
- **H-5 Secrets nur per Name**: `config.existingSecret` (offener Punkt 13: nur Name).
- **H-6 Migrationen** als Helm-Hook-Job (`pre-install,pre-upgrade`), nur wenn
  `config.existingSecret` gesetzt ist (dort steht `DATABASE_URL`). Ohne Secret rendert das Chart
  ohne Job: `helm install` ohne Values läuft durch, der Pod bricht bis zur Konfiguration beim Start
  ab (keine Datenbank). Der Job liest das Secret und die drei Einbettungswerte direkt aus den Values,
  keine ConfigMap (gibt es bei `pre-install` noch nicht).
- **H-7 Proben**: Liveness und Startup `/health`, Readiness `/ready`, alle am Port `management`.
  Abweichung vom Muster (Readiness `/health` am API-Port): `/ready` prüft nur die eigene
  Datenbank (Frist 2 s), keine fremden Dienste — so hält es auch der Leitfaden.
- **H-8 Abschaltbar, ab Werk aus**: Ingress, NetworkPolicy, ServiceMonitor, PrometheusRule, PDB,
  Valkey (mitgeliefert, für mehrere Pods), Volume für das Reranker-Modell. Postgres wird nicht
  mitgeliefert (geteilte Instanz über `DATABASE_URL`; Compose für einen Host).
- **H-9 NetworkPolicy** aus der Common Lib: API von `clients` (Vorgabe `[bildungs-api]`) und, bei
  eingeschaltetem Ingress oder `networkPolicy.fromIngressController`, vom Ingress-Controller
  (Widget und Tauschpfad kommen von dort); `management` nur von Prometheus. Valkey bekommt eine
  eigene kleine Policy (nur vom Chatbot).
- **H-10 Alarme**: die bisherigen Regeln aus `values.example.yaml` plus `serviceDown`, je unter
  `config.metrics.rules.<regel>` mit `enabled`, `for`, `labels`, auf den eigenen Namespace begrenzt.
- **H-11 CI**: GitHub `ci.yml` bekommt den Job `helm` (`repo add` + `dependency build`, `lint --strict`,
  `template` ohne Values und mit allen Schaltern). Für GitLab liegt `deploy/gitlab-ci.yml` als
  Vorschlag nach Anhang B (Branch-Slug, Branch-Chart `0.0.0-<slug>`, delete-pod); er ersetzt
  Manuels Datei erst nach Klärung von Agent und Namespace (Punkte 7, 8, 10) — eine `.gitlab-ci.yml`
  im Repository würde beim nächsten Release-Spiegel Manuels Datei überschreiben.
- **H-12 Session-Ingress** bleibt ein eigenes kleines Chart (anderer Host, anderer Namespace
  möglich); Ziel `backend.service.name: boerdi-chat`.

## Aufgaben

1. Chart `deploy/helm/boerdi-chat`: Chart.yaml + Chart.lock, values.yaml (`## @param` je Wert),
   Templates configmap-env, deployment, service, ingress, networkpolicy, servicemonitor,
   prometheusrule, job-migrate, valkey, pvc, pdb, NOTES.
2. Wächter `backend/tests/test_helm_values.py` auf das Chart umstellen; `test_review_gesamt_d.py`.
3. Logzeile `service`, OTel-Name `boerdi-chat`.
4. CI-Job `helm`; `deploy/gitlab-ci.yml`.
5. Doku: `uebergabe-betrieb.md`, `cluster-checkliste.md`, `steckbrief-uebergabe.md`
   (Abweichungen, offene IT-Punkte), Änderungsnotiz; Review, Suite, PR.

## Prüfung (Kapitel 10 der IT-Vorgaben)

- `helm lint --strict`, `helm template` ohne eigene Values.
- `helm template` mit allen Schaltern: Ingress, NetworkPolicy, ServiceMonitor, PrometheusRule
  (mit `--api-versions monitoring.coreos.com/v1`), Valkey, PDB, PVC entstehen.
- Pod-Muster für delete-pod `^boerdi-chat-[0-9a-f]+-[0-9a-z]+$` trifft die Valkey-Pods
  (`boerdi-chat-valkey-…`) nicht.
