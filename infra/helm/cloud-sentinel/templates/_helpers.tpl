{{- define "sentinel.name" -}}
{{- .Release.Name | trunc 40 | trimSuffix "-" -}}
{{- end -}}
{{- define "sentinel.labels" -}}
app.kubernetes.io/name: cloud-sentinel
app.kubernetes.io/instance: {{ .Release.Name }}
{{- end -}}
{{- define "sentinel.databaseEnv" -}}
- name: PGHOST
  value: {{ include "sentinel.name" . }}-postgres
- name: PGPORT
  value: '5432'
- name: PGDATABASE
  value: cloud_sentinel
- name: PGUSER
  value: postgres
- name: PGPASSWORD
  valueFrom:
    secretKeyRef:
      name: {{ required "existingSecret is required" .Values.existingSecret | quote }}
      key: POSTGRES_PASSWORD
- name: REDIS_URL
  value: redis://{{ include "sentinel.name" . }}-redis:6379
- name: AWS_REGION
  value: {{ .Values.awsRegion | quote }}
- name: FLOCI_ENDPOINT
  value: {{ .Values.flociEndpoint | quote }}
- name: METRICS_ENABLED
  value: {{ .Values.metricsEnabled | quote }}
{{- end -}}
