from scans.common import check, guarded, inventory

def list_running_ec2_instances(ec2_client):
    response = {"Reservations": inventory(ec2_client, "describe_instances", "Reservations", Filters=[{"Name": "instance-state-name", "Values": ["running"]}])}

    instances = []

    for reservation in response.get("Reservations", []):
        for instance in reservation.get("Instances", []):
            instances.append({
                "instance_id": instance.get("InstanceId"),
                "state": instance.get("State", {}).get("Name"),
                "type": instance.get("InstanceType"),
                "public_ip": instance.get("PublicIpAddress"),
                "security_groups": [
                    sg.get("GroupId") for sg in instance.get("SecurityGroups", [])
                ],
            })

    return instances


# Ports that are almost never safe to expose to the entire internet.
RISKY_PORTS = {
    21: "FTP",
    22: "SSH",
    23: "Telnet",
    445: "SMB",
    1433: "MSSQL",
    3306: "MySQL",
    3389: "RDP",
    5432: "PostgreSQL",
    5900: "VNC",
    6379: "Redis",
    9200: "Elasticsearch",
    11211: "Memcached",
    27017: "MongoDB",
}

# Ports where public exposure is often intentional (a public web server) -
# still worth surfacing, but not alarming by default.
WEB_PORTS = {80, 443}

WORLD_CIDRS = {"0.0.0.0/0", "::/0"}


def _open_to_world_cidrs(perm):
    """Return the world-open CIDRs (v4/v6) referenced by this permission."""
    cidrs = []
    for r in perm.get("IpRanges", []):
        if r.get("CidrIp") in WORLD_CIDRS:
            cidrs.append(r["CidrIp"])
    for r in perm.get("Ipv6Ranges", []):
        if r.get("CidrIpv6") in WORLD_CIDRS:
            cidrs.append(r["CidrIpv6"])
    return cidrs


def _classify_permission(perm):
    """Decide severity + title + description for one open permission.
    Returns (severity, title, description) or None if nothing risky."""
    protocol = perm.get("IpProtocol")
    from_port = perm.get("FromPort")
    to_port = perm.get("ToPort")

    # Only the explicit all-protocol value represents every protocol.
    if protocol == "-1":
        return (
            "critical",
            "All ports and protocols allowed from the internet",
            "This security group allows every port and protocol from anywhere on the internet. This check does not verify end-to-end network reachability.",
        )

    if protocol not in ('tcp', '6', 'udp', '17') or from_port is None or to_port is None:
        return (
            'medium',
            f'Protocol {protocol} ingress allowed from the internet',
            f'This security group allows inbound traffic for protocol {protocol} from anywhere. End-to-end reachability was not tested.',
        )

    is_tcp = protocol in ('tcp', '6')
    matched_risky = sorted(p for p in RISKY_PORTS if is_tcp and from_port <= p <= to_port)
    if matched_risky:
        services = ", ".join(f"{RISKY_PORTS[p]} ({p})" for p in matched_risky)
        return (
            "critical",
            f"Sensitive service ingress allowed: {services}",
            f"This security group allows inbound traffic for {services} from anywhere on the internet. This check does not verify end-to-end network reachability.",
        )

    port_span = to_port - from_port
    if port_span >= 1000:
        return (
            "medium",
            f"Wide port range open: {from_port}-{to_port}",
            f"This security group allows inbound ports {from_port}-{to_port} from anywhere on the internet - unusually broad for a single rule. End-to-end reachability was not tested.",
        )

    matched_web = sorted(p for p in WEB_PORTS if is_tcp and from_port <= p <= to_port)
    if matched_web and from_port == to_port:
        return (
            "low",
            f"Web port {from_port} ingress allowed from the internet",
            f"This security group allows inbound port {from_port} from anywhere. This may be expected for a public web server; confirm that it is intentional. End-to-end reachability was not tested.",
        )

    if from_port == to_port:
        return (
            "medium",
            f"Port {from_port} ingress allowed from the internet",
            f"This security group allows inbound port {from_port} ({protocol}) from anywhere on the internet. End-to-end reachability was not tested.",
        )

    return (
        "medium",
        f"Ports {from_port}-{to_port} ingress allowed from the internet",
        f"This security group allows inbound ports {from_port}-{to_port} ({protocol}) from anywhere on the internet. End-to-end reachability was not tested.",
    )


def check_open_security_groups(ec2_client):
    """Assess world-open ingress rules and record passing groups when absent.

    Severity and descriptions reflect the actual exposed ports. Public web
    ingress may be intentional; SSH and other administrative ports are riskier.
    """
    findings = []

    response = {"SecurityGroups": inventory(ec2_client, "describe_security_groups", "SecurityGroups")}

    for sg in response.get("SecurityGroups", []):
        group_findings = []
        for perm in sg.get("IpPermissions", []):
            world_cidrs = _open_to_world_cidrs(perm)
            if not world_cidrs:
                continue

            classification = _classify_permission(perm)
            if not classification:
                continue

            severity, title, description = classification
            group_findings.append({
                "type": "SecurityGroupOpen",
                "rule": {"protocol": perm.get("IpProtocol"), "from_port": perm.get("FromPort"), "to_port": perm.get("ToPort"), "cidrs": sorted(world_cidrs)},
                "resource": sg.get("GroupId"),
                "severity": severity,
                "title": title,
                "details": f"{description} (open to {', '.join(world_cidrs)})",
            })
        findings.extend(group_findings)
        if not group_findings:
            findings.append({
                "type": "SecurityGroupRestricted",
                "resource": sg.get("GroupId"),
                "severity": "good",
                "title": "No world-open security group ingress",
                "details": "No ingress rule allows 0.0.0.0/0 or ::/0. Other network exposure is outside this check.",
            })

    return findings


def scan(clients, region):
    ec2 = clients['ec2']
    def instances():
        return [check('EC2Instance', 'EC2', instance['instance_id'], 'SKIPPED', 'Running instance inventory',
                              f"Type: {instance['type']}. Inventory only; running an instance is not itself a security failure.",
                              region=region, security_groups=instance['security_groups'], public_ip=instance['public_ip'])
                for instance in list_running_ec2_instances(ec2)]
    def groups():
        findings = []
        for f in check_open_security_groups(ec2):
            if f['type'] == 'SecurityGroupRestricted':
                findings.append(check(f['type'], 'EC2', f['resource'], 'PASS', f['title'], f['details'], region=region))
            else:
                findings.append(check(f['type'], 'EC2', f['resource'], 'FAIL', f['title'], f['details'],
                                      'Restrict ingress to trusted networks; review intended public services.', severity=f['severity'],
                                      region=region, identity=f['rule'], rule=f['rule']))
        return findings
    return (guarded('EC2InstanceInventory', 'EC2', 'instances', region, instances)
            + guarded('SecurityGroupInventory', 'EC2', 'security groups', region, groups))
