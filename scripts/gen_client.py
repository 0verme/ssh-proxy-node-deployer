#!/usr/bin/env python3
"""gen_client.py — deterministic client-file generator for ssh-proxy-node-deployer.

Generates the client artifacts for one personal node from credentials that
were created during the deployment run:

  * share links (vless:// and hysteria2://)
  * a Mihomo / Clash proxy snippet (YAML)
  * a sing-box client configuration (JSON)

The script is local-only and deterministic: same inputs, same outputs, no
network access, no improvisation by the calling agent. It never emits
`insecure: true` / `skip-cert-verify`: for a self-signed Hysteria2
certificate, pass --hy2-ca with the path of the securely delivered
certificate to pin into the sing-box client, and verify the identity per
SKILL.md before handing the files over. Clients that cannot verify the
self-signed identity must not receive an HY2 profile at all (SKILL.md).

Example:
  gen_client.py --name mynode --server 203.0.113.10 \
      --uuid <uuid> --reality-pbk <public-key> --reality-sid <short-id> \
      --reality-sni gateway.icloud.com \
      --hy2-password <password> --hy2-obfs-password <obfs-secret> \
      --out-dir ./client-files
"""

import argparse
import json
import pathlib
import sys
import urllib.parse


def build_links(a):
    links = []
    if a.uuid and a.reality_pbk:
        q = {
            "encryption": "none",
            "flow": "xtls-rprx-vision",
            "security": "reality",
            "sni": a.reality_sni,
            "fp": "chrome",
            "pbk": a.reality_pbk,
            "sid": a.reality_sid,
            "type": "tcp",
        }
        links.append(
            "vless://{}@{}:{}?{}#{}".format(
                a.uuid, a.server, a.reality_port,
                urllib.parse.urlencode(q), urllib.parse.quote(a.name),
            )
        )
    if a.hy2_password and a.hy2_obfs_password:
        q = {
            "obfs": "salamander",
            "obfs-password": a.hy2_obfs_password,
            "sni": a.hy2_sni,
        }
        links.append(
            "hysteria2://{}@{}:{}?{}#{}".format(
                urllib.parse.quote(a.hy2_password, safe=""), a.server, a.hy2_port,
                urllib.parse.urlencode(q), urllib.parse.quote(a.name + "-hy2"),
            )
        )
    return links


def build_mihomo(a):
    lines = ["proxies:"]
    if a.uuid and a.reality_pbk:
        lines += [
            f"  - name: {a.name}",
            "    type: vless",
            f"    server: {a.server}",
            f"    port: {a.reality_port}",
            f"    uuid: {a.uuid}",
            "    network: tcp",
            "    udp: true",
            "    tls: true",
            "    flow: xtls-rprx-vision",
            f"    servername: {a.reality_sni}",
            "    reality-opts:",
            f"      public-key: {a.reality_pbk}",
            f"      short-id: {a.reality_sid}",
            "    client-fingerprint: chrome",
        ]
    if a.hy2_password and a.hy2_obfs_password:
        lines += [
            f"  - name: {a.name}-hy2",
            "    type: hysteria2",
            f"    server: {a.server}",
            f"    port: {a.hy2_port}",
            f"    password: {a.hy2_password}",
            "    obfs: salamander",
            f"    obfs-password: {a.hy2_obfs_password}",
            f"    sni: {a.hy2_sni}",
            "    # Self-signed server certificate: this client must verify the",
            "    # server identity per SKILL.md (trusted certificate / pin). If it",
            "    # cannot, do not deliver this HY2 entry; never add skip-cert-verify.",
        ]
    return "\n".join(lines) + "\n"


def build_singbox(a):
    outbounds = []
    if a.uuid and a.reality_pbk:
        outbounds.append({
            "type": "vless",
            "tag": a.name,
            "server": a.server,
            "server_port": a.reality_port,
            "uuid": a.uuid,
            "flow": "xtls-rprx-vision",
            "tls": {
                "enabled": True,
                "server_name": a.reality_sni,
                "utls": {"enabled": True, "fingerprint": "chrome"},
                "reality": {
                    "enabled": True,
                    "public_key": a.reality_pbk,
                    "short_id": a.reality_sid,
                },
            },
        })
    if a.hy2_password and a.hy2_obfs_password:
        tls = {"enabled": True, "server_name": a.hy2_sni}
        if a.hy2_ca:
            tls["certificate_path"] = a.hy2_ca
        outbounds.append({
            "type": "hysteria2",
            "tag": a.name + "-hy2",
            "server": a.server,
            "server_port": a.hy2_port,
            "password": a.hy2_password,
            "obfs": {"type": "salamander", "password": a.hy2_obfs_password},
            "tls": tls,
        })
    outbounds.append({"type": "direct", "tag": "direct"})
    return json.dumps({"outbounds": outbounds}, indent=2, ensure_ascii=False) + "\n"


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--name", required=True, help="node label used in file names and proxy names")
    ap.add_argument("--server", required=True, help="server address (IP or the authorized domain endpoint)")
    ap.add_argument("--uuid")
    ap.add_argument("--reality-pbk")
    ap.add_argument("--reality-sid", default="")
    ap.add_argument("--reality-sni", default="gateway.icloud.com")
    ap.add_argument("--reality-port", type=int, default=443)
    ap.add_argument("--hy2-password")
    ap.add_argument("--hy2-obfs-password")
    ap.add_argument("--hy2-sni", default="", help="certificate hostname for Hysteria2 (defaults to --server)")
    ap.add_argument("--hy2-port", type=int, default=443)
    ap.add_argument("--hy2-ca", default="", help="path of the securely delivered self-signed certificate to trust in the sing-box client")
    ap.add_argument("--out-dir", default="", help="write files here (created if needed); default: print to stdout")
    a = ap.parse_args()

    if not a.hy2_sni:
        a.hy2_sni = a.server
    if bool(a.uuid) != bool(a.reality_pbk):
        ap.error("--uuid and --reality-pbk must be given together")
    if bool(a.hy2_password) != bool(a.hy2_obfs_password):
        ap.error("--hy2-password and --hy2-obfs-password must be given together")
    if not a.uuid and not a.hy2_password:
        ap.error("nothing to generate: provide the REALITY pair and/or the Hysteria2 pair")

    artifacts = {
        f"{a.name}-links.txt": "\n".join(build_links(a)) + "\n",
        f"{a.name}-mihomo.yaml": build_mihomo(a),
        f"{a.name}-sing-box.json": build_singbox(a),
    }
    if a.out_dir:
        out = pathlib.Path(a.out_dir)
        out.mkdir(parents=True, exist_ok=True)
        for fname, content in artifacts.items():
            (out / fname).write_text(content, encoding="utf-8")
            print(f"wrote {out / fname}")
    else:
        for fname, content in artifacts.items():
            print(f"===== {fname} =====")
            print(content, end="")
    return 0


if __name__ == "__main__":
    sys.exit(main())
