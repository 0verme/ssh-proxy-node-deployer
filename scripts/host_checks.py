"""Read-only Linux host probes. Can be streamed as python3 -IB - audit|verify.
No probe stderr, service command line, configuration body or journal message is forwarded.
"""
import argparse
from datetime import datetime, timezone
import fnmatch
import grp
import ipaddress
import json
import os
from pathlib import Path
import re
import shlex
import shutil
import stat
import subprocess
import sys


class Unknown(Exception):
    """A mandatory observation is unavailable."""


class Failure(Exception):
    """Positive evidence contradicts the requested server state."""


def probe(*argv, allow=()):
    try:
        p = subprocess.run(argv, stdin=subprocess.DEVNULL, capture_output=True, timeout=20,
                           env={**os.environ, "LC_ALL": "C", "SYSTEMD_PAGER": "cat"})
    except FileNotFoundError:
        raise Unknown("tool missing")
    except (OSError, subprocess.TimeoutExpired):
        raise Unknown("probe unavailable or timed out")
    if p.stderr or (p.returncode != 0 and p.returncode not in allow):
        reason = "permission denied" if re.search(rb"denied|not permitted|privilege", p.stderr, re.I) else "probe failed or warned"
        raise Unknown(reason)
    return p.stdout.decode("utf-8", errors="strict").strip()


class Report:
    def __init__(self):
        self.states = []

    def emit(self, state, key, reason):
        self.states.append(state)
        print(f"{state} {key}: {reason}")

    def check(self, key, observe):
        try:
            detail = observe()
            self.emit("PASS", key, detail if detail else "empty result")
            return detail
        except Failure as exc:
            self.emit("FAIL", key, str(exc))
        except Unknown as exc:
            self.emit("UNKNOWN", key, str(exc))
        except PermissionError:
            self.emit("UNKNOWN", key, "permission denied")
        except FileNotFoundError:
            self.emit("UNKNOWN", key, "required file absent")
        except (OSError, ValueError, KeyError, IndexError, TypeError, RecursionError):
            self.emit("UNKNOWN", key, "incomplete or unreadable evidence")

    def finish(self, mode):
        result = "FAIL" if "FAIL" in self.states else "UNKNOWN" if "UNKNOWN" in self.states else "PASS"
        print(f"{result} overall: {mode}, local server evidence only")
        return {"FAIL": 1, "UNKNOWN": 2, "PASS": 0}[result]


def plain(value):
    # Only render printable, single-line paths and identifiers in a local report.
    if not isinstance(value, str) or not value.isprintable():
        raise Unknown("unexpected text in evidence")
    return value


def lines(value):
    if not value:
        raise Unknown("empty evidence")
    return "\n".join(plain(line) for line in value.splitlines())


def mapped(root, path):
    if not str(path).startswith("/") or ".." in Path(path).parts:
        raise Unknown("expected an absolute local path")
    return root / str(path).lstrip("/")


def properties(service, *keys):
    data = probe("systemctl", "show", "--no-pager", *["--property=" + k for k in keys], "--", service)
    values = dict(row.split("=", 1) for row in data.splitlines())
    if not all(k in values for k in keys):
        raise Unknown("missing systemd properties")
    return values


def process(root, pid):
    base = mapped(root, f"/proc/{pid}")
    binary = base / "exe"
    args = (base / "cmdline").read_bytes().split(b"\0")
    if not args or args.pop() != b"":
        raise Unknown("incomplete running command line")
    return binary, [os.fsdecode(a) for a in args]


def config_args(argv):
    """Recognize only unambiguous sing-box run invocations, including packaged -D/-C units."""
    options = {"-D": "-D", "--directory": "-D", "-C": "-C", "--config-directory": "-C",
               "-c": "-c", "--config": "-c"}
    args = iter(argv[1:])
    sources, directories, run = [], [], False
    for arg in args:
        if arg == "run" and not run:
            run = True
        elif arg in options:
            value = next(args, "")
            if not value.startswith("/") or ".." in Path(value).parts:
                raise Unknown("relative or ambiguous service config path")
            if options[arg] == "-D":
                directories.append(value)
            else:
                sources.append((options[arg], value))
        elif arg not in ("--disable-color",):
            raise Unknown("unrecognized service invocation")
    if not run or len(directories) > 1 or not sources:
        raise Unknown("running config arguments unavailable")
    return sources, directories


