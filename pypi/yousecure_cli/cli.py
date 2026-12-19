#!/usr/bin/env python3
"""Official Host You Secure CLI (`yousecure`).

Zero external dependencies (Python 3 stdlib only).
Docs: https://yousecure.io/docs/cli
"""

from __future__ import annotations

import argparse
import json
import os
import stat
import sys
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any, Dict, Optional


DEFAULT_BASE_URL = os.environ.get("YOUSECURES_API_URL", "https://yousecure.io").rstrip("/")
CONFIG_DIR = Path.home() / ".config" / "yousecure"
CONFIG_FILE = CONFIG_DIR / "credentials.json"


def _load_config() -> Dict[str, Any]:
    if CONFIG_FILE.is_file():
        try:
            return json.loads(CONFIG_FILE.read_text(encoding="utf-8"))
        except Exception:
            return {}
    return {}


def _save_config(cfg: Dict[str, Any]) -> None:
    CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    CONFIG_FILE.write_text(json.dumps(cfg, indent=2), encoding="utf-8")
    try:
        os.chmod(CONFIG_FILE, stat.S_IRUSR | stat.S_IWUSR)
    except Exception:
        pass


def _get_token(cli_token: Optional[str] = None) -> str:
    if cli_token:
        return cli_token.strip()
    env_tok = os.environ.get("YOUSECURES_TOKEN") or os.environ.get("YOUSECURES_API_TOKEN") or ""
    if env_tok.strip():
        return env_tok.strip()
    cfg = _load_config()
    tok = str(cfg.get("token") or "").strip()
    if not tok:
        sys.stderr.write(
            "Erro: nenhum token configurado.\n"
            "Execute: yousecure login --token ysk_cloud_...\n"
            "Gere seu token em: https://yousecure.io/dashboard (aba API & CLI)\n"
        )
        sys.exit(2)
    return tok


def _get_base_url(cli_url: Optional[str] = None) -> str:
    if cli_url:
        return cli_url.rstrip("/")
    cfg = _load_config()
    return str(cfg.get("base_url") or DEFAULT_BASE_URL).rstrip("/")


def _api_request(
    method: str,
    path: str,
    *,
    payload: Optional[Dict[str, Any]] = None,
    token: Optional[str] = None,
    base_url: Optional[str] = None,
) -> Dict[str, Any]:
    tok = _get_token(token)
    url = _get_base_url(base_url) + path
    body = json.dumps(payload).encode("utf-8") if payload is not None else None
    headers = {
        "Authorization": f"Bearer {tok}",
        "Accept": "application/json",
        "User-Agent": "yousecure-cli/1.0.0",
    }
    if body is not None:
        headers["Content-Type"] = "application/json"

    req = urllib.request.Request(url, data=body, headers=headers, method=method.upper())
    try:
        with urllib.request.urlopen(req, timeout=90) as resp:
            raw = resp.read().decode("utf-8")
            return json.loads(raw) if raw.strip() else {}
    except urllib.error.HTTPError as exc:
        raw_err = exc.read().decode("utf-8", errors="replace")
        try:
            err_obj = json.loads(raw_err)
            msg = err_obj.get("error") or raw_err
        except Exception:
            msg = raw_err
        sys.stderr.write(f"Erro HTTP {exc.code}: {msg}\n")
        sys.exit(1)
    except urllib.error.URLError as exc:
        sys.stderr.write(f"Erro de conexão com {url}: {exc.reason}\n")
        sys.exit(1)


def _emit(data: Any, as_json: bool, formatter=None) -> None:
    if as_json or formatter is None:
        print(json.dumps(data, indent=2, ensure_ascii=False))
    else:
        formatter(data)


