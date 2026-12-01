"""Find and append private local deployment history. Never connects to a host."""
import argparse
import base64
from datetime import date, datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
from private_files import private_parent, read_private, write_bundle
from gen_client import unique_object

STATES = {"PASS", "FAIL", "UNKNOWN", "SKIP", "NOT RUN"}
CHECKS = {"config", "service", "listeners", "independent_login", "sudo", "external_client",
          "family_enforcement", "server_log_corroboration", "provider_rules"}
SLUG = r"[A-Za-z0-9][A-Za-z0-9._-]{0,63}"
FIELDS = {"schema", "observed", "alias", "ssh_port", "host_key", "platform", "provider", "region",
          "os", "arch", "sing_box", "mode", "path", "initial_user", "admin", "account_action",
          "tcp", "udp", "target_mode", "target_name", "certificate", "cert_name", "families",
          "firewall", "provider_ports", "clients", "config_file", "backups", "features", "checks", "outstanding"}
ISSUES = {"verify_external_client", "verify_family", "verify_provider_rules", "set_password_in_tty",
          "inspect_config", "verify_sudo", "verify_identity", "verify_listener", "review_privately"}
GENESIS = "0" * 64


class RecordError(ValueError):
    """Safe operator-facing reason containing no record values."""


def require(condition, reason="invalid record schema or value"):
    if not condition:
        raise RecordError(reason)


def utc_today():
    return datetime.now(timezone.utc).date()


def validate_identity(alias, port, key):
    require(isinstance(alias, str) and re.fullmatch(r"[a-z][a-z0-9_-]{0,39}", alias))
    require(type(port) is int and 1 <= port <= 65535)
    require(isinstance(key, str) and re.fullmatch(r"SHA256:[A-Za-z0-9+/]{43}", key))
    raw = base64.b64decode(key[7:] + "=", validate=True)
    require(len(raw) == 32 and base64.b64encode(raw).decode().rstrip("=") == key[7:])


def simple(value, pattern):
    require(isinstance(value, str) and re.fullmatch(pattern, value, flags=re.ASCII))
    # Reject common key material/UUIDs even in otherwise legal labels or paths.
    require(not re.search(r"[a-f0-9]{8}-(?:[a-f0-9]{4}-){3}[a-f0-9]{12}|[A-Za-z0-9_+-]{40,}", value, re.I))


def path_ref(value):
    simple(value, r"/(?:[\w.-]+/)*[\w.-]+")
    require(not {".", ".."}.intersection(value.split("/")))


def validate(record):
    require(isinstance(record, dict) and set(record) == FIELDS)
    require(type(record["schema"]) is int and record["schema"] == 2)
    validate_identity(record["alias"], record["ssh_port"], record["host_key"])
    observed = date.fromisoformat(record["observed"])
    require(observed <= utc_today() and observed.isoformat() == record["observed"])
    for field in ("platform", "provider", "region", "os", "arch", "sing_box", "initial_user", "admin"):
        simple(record[field], SLUG)
    for field, choices in {
        "mode": ("beginner", "expert"), "path": ("fast", "full"), "account_action": ("created", "reused"),
        "target_mode": ("default", "nearby", "custom"), "certificate": ("acme", "trusted-leaf", "pin", "unknown"),
        "firewall": ("inactive", "unchanged", "selected-rules-added", "unknown"),
    }.items():
        require(record[field] in choices)
    for field in ("target_name", "cert_name"):
        simple(record[field], r"[A-Za-z0-9.-]{1,253}")
    for field in ("tcp", "udp"):
        require(type(record[field]) is int and 1 <= record[field] <= 65535)
    for field in ("families", "provider_ports", "features", "clients", "backups", "outstanding"):
        require(isinstance(record[field], list) and len(record[field]) <= 64)
    require(set(record["families"]) <= {"ipv4", "ipv6"})
    require(set(record["outstanding"]) <= ISSUES)
    for item in record["provider_ports"]:
        simple(item, r"[1-9][0-9]{0,4}/(?:tcp|udp)")
        require(int(item.split("/")[0]) <= 65535)
    for item in record["features"]:
        simple(item, r"[a-z][a-z0-9-]{0,39}")
    for item in record["clients"]:
        require(isinstance(item, dict) and set(item) == {"app", "file"})
        simple(item["app"], SLUG)
        path_ref(item["file"])
    path_ref(record["config_file"])
    for item in record["backups"]:
        path_ref(item)
    checks = record["checks"]
    require(isinstance(checks, dict) and set(checks) == CHECKS and set(checks.values()) <= STATES)