def listeners(transport, number=None):
    flags = "-Hlnpt" if transport == "tcp" else "-Hlnpu"
    args = ("sport", "=", ":" + str(number)) if number else ()
    out = probe("ss", flags, *args)
    rows = []
    for row in out.splitlines():
        if row.split(None, 1)[0] == transport:
            row = row.split(None, 1)[1]
        cols = row.split(None, 5)
        # ss with a single protocol omits Netid. Parse the local endpoint
        # (never the peer endpoint) and every process in the users column.
        if len(cols) < 5 or cols[0] != ("LISTEN" if transport == "tcp" else "UNCONN"):
            raise Unknown("unrecognized socket row")
        address, sep, p = cols[3].rpartition(":")
        if not sep or not p.isdecimal() or (number and int(p) != number):
            raise Unknown("unexpected local socket address")
        owners = re.findall(r'\("([^"]+)",pid=(\d+),fd=\d+\)', cols[5] if len(cols) > 5 else "")
        if len(cols) > 5 and len(owners) != cols[5].count("pid="):
            raise Unknown("incomplete socket owner details")
        rows.append((plain(address), p, owners))
    return rows


def owned_socket(transport, number, pid):
    rows = listeners(transport, number)
    if not rows:
        raise Failure("no selected listener")
    if any(owner != pid for _, _, owners in rows for _, owner in owners):
        raise Failure("selected listener has a different owner")
    if not pid or any(not owners for _, _, owners in rows):
        raise Unknown("listener or service PID unavailable")
    return f"all {len(rows)} matching sockets owned by MainPID {pid}"


def running_check(root, pid, config, binary):
    proc_exe, args = process(root, pid)
    if not os.path.samefile(proc_exe, binary):
        raise Failure("running executable differs from installed binary")
    sources, directories = config_args(args)
    requested = mapped(root, config)
    files, snapshot = set(), {}
    proc = mapped(root, f"/proc/{pid}")
    stat_fields = (proc / "stat").read_text().rsplit(")", 1)[1].split()
    boot = next((row[6:] for row in (root / "proc/stat").read_text().splitlines() if row.startswith("btime ")), None)
    if boot is None:
        raise Unknown("process start time unavailable")
    # btime has one-second resolution. Only timestamps strictly before this
    # lower bound can demonstrate that current sources predate the process.
    started = int(boot) + int(stat_fields[19]) / os.sysconf("SC_CLK_TCK")
    def inspect(path):
        # Keep the spelling from argv. resolve()/stat() erase the identity
        # of a link. An older destination says nothing about when it was selected.
        if path == root:
            raise Unknown("filesystem root as config source is ambiguous")
        current = root
        for component in path.relative_to(root).parts:
            current = current / component
            st = current.lstat()
            if stat.S_ISLNK(st.st_mode):
                raise Unknown("configuration path contains a symbolic link")
            if max(st.st_mtime, st.st_ctime) >= started:
                raise Unknown("configuration changed since service start or timestamp is ambiguous")
            identity = (st.st_dev, st.st_ino, st.st_mtime_ns, st.st_ctime_ns)
            if snapshot.setdefault(current, identity) != identity:
                raise Unknown("configuration path changed during inspection")
        return st.st_mode

    if not stat.S_ISREG(inspect(requested)):
        raise Unknown("selected configuration is not a regular file")
    for flag, source in sources:
        path = mapped(root, source)
        mode = inspect(path)
        if not os.path.samefile(path, proc / "root" / source.lstrip("/")):
            raise Unknown("service sees a different configuration filesystem")
        if flag == "-c" and stat.S_ISREG(mode):
            files.add(path)
        elif flag == "-C" and stat.S_ISDIR(mode):
            for item in path.iterdir():
                if item.suffix == ".json":
                    if not stat.S_ISREG(inspect(item)):
                        raise Unknown("non-regular configuration directory member")
                    files.add(item)
        else:
            raise Unknown("unexpected configuration source type")
    if requested not in files:
        raise Failure("selected config outside running invocation")
    options = []
    if directories:
        options.extend(("-D", directories[0]))
    for flag, source in sources:
        options.extend((flag, source))
    return options, sorted(snapshot.items())


