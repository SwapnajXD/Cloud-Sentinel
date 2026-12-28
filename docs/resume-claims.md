# Resume claims

## Safe to claim now

- Built-in AWS scanning covers 15 finding check types across 5 services: S3 (4), EC2 (3), IAM (3), RDS (2), and Lambda (3), including explicit EC2 restricted-ingress evidence.
- Selected CIS AWS Foundations Benchmark v1.4.0 evidence maps to 4 controls: 1.5, 1.10, 2.1.5, and 5.2.
- Local verification after the DevOps upgrade passed 193 tests: gateway 80, dashboard 35, Python unit tests 70, and PostgreSQL integration tests 8 against a disposable database.
- PostgreSQL stores durable scan jobs; Redis supplies best-effort wakeups, and workers poll PostgreSQL.
- Workers claim jobs with PostgreSQL `SKIP LOCKED` and fenced renewable leases. Verified that a killed worker process leaves an expired lease that a replacement worker reclaims, producing exactly one report.
- SARIF 2.1.0 export is available from authenticated report endpoints and excludes passing findings from SARIF results.
- Implemented CI gates for production npm advisories, Trivy secret and image scanning, and SHA-tagged GHCR image publishing after all three images pass. All three locally rebuilt application images had zero fixable HIGH/CRITICAL findings in the final Trivy scans, and the repository secret scan passed. The [GitHub Actions workflow](https://github.com/SwapnajXD/Cloud-Sentinel/actions/runs/52145126797) completed the application and infrastructure tests, browser smoke test, three image scans and GHCR publication.
- Implemented gateway and worker Prometheus metrics, importable Grafana operations dashboard, queue-depth and health alert rules. Verified Prometheus configuration, live metrics in external Grafana, two healthy worker replicas and seven Grafana alert rules using an existing notification destination.
- Provisioned and destroyed a temporary AWS EC2 lab with Terraform, verified SSM access, encrypted storage, CloudWatch log ingestion and a successful SNS alarm action. See the [AWS lab verification record](AWS-LAB.md) for the temporary lab configuration and evidence.
- Deployed Cloud-Sentinel with Helm on a homelab Kubernetes cluster, verified six healthy pods, a bound PostgreSQL volume and successful gateway and dashboard health checks.
- Implemented PostgreSQL backup, scratch-database restore verification, and a systemd daily backup timer. Verified a dump and restore containing a report using a disposable database.

## Needs work first

- Add a GitHub Actions workflow example that authenticates and uploads exported SARIF to code scanning.
- Add more CIS control mappings and validation before claiming full CIS benchmark coverage.
- Add a separately persisted dead-letter queue/table only if a distinct DLQ is required; current failed-job routes inspect and dismiss `audit_tasks` rows.
- Measure throughput under a representative large-account workload before claiming performance or production scale.
