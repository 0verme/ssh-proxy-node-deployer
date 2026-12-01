#!/usr/bin/env python3
"""Generate selected client artifacts locally from a private request. See references/helper-usage.md."""
import argparse
import base64
import hashlib
import ipaddress
import json
from pathlib import Path
import re
import ssl
import subprocess
import time
import sys
from urllib.parse import quote, urlencode
import uuid

# Also support python3 -IB (isolated, no bytecode) from an installed bundle.
sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
from private_files import read_private, write_bundle


def need(condition):
    if not condition:
        raise ValueError("invalid request")


def unique_object(pairs):
    obj = dict(pairs)
    need(len(obj) == len(pairs))
    return obj


def fields(obj, required, optional=()):
    need(isinstance(obj, dict) and set(required) <= obj.keys() <= set(required) | set(optional))


def string(value, limit=1024):
    need(isinstance(value, str) and 0 < len(value) <= limit and value.isprintable()
         and bool(value.strip()))
    return value


def endpoint(value):
    string(value, 253)
    need("%" not in value)
    try:
        return str(ipaddress.ip_address(value))
    except ValueError:
        need(not re.fullmatch(r"[\d.]+", value) and all(
            re.fullmatch(r"[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?", label)
            for label in value.split(".")))
        return value


def port(obj):
    value = obj.get("port", 443)
    need(type(value) is int and 1 <= value <= 65535)
    return value


def reality_fields(obj):
    fields(obj, ("uuid", "public_key", "short_id", "sni"), ("port",))
    ident = uuid.UUID(string(obj["uuid"]))
    need(str(ident) == obj["uuid"].lower() and ident.int != 0)
    key = string(obj["public_key"])
    need(re.fullmatch(r"[\w-]{43}", key, re.ASCII))
    raw = base64.urlsafe_b64decode(key + "=")
    need(any(raw) and base64.urlsafe_b64encode(raw).decode().rstrip("=") == key)
    need(isinstance(obj["short_id"], str) and re.fullmatch(r"(?:[0-9a-fA-F]{2}){0,8}", obj["short_id"]))
    endpoint(obj["sni"])
    port(obj)


def certificate_matches(pem, hostname):
    # Only the selected public certificate reaches OpenSSL, via stdin.
    # Accept exact SANs. An unsupported extension reader or unusual encoding
    # withholds this artifact without changing other requested protocols.
    try:
        result = subprocess.run(
            ["openssl", "x509", "-noout", "-dates", "-ext", "subjectAltName"],
            input=pem.encode("ascii"), capture_output=True, timeout=5)
        if result.returncode or result.stderr:
            return False
        dates, sans = {}, []
        for line in result.stdout.decode("ascii").splitlines():
            if line.startswith(("notBefore=", "notAfter=")):
                key, value = line.split("=", 1)
                dates[key] = ssl.cert_time_to_seconds(value)
            elif line.startswith(" "):
                sans.extend(item.strip() for item in line.split(","))
        if not dates["notBefore"] <= time.time() < dates["notAfter"]:
            return False
        try:
            address = ipaddress.ip_address(hostname)
        except ValueError:
            return any(item.lower() == "dns:" + hostname.lower() for item in sans)
        return any(ipaddress.ip_address(item[11:]) == address for item in sans if item.startswith("IP Address:"))
    except (KeyError, ValueError, OSError, subprocess.TimeoutExpired):
        return False


def hy2_anchor(obj):
    """None withholds HY2; empty text selects the client's public root store."""
    if obj.get("identity_verified") is not True:
        return None
    if obj.get("trust") == "acme":
        if "certificate" not in obj and "sha256" not in obj:
            return ""
    elif obj.get("trust") == "self-signed":
        pem = obj.get("certificate")
        if not isinstance(pem, str) or not re.fullmatch(
                r"-----BEGIN CERTIFICATE-----\n[A-Za-z0-9+/=\n]+\n-----END CERTIFICATE-----\n?", pem):
            return None
        try:
            der = ssl.PEM_cert_to_DER_cert(pem)
            if hashlib.sha256(der).hexdigest() == obj.get("sha256"):
                ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT).load_verify_locations(cadata=pem)
                if certificate_matches(pem, obj["sni"]):
                    return pem
        except (ValueError, ssl.SSLError):
            pass
    return None


def link(scheme, user, server, number, params, label):
    host = "[" + server + "]" if ":" in server else server
    return f"{scheme}://{quote(user, safe='')}@{host}:{number}/?{urlencode(params)}#{quote(label, safe='')}\n"


