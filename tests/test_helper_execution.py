"""Execute the public helper commands offline. All credentials and hosts are synthetic."""
import base64
import hashlib
import json
import os
from pathlib import Path
import shutil
import ssl
import stat
import subprocess
import sys
import tempfile
import unittest
from unittest import mock
import uuid
from urllib.parse import parse_qs, unquote, urlsplit

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"


class ClientFiles(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.private = Path(tmp.name).resolve()
        self.source = self.private / "request.json"
        self.dest = self.private / "delivery"
        self.secret = "fixture /:#?@% 01"
        self.request = {
            "name": "Node / 01: 北", "server": "2001:db8::1",
            "reality": {"uuid": str(uuid.uuid4()), "public_key": base64.urlsafe_b64encode(
                bytes(range(32))).decode().rstrip("="), "short_id": "000001", "sni": "target.example"},
            "hy2": {"password": self.secret, "obfs_password": "true", "sni": "cert.example",
                    "trust": "acme", "identity_verified": True},
            "outputs": {"mihomo": "1.19.34", "sing-box": "1.14.7",
                        "vless-uri": "selected importer", "hysteria-uri": "2.14.0"},
        }
        self.save()

    def save(self):
        self.source.write_text(json.dumps(self.request))
        self.source.chmod(0o600)

    def run_gen(self, *args):
        if not args:
            args = ("--input", str(self.source), "--out-dir", str(self.dest), "--private-location-verified")
        result = subprocess.run([sys.executable, "-IB", SCRIPTS / "gen_client.py", *args],
                                capture_output=True, text=True)
        for stream in (result.stdout, result.stderr):
            self.assertNotIn(self.secret, stream)
            self.assertNotIn(self.request.get("reality", {}).get("uuid", "not-a-credential"), stream)
            self.assertNotIn("Traceback", stream)
        return result

    def test_legacy_secret_flags_are_rejected_without_echo(self):
        self.assertNotEqual(self.run_gen("--name", "fixture", "--server", "2001:db8::1",
                                         "--hy2-password", self.secret, "--hy2-obfs-password", "synthetic").returncode, 0)

    def test_scoped_serialization_and_private_publication(self):
        res = self.run_gen()
        self.assertEqual(res.returncode, 0, res.stderr)
        files = {p.name for p in self.dest.iterdir()}
        self.assertEqual(files, {"mihomo.yaml", "sing-box.json", "vless.txt", "hysteria2.txt"})
        self.assertEqual(stat.S_IMODE(self.dest.stat().st_mode), 0o700)
        for path in self.dest.iterdir():
            self.assertEqual(stat.S_IMODE(path.stat().st_mode), 0o600)
        # Parse with an independent YAML reader, including YAML scalar typing.
        parsed = subprocess.check_output(["ruby", "-ryaml", "-rjson", "-e",
            "puts JSON.generate(YAML.safe_load(File.read(ARGV.fetch(0))))", str(self.dest / "mihomo.yaml")])
        vless, hy2 = json.loads(parsed)["proxies"]
        self.assertEqual(vless["reality-opts"]["short-id"], "000001")
        self.assertEqual(hy2["obfs-password"], "true")
        self.assertEqual(hy2["password"], self.secret)
        outbounds = json.loads((self.dest / "sing-box.json").read_text())["outbounds"]
        self.assertEqual([x["type"] for x in outbounds], ["vless", "hysteria2"])
        self.assertEqual(outbounds[1]["tls"], {"enabled": True, "server_name": "cert.example"})
        for name in ("vless.txt", "hysteria2.txt"):
            url = urlsplit((self.dest / name).read_text().strip())
            self.assertEqual(url.hostname, "2001:db8::1")
            self.assertEqual(url.port, 443)
            self.assertNotIn("/", url.fragment)
        self.assertEqual(unquote(url.username), self.secret)
        self.assertEqual(parse_qs(url.query)["sni"], ["cert.example"])

    def test_one_format_one_protocol(self):
        del self.request["hy2"]
        self.request["outputs"] = {"mihomo": "1.19.34"}
        self.save()
        self.assertEqual(self.run_gen().returncode, 0)
        self.assertEqual([p.name for p in self.dest.iterdir()], ["mihomo.yaml"])

    def test_withheld_hy2_preserves_reality(self):
        for trust, verified in (("self-signed", True), ("acme", False), ("unspecified", True)):
            with self.subTest(trust=trust):
                self.request["hy2"].update(trust=trust, identity_verified=verified)
                self.save()
                self.assertEqual(self.run_gen().returncode, 3)
                self.assertFalse((self.dest / "hysteria2.txt").exists())
                self.assertEqual(len(json.loads((self.dest / "sing-box.json").read_text())["outbounds"]), 1)
                self.assertNotIn(self.secret, (self.dest / "mihomo.yaml").read_text())
                shutil.rmtree(self.dest)

    def test_unreviewed_hy2_version_no_empty_delivery(self):
        del self.request["reality"]
        self.request["outputs"] = {"sing-box": "0.0.1"}
        self.save()
        self.assertEqual(self.run_gen().returncode, 3)
        self.assertFalse(self.dest.exists())

    def test_authenticated_self_signed_certificate_and_wrong_identity(self):
        # macOS also ships LibreSSL. Locate an extension-capable OpenSSL for
        # the positive test; the helper itself uses the operator's normal PATH.
        commands = [shutil.which("openssl"), "/opt/homebrew/opt/openssl@3/bin/openssl",
                    "/usr/local/opt/openssl@3/bin/openssl"]
        openssl = next((path for path in commands if path and Path(path).exists() and
                        b"-ext " in subprocess.run([path, "x509", "-help"], capture_output=True).stderr), None)
        self.assertIsNotNone(openssl, "this test requires OpenSSL with x509 -ext")
        cert = self.private / "cert.pem"
        subprocess.run([openssl, "req", "-x509", "-newkey", "rsa:2048", "-nodes", "-days", "1",
                        "-subj", "/CN=fixture", "-addext", "subjectAltName=DNS:cert.example",
                        "-keyout", str(self.private / "temp.key"), "-out", str(cert)],
                       capture_output=True, check=True)
        pem = cert.read_text()
        digest = hashlib.sha256(ssl.PEM_cert_to_DER_cert(pem)).hexdigest()
        h = self.request["hy2"]
        h.update(trust="self-signed", certificate=pem, sha256=digest)
        with mock.patch.dict(os.environ, PATH=str(Path(openssl).parent) + os.pathsep + os.environ["PATH"]):
            self.save()
            self.assertEqual(self.run_gen().returncode, 3)  # only sing-box has a reviewed anchor
            cfg = json.loads((self.dest / "sing-box.json").read_text())
            self.assertEqual(cfg["outbounds"][1]["tls"]["certificate"], pem)
            self.assertNotIn(self.secret, (self.dest / "mihomo.yaml").read_text())
            self.assertFalse((self.dest / "hysteria2.txt").exists())
            for changes in ({"sha256": "0" * 64}, {"sni": "wrong.example", "sha256": digest},
                            {"certificate": "invalid PEM", "sni": "cert.example"}):
                shutil.rmtree(self.dest)
                h.update(changes)
                self.save()
                self.assertEqual(self.run_gen().returncode, 3)
                cfg = json.loads((self.dest / "sing-box.json").read_text())
                self.assertEqual(len(cfg["outbounds"]), 1)

    def test_requires_explicit_private_parent_and_disallows_traversal(self):
        self.assertNotEqual(self.run_gen("--input", str(self.source)).returncode, 0)
        self.assertNotEqual(self.run_gen("--input", str(self.source), "--out-dir", str(self.dest)).returncode, 0)
        parent = self.private / "shared"
        parent.mkdir(mode=0o755)
        parent.chmod(0o755)
        self.dest = parent / "delivery"
        self.assertNotEqual(self.run_gen().returncode, 0)
        self.dest = parent / ".." / "delivery"
        self.assertNotEqual(self.run_gen().returncode, 0)
        self.assertFalse(self.dest.exists())
        (self.private / ".git").write_text("worktree marker")
        self.dest = self.private / "delivery"
        self.assertNotEqual(self.run_gen().returncode, 0)
        self.assertFalse(self.dest.exists())

    def test_atomic_publication_on_write_failure_and_concurrent_retry(self):
        # Inject a file-size limit into the real subprocess. The first file
        # fits, the second fails; the final directory must never be visible.
        import resource
        import signal
        self.request["outputs"] = {"vless-uri": "selected importer", "sing-box": "1.14.7"}
        self.save()
        args = [sys.executable, "-IB", SCRIPTS / "gen_client.py", "--input", str(self.source),
                "--out-dir", str(self.dest), "--private-location-verified"]
        def limit():
            signal.signal(signal.SIGXFSZ, signal.SIG_IGN)
            resource.setrlimit(resource.RLIMIT_FSIZE, (400, 400))
        failed = subprocess.run(args, preexec_fn=limit, capture_output=True)
        self.assertEqual(failed.returncode, 2)
        self.assertNotIn(self.secret.encode(), failed.stderr + failed.stdout)
        self.assertEqual(list(self.private.iterdir()), [self.source])
        from concurrent.futures import ThreadPoolExecutor
        with ThreadPoolExecutor(2) as pool:
            results = list(pool.map(lambda _: self.run_gen().returncode, range(2)))
        self.assertEqual(sorted(results), [0, 2])
        self.assertEqual({p.name for p in self.dest.iterdir()}, {"vless.txt", "sing-box.json"})
        self.assertFalse(list(self.private.glob(".client-*")))

    def test_input_and_output_boundaries(self):
        self.source.chmod(0o640)
        self.assertNotEqual(self.run_gen().returncode, 0)
        self.assertFalse(self.dest.exists())
        self.save()
        for prefix in ("public_html", ".git"):
            blocked = self.private / prefix
            blocked.mkdir(mode=0o700)
            self.dest = blocked / "delivery"
            self.assertNotEqual(self.run_gen().returncode, 0)
            self.assertFalse(self.dest.exists())
            blocked.rmdir()
        self.dest = self.private / "existing"
        self.dest.mkdir(mode=0o700)
        marker = self.dest / "keep"
        marker.write_text("unchanged")
        self.assertNotEqual(self.run_gen().returncode, 0)
        self.assertEqual(list(self.dest.iterdir()), [marker])
        self.assertEqual(marker.read_text(), "unchanged")
        self.dest = self.private / "link"
        self.dest.symlink_to(marker.parent)
        self.assertNotEqual(self.run_gen().returncode, 0)
        self.dest = self.dest / "child"
        self.assertNotEqual(self.run_gen().returncode, 0)
        self.assertFalse(self.dest.exists())

    def test_malformed_data_and_symlinked_or_hardlinked_input(self):
        real = self.source.with_suffix(".real")
        self.source.rename(real)
        self.source.symlink_to(real)
        self.assertNotEqual(self.run_gen().returncode, 0)
        self.source.unlink()
        os.link(real, self.source)
        self.assertNotEqual(self.run_gen().returncode, 0)
        real.unlink()
        self.source.write_text('{"bad":')
        self.assertNotEqual(self.run_gen().returncode, 0)
        for key, value in (("server", "bad@host"), ("server", "999.1.2.3"), ("name", "a\nb"),
                           ("outputs", {"not-an-app": "1"})):
            previous = self.request[key]
            self.request[key] = value
            self.save()
            self.assertNotEqual(self.run_gen().returncode, 0)
            self.request[key] = previous
        for key, value in (("port", 65536), ("port", True), ("uuid", "bad"),
                           ("public_key", "bad"), ("short_id", "abc"), ("sni", "bad/name")):
            previous = self.request["reality"].get(key)
            self.request["reality"][key] = value
            self.save()
            self.assertNotEqual(self.run_gen().returncode, 0)
            if previous is None:
                del self.request["reality"][key]
            else:
                self.request["reality"][key] = previous
        self.assertFalse(self.dest.exists())


class BaselineServerRegressions(unittest.TestCase):
    def test_missing_tools_cannot_pass_verify_or_audit(self):
        with tempfile.TemporaryDirectory() as tmp:
            config = Path(tmp) / "config.json"
            config.write_text("{}")
            binary = Path(tmp) / "sing-box"
            binary.write_text("#!/bin/sh\nexit 0\n")
            binary.chmod(0o700)
            for script, args in (("verify.sh", ["--config", str(config)]), ("audit.sh", [])):
                with self.subTest(script=script):
                    result = subprocess.run(["/bin/bash", SCRIPTS / script, *args], env={"PATH": tmp},
                                            capture_output=True, text=True)
                    self.assertEqual(result.returncode, 2)
                    self.assertIn("UNKNOWN", result.stdout)
