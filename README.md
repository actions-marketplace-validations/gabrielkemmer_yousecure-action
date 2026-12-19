# Host You Secure GitHub Action

Automate **Host You Secure** Cloud operations directly from GitHub Actions: take 1-click KVM snapshots before every production deploy, trigger DBaaS backups, update Cloud Firewall rules, or inspect VPS metrics.

Documentation: https://yousecure.io/docs/cli

## Example: Automatic Pre-Deploy Snapshot

```yaml
name: Deploy with Pre-Deploy Snapshot
on:
  push:
    branches: [main]

jobs:
  deploy:
    runs-on: ubuntu-latest
    steps:
      - name: Take 1-Click KVM Snapshot on Host You Secure
        uses: gabrielkemmer/yousecure-action@v1
        with:
          token: ${{ secrets.YOUSECURES_TOKEN }}
          command: 'snapshots create --label "pre-deploy-${{ github.sha }}" --json'
```

## Container Image (GHCR & Docker)

```bash
docker run --rm -e YOUSECURES_TOKEN=ysk_cloud_... ghcr.io/gabrielkemmer/yousecure-action:latest whoami
```