def reality_entry(fmt, name, server, r):
    number = port(r)
    if fmt == "vless-uri":
        return link("vless", r["uuid"], server, number, dict(
            encryption="none", flow="xtls-rprx-vision", security="reality", sni=r["sni"],
            fp="chrome", pbk=r["public_key"], sid=r["short_id"], type="tcp"), name)
    if fmt == "mihomo":
        return {"type": "vless", "name": name, "server": server, "port": number, "uuid": r["uuid"],
                "network": "tcp", "udp": True, "tls": True, "flow": "xtls-rprx-vision",
                "servername": r["sni"], "client-fingerprint": "chrome",
                "reality-opts": {"public-key": r["public_key"], "short-id": r["short_id"]}}
    return {"type": "vless", "tag": name, "server": server, "server_port": number, "uuid": r["uuid"],
            "flow": "xtls-rprx-vision", "tls": {"enabled": True, "server_name": r["sni"],
            "utls": {"enabled": True, "fingerprint": "chrome"}, "reality": {
                "enabled": True, "public_key": r["public_key"], "short_id": r["short_id"]}}}


def hy2_entry(fmt, name, server, h, anchor):
    number = port(h)
    if fmt == "hysteria-uri":
        return link("hysteria2", h["password"], server, number, {
            "obfs": "salamander", "obfs-password": h["obfs_password"], "sni": h["sni"]}, name)
    if fmt == "mihomo":
        return {"type": "hysteria2", "name": name, "server": server, "port": number,
                "password": h["password"], "obfs": "salamander",
                "obfs-password": h["obfs_password"], "sni": h["sni"]}
    tls = {"enabled": True, "server_name": h["sni"]}
    if anchor:
        tls["certificate"] = anchor
    return {"type": "hysteria2", "tag": name, "server": server, "server_port": number,
            "password": h["password"], "obfs": {"type": "salamander", "password": h["obfs_password"]},
            "tls": tls}


# Version-specific source evidence for HY2 is recorded in references/helper-usage.md.
HY2_VERSIONS = {"sing-box": "1.14.7", "mihomo": "1.19.34", "hysteria-uri": "2.14.0"}
FILENAMES = {"sing-box": "sing-box.json", "mihomo": "mihomo.yaml",
             "vless-uri": "vless.txt", "hysteria-uri": "hysteria2.txt"}


def generate(request):
    fields(request, ("name", "server", "outputs"), ("reality", "hy2"))
    name, server = string(request["name"], 128), endpoint(request["server"])
    outputs = request["outputs"]
    need(isinstance(outputs, dict) and outputs and outputs.keys() <= FILENAMES.keys())
    need("hy2" in request or "reality" in request)
    if "reality" in request:
        reality_fields(request["reality"])
    anchor = None
    if "hy2" in request:
        h = request["hy2"]
        fields(h, ("password", "obfs_password", "sni"),
               ("port", "trust", "identity_verified", "certificate", "sha256"))
        string(h["password"])
        string(h["obfs_password"])
        endpoint(h["sni"])
        port(h)
        anchor = hy2_anchor(h)

    artifacts, withheld = {}, []
    for fmt, version in outputs.items():
        string(version, 128)
        entries = []
        if "reality" in request and fmt != "hysteria-uri":
            entries.append(reality_entry(fmt, name, server, request["reality"]))
        if "hy2" in request and fmt != "vless-uri":
            if version == HY2_VERSIONS[fmt] and anchor is not None and (not anchor or fmt == "sing-box"):
                entries.append(hy2_entry(fmt, name + "-hy2", server, h, anchor))
            else:
                withheld.append(fmt + " HY2: trust or version evidence unavailable")
        if not entries:
            if fmt in ("hysteria-uri", "vless-uri") and (
                    ("hy2" if fmt == "hysteria-uri" else "reality") not in request):
                withheld.append(fmt + ": requested protocol absent")
            continue
        if fmt.endswith("-uri"):
            content = entries[0]
        else:
            # JSON is a structured YAML 1.2 representation, including quoted scalars.
            key = "proxies" if fmt == "mihomo" else "outbounds"
            content = json.dumps({key: entries}, ensure_ascii=False, indent=2) + "\n"
        artifacts[FILENAMES[fmt]] = content
    return artifacts, withheld


class PrivateParser(argparse.ArgumentParser):
    def error(self, message):
        self.exit(2, "Invalid arguments. Use --help for the private-file interface.\n")


def main():
    parser = PrivateParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--input", required=True, help="absolute path to owner-only request JSON")
    parser.add_argument("--out-dir", required=True, help="new bundle directory under a private parent")
    parser.add_argument("--private-location-verified", required=True, action="store_true",
                        help="operator verified both paths are private, outside repositories and served roots")
    args = parser.parse_args()
    try:
        artifacts, withheld = generate(json.loads(read_private(args.input), object_pairs_hook=unique_object))
        write_bundle(args.out_dir, artifacts)
    except (OSError, ValueError, TypeError, RecursionError, AttributeError, NotImplementedError):
        print("Request, privacy check or private publication failed. Verify the schema, paths and permissions.",
              file=sys.stderr)
        return 2
    for warning in withheld:
        print("WITHHELD " + warning, file=sys.stderr)
    print("Published artifacts:", ", ".join(artifacts) if artifacts else "none")
    return 3 if withheld else 0


if __name__ == "__main__":
    sys.exit(main())