def cmd_login(args: argparse.Namespace) -> None:
    token = (args.token or "").strip()
    if not token:
        token = input("Cole seu Token Cloud API (ysk_cloud_...): ").strip()
    if not token.startswith("ysk_cloud_"):
        sys.stderr.write("Token inválido. O token deve começar com 'ysk_cloud_'.\n")
        sys.exit(2)
    base_url = (args.url or DEFAULT_BASE_URL).rstrip("/")
    me = _api_request("GET", "/api/v1/cloud/me", token=token, base_url=base_url)
    _save_config({"token": token, "base_url": base_url})
    if args.json:
        print(json.dumps({"authenticated": True, "account": me}, indent=2, ensure_ascii=False))
    else:
        print(f"Autenticado com sucesso em {base_url}!")
        print(f"  Conta:  {me.get('domain')} ({me.get('email')})")
        print(f"  Plano:  {me.get('plan')} | Status: {me.get('status')}")
        print(f"  Perfil: {me.get('token_role')} ({me.get('token_label')})")


def cmd_whoami(args: argparse.Namespace) -> None:
    data = _api_request("GET", "/api/v1/cloud/me", token=args.token, base_url=args.url)
    def fmt(d):
        print(f"Conta:   {d.get('domain')} ({d.get('email')})")
        print(f"Plano:   {d.get('plan')} | Status: {d.get('status')}")
        print(f"VPS IP:  {d.get('ip') or '-'} ({d.get('os')})")
        print(f"S3:      {'Ativo' if d.get('s3_active') else 'Inativo'}")
        print(f"Token:   {d.get('token_label')} (perfil: {d.get('token_role')})")
    _emit(data, args.json, fmt)


def cmd_vps_metrics(args: argparse.Namespace) -> None:
    data = _api_request("GET", "/api/v1/cloud/vps/metrics", token=args.token, base_url=args.url)
    def fmt(d):
        print(f"VM:      {d.get('vm_name')} ({d.get('state')}) no hypervisor {d.get('hypervisor')}")
        print(f"CPU:     {d.get('cpu_pct')}% ({d.get('vcpus')} vCPUs)")
        print(f"RAM:     {d.get('ram_used_mb')} / {d.get('ram_total_mb')} MB ({d.get('ram_pct')}%)")
        print(f"Disco:   {d.get('disk_used_gb')} / {d.get('disk_total_gb')} GB ({d.get('disk_pct')}%)")
        print(f"Rede:    RX {d.get('net_rx_gb')} GB | TX {d.get('net_tx_gb')} GB")
    _emit(data, args.json, fmt)


def cmd_snapshots(args: argparse.Namespace) -> None:
    if args.action == "list":
        data = _api_request("GET", "/api/v1/cloud/snapshots", token=args.token, base_url=args.url)
        def fmt(d):
            snaps = d.get("snapshots") or []
            if not snaps:
                print("Nenhum snapshot encontrado.")
                return
            for s in snaps:
                print(f"- {s.get('snapshot_id')} | {s.get('label')} | {s.get('size_gb')} GB | {s.get('created_at')}")
        _emit(data, args.json, fmt)
    elif args.action == "create":
        data = _api_request("POST", "/api/v1/cloud/snapshots", payload={"label": args.label or ""}, token=args.token, base_url=args.url)
        _emit(data, args.json)
    elif args.action == "restore":
        data = _api_request("POST", f"/api/v1/cloud/snapshots/{args.snapshot_id}/restore", payload={"confirm": True}, token=args.token, base_url=args.url)
        _emit(data, args.json)
    elif args.action == "delete":
        data = _api_request("DELETE", f"/api/v1/cloud/snapshots/{args.snapshot_id}", token=args.token, base_url=args.url)
        _emit(data, args.json)


def cmd_firewall(args: argparse.Namespace) -> None:
    if args.action == "list":
        data = _api_request("GET", "/api/v1/cloud/firewall/rules", token=args.token, base_url=args.url)
        def fmt(d):
            rules = d.get("rules") or []
            if not rules:
                print("Nenhuma regra de firewall configurada (tráfego padrão liberado).")
                return
            for r in rules:
                print(f"- {r.get('rule_id')} | {r.get('action')} {r.get('proto')}/{r.get('port')} de {r.get('source_cidr')} ({r.get('comment') or '-'})")
        _emit(data, args.json, fmt)
    elif args.action == "add":
        payload = {
            "proto": args.proto,
            "port": args.port,
            "source_cidr": args.source,
            "action": args.rule_action,
            "comment": args.comment or "",
        }
        data = _api_request("POST", "/api/v1/cloud/firewall/rules", payload=payload, token=args.token, base_url=args.url)
        _emit(data, args.json)
    elif args.action == "delete":
        data = _api_request("DELETE", f"/api/v1/cloud/firewall/rules/{args.rule_id}", token=args.token, base_url=args.url)
        _emit(data, args.json)
    elif args.action == "reset":
        data = _api_request("POST", "/api/v1/cloud/firewall/reset", payload={}, token=args.token, base_url=args.url)
        _emit(data, args.json)