def config_gate(binary, options, cwd):
    if not binary:
        raise Unknown("installed sing-box unavailable")
    # check constructs a box instance, which can open a configured log or
    # initialize state. Enforce read-only host mounts and an isolated network.
    # Reserve a child exit code to distinguish validator rejection from bwrap setup.
    command = ['bwrap', '--unshare-all', '--die-with-parent', '--ro-bind', '/', '/',
               '--dev', '/dev', '--proc', '/proc', '--chdir', str(cwd), '--remount-ro', '/proc',
               '--new-session', '--cap-drop', 'ALL', '--',
               '/bin/sh', '-c', '"$@"; rc=$?; case $rc in 0) exit 0;; 1) exit 42;; *) exit 43;; esac',
               'config-check', binary, 'check', *options]
    try:
        p = subprocess.run(command, stdin=subprocess.DEVNULL, capture_output=True, timeout=20,
                           env={**os.environ, "LC_ALL": "C"})
    except (OSError, subprocess.TimeoutExpired):
        raise Unknown("read-only validator unavailable or timed out")
    if p.returncode == 42:
        if re.search(rb"permission denied|read-only file system|operation not permitted|network is unreachable",
                     p.stderr + p.stdout, re.I):
            raise Unknown("validation requires unavailable access")
        raise Failure("installed binary rejected config; hard gate closed")
    if p.returncode:
        raise Unknown("isolated validation could not complete; hard gate closed")
    return "installed binary accepted the inspected configuration"


def service_health(values):
    if values["LoadState"] != "loaded" or values["ActiveState"] != "active":
        if values["LoadState"] in ("not-found", "masked", "error") or values["ActiveState"] in ("failed", "inactive"):
            raise Failure("unit absent, masked, inactive or failed")
        raise Unknown("service in transitional or unknown state")
    if not re.fullmatch(r"[1-9][0-9]*", values["MainPID"]):
        raise Unknown("active unit has no usable MainPID")
    return "active with MainPID " + values["MainPID"]


def journal(service):
    # journalctl can silently return a partial view to unprivileged users.
    if os.geteuid() != 0:
        groups = {grp.getgrgid(g).gr_name for g in os.getgroups()}
        if "systemd-journal" not in groups:
            raise Unknown("full system journal access unestablished")
    output = probe("journalctl", "--no-pager", "-q", "-u", service, "-n", "100", "-o", "json")
    records = [json.loads(line) for line in output.splitlines()]
    if not records:
        raise Unknown("no journal evidence")
    errors = 0
    for record in records:
        priority = int(record["PRIORITY"])
        if priority not in range(8) or not isinstance(record["MESSAGE"], str):
            raise Unknown("incomplete journal record")
        if priority <= 3 or re.search(r"\b(error|fatal|failed)\b", record["MESSAGE"], re.I):
            errors += 1
    if errors:
        raise Unknown(f"{errors} possible errors in last {len(records)} entries; inspect privately")
    return f"inspected last {len(records)} entries; no error indicators"


def certificate(path):
    data = probe("openssl", "x509", "-in", str(path), "-noout", "-dates")
    dates = dict(line.split("=", 1) for line in data.splitlines())
    def parse(field):
        return datetime.strptime(dates[field], "%b %d %H:%M:%S %Y GMT").replace(tzinfo=timezone.utc)
    if not parse("notBefore") <= datetime.now(timezone.utc) < parse("notAfter"):
        raise Failure("certificate outside validity period")
    return "local validity interval includes now; expires " + parse("notAfter").date().isoformat()


