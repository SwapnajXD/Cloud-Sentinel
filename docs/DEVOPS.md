# DevOps deployment and operations

Cloud-Sentinel supports three deployment workflows. Use Docker Compose for a
local portfolio demonstration, Terraform for a single AWS EC2 host, and Helm
for an existing Kubernetes cluster. The application remains single-owner in
all three workflows. The Terraform configuration creates billable resources
only when you run `terraform apply`.

## 1. CI/CD and container security

[GitHub Actions](../.github/workflows/ci.yml) runs application tests, builds,
PostgreSQL integration tests, browser smoke tests, Terraform validation, Helm
linting, Prometheus configuration checks, and Trivy secret and infrastructure
scans. After verification, it builds gateway, dashboard, and worker images in a matrix. A separate publishing job requires all three image scans to pass.
Production npm audits gate high and critical dependency advisories, and Trivy
blocks publishing on fixable HIGH or CRITICAL image vulnerabilities. The
dashboard uses Next.js 15 and React 19 with a patched PostCSS override. Worker
dependency versions are pinned. Runtime images upgrade distribution packages
and remove build-only package managers after installing application dependencies.
Infrastructure misconfigurations are reported for review. Dependabot opens
updates for application dependencies, Dockerfiles, Terraform and Actions.

Successful pushes to `main` and `v*` tags publish three images to GHCR under
`ghcr.io/<owner>/<repository>/<service>`. Each image receives the full Git
commit SHA, with the release tag added for tag pushes. Pull requests build and
scan images without publishing. A blocked build or vulnerability gate must be
resolved before a tag becomes available. Private GHCR images require registry
credentials with package-read access.

To run an already-published version locally or on an EC2 host, set `IMAGE_TAG`
to a published SHA or version in `infra/.env`. Set `IMAGE_REGISTRY` if you use
a fork or private registry.

```bash
docker compose --env-file infra/.env -f infra/docker-compose.yml \
  -f infra/compose.images.yml pull
docker compose --env-file infra/.env -f infra/docker-compose.yml \
  -f infra/compose.images.yml up -d --no-build
```

For local source builds, use the base Compose file and `--build` as usual.

## 2. Observability with an existing Grafana

Start Cloud-Sentinel and its dedicated Prometheus collector from the repository
root. Use `sudo` with Docker commands if required by your installation.

```bash
docker compose --env-file infra/.env -f infra/docker-compose.yml \
  -f infra/compose.monitoring.yml up -d --build
```

The overlay runs Prometheus and enables gateway and worker telemetry. It uses
an existing Grafana instance for dashboard visualization. Prometheus defaults
to loopback on port 9090. For a Grafana server on another machine, set
`PROMETHEUS_BIND_ADDRESS` to a private address of the Cloud-Sentinel host and
`PROMETHEUS_WEB_CONFIG` to a private Prometheus web configuration containing
Basic authentication. The web configuration is mounted read-only. Restrict
access using your private network policy and use TLS or an encrypted overlay.
For example, a Tailscale-connected Grafana server can query the Cloud-Sentinel
host's Tailscale address on port 9090. Keep the authentication password in the
ignored local environment file and store only the bcrypt hash in the private
web configuration. The configured port can be overridden with
`PROMETHEUS_HOST_PORT`.

In your existing Grafana instance, add a dedicated Prometheus data source named
**Cloud-Sentinel Prometheus**, using the address and port configured above.
Enable Basic authentication when using the private web configuration, with user
`sentinel` and the configured datasource password. Save and test the data
source. Keep your existing default datasource selected for other dashboards.
Import [Cloud-Sentinel Operations](../infra/monitoring/grafana/dashboards/operations.json)
and select the new data source when Grafana prompts for it.

