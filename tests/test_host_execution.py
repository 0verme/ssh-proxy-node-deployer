"""Real shell entry points and Python probes against a synthetic Linux filesystem and command PATH."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import unittest

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
CANARY = "SYNTHETIC-do-not-print"
COMMAND = """import json, os, sys
from pathlib import Path
base = Path(os.environ['FIXTURE'])
args = [Path(sys.argv[0]).name] + sys.argv[1:]
with (base/'calls').open('a') as log:
    log.write(json.dumps(args) + '\\n')
if args[0] == 'bwrap':
    assert args[1:11] == ['--unshare-all', '--die-with-parent', '--ro-bind', '/', '/', '--dev', '/dev', '--proc', '/proc', '--chdir']
    inside = args[args.index('--')+1:]
    os.execv(inside[0], inside)
rules = json.loads((base/'commands.json').read_text())
entry = rules.get(' '.join(args))
if entry is None:
    print('UNEXPECTED FIXTURE CALL', file=sys.stderr)
    sys.exit(94)
print(entry[0], end='')
print(entry[1], file=sys.stderr, end='')
sys.exit(entry[2])
"""


class HostFixtures(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name).resolve()
        self.root = self.tmp / "host"
        self.bin = self.tmp / "bin"
        self.bin.mkdir()
        self.rules = {}
        self.put("/etc/os-release", 'ID=fixture\nPRETTY_NAME="Test Linux"\n')
        self.put("/etc/ssh/sshd_config", "Include site/*.conf\nPubkeyAuthentication no\n")
        self.put("/etc/ssh/site/auth.conf", "Include /etc/ssh/other.conf\n")
        self.put("/etc/ssh/other.conf", "PasswordAuthentication no\n")
        self.unit = {"LoadState": "loaded", "ActiveState": "active", "MainPID": "27",
                     "FragmentPath": "/etc/systemd/system/sing-box.service"}
        self.mock_unit()
        self.tool("python3", """import os, runpy, sys