def verify(report, root, args):
    values = {}
    def health():
        values.update(properties(args.service, "LoadState", "ActiveState", "MainPID"))
        return service_health(values)
    active = report.check("service", health)
    pid = values.get("MainPID") if active else None
    binary = shutil.which("sing-box")
    options, snapshot = [], []
    def invocation():
        if not pid or not binary:
            raise Unknown("service PID or installed binary unavailable")
        selected, evidence = running_check(root, pid, args.config, binary)
        options.extend(selected)
        snapshot.extend(evidence)
        return "installed executable and selected configuration source matched"
    matched = report.check("running-config", invocation)

    def gate():
        if not matched:
            raise Unknown("running configuration unconfirmed; hard gate closed")
        return config_gate(binary, options, mapped(root, f"/proc/{pid}/cwd").resolve(strict=True))
    report.check("config-check", gate)
    for transport, number in args.pairs:
        if not pid:
            report.emit("UNKNOWN", f"{transport}/{number}", "service PID unavailable")
        else:
            report.check(f"{transport}/{number}", lambda: owned_socket(transport, number, pid))
    report.check("journal", lambda: journal(args.service))
    if args.cert:
        report.check("certificate", lambda: certificate(mapped(root, args.cert)))
    else:
        report.emit("SKIP", "certificate", "no certificate path selected")
    if matched:
        def consistency():
            current = properties(args.service, "LoadState", "ActiveState", "MainPID")
            if current != values or running_check(root, pid, args.config, binary) != (options, snapshot):
                raise Unknown("service changed while collecting evidence")
            return "service PID and invocation stable across probes"
        report.check("service-recheck", consistency)
    report.emit("SKIP", "external-client", "requires a separate client handshake and tunnel test")


AUTH = {"port", "permitrootlogin", "passwordauthentication", "pubkeyauthentication",
        "authenticationmethods", "kbdinteractiveauthentication", "challengeresponseauthentication",
        "permitemptypasswords", "usepam", "authorizedkeysfile"}
REQUIRED_AUTH = {"port", "permitrootlogin", "passwordauthentication", "pubkeyauthentication",
                 "authenticationmethods"}


def auth_value(key, values):
    if not values or not all(re.fullmatch(r"[\w./%+@,:*-]+", v, re.ASCII) for v in values):
        raise Unknown("unrecognized authentication directive")
    return key + " " + " ".join(values)


def effective_auth():
    result = {}
    for line in probe("sshd", "-T").splitlines():
        fields = line.split()
        if fields and fields[0] in AUTH:
            result.setdefault(fields[0], []).append(auth_value(fields[0], fields[1:]))
    if not REQUIRED_AUTH <= result.keys():
        raise Unknown("effective authentication values missing")
    return "\n" + "\n".join(value for group in result.values() for value in group)


def expand_include(root, pattern):
    # glob.glob suppresses PermissionError. Walk every component so an
    # unreadable directory cannot be mistaken for an empty expansion.
    path = Path(pattern)
    if not path.is_absolute():
        path = Path("/etc/ssh") / path
    if ".." in path.parts or any(c in pattern for c in "$~%"):
        raise Unknown("SSH Include requires private inspection")
    paths = [root]
    for component in path.parts[1:]:
        found = []
        for parent in paths:
            if any(c in component for c in "*?["):
                try:
                    entries = sorted(parent.iterdir())
                except FileNotFoundError:
                    continue
                found.extend(p for p in entries if fnmatch.fnmatchcase(p.name, component)
                             and (not p.name.startswith(".") or component.startswith(".")))
            else:
                candidate = parent / component
                try:
                    candidate.lstat()
                except FileNotFoundError:
                    continue
                found.append(candidate)
        paths = found
    return paths


