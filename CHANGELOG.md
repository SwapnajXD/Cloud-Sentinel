# Changelog

## v0.3.0 — Cloud and DevOps delivery

- Added Terraform for an SSM-accessible AWS EC2 deployment with encrypted storage, IAM, CloudWatch logging and SNS alarms.
- Added a Helm chart for deployment to an existing Kubernetes cluster with persistent PostgreSQL and configurable worker replicas.
- Extended GitHub Actions with infrastructure validation, dependency audits, Trivy secret and image scans, and gated SHA and release-tag publishing to GHCR.
- Added Prometheus telemetry, an importable Grafana dashboard and seven managed operational alerts with configurable notification routing.
- Hardened container runtime images, updated production dependencies and corrected scan-role permissions and EC2 evidence handling.
- Added backup and restore verification, and a process-kill regression that verifies expired lease recovery with exactly one persisted report.
- Added architecture documentation and screenshots captured from the CI fictional-data browser demo.

Verified locally and in GitHub Actions. Terraform and Helm configurations are
validated, while live cloud and cluster rollout verification remains a separate
deployment milestone.