Alternatively, create a Grafana service account with permission to create and
update data sources and dashboards. Put the service-account token in the ignored
`infra/.env` as `GRAFANA_API_TOKEN` and set `GRAFANA_URL` to the existing Grafana
server URL. Set `PROMETHEUS_DATASOURCE_PASSWORD` to the password corresponding to
the Prometheus web configuration. Then run `python3 scripts/connect_homelab_grafana.py`.
The helper creates or updates only the dedicated Cloud-Sentinel integration and
tests Grafana's data-source connectivity. It leaves the default data source and
other dashboards alone. The helper uses Grafana's
[data-source HTTP API](https://grafana.com/docs/grafana/latest/developer-resources/api-reference/http-api/data_source/).

The dashboard displays request rate and errors, durable scan queue state,
oldest ready job, live workers, mean request and scan durations, heartbeat age
and database health. Prometheus resolves each worker through Docker DNS. Scale
workers with `--scale worker=2` on the same Compose command to observe multiple
targets without publishing each worker individually. The local deployment has
been verified with two healthy worker scrape targets and two live database
heartbeats. The PostgreSQL integration suite also kills a separate worker
process after a committed claim and verifies fenced recovery.

Use the same AWS credential setup described in [AWS](AWS.md) for real scans.
For an offline demo, create the owner in the dashboard and seed fictional
reports following [Demo data](DEMO.md). No AWS account is required for that
walkthrough.

Gateway metrics use fixed status labels and route patterns. Worker metrics use
attempt outcomes (`ok`, `error`, `stale`) and process-local counters; counters
reset when containers restart. Queue metrics are durable database gauges and
include all retained jobs, including demo jobs. `ok` means the worker
published a report, including partial reports. Prometheus alerts evaluate a
missing gateway, database, worker or prolonged queue delay. Alert state is
visible on the Prometheus Alerts page. The Grafana integration also supports
seven managed alert rules routed to an existing Grafana notification contact
point. Set `GRAFANA_ALERT_RECEIVER` to its name in `infra/.env` and run
`python3 scripts/configure_grafana_alerts.py`. The helper creates a dedicated
Cloud-Sentinel rule folder and checks each Prometheus query before creating or
updating the rules. It preserves the existing shared notification routing.
The optional AWS deployment also supports CloudWatch/SNS email delivery.

The worker listens internally on port 9101. Metrics contain no report content,
account IDs or credentials, and the application reverse proxy excludes
`/metrics`. Prometheus retains samples for 15 days. The Grafana server owns its
own data sources, dashboards and persistent storage.

Use the same Compose file set for `up`, `ps`, `logs` and `down` when managing
the combined stack.

## 3. AWS deployment with Terraform

The Terraform root provisions a dedicated VPC, subnet and internet route,
security group with no inbound rules, an encrypted EC2 root volume, IMDSv2,
SSM access, an instance IAM role, a CloudWatch log group and two alarms, and
an encrypted SNS topic. The EC2 host receives a public IP for outbound access;
application access is through an authenticated SSM port-forwarding session.
The IAM role can assume the existing `CloudSentinelScanRole*` pattern. Direct
scans using the instance role are available only with `enable_direct_scan=true`.
The host role is shared by the containers on this single host, so run trusted
images on it. The default Compose stack uses one PostgreSQL instance on an
encrypted root volume. Changes to the latest AMI lookup do not automatically replace the host. Back up data before explicitly replacing or destroying the host.

Install Terraform and AWS CLI v2, authenticate an AWS deployment profile, and
ensure you have permission to create the described resources. Validate the
configuration without creating resources.

```bash
terraform -chdir=infra/terraform init
terraform -chdir=infra/terraform fmt -check
terraform -chdir=infra/terraform validate
```

Review the plan and the expected charges first. The default `t3.medium`, root
volume, public IPv4, CloudWatch logs/alarms, KMS key and SNS delivery may incur
charges. Set an appropriate region and optional email in a local, ignored
`infra/terraform/terraform.tfvars` file as shown below. Terraform state is
local by default and may contain sensitive infrastructure metadata. Use an
access-controlled remote state backend for team deployments.

```hcl
region             = "us-east-1"
instance_type      = "t3.medium"
alert_email        = ""
enable_direct_scan = false
```

On an AWS Free Tier-restricted account, check eligible instance types and
their availability in the selected subnet's availability zone before applying.
Customer-managed KMS keys require a minimum seven-day deletion window. For
short-lived verification with no active or pending lab infrastructure, see
the [AWS lab verification record](AWS-LAB.md).

```bash
terraform -chdir=infra/terraform plan -out=sentinel.tfplan
terraform -chdir=infra/terraform apply sentinel.tfplan
terraform -chdir=infra/terraform output
```

If you configured an email, confirm the SNS subscription from your inbox.
The EC2 bootstrap installs Docker, Git and a checksum-verified [Docker Compose release](https://github.com/docker/compose/releases/tag/v2.39.4). After cloud-init completes,
open the SSM session using the `session_command` output. On the host, clone and configure the application.

```bash
sudo cloud-init status --wait
sudo git clone https://github.com/SwapnajXD/Cloud-Sentinel.git /opt/cloud-sentinel
cd /opt/cloud-sentinel
sudo cp infra/.env.example infra/.env
sudo chmod 600 infra/.env
sudoedit infra/.env
```

Set independent random `JWT_SECRET` and `POSTGRES_PASSWORD`, the deployment
region, the `IMAGE_TAG` of a verified published image, `TRUSTED_PRINCIPAL_ARN`
from `worker_principal_arn`, and `AWS_LOGS_GROUP` from `cloudwatch_log_group`.
Keep `BIND_ADDRESS=127.0.0.1`. Do not copy local `.aws.env` to the host when
using the instance role. Use the published-image and CloudWatch overlays.

```bash
sudo docker compose --env-file infra/.env -f infra/docker-compose.yml \
  -f infra/compose.images.yml -f infra/compose.cloudwatch.yml pull
sudo docker compose --env-file infra/.env -f infra/docker-compose.yml \
  -f infra/compose.images.yml -f infra/compose.cloudwatch.yml up -d --no-build
```

Alternatively, omit the published-image overlay and use `--build` from the
checked-out source. Run the `port_forward_command` Terraform output on your
local machine (AWS Session Manager plugin required), then open
`http://localhost:8080`. Connect an AWS scan account using the read-only
CloudFormation role and the Terraform worker principal ARN. With direct scan
permissions enabled, the worker identity can also scan its own account.

The CloudWatch overlay sends application logs to the pre-created group with
14-day retention. A metric filter counts structured `scan_failed` events and
an alarm sends SNS notifications on terminal scan failures; a second alarm
reports EC2 status-check failures and recoveries. Non-blocking log delivery
prioritizes application availability during CloudWatch interruptions and may
drop buffered messages. Scan task history remains in PostgreSQL. Log access
should be restricted because logs contain operational account and task metadata.

When you are finished with the lab, export and verify backups, review the
Terraform destroy plan, then run `terraform destroy` if you intend to remove
the paid resources. This deletes the EC2 volume and its local application data.

## 4. Kubernetes / Helm deployment

Use an existing cluster with a default dynamic PersistentVolume provisioner
(e.g., a local kind, minikube or managed cluster). The chart creates a
PostgreSQL StatefulSet and PVC, Redis, gateway, worker, dashboard and NGINX
Deployments, and internal Services. Redis wakeups are disposable. The chart
supports multiple worker replicas, resource requests/limits, probe-based
readiness, restart policies and opt-in AWS worker credentials. It uses the
existing shared SQL migrations and job leases. It does not create a cluster.

First create the namespace and an existing Secret from a private temporary file.

```bash
kubectl create namespace cloud-sentinel
secret_file=$(mktemp)
chmod 600 "$secret_file"
{
  printf 'JWT_SECRET=%s\n' "$(openssl rand -hex 32)"
  printf 'POSTGRES_PASSWORD=%s\n' "$(openssl rand -hex 32)"
} > "$secret_file"
kubectl -n cloud-sentinel create secret generic sentinel-secrets \
  --from-env-file="$secret_file"
rm -f "$secret_file"
```

Set `IMAGE_TAG` in your shell to a verified image tag. If testing on a local cluster before CI publishes, build
all three images with the matching repository/tag and load them into the
cluster using your Kubernetes distribution's image-loading mechanism.

```bash
helm upgrade --install sentinel infra/helm/cloud-sentinel \
  --namespace cloud-sentinel \
  --set existingSecret=sentinel-secrets \
  --set-string image.tag="$IMAGE_TAG"
kubectl -n cloud-sentinel get pods,pvc
kubectl -n cloud-sentinel port-forward service/sentinel-proxy 8080:8080
```

Open `http://localhost:8080`, register the owner and optionally seed fictional
reports.

```bash
kubectl -n cloud-sentinel exec deployment/sentinel-worker -- python demo_data.py --seed
```

For actual AWS scanning, configure a worker-only service account with workload
identity and set `workerServiceAccount` to its name. Alternatively, supply an
existing worker-only Secret with AWS credential environment variables via
`awsCredentialsSecret`. Temporary credentials in a Secret require rotation and
worker restart. Other application containers do not receive that Secret.
For private image repositories, set `imagePullSecrets` to the appropriate
registry Secret. The chart uses internal Services and assumes a trusted cluster
network. Configure network policies and TLS before broader access.

Scale workers without redeploying the database.

```bash
helm upgrade sentinel infra/helm/cloud-sentinel --namespace cloud-sentinel \
  --reuse-values --set replicas.worker=2
```

Inspect telemetry via port-forward to the gateway Service or a worker Pod on
ports 3000 and 9101 respectively, or configure your cluster's Prometheus to
scrape those pod endpoints. The chart does not install a cluster-wide monitoring
operator. To uninstall the application, use `helm uninstall sentinel -n
cloud-sentinel`; the PostgreSQL PVC is retained by default. Back it up before
intentionally removing the storage or namespace.

## 5. Backup and recovery

Run the backup from the repository root with a running Compose database and
sufficient Docker permissions. Pass the archive path printed by the first
command to the verification script.

```bash
./scripts/backup_database.sh
./scripts/verify_database_backup.sh "backups/cloud-sentinel-YYYYMMDDTHHMMSSZ-XXXXXX.dump"
```

The scripts honor `COMPOSE_PROJECT_NAME` and an optional `SENTINEL_COMPOSE_ENV_FILE` for a dedicated test project. By default they use the base deployment and `infra/.env`.

The backup uses `pg_dump` custom format, writes a private archive (`0600`), and
checks its table of contents. The verification script restores it into a newly
created scratch database, checks migrations and reports, then drops that scratch
database. The active database is unaffected. Store backups off-host in private,
encrypted storage and apply a retention policy appropriate for your environment.
The archives include application data and password hashes; they must be protected.

For scheduled backups on the Terraform host, install the supplied service and
timer (these paths assume the repository lives at `/opt/cloud-sentinel`).

```bash
sudo install -m 0644 infra/backup/cloud-sentinel-backup.service /etc/systemd/system/
sudo install -m 0644 infra/backup/cloud-sentinel-backup.timer /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now cloud-sentinel-backup.timer
sudo systemctl start cloud-sentinel-backup.service
sudo systemctl list-timers cloud-sentinel-backup.timer
```

The timer writes daily archives to `/var/backups/cloud-sentinel`. Move verified
copies off the EC2 root volume. Automated deletion is omitted so you can choose
retention after setting up off-host backups.

For disaster recovery, provision a fresh installation with an empty cloud_sentinel
PostgreSQL database and start only its `db` service. Restore the verified archive
before running gateway or worker migrations.

```bash
docker compose --env-file infra/.env -f infra/docker-compose.yml up -d db
docker compose --env-file infra/.env -f infra/docker-compose.yml exec -T db \
  pg_restore -U postgres --exit-on-error --no-owner -d cloud_sentinel < backup.dump
```

Wait for the database to be healthy before restoring. Restore into an empty
database; use the scratch verification command for an existing installation.
Start the full application after restoration. Keep the original archive until
you have checked the restored owner, reports, schedules and connection metadata.
Worker AWS credentials and runtime configuration must be supplied separately.

## Internship demonstration

1. Explain how PostgreSQL stores scan jobs and renewable leases while Redis
   reduces dispatch latency.
2. Show the CI jobs for tests, infrastructure validation and image security.
   After a successful publish, show the three images tagged with the commit SHA.
3. Run the local monitoring stack, seed fictional reports, and use Grafana to
   inspect durable queue states and gateway requests. Scale the worker service
   and observe the live-worker metric.
4. Create and verify a PostgreSQL backup. Explain how the scratch restore avoids
   modifying the active application database.
5. Show `terraform validate`, `helm lint`, the live homelab deployment, and
   the [AWS lab verification record](AWS-LAB.md). Explain the EC2 SSM access,
   CloudWatch-to-SNS alarm action, and Terraform teardown. An AWS lab can be
   recreated in an authorized account if a live cloud demonstration is needed.

The local Compose demonstration and configuration validation are sufficient to
walk through the architecture without incurring AWS infrastructure charges.