from pathlib import Path
assert sys.argv[1] == '-IB'
os.geteuid = lambda: 0
sys.exit(runpy.run_path(sys.argv[2])['main'](sys.argv[3:], Path(os.environ['FIXTURE'])/'host'))
""")
        self.command("sing-box check -c /etc/sing-box/config.json", CANARY)
        self.tool("bwrap")
        self.put("/etc/sing-box/config.json", '{"secret":"' + CANARY + '"}')
        self.put("/proc/stat", "btime " + str(int(time.time()) - 100))
        self.put("/proc/27/stat", "27 (sing-box) " + " ".join(["0"] * 19 + [str(200 * os.sysconf("SC_CLK_TCK"))]))
        (self.root / "proc/27/root").symlink_to(self.root)
        self.put("/proc/27/cmdline", "/usr/bin/sing-box\0run\0-c\0/etc/sing-box/config.json\0")
        (self.root / "proc/27/exe").symlink_to(self.bin / "sing-box")
        (self.root / "proc/27/cwd").symlink_to(self.root)
        for transport in ("tcp", "udp"):
            for port in (443, 46690, 46691, 4242):
                self.socket(transport, port)
            self.socket(transport)
        self.log_command = "journalctl --no-pager -q -u sing-box.service -n 100 -o json"
        self.command(self.log_command, json.dumps({"PRIORITY": "6", "MESSAGE": CANARY}))
        self.command("openssl x509 -in " + str(self.root / "cert.pem") + " -noout -dates",
                     "notBefore=Jan  1 00:00:00 2020 GMT\nnotAfter=Jan  1 00:00:00 2099 GMT")
        self.put("/cert.pem", "fixture")
        self.tool("apt")
        for cmd, result in (("date -Is", "fixture-date"), ("whoami", "fixture"), ("hostname", "host"),
                            ("uname -m", "x86_64"), ("nproc", "2"), ("free -h", "fixture memory"),
                            ("df -h /", "fixture disk"), ("ip -brief address", "lo 127.0.0.1"),
                            ("ip -4 route show default", "default via 192.0.2.1"),
                            ("ip -6 route show default", ""), ("ps -e -o comm=", "init\nsing-box")):
            self.command(cmd, result)
        self.auth = "port 22\npermitrootlogin no\npasswordauthentication no\npubkeyauthentication yes\nauthenticationmethods any"
        self.command("sshd -T", self.auth)
        rules = [{"rule": {"expr": [{"match": {"left": {"payload": {"protocol": "tcp", "field": "dport"}},
                                  "op": "==", "right": i}}, {"accept": None}], "comment": CANARY}} for i in range(51)]
        self.command("nft -n -j list ruleset", json.dumps({"nftables": rules}))

    def put(self, path, data):
        target = self.root / path.lstrip("/")
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(data)
        return target

    def tool(self, name, body=COMMAND):
        path = self.bin / name
        path.write_text("#!" + sys.executable + "\n" + body)
        path.chmod(0o700)

    def command(self, command, out="", err="", code=0):
        self.tool(command.split()[0])
        self.rules[command] = [out, err, code]

    def mock_unit(self):
        for keys in (("LoadState", "ActiveState", "MainPID"),
                     ("LoadState", "ActiveState", "FragmentPath", "MainPID")):
            self.command("systemctl show --no-pager " + " ".join("--property=" + k for k in keys)
                         + " -- sing-box.service", "\n".join(k + "=" + self.unit[k] for k in keys))

    def socket(self, proto, number=None, owner=27):
        state, flags = ("LISTEN", "-Hlnpt") if proto == "tcp" else ("UNCONN", "-Hlnpu")
        command = "ss " + flags + (f" sport = :{number}" if number else "")
        line = f"{state} 0 511 [::]:{number or 443} [::]:*" + (
            f' users:(("sing-box",pid={owner},fd=3))' if owner else "")
        self.command(command, line)
        return command

    def host_snapshot(self):
        result = {}
        for path in self.root.rglob("*"):
            if path.is_symlink():
                value = ("link", os.readlink(path))
            elif path.is_file():
                value = ("file", path.read_bytes())
            else:
                value = ("directory",)
            result[path.relative_to(self.root)] = (value, path.lstat().st_mode)
        return result

    def call(self, mode, *args, code):
        (self.tmp / "commands.json").write_text(json.dumps(self.rules))
        (self.tmp / "calls").write_text("")
        before = self.host_snapshot()
        result = subprocess.run(["/bin/bash", str(SCRIPTS / (mode + ".sh")), *args],
                                env={"PATH": str(self.bin), "FIXTURE": str(self.tmp)}, capture_output=True, text=True)
        self.assertEqual(before, self.host_snapshot())
        self.assertNotIn(CANARY, result.stdout + result.stderr)
        self.assertNotIn("Traceback", result.stderr)
        self.assertEqual(result.returncode, code, result.stdout + result.stderr)
        self.calls = [json.loads(row) for row in (self.tmp / "calls").read_text().splitlines()]
        for call in self.calls:
            if call[0] != "bwrap":
                self.assertIn(" ".join(call), self.rules)
        return result.stdout

    def test_transport_selection_and_read_only_command_set(self):
        for args, pairs in (([], [("tcp", 443), ("udp", 443)]),
                            (["--profile", "high"], [("tcp", 46690), ("udp", 46691)]),
                            (["--tcp-port", "4242"], [("tcp", 4242)]),
                            (["--udp-port", "4242"], [("udp", 4242)]),
                            (["--tcp-port", "4242", "--udp-port", "443"], [("tcp", 4242), ("udp", 443)])):
            with self.subTest(args=args):
                out = self.call("verify", *args, code=0)
                self.assertIn("PASS overall: verify, local server evidence only", out)
                self.assertIn("SKIP external-client:", out)
                self.assertEqual([(c[1], c[-1]) for c in self.calls if c[0] == "ss"],
                                 [("-Hlnpt" if t == "tcp" else "-Hlnpu", ":" + str(p)) for t, p in pairs])

    def test_wrong_owner_hidden_owner_or_failed_socket_probe(self):
        command = self.socket("tcp", 443, owner=77)
        self.assertIn("FAIL tcp/443", self.call("verify", code=1))
        self.socket("tcp", 443, owner=None)
        self.assertIn("UNKNOWN tcp/443", self.call("verify", code=2))
        self.command(command, "", CANARY, 1)
        self.assertIn("UNKNOWN tcp/443", self.call("verify", code=2))
        self.command(command, "")
        self.assertIn("FAIL tcp/443", self.call("verify", code=1))

    def test_unit_binary_and_active_config_identity(self):
        self.put("/etc/different.json", "{}")
        self.assertIn("FAIL running-config", self.call("verify", "--config", "/etc/different.json", code=1))
        self.assertFalse(any(c[0] == "sing-box" for c in self.calls))
        exe = self.root / "proc/27/exe"
        exe.unlink()
        exe.symlink_to(self.bin / "ss")
        self.assertIn("FAIL running-config", self.call("verify", code=1))
        self.unit["ActiveState"] = "inactive"
        self.mock_unit()
        self.assertIn("FAIL service:", self.call("verify", code=1))
        (self.bin / "systemctl").unlink()
        self.assertIn("UNKNOWN service:", self.call("verify", code=2))

    def test_changed_config_and_missing_proc_evidence(self):
        self.put("/proc/stat", "btime 1")
        self.assertIn("UNKNOWN running-config: configuration changed", self.call("verify", code=2))
        (self.root / "proc/27/cmdline").unlink()
        self.assertIn("UNKNOWN running-config", self.call("verify", code=2))

    def test_config_file_link(self):
        config = self.root / "etc/sing-box/config.json"
        config.rename(config.with_suffix(".old"))
        config.symlink_to("config.old")
        self.assertIn("UNKNOWN running-config", self.call("verify", code=2))
        self.assertFalse(any(c[0] == "bwrap" for c in self.calls))

    def test_config_parent_link(self):
        directory = self.root / "etc/sing-box"
        directory.rename(directory.with_name("versions"))
        directory.symlink_to("versions")
        self.assertIn("UNKNOWN running-config", self.call("verify", code=2))

    def test_retarget_after_start_to_preexisting_config(self):
        target = self.put("/etc/sing-box/older", "{}")
        config = self.root / "etc/sing-box/config.json"
        config.rename(config.with_suffix(".old"))
        config.symlink_to("config.old")
        # Put the process start bound strictly between target creation and relink.
        start = int(time.time()) + 1
        time.sleep(max(0, start - time.time()) + 0.02)
        self.put("/proc/stat", f"btime {start - 200}")
        config.unlink()
        config.symlink_to(target.name)
        self.assertLess(target.stat().st_ctime, start)
        self.assertGreaterEqual(config.lstat().st_ctime, start)
        self.assertIn("UNKNOWN running-config", self.call("verify", code=2))

    def test_config_directory_linked_member(self):
        member = self.root / "etc/sing-box/extra.json"
        member.symlink_to("config.json")
        self.put("/proc/27/cmdline", "sing-box\0run\0-C\0/etc/sing-box\0")
        self.command("sing-box check -C /etc/sing-box")
        self.assertIn("UNKNOWN running-config", self.call("verify", code=2))

    def test_parent_link_switched_and_restored_during_collection(self):
        # Model an external change during the probe. Content, inode and final
        # spelling of the config file all stay the same across the two reads.
        self.tool("journalctl", """import os, sys
