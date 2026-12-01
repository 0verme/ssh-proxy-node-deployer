"""Check Skill dependencies and compare runtime bytes with a caller-selected Git commit."""
import argparse
import hashlib
from pathlib import Path
import re
import subprocess
import sys
from urllib.parse import unquote, urlsplit

ROOT = Path(__file__).resolve().parents[1]
RUNTIME = ("SKILL.md", "README.md", "agents", "references", "scripts", "tools", "evals")
REQUIRED = {
    "SKILL.md", "README.md", "agents/openai.yaml", "tools/check_package.py",
    "evals/README.md", "evals/run.py", "evals/evals.json",
    *("scripts/" + name for name in ("audit.sh", "verify.sh", "host_checks.py",
                                      "gen_client.py", "private_files.py", "deployment_record.py")),
    *("references/" + name + ".md" for name in (
        "account-initialization", "deployment-record-template", "distribution", "expert-domain-reality",
        "helper-usage", "optional-features", "ports-and-identity", "provider-evidence",
        "ssh-prechecks", "troubleshooting")),
}


def check(root, pin):
    if not re.fullmatch("[0-9a-f]{40}", pin):
        raise ValueError("supply the independently selected full commit")
    def git(*args):
        return subprocess.check_output(["git", "-C", str(root), *args])
    if git("rev-parse", "HEAD").decode().strip() != pin:
        raise ValueError("checkout differs from the selected revision")
    entries = {}
    for item in git("ls-tree", "-rz", pin, "--", *RUNTIME).split(b"\0"):
        if item:
            info, path = item.decode().split("\t", 1)
            mode, kind, oid = info.split()
            if kind != "blob" or mode not in {"100644", "100755"}:
                raise ValueError("unexpected runtime entry type")
            entries[path] = oid
    if not REQUIRED <= entries.keys():
        raise ValueError("incomplete revision: " + ", ".join(sorted(REQUIRED - entries.keys())))
    for runtime in RUNTIME:
        top = root / runtime
        for item in [top, *top.rglob("*")]:
            if item.is_symlink() or (not item.is_dir() and str(item.relative_to(root).as_posix()) not in entries):
                raise ValueError("unexpected runtime file or symbolic link")
    for name, oid in entries.items():
        data = (root / name).read_bytes()
        if hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest() != oid:
            raise ValueError("revision mismatch: " + name)
    for doc in (root / name for name in entries if name.endswith(".md")):
        for target in re.findall(r"\]\(([^()\s]+)\)", doc.read_text(encoding="utf-8")):
            link = urlsplit(target)
            if link.scheme:
                continue
            dest = (doc.parent / unquote(link.path)).resolve() if link.path else doc
            if not dest.is_relative_to(root) or not dest.exists():
                raise ValueError("broken reference in " + doc.name + ": " + target)
            if link.fragment and dest.suffix == ".md":
                headings = re.findall(r"^#{1,6} (.+)$", dest.read_text(encoding="utf-8"), re.M)
                anchors = {re.sub(r"[^\w -]", "", h.lower()).replace(" ", "-") for h in headings}
                if unquote(link.fragment) not in anchors:
                    raise ValueError("broken section in " + doc.name + ": " + target)
    return len(entries)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("commit")
    args = parser.parse_args()
    try:
        count = check(ROOT, args.commit)
    except (ValueError, OSError, subprocess.SubprocessError) as exc:
        sys.exit("Package check failed: " + str(exc))
    print(f"PASS {args.commit} ({count} pinned runtime files and local document links checked)")
