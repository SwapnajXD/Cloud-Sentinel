# AWS deployment verification

On December 28, 2026, Cloud-Sentinel v0.3.0 was deployed to a temporary AWS
EC2 instance in `us-east-1`, verified through AWS Systems Manager Run Command,
and removed with Terraform. This record contains the observed results with
account identifiers and infrastructure IDs omitted.

## Lab configuration

- Amazon Linux 2023 on a Free Tier-eligible `c7i-flex.large` in `us-east-1a`.
- Dedicated VPC, subnet, internet gateway, route table and security group.
- Encrypted 30 GiB gp3 root volume, required IMDSv2 tokens, no inbound security
  group rules and outbound HTTPS.
- Instance IAM role for SSM and application logging. No direct AWS inventory
  scans were enabled, and no personal AWS keys were copied to the host.
- Three previously scanned GHCR images tagged `v0.3.0`, plus PostgreSQL, Redis
  and NGINX, deployed with the Compose image and CloudWatch overlays.
- CloudWatch application logs, two alarms and a dedicated SNS topic with zero
  subscribers. SNS encryption was disabled for this temporary lab to avoid a
  customer-managed KMS key's mandatory pending-deletion window.

The normal Terraform configuration retains SNS encryption. The temporary
deployment used a separate copy of the Terraform root and this local
`lab_override.tf` to accommodate the account's instance availability and
immediate cleanup requirement:

```hcl
resource "aws_kms_key" "alerts" {
  count = 0
}

resource "aws_sns_topic" "alerts" {
  kms_master_key_id = null
}

resource "aws_subnet" "sentinel" {
  availability_zone = "us-east-1a"
}
```

The lab set `name=cloud-sentinel-lab` and `instance_type=c7i-flex.large`.
Recheck eligible instance types and availability before recreating it. The
[AWS KMS deletion documentation](https://docs.aws.amazon.com/kms/latest/developerguide/deleting-keys.html)
explains the mandatory seven-day minimum waiting period.

## Observed results

| Verification | Result |
| --- | --- |
| Terraform state | 19 managed resources created |
| SSM managed instance | Online, Amazon Linux |
| EC2 disk | Encrypted, 30 GiB gp3 |
| Network | No inbound security-group rules |
| Container runtime | Docker Compose v2.39.4 |
| Application containers | All six healthy |
| Gateway readiness | HTTP 200, `{"status":"ready"}` |
| Gateway health | PostgreSQL, Redis and worker all `ok` |
| Dashboard login | HTTP 200 |
| Setup endpoint | Single-user registration available |
| CloudWatch | Received gateway, dashboard and worker log events |
| SNS | CloudWatch successfully executed the alarm action to the dedicated topic |

The SNS check used a synthetic alarm-state change, with no subscribers and
no customer scan. The deployment also surfaced two SNS topic-policy defects
that were corrected in Terraform: unsupported wildcard topic actions and
missing unique statement IDs.

## AWS evidence screenshots

The following images were captured from rendered, redacted AWS CLI records
recovered after teardown. CloudTrail, SSM Run Command and CloudWatch history
preserved the original deployment events. The cleanup checks were queried
again directly from the AWS APIs. See the [sanitized data](aws-lab-evidence.json)
for the values used in these images.

![AWS CloudTrail launch and termination events with encrypted disk and IMDSv2](screenshots/aws-ec2-lifecycle.png)

![Historical SSM Run Command output showing six healthy containers and successful HTTP checks](screenshots/aws-ssm-verification.png)

![Successful CloudWatch SNS alarm action and post-teardown AWS resource checks](screenshots/aws-cloudwatch-cleanup.png)

## Cleanup

The saved destroy plan contained zero additions, zero changes and 19
deletions. Terraform reported:

```text
Apply complete! Resources: 0 added, 0 changed, 19 destroyed.
```

Independent AWS API checks then confirmed the following:

- EC2 terminated and its EBS root volume deleted.
- Lab VPC, subnet, internet gateway, route table and security group deleted.
- IAM role and instance profile deleted.
- SNS topic, CloudWatch log group and both alarms deleted.
- No live SSM managed instance and zero remaining managed resources in
  the lab Terraform state.

The lab created no customer-managed KMS key. AWS may retain historical API
and terminated-instance records, and charges incurred while the lab ran may
appear later in billing. There is no running lab infrastructure to maintain.

## Demonstrating the project without AWS resources

1. Open the [v0.3.0 release](https://github.com/SwapnajXD/Cloud-Sentinel/releases/tag/v0.3.0)
   and [successful release pipeline](https://github.com/SwapnajXD/Cloud-Sentinel/actions/runs/52325999808).
   Explain tests, infrastructure validation, vulnerability scans and gated image publishing.
2. Show the local dashboard with the [fictional demo reports](DEMO.md), then
   open Grafana and explain worker health, queue depth and gateway metrics.
3. Show a live Kubernetes deployment using `helm list`, `kubectl get pods`,
   and `kubectl get pvc`. Explain how readiness probes and a persistent
   PostgreSQL volume help keep the service available.
4. Walk through `infra/terraform/main.tf`, describe SSM access and the
   CloudWatch-to-SNS path, then show the verification and teardown evidence
   above. No AWS account access is required for this walkthrough.