def ssh_sources(root):
    folder = mapped(root, "/etc/ssh/sshd_config.d")
    try:
        dropins = sorted(folder.iterdir())
    except FileNotFoundError:
        dropins = []
    print("INFO ssh-dropins: " + (", ".join(plain(p.name) for p in dropins) or "absent or empty"))
    conditional = False
    def visit(path, stack):
        nonlocal conditional
        resolved = path.resolve(strict=True)
        if resolved in stack or len(stack) >= 16 or not stat.S_ISREG(path.stat().st_mode):
            raise Unknown("cyclic, too deep or non-regular SSH source")
        display = plain("/" + str(path.relative_to(root)))
        print("INFO ssh-source: " + display)
        for index, line in enumerate(path.read_text().splitlines(), 1):
            fields = shlex.split(line, comments=True)
            if not fields:
                continue
            key, separator, value = fields[0].partition("=")
            key = key.lower()
            values = ([value] if separator and value else []) + fields[1:]
            if values[:1] == ["="]:
                values = values[1:]
            if key == "include":
                if not values:
                    raise Unknown("empty SSH Include")
                for pattern in values:
                    paths = expand_include(root, pattern)
                    if not paths:
                        print(f"INFO ssh-include: {display}:{index} no matches")
                    for child in paths:
                        visit(child, stack + [resolved])
            elif key == "match":
                conditional = True
                print(f"INFO ssh-match: {display}:{index} conditional scope")
            elif key in AUTH:
                print(f"INFO ssh-directive: {display}:{index} {auth_value(key, values)}")
    visit(mapped(root, "/etc/ssh/sshd_config"), [])
    if conditional:
        raise Unknown("Match scope requires connection-specific sshd -T -C evidence")
    return "main and recursively included files inspected"


def node_evidence(report, root):
    found = []
    incomplete = False
    binary = shutil.which("sing-box")
    if binary:
        found.append("installed binary")
        print("INFO binary: " + plain(binary))
    for directory in ("/etc/sing-box", "/usr/local/etc/sing-box", "/var/lib/sing-box"):
        path = mapped(root, directory)
        try:
            path.lstat()
        except FileNotFoundError:
            print("INFO path absent: " + directory)
            continue
        except OSError:
            incomplete = True
            report.emit("UNKNOWN", "node-path", "directory inaccessible")
            continue
        found.append(directory)
        print("INFO existing path: " + directory)
        try:
            for item in sorted(path.iterdir()):
                if item.suffix == ".json":
                    print("INFO existing config: " + directory + "/" + plain(item.name))
        except (OSError, Unknown):
            incomplete = True
            report.emit("UNKNOWN", "node-path", "cannot enumerate existing directory")
    def unit():
        data = properties("sing-box.service", "LoadState", "ActiveState", "FragmentPath", "MainPID")
        if data["LoadState"] == "not-found" and data["ActiveState"] == "inactive":
            return "unit absent"
        found.append("existing or ambiguous unit")
        detail = plain(data["LoadState"]) + "/" + plain(data["ActiveState"])
        if data["FragmentPath"]:
            detail += " " + plain(data["FragmentPath"])
        if data["MainPID"] != "0":
            _, argv = process(root, int(data["MainPID"]))
            sources, _ = config_args(argv)
            detail += " sources: " + ", ".join(plain(v) for _, v in sources)
        return detail
    unit_ok = report.check("sing-box-unit", unit)
    def processes():
        names = lines(probe("ps", "-e", "-o", "comm=")).splitlines()
        if any(Path(name.strip()).name == "sing-box" for name in names):
            found.append("running process")
            return "sing-box process present"
        return "no named sing-box process in visible process table"
    process_ok = report.check("sing-box-process", processes)
    if found:
        report.emit("FAIL", "new-install", "existing node evidence; preserve state: " + ", ".join(found))
    elif incomplete or not unit_ok or not process_ok:
        report.emit("UNKNOWN", "new-install", "installation evidence incomplete")
    else:
        report.emit("PASS", "node-inventory", "no indicators in checked unit, process, PATH and standard paths")


