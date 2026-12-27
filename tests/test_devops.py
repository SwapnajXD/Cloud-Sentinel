"""Regression checks for permission parity and worker telemetry."""
import json
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'worker'))
from services import metrics


class DevOpsTests(unittest.TestCase):
    def test_scan_permissions_match_cloudformation(self):
        template = (ROOT / 'infra/cloudformation/cloud-sentinel-scan-role.yaml').read_text()
        actions = set(re.findall(r'^\s+- ((?:s3|ec2|iam|sts|rds|lambda):\w+)\s*$', template, re.M))
        terraform_actions = set(json.loads((ROOT / 'infra/terraform/scan-actions.json').read_text()))
        self.assertEqual(actions, terraform_actions)
        self.assertTrue({'s3:GetBucketLocation', 's3:GetAccountPublicAccessBlock',
                         's3:GetBucketPublicAccessBlock', 's3:GetBucketPolicyStatus',
                         'iam:GetLoginProfile'} <= actions)

    def test_worker_metrics_track_attempts_without_resource_labels(self):
        with metrics._lock:
            before = metrics._results['error']
        metrics.observe_attempt('error', 1.25)
        output = metrics.render_metrics()
        self.assertIn(f'sentinel_worker_scan_attempts_total{{outcome="error"}} {before + 1}', output)
        self.assertIn('sentinel_worker_scan_duration_seconds_sum ', output)
        self.assertIn('sentinel_worker_heartbeat_age_seconds ', output)


if __name__ == '__main__':
    unittest.main()