def cmd_db(args: argparse.Namespace) -> None:
    if args.action == "list":
        data = _api_request("GET", "/api/v1/cloud/dbaas", token=args.token, base_url=args.url)
        def fmt(d):
            dbs = d.get("databases") or []
            if not dbs:
                print("Nenhum banco gerenciado (DBaaS) ativo.")
                return
            for b in dbs:
                print(f"- {b.get('db_id')} | {b.get('name')} ({b.get('engine_label')} / {b.get('plan')}) | {b.get('host')}:{b.get('port')}")
        _emit(data, args.json, fmt)
    elif args.action == "create":
        payload = {
            "name": args.name,
            "engine": args.engine,
            "plan": args.plan,
            "trusted_sources": [x.strip() for x in (args.trusted_sources or "").split(",") if x.strip()],
        }
        data = _api_request("POST", "/api/v1/cloud/dbaas", payload=payload, token=args.token, base_url=args.url)
        _emit(data, args.json)
    elif args.action == "backup":
        data = _api_request("POST", f"/api/v1/cloud/dbaas/{args.db_id}/backup", payload={}, token=args.token, base_url=args.url)
        _emit(data, args.json)
    elif args.action == "delete":
        data = _api_request("DELETE", f"/api/v1/cloud/dbaas/{args.db_id}", token=args.token, base_url=args.url)
        _emit(data, args.json)


def cmd_vpc(args: argparse.Namespace) -> None:
    if args.action == "list":
        data = _api_request("GET", "/api/v1/cloud/vpc", token=args.token, base_url=args.url)
        def fmt(d):
            vpcs = d.get("vpcs") or []
            if not vpcs:
                print("Nenhuma VPC privada configurada.")
                return
            for v in vpcs:
                members = ", ".join(f"{m['domain']}({m['private_ip']})" for m in (v.get("members") or [])) or "vazia"
                print(f"- {v.get('vpc_id')} | {v.get('name')} | {v.get('cidr')} | Membros: {members}")
        _emit(data, args.json, fmt)
    elif args.action == "create":
        data = _api_request("POST", "/api/v1/cloud/vpc", payload={"name": args.name}, token=args.token, base_url=args.url)
        _emit(data, args.json)
    elif args.action == "attach":
        data = _api_request("POST", f"/api/v1/cloud/vpc/{args.vpc_id}/attach", payload={"vm_domain": args.vm_domain}, token=args.token, base_url=args.url)
        _emit(data, args.json)
    elif args.action == "detach":
        data = _api_request("POST", f"/api/v1/cloud/vpc/{args.vpc_id}/detach", payload={"vm_domain": args.vm_domain}, token=args.token, base_url=args.url)
        _emit(data, args.json)
    elif args.action == "delete":
        data = _api_request("DELETE", f"/api/v1/cloud/vpc/{args.vpc_id}", token=args.token, base_url=args.url)
        _emit(data, args.json)


def cmd_s3_iam(args: argparse.Namespace) -> None:
    if args.action == "list":
        data = _api_request("GET", "/api/v1/cloud/s3/iam", token=args.token, base_url=args.url)
        def fmt(d):
            keys = d.get("keys") or []
            if not keys:
                print("Nenhuma sub-chave IAM S3 cadastrada.")
                return
            for k in keys:
                print(f"- {k.get('key_id')} | {k.get('label')} | {k.get('role')} | {k.get('access_key')}")
        _emit(data, args.json, fmt)
    elif args.action == "create":
        data = _api_request("POST", "/api/v1/cloud/s3/iam", payload={"label": args.label, "role": args.role}, token=args.token, base_url=args.url)
        _emit(data, args.json)
    elif args.action == "revoke":
        data = _api_request("DELETE", f"/api/v1/cloud/s3/iam/{args.key_id}", token=args.token, base_url=args.url)
        _emit(data, args.json)