def audit_sockets(report, protocol):
    def snapshot():
        rows = listeners(protocol)
        for addr, port, owners in rows:
            owner = ", ".join(f"{plain(name)}[{pid}]" for name, pid in owners) or "unavailable"
            print(f"INFO {protocol}-socket: {addr}:{port} owner={owner}")
        if any(not owners for _, _, owners in rows):
            raise Unknown("socket ownership incomplete")
        return f"{len(rows)} local listening sockets inspected"
    report.check(protocol + "-listeners", snapshot)


# Firewall comments, logging prefixes, arbitrary set/chain names and opaque
# values must not become a channel for printing credentials. Keep identifiers
# correlated within a ruleset and show the full rule order without raw text.
FW_WORDS = set("""nftables metainfo table chain rule family name type hook prio policy handle index
 inet ip ip6 arp bridge netdev input output forward prerouting postrouting filter nat raw mangle
 priority accept drop reject return continue jump goto target expr match op left right meta key
 l4proto nfproto iifname oifname payload protocol field tcp udp icmp icmpv6 ipv4 ipv6
 dport sport saddr daddr == != in set elem val prefix addr len range concat counter bytes packets
 ct state established related invalid new notrack dnat snat masquerade redirect port flags
 icmpx limit rate per burst second minute hour day log level info warn prefixlen
 -A -P -N -s -d -p -m --dport --sport --dports --sports -j -g --ctstate --state
 --to-destination --to-source --to-ports --reject-with -i -o multiport conntrack
 *filter *nat *raw *mangle *security commit all anywhere allow deny limit reject forward
 active inactive running enabled disabled yes no status default incoming outgoing routed
 to action from on in out services ports protocols interfaces sources target rich rules
 public trusted block external internal drop work home zones firewall-cmd ufw
 """.split())


def firewall(report, root):
    symbols = {}
    def token(value):
        text = str(value)
        if text in FW_WORDS or text.lower() in FW_WORDS or re.fullmatch(r"[:.,\[\]/0-9-]+", text):
            return text
        try:
            ipaddress.ip_network(text, strict=False)
            return text
        except ValueError:
            return symbols.setdefault(text, f"<name-{len(symbols) + 1}>")
    def clean(obj):
        if isinstance(obj, dict):
            return {token(k): clean(v) for k, v in obj.items()
                    if k not in ("comment", "userdata", "prefix") or (k == "prefix" and isinstance(v, dict))}
        if isinstance(obj, list):
            return [clean(v) for v in obj]
        return token(obj) if isinstance(obj, str) else obj
    def nft():
        rules = json.loads(probe("nft", "-n", "-j", "list", "ruleset"))["nftables"]
        if not isinstance(rules, list):
            raise Unknown("unrecognized nft rules")
        return json.dumps(clean(rules), ensure_ascii=True)
    def rules_text(argv):
        result = probe(*argv)
        rows = []
        for line in result.splitlines():
            if line.lstrip().startswith("#"):
                continue
            parts = iter(shlex.split(line))
            row = []
            for part in parts:
                if part in ("--comment", "--log-prefix"):
                    next(parts, None)
                else:
                    row.append(token(part))
            rows.append(" ".join(row))
        return "\n".join(rows) or "no rules returned"
    backends = [("nft", nft), ("iptables-save", lambda: rules_text(["iptables-save"])),
                ("ip6tables-save", lambda: rules_text(["ip6tables-save"])),
                ("ufw", lambda: rules_text(["ufw", "status", "verbose"])),
                ("firewall-cmd", lambda: "unit state " + plain(
                    properties("firewalld.service", "ActiveState")["ActiveState"]) + "; kernel rules collected separately")]
    for name, inspect in backends:
        if shutil.which(name):
            report.check("firewall-" + name, inspect)
        else:
            report.emit("SKIP", "firewall-" + name, "tool absent")
    if not shutil.which("nft") and not (shutil.which("iptables-save") and shutil.which("ip6tables-save")):
        report.emit("UNKNOWN", "firewall-rules", "kernel rule evidence incomplete")
    for family, prefix in (("IPv4", "ip"), ("IPv6", "ip6")):
        # An nft snapshot can coexist with independent legacy xtables rules.
        def legacy():
            tables = mapped(root, "/proc/net/" + prefix + "_tables_names")
            try:
                active = tables.read_text().strip()
            except FileNotFoundError:
                return "legacy table list absent in this namespace"
            if not active:
                return "no legacy tables"
            return rules_text([prefix + "tables-legacy-save"])
        report.check("firewall-legacy-" + family, legacy)


