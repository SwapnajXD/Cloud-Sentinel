#!/bin/bash
set -euo pipefail
dnf install -y docker git
systemctl enable --now docker
install -d -m 0755 /usr/local/lib/docker/cli-plugins
compose_tmp=$(mktemp)
trap 'rm -f -- "$compose_tmp"' EXIT
curl -fsSL --retry 3 https://github.com/docker/compose/releases/download/v2.39.4/docker-compose-linux-x86_64 -o "$compose_tmp"
# Published release digest: https://github.com/docker/compose/releases/expanded_assets/v2.39.4
printf '%s  %s\n' 7af95166a730b87e172d4fc9aefea8725d3c6c7327d59149267b452114ddb7d4 "$compose_tmp" | sha256sum -c -
install -m 0755 "$compose_tmp" /usr/local/lib/docker/cli-plugins/docker-compose
install -d -m 0700 /opt/cloud-sentinel
systemctl enable --now amazon-ssm-agent
