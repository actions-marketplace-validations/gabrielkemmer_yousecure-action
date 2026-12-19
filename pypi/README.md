# Host You Secure Official CLI (`yousecure-cli`)

Manage your Host You Secure infrastructure in Brazil (VPS Metrics, 1-Click Snapshots, Cloud Firewall, Managed DBaaS, Private VPC, and S3 IAM sub-keys) from the terminal or CI/CD pipelines.

## Installation

```bash
pip install yousecure-cli
# or without installing:
uvx yousecure-cli --help
```

## Quick Start

```bash
yousecure login --token ysk_cloud_YOUR_TOKEN
yousecure whoami
yousecure vps metrics --json
```

Full documentation: https://yousecure.io/docs/cli
