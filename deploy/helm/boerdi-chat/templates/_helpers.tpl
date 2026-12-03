{{/*
Own helpers only for what the common lib does not know (IT guideline chapter 2).
*/}}

{{/* Name of the bundled Valkey. */}}
{{- define "boerdi_chat.valkey.name" -}}
{{- printf "%s-valkey" (include "edusharing_common_lib.names.name" .) | trunc 63 | trimSuffix "-" -}}
{{- end -}}

{{/* Labels of the bundled Valkey; a component of its own so the Service of the chatbot never selects it. */}}
{{- define "boerdi_chat.valkey.labels" -}}
app: {{ include "boerdi_chat.valkey.name" . }}
app.kubernetes.io/name: {{ include "boerdi_chat.valkey.name" . }}
app.kubernetes.io/component: valkey
app.kubernetes.io/part-of: {{ include "edusharing_common_lib.names.name" . }}
{{- end -}}

{{/* One env value as a quoted string. Unquoted numbers from a values file arrive as float64;
     toString would write 20000000 as "2e+07", which the settings reject (review 1, finding 5). */}}
{{- define "boerdi_chat.envwert" -}}
{{- if and (kindIs "float64" .) (eq (float64 (int64 .)) .) -}}
{{- int64 . | toString | quote -}}
{{- else -}}
{{- toString . | quote -}}
{{- end -}}
{{- end -}}

{{/* Name of the PVC for the reranker model. */}}
{{- define "boerdi_chat.models.claim" -}}
{{- default (printf "%s-models" (include "edusharing_common_lib.names.name" .)) .Values.rerankerModels.persistence.existingClaim -}}
{{- end -}}