def audit(report, root):
    def os_info():
        fields = dict(line.split("=", 1) for line in mapped(root, "/etc/os-release").read_text().splitlines()
                      if line.startswith(("ID=", "VERSION_ID=", "PRETTY_NAME=")))
        return plain(fields["ID"]) + " " + plain(fields.get("PRETTY_NAME", fields.get("VERSION_ID", "")))
    def package_tools():
        tools = [name for name in ("apt", "dpkg", "dnf", "yum", "rpm", "apk", "pacman", "zypper")
                 if shutil.which(name)]
        if not tools:
            raise Unknown("no recognized package manager in PATH")
        return ", ".join(tools)
    if os.geteuid() != 0:
        report.emit("UNKNOWN", "host-visibility", "full process, owner and protected path visibility unestablished")
    report.check("distribution", os_info)
    report.check("package-tools", package_tools)
    for key, argv in [
        ("date", ["date", "-Is"]), ("inspection-user", ["whoami"]), ("hostname", ["hostname"]),
        ("architecture", ["uname", "-m"]), ("cpu", ["nproc"]), ("memory", ["free", "-h"]),
        ("disk", ["df", "-h", "/"]), ("addresses", ["ip", "-brief", "address"]),
    ]:
        report.check(key, lambda: lines(probe(*argv)))
    for family in ("-4", "-6"):
        report.check("default-route" + family, lambda: probe("ip", family, "route", "show", "default")
                     or "no default route reported")
    audit_sockets(report, "tcp")
    audit_sockets(report, "udp")
    node_evidence(report, root)
    report.check("ssh-sources", lambda: ssh_sources(root))
    report.check("ssh-effective", effective_auth)
    firewall(report, root)
    report.emit("SKIP", "provider-firewall", "requires provider console evidence")
    report.emit("SKIP", "external-reachability", "requires independent external testing")
    print("INFO scope: inspect container mappings, forwarding and selected port conflicts before any write")


def positive_port(value):
    if not re.fullmatch(r"[0-9]{1,5}", value) or not 1 <= int(value) <= 65535:
        raise argparse.ArgumentTypeError("invalid port")
    return int(value)


def main(argv=None, root=Path("/")):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    sub = parser.add_subparsers(dest="mode", required=True)
    sub.add_parser("audit")
    check = sub.add_parser("verify", allow_abbrev=False)
    check.add_argument("--config", default="/etc/sing-box/config.json")
    check.add_argument("--service", default="sing-box.service")
    check.add_argument("--profile", choices=("default", "high"))
    check.add_argument("--tcp-port", type=positive_port)
    check.add_argument("--udp-port", type=positive_port)
    check.add_argument("--cert")
    args = parser.parse_args(argv)
    report = Report()
    if args.mode == "audit":
        audit(report, root)
    else:
        if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9@_.-]*", args.service):
            parser.error("invalid service name")
        if not args.service.endswith(".service"):
            args.service += ".service"
        if not Path(args.config).is_absolute() or (args.cert and not Path(args.cert).is_absolute()):
            parser.error("config and certificate paths must be absolute")
        if args.tcp_port or args.udp_port:
            if args.profile:
                parser.error("select a profile or explicit transport/port pairs")
            args.pairs = [(t, p) for t, p in (("tcp", args.tcp_port), ("udp", args.udp_port)) if p]
        else:
            tcp, udp = (46690, 46691) if args.profile == "high" else (443, 443)
            args.pairs = [("tcp", tcp), ("udp", udp)]
        verify(report, root, args)
    return report.finish(args.mode)


if __name__ == "__main__":
    sys.exit(main())
