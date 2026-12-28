# Cloud-Sentinel

[![CI](https://github.com/SwapnajXD/Cloud-Sentinel/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/SwapnajXD/Cloud-Sentinel/actions/workflows/ci.yml)

A self-hosted, single-owner AWS security auditing console. A Node.js gateway
records scan jobs in PostgreSQL, a Python worker inspects AWS configuration,
and a Next.js dashboard presents scoped findings and reports.

## Features

- Select an AWS connection, region, and services for manual or scheduled scans.
- Inspect S3 public access and encryption, EC2 security-group ingress, IAM MFA
  and unused access keys, RDS exposure and encryption, and Lambda access and runtimes.
- Trace a potential EC2 administrative exposure path back to its ingress rule
  and instance evidence without claiming end-to-end reachability.
- Keep explicit `PASS`, `FAIL`, `UNKNOWN`, and `SKIPPED` evidence. Incomplete
  scans produce partial reports with provisional scores.
- Author versioned, read-only YAML policies and evaluate them against saved reports.
- Export sanitized JSON, standalone offline HTML, and SARIF 2.1.0 for CI workflows;
  query saved finding snapshots with the restricted dashboard prototype.
- Track durable jobs with progress, renewable leases, retries with backoff,
  and failed-job inspection and dismissal.
- Compare reports for matching accounts and scope; inspect findings, print
  reports, and optionally request Gemini interpretation.
- Connect additional AWS accounts through AssumeRole and an External ID.
- Use database-enforced single-owner registration and one-hour JWT sessions.

Scores cover observed checks only: start at 100 and deduct 15 per critical,
5 per medium, and 1 per low failed check, floored at zero. Higher is better.
Correlated findings do not add duplicate penalties. Selected checks map to
CIS AWS Foundations Benchmark v1.4.0; this is not a complete benchmark assessment.

## Console preview

These screenshots come from the CI browser test with fictional assessment data.
The demonstration uses saved reports with the scan worker offline.

![Security overview with fictional assessments](docs/screenshots/overview.png)

<details>
<summary>Compliance evidence</summary>

![Selected CIS controls and fictional findings](docs/screenshots/compliance.png)

</details>

## Architecture

```text
Browser → NGINX → Next.js dashboard
              └→ Express gateway → PostgreSQL (jobs, reports, configuration)
                                └→ Redis (optional worker wakeups)
                    Python worker ↔ PostgreSQL
                                  → AWS APIs / Floci emulator
```

PostgreSQL is the durable queue. Redis notifications reduce dispatch latency;
the worker can recover queued work by polling PostgreSQL when Redis is unavailable.
Failed jobs remain in `audit_tasks`; the “dead-letter” API is a filtered,
dismissible inspection view, not a separate queue or table.
See [Architecture](docs/ARCHITECTURE.md) for leases, retries, and scheduling.

## Delivery and observability

```mermaid
flowchart LR
    Git[GitHub repository] --> CI[GitHub Actions]
    CI --> Tests[Tests and browser smoke]
    CI --> IaC[Terraform and Helm validation]
    Tests --> Scan[Build and Trivy scan]
    IaC --> Scan
    Scan --> GHCR[GHCR release images]
    GHCR --> Compose[Docker Compose / AWS EC2]
    GHCR --> K8s[Helm / Kubernetes]
    Compose --> Gateway[Gateway]
    Compose --> Worker[Worker replicas]
    Gateway --> PG[(PostgreSQL)]
    Worker --> PG
    Gateway --> Metrics[Prometheus]
    Worker --> Metrics
    Metrics --> Grafana[Grafana and alert rules]
    PG --> Backup[Backup and recovery verification]
```

The CI pipeline builds and scans all three service images before allowing
publication. The local observability deployment supports multiple worker
replicas, and the database integration suite exercises abruptly terminated
worker recovery with fenced leases and a single persisted report.

## Quick start

Install Docker with Compose v2. Use an AWS CLI profile or a workload IAM role
for real AWS scans. Run these commands from the repository root:

```bash
git clone https://github.com/SwapnajXD/Cloud-Sentinel.git
cd Cloud-Sentinel
cp infra/.env.example infra/.env
openssl rand -hex 32
openssl rand -hex 32
```

Set `JWT_SECRET` and `POSTGRES_PASSWORD` in `infra/.env` to the two separately
generated values. The JWT secret must have at least 32 characters.

To use your AWS console login credentials and launch (AWS CLI v2 required):

```bash
aws login
./start.sh
```

This writes credentials to the ignored `.aws.env` file with private file
permissions on every start. If export fails, the script runs `aws login` and
retries. Use `AWS_PROFILE=my-profile ./start.sh` for a named profile. Rerun
`./start.sh` when temporary container credentials expire; they do not refresh
inside the running container. To use an existing `.aws.env` or a workload IAM
role, launch with `./start.sh --skip-aws-refresh`.

For Floci-only scans, set `FLOCI_ENDPOINT` in `infra/.env` to an address the
worker container can reach, then use `./start.sh --skip-aws-refresh`. Floci uses
dummy credentials; no AWS login is needed. If another local service occupies
port 3000, set `GATEWAY_HOST_PORT=3002` in `infra/.env`. The browser still opens
at **http://localhost:8080**. See [Floci mode](docs/AWS.md#floci-mode) for
emulator limitations.

Open **http://localhost:8080** and create the owner account. Registration
closes after that account exists. Passwords require at least 12 characters
and at most 72 UTF-8 bytes. `SINGLE_USER_MODE=false` is no longer supported.

For a forgotten password on a running Compose installation:

```bash
python3 scripts/reset_owner_password.py owner@example.com
```

The command privately prompts for a new password. See
[Owner password recovery](docs/DEPLOYMENT.md#owner-password-recovery) for
requirements, sudo usage, and session behavior.

## Development and tests

See [Deployment](docs/DEPLOYMENT.md#local-development) for dependency setup
and `./dev.sh`. After installing dependencies:

```bash
npm test --prefix gateway
npm test --prefix dashboard -- --runInBand
.venv/bin/python -m unittest discover -s tests -p test_worker.py
python3 -m unittest discover -s tests -p test_password_reset.py
```

[Testing](docs/TESTING.md) covers type checks, production builds, and isolated
PostgreSQL integration tests. GitHub Actions also runs a browser smoke test
against the fictional demo reports on every push and pull request.

For a dashboard walkthrough without AWS or Floci, use the explicitly seeded
[fictional demo reports](docs/DEMO.md).

## DevOps deployment and monitoring

- GitHub Actions validates application code, Terraform, Helm, Prometheus and
  container images with Trivy. Verified main and release builds publish SHA-tagged
  images to GHCR.
- Optional Prometheus collection and an importable Grafana dashboard provide
  operational visibility for request rates, queue depth, worker health and scan
  duration. The dashboard uses an existing Grafana instance with operational
  alert rules and an existing notification contact point.
- Terraform provisions an AWS EC2 deployment with SSM access, encrypted storage,
  IAM roles, CloudWatch logs and SNS alarms. See the [verified AWS lab and teardown](docs/AWS-LAB.md),
  including [deployment evidence screenshots](docs/AWS-LAB.md#aws-evidence-screenshots).
- A Helm chart deploys Cloud-Sentinel to an existing Kubernetes cluster with
  persistent PostgreSQL, internal services, health probes and scalable workers.
- PostgreSQL backup and restore-verification scripts and a systemd backup timer
  support recovery drills.

See [DevOps deployment and operations](docs/DEVOPS.md) for reproducible local
and cloud walkthroughs, image publishing, monitoring, backups, and teardown.
Cloud resources are created only by explicitly applying Terraform.

## Project structure

```text
Cloud-Sentinel/
├── dashboard/           # Next.js console and development API proxy
├── gateway/             # Express API and shared SQL migrations
├── worker/              # Python worker, scan modules, report services
├── scripts/             # Owner recovery, database backups and verification
├── tests/               # Gateway, worker, recovery, and database tests
├── nginx/               # Reverse proxy configuration
├── infra/               # Compose, Terraform, Helm, monitoring and IAM templates
├── docs/
├── start.sh             # Container launch and explicit credential refresh
└── dev.sh               # Local gateway, worker, and dashboard processes
```

## Documentation

- [Console and developer guide](docs/GUIDE.md)
- [Architecture](docs/ARCHITECTURE.md)
- [API reference](docs/API.md)
- [AWS checks and connections](docs/AWS.md)
- [Database and migrations](docs/DATABASE.md)
- [Deployment and password recovery](docs/DEPLOYMENT.md)
- [DevOps deployment and operations](docs/DEVOPS.md)
- [Testing](docs/TESTING.md)
- [Offline demo data](docs/DEMO.md)
- [Troubleshooting](docs/TROUBLESHOOTING.md)
- [Roadmap](docs/ROADMAP.md)

## Deployment scope and limitations

This is a personal tool with one owner; that owner can connect multiple AWS
accounts. The database enforces this access model. The default deployment
binds to loopback and serves HTTP. Configure TLS and appropriate access
controls before exposing it beyond your machine.

AWS scans inspect selected configuration, not end-to-end network reachability.
IAM is account-wide; S3 inventories buckets across their actual regions;
EC2, RDS, and Lambda use the selected region. Unknown or skipped evidence
does not establish a pass, and a high score does not establish full coverage.
Lambda runtime checks depend on the worker's maintained runtime table.

Passwords are bcrypt-hashed; authentication attempts are rate-limited. Owner
password recovery requires terminal and container access. There is no public
password-reset endpoint or email recovery flow. Optional AI interpretation
sends the selected report to Gemini only when requested from the console.