def cmd_team(args: argparse.Namespace) -> None:
    data = _api_request("GET", "/api/v1/cloud/team", token=args.token, base_url=args.url)
    def fmt(d):
        members = d.get("members") or []
        if not members:
            print("Nenhum membro adicional na equipe.")
            return
        for m in members:
            print(f"- {m.get('member_id')} | {m.get('name')} <{m.get('email')}> | {m.get('role')}")
    _emit(data, args.json, fmt)


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="yousecure",
        description="CLI oficial da Host You Secure (VPS, Snapshots, Firewall, DBaaS, VPC e S3 IAM).",
    )
    p.add_argument("--json", action="store_true", help="Retorna saída JSON pura (ideal para CI/CD e agentes)")
    p.add_argument("--token", help="Sobrescreve o token Bearer (padrão: YOUSECURES_TOKEN ou ~/.config/yousecure/credentials.json)")
    p.add_argument("--url", help="URL base da API (padrão: https://yousecure.io)")
    sub = p.add_subparsers(dest="command", required=True)

    # login
    p_login = sub.add_parser("login", help="Autentica a CLI com um token ysk_cloud_...")
    p_login.add_argument("--token", dest="token", help="Token Cloud API")
    p_login.set_defaults(func=cmd_login)

    # whoami
    p_who = sub.add_parser("whoami", help="Exibe dados da conta autenticada")
    p_who.set_defaults(func=cmd_whoami)

    # vps
    p_vps = sub.add_parser("vps", help="Operações da VPS")
    vps_sub = p_vps.add_subparsers(dest="vps_cmd", required=True)
    p_vps_m = vps_sub.add_parser("metrics", help="Métricas em tempo real da VPS (CPU, RAM, Disco, Rede)")
    p_vps_m.set_defaults(func=cmd_vps_metrics)

    # snapshots
    p_snap = sub.add_parser("snapshots", help="Gerenciar snapshots KVM 1-clique")
    snap_sub = p_snap.add_subparsers(dest="action", required=True)
    snap_sub.add_parser("list", help="Lista snapshots").set_defaults(func=cmd_snapshots)
    p_sc = snap_sub.add_parser("create", help="Cria um novo snapshot")
    p_sc.add_argument("--label", default="", help="Rótulo do snapshot")
    p_sc.set_defaults(func=cmd_snapshots)
    p_sr = snap_sub.add_parser("restore", help="Restaura um snapshot")
    p_sr.add_argument("snapshot_id", help="ID do snapshot")
    p_sr.set_defaults(func=cmd_snapshots)
    p_sd = snap_sub.add_parser("delete", help="Remove um snapshot")
    p_sd.add_argument("snapshot_id", help="ID do snapshot")
    p_sd.set_defaults(func=cmd_snapshots)

    # firewall
    p_fw = sub.add_parser("firewall", help="Gerenciar regras do Cloud Firewall de borda")
    fw_sub = p_fw.add_subparsers(dest="action", required=True)
    fw_sub.add_parser("list", help="Lista regras ativas").set_defaults(func=cmd_firewall)
    p_fa = fw_sub.add_parser("add", help="Adiciona uma regra")
    p_fa.add_argument("--proto", default="tcp", choices=["tcp", "udp", "icmp"])
    p_fa.add_argument("--port", required=True, help="Porta ou faixa (ex.: 443 ou 8000:8080)")
    p_fa.add_argument("--source", default="0.0.0.0/0", help="IP ou CIDR de origem")
    p_fa.add_argument("--action", dest="rule_action", default="ALLOW", choices=["ALLOW", "DROP"])
    p_fa.add_argument("--comment", default="", help="Descrição opcional")
    p_fa.set_defaults(func=cmd_firewall)
    p_fd = fw_sub.add_parser("delete", help="Remove uma regra pelo ID")
    p_fd.add_argument("rule_id")
    p_fd.set_defaults(func=cmd_firewall)
    fw_sub.add_parser("reset", help="Remove todas as regras de borda").set_defaults(func=cmd_firewall)

    # db (DBaaS)
    p_db = sub.add_parser("db", help="Gerenciar Bancos de Dados Gerenciados (DBaaS)")
    db_sub = p_db.add_subparsers(dest="action", required=True)
    db_sub.add_parser("list", help="Lista bancos gerenciados").set_defaults(func=cmd_db)
    p_dc = db_sub.add_parser("create", help="Cria um banco gerenciado (requer saldo/DBaaS ativo)")
    p_dc.add_argument("--name", required=True, help="Nome do banco")
    p_dc.add_argument("--engine", default="postgresql", choices=["postgresql", "mysql", "redis", "mongodb"])
    p_dc.add_argument("--plan", default="starter", choices=["starter", "pro", "scale"])
    p_dc.add_argument("--trusted-sources", default="", help="IPs/CIDRs separados por vírgula")
    p_dc.set_defaults(func=cmd_db)
    p_dbkp = db_sub.add_parser("backup", help="Executa backup imediato")
    p_dbkp.add_argument("db_id")
    p_dbkp.set_defaults(func=cmd_db)
    p_dd = db_sub.add_parser("delete", help="Exclui um banco gerenciado")
    p_dd.add_argument("db_id")
    p_dd.set_defaults(func=cmd_db)

    # vpc
    p_vpc = sub.add_parser("vpc", help="Gerenciar Redes Privadas (VPC WireGuard)")
    vpc_sub = p_vpc.add_subparsers(dest="action", required=True)
    vpc_sub.add_parser("list", help="Lista VPCs e VMs elegíveis").set_defaults(func=cmd_vpc)
    p_vc = vpc_sub.add_parser("create", help="Cria uma nova VPC")
    p_vc.add_argument("--name", required=True)
    p_vc.set_defaults(func=cmd_vpc)
    p_va = vpc_sub.add_parser("attach", help="Conecta uma VPS à VPC")
    p_va.add_argument("vpc_id")
    p_va.add_argument("vm_domain")
    p_va.set_defaults(func=cmd_vpc)
    p_vdet = vpc_sub.add_parser("detach", help="Remove uma VPS da VPC")
    p_vdet.add_argument("vpc_id")
    p_vdet.add_argument("vm_domain")
    p_vdet.set_defaults(func=cmd_vpc)
    p_vdel = vpc_sub.add_parser("delete", help="Exclui uma VPC")
    p_vdel.add_argument("vpc_id")
    p_vdel.set_defaults(func=cmd_vpc)

    # s3 iam
    p_s3 = sub.add_parser("s3", help="Operações de Storage S3")
    s3_sub = p_s3.add_subparsers(dest="s3_cmd", required=True)
    p_iam = s3_sub.add_parser("iam", help="Sub-chaves IAM S3")
    iam_sub = p_iam.add_subparsers(dest="action", required=True)
    iam_sub.add_parser("list", help="Lista sub-chaves IAM").set_defaults(func=cmd_s3_iam)
    p_ic = iam_sub.add_parser("create", help="Cria sub-chave IAM")
    p_ic.add_argument("--label", required=True)
    p_ic.add_argument("--role", default="write_only", choices=["write_only", "read_only", "read_write"])
    p_ic.set_defaults(func=cmd_s3_iam)
    p_ir = iam_sub.add_parser("revoke", help="Revoga sub-chave IAM")
    p_ir.add_argument("key_id")
    p_ir.set_defaults(func=cmd_s3_iam)

    # team
    p_team = sub.add_parser("team", help="Lista membros da equipe da conta")
    p_team.set_defaults(func=cmd_team)

    return p


def main() -> None:
    parser = build_parser()
    args = parser.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