def digest(obj):
    return hashlib.sha256(json.dumps(obj, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def history(store):
    # Published revisions are contiguous. A concurrent writer either appears
    # in this listing or wins the no-replace rename for the same next number.
    with private_parent(store / "index") as (fd, _):
        names = sorted(n for n in os.listdir(fd) if not re.fullmatch(r"\.client-[0-9a-f]{32}", n))
    head, latest = GENESIS, {}
    for number, name in enumerate(names, start=1):
        require(name == f"{number:08d}", "unexpected or ambiguous record history")
        entry = json.loads(read_private(store / name / "record.json"), object_pairs_hook=unique_object)
        require(isinstance(entry, dict) and set(entry) == {"previous", "record", "digest"})
        record = entry["record"]
        validate(record)
        expected = digest({"previous": head, "record": record})
        require(entry["previous"] == head and entry["digest"] == expected, "history integrity failure")
        match(latest, record["alias"], record["ssh_port"], record["host_key"])
        old = latest.get(record["alias"])
        require(not old or record["observed"] >= old[1]["observed"], "observation predates history")
        latest[record["alias"]] = (name, record)
        head = expected
    return len(names), head, latest


def match(latest, alias, port, key):
    named = latest.get(alias)
    aliases = {label for label, (_, r) in latest.items() if r["host_key"] == key}
    if aliases - {alias}:
        raise RecordError("ambiguous host identity")
    if named and (named[1]["ssh_port"], named[1]["host_key"]) != (port, key):
        raise RecordError("alias or host identity mismatch")
    return named


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("lookup", "append"))
    parser.add_argument("--store", type=Path, default=Path.home() / ".local/state/ssh-proxy-node-deployer/records")
    parser.add_argument("--alias", required=True)
    parser.add_argument("--ssh-port", type=int, required=True)
    parser.add_argument("--host-key", required=True, help="independently authenticated public fingerprint")
    parser.add_argument("--private-location-verified", action="store_true", required=True)
    parser.add_argument("--input", type=Path)
    parser.add_argument("--expected-head", help="digest printed by lookup, including for MISSING")
    parser.add_argument("--reviewed-current-facts", action="store_true")
    a = parser.parse_args()
    try:
        validate_identity(a.alias, a.ssh_port, a.host_key)
        number, head, latest = history(a.store)
        old = match(latest, a.alias, a.ssh_port, a.host_key)
        if a.action == "lookup":
            status = "MISSING"
            if old:
                age = (utc_today() - date.fromisoformat(old[1]["observed"])).days
                status = "STALE" if age > 30 else "HISTORICAL"
            print(status, "revision=" + (old[0] if old else "none"), "head=" + head)
            return 0
        require(a.input and a.expected_head == head and a.reviewed_current_facts,
                "fresh review and matching history head required")
        record = json.loads(read_private(a.input), object_pairs_hook=unique_object)
        validate(record)
        require((record["alias"], record["ssh_port"], record["host_key"]) ==
                (a.alias, a.ssh_port, a.host_key), "input identity mismatch")
        require(record["observed"] == utc_today().isoformat(), "fresh observation date required")
        new = {"previous": head, "record": record}
        new["digest"] = digest(new)
        revision = f"{number + 1:08d}"
        write_bundle(a.store / revision, {"record.json": json.dumps(new, indent=2) + "\n"})
        print("SAVED revision=" + revision, "head=" + new["digest"])
        return 0
    except RecordError as exc:
        print("UNKNOWN record:", exc, file=sys.stderr)
        return 2
    except (OSError, ValueError, KeyError, TypeError, RecursionError):
        print("UNKNOWN record: verify private paths, schema, identity and history; repeat lookup before updating",
              file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