from pathlib import Path
directory = Path(os.environ["FIXTURE"]) / "host/etc/sing-box"
other = directory.with_name("moved")
directory.rename(other)
directory.symlink_to(other)
directory.unlink()
other.rename(directory)
""" + COMMAND)
        self.assertIn("UNKNOWN service-recheck", self.call("verify", code=2))

    def test_conditional_ssh_and_concurrent_legacy_firewall(self):
        self.fresh()
        self.put("/etc/ssh/other.conf", "Match User admin\n PasswordAuthentication no")
        self.put("/proc/net/ip_tables_names", "filter")
        out = self.call("audit", code=2)
        self.assertIn("UNKNOWN ssh-sources: Match scope", out)
        self.assertIn("UNKNOWN firewall-legacy-IPv4: tool missing", out)
        self.command("iptables-legacy-save", '*filter\n-A INPUT -p tcp --dport 80 --comment "' + CANARY + '" -j DROP')
        out = self.call("audit", code=2)
        self.assertIn("--dport 80 -j DROP", out)

    def test_packaged_config_directory_and_unrecognized_argv(self):
        self.put("/proc/27/cmdline", "sing-box\0-D\0/var/lib/sing-box\0-C\0/etc/sing-box\0run\0")
        self.command("sing-box check -D /var/lib/sing-box -C /etc/sing-box", "")
        self.assertIn("PASS config-check", self.call("verify", code=0))
        self.put("/proc/27/cmdline", "sing-box\0run\0--unknown\0" + CANARY + "\0")
        self.assertIn("UNKNOWN running-config", self.call("verify", code=2))

    def test_validation_hard_gate_and_journal_uncertainty(self):
        self.command("sing-box check -c /etc/sing-box/config.json", "", CANARY, 1)
        self.assertIn("FAIL config-check", self.call("verify", code=1))
        (self.bin / "bwrap").unlink()
        self.assertIn("UNKNOWN config-check", self.call("verify", code=2))
        self.tool("bwrap")
        self.command("sing-box check -c /etc/sing-box/config.json", "")
        for result, error in (("", ""), ("malformed", ""), ("", CANARY),
                              (json.dumps({"PRIORITY": "3", "MESSAGE": CANARY}), "")):
            self.command(self.log_command, result, error)
            self.assertIn("UNKNOWN journal", self.call("verify", code=2))

    def test_certificate_separate_from_external_identity(self):
        self.assertIn("PASS certificate: local validity", self.call("verify", "--cert", "/cert.pem", code=0))
        self.command("openssl x509 -in " + str(self.root / "cert.pem") + " -noout -dates",
                     "notBefore=Jan  1 00:00:00 2000 GMT\nnotAfter=Jan  1 00:00:00 2001 GMT")
        self.assertIn("FAIL certificate", self.call("verify", "--cert", "/cert.pem", code=1))
        (self.bin / "openssl").unlink()
        self.assertIn("UNKNOWN certificate", self.call("verify", "--cert", "/cert.pem", code=2))

    def fresh(self):
        self.unit.update(LoadState="not-found", ActiveState="inactive", FragmentPath="", MainPID="0")
        self.mock_unit()
        (self.bin / "sing-box").unlink()
        (self.root / "etc/sing-box/config.json").unlink()
        (self.root / "etc/sing-box").rmdir()
        self.command("ps -e -o comm=", "init")

    def test_audit_existing_node_and_full_evidence(self):
        out = self.call("audit", code=1)
        for part in ("FAIL new-install:", "/etc/sing-box/config.json", "main and recursively included",
                     "/etc/ssh/other.conf:1 passwordauthentication no", "/etc/ssh/sshd_config:2 pubkeyauthentication no",
                     "PASS ssh-effective", "PASS package-tools: apt", '"right": 50', "sing-box[27]",
                     "SKIP provider-firewall", "SKIP external-reachability"):
            self.assertIn(part, out)
        self.fresh()
        out = self.call("audit", code=0)
        self.assertIn("PASS node-inventory", out)
        self.assertIn("no default route reported", out)
        self.assertNotIn("ports are free", out)

    def test_incomplete_inventory_ssh_and_firewall(self):
        self.fresh()
        (self.bin / "systemctl").unlink()
        self.command("sshd -T", "port 22")
        self.command("nft -n -j list ruleset", "", "Permission denied: " + CANARY, 1)
        self.put("/etc/ssh/other.conf", "Include site/*.conf")
        out = self.call("audit", code=2)
        for part in ("UNKNOWN new-install", "UNKNOWN ssh-sources", "UNKNOWN ssh-effective",
                     "UNKNOWN firewall-nft: permission denied"):
            self.assertIn(part, out)
        (self.bin / "nft").unlink()
        (self.root / "etc/ssh/sshd_config").unlink()
        self.socket("udp", owner=None)
        out = self.call("audit", code=2)
        for part in ("UNKNOWN firewall-rules", "UNKNOWN ssh-sources: required file absent", "UNKNOWN udp-listeners"):
            self.assertIn(part, out)

    def test_inactive_unit_or_config_alone_preserves_existing_node(self):
        self.fresh()
        self.unit.update(LoadState="loaded", ActiveState="inactive", FragmentPath="/etc/systemd/system/a.service")
        self.mock_unit()
        self.assertIn("FAIL new-install", self.call("audit", code=1))
        self.unit.update(LoadState="not-found", ActiveState="inactive", FragmentPath="")
        self.mock_unit()
        self.put("/usr/local/etc/sing-box/config.json", CANARY)
        self.assertIn("FAIL new-install", self.call("audit", code=1))
