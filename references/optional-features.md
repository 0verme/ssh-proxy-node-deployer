# Optional features (reference)

> Part of the ssh-proxy-node-deployer skill. This file is authoritative for its topic; SKILL.md routes here. Content moved from SKILL.md in the slimming change (issue #15); wording is unchanged apart from this header.

## Optional features

The README lists stable feature IDs. The user can write `可选项：feature-id, feature-id` or `Optional features: feature-id, feature-id`; ordinary language requests count too. Enable only the named options. An omitted list, an empty list, or `无` / `none` means keep the default profile with no optional features. If an ID is unknown or its requested scope is unclear, ask instead of guessing. Feature IDs do not bypass the safety checks below or elsewhere in this skill.

Supported IDs:

- `ports-high`: explicitly select TCP/46690 for REALITY and UDP/46691 for Hysteria2 for a new installation; check both and stop on conflict without automatic replacement.
- `ports-443`: compatibility alias for the new-installation default TCP/443 and UDP/443; it never authorizes changing existing nodes. If `ports-high` and `ports-443` are both selected, stop and ask the user to choose explicitly before any writes.
- `domain-endpoint`: expert-mode explicit selection of a user-controlled client connection domain; follow the domain and REALITY contract below.
- `reality-nearby-target`: expert-mode explicit selection of passive candidate discovery and user selection.
- `reality-custom-target`: expert-mode explicit selection of a user-supplied handshake target.
- `fusion-basic`: run the documented, time-limited basic Fusion Monster check with upload and heavy suites disabled. Tell the user first that basic IP lookups may send the VPS public IP to third-party services.
- `fusion-full`: run a full benchmark only after explaining that it can load CPU/disk and consume substantial bandwidth. Never publish results unless separately asked.
- `firewall-ufw` / `firewall-firewalld`: set up the named host firewall only after checking current rules and preserving SSH access; do not replace an existing firewall blindly.
- `ssh-hardening`: harden SSH only after testing an alternate administrator login and preparing rollback. Confirm the intended changes if the user has not specified them.
- `protocol-anytls`, `protocol-tuic`, `protocol-shadowsocks`: add the named protocol. `protocol-other` requires the user to name the protocol.
- `multi-user`: add multiple users and separate credentials. `traffic-accounting`: add traffic/quota tracking; explain storage and accuracy limits before choosing a method.
- `warp`: configure WARP. `bbr-fq`: apply BBR/fq tuning. `swap`: configure swap. `udp-buffer-tuning`: change UDP buffer settings. Check compatibility and impact before applying system-wide changes.
- `sing-box-dashboard`: enable the official Dashboard only on sing-box 1.14.0 or later. Check resource headroom; keep it off on low-resource hosts unless the user explicitly accepts the trade-off. Require a strong, non-empty API secret and loopback binding with SSH-tunnel access by default. Direct remote exposure still requires a separate explicit request, TLS, and strict network restrictions. Check the installed version against the [official API documentation](https://sing-box.sagernet.org/configuration/service/api/) before enabling it.
- `third-party-panel`: install a third-party panel only when the user names the panel or approves a clearly described choice. Check resources, supported installation method, and exposure/security requirements first.
- `private-subscription`: create a private HTTPS subscription; keep it access-controlled and out of public repositories/pages. A domain-backed ACME certificate remains the default when the user provides a domain and controls its DNS.
- `qr-code`: generate QR codes for client configurations; treat them as credentials and save/share them only through the same private path as client files.

## Machine benchmark (Fusion Monster)

Run Fusion Monster only when the user explicitly asks for a machine check, benchmark, or performance test. Use the maintained Go edition from the [official oneclickvirt/ecs repository](https://github.com/oneclickvirt/ecs), resolve one official release, download the matching OS/architecture asset, and verify it against that release's SHA-256 file before execution. Run it from a unique temporary directory; do not pipe an unreviewed script to a shell or install the benchmark globally.

When the user requests a basic check, use the current release's documented system-only profile: disable CPU, memory, disk, speed, route, media/IP-quality suites, logging, and public result upload; verify the upload-off flag and bound runtime to 25 seconds. Basic IP lookups may still send the VPS public IP to third-party information services; tell the user before running. If upload cannot be disabled, checksum verification fails, or a reliable time limit is unavailable, skip the benchmark. Clean only this run's temporary files on success, failure, timeout, or interruption, then continue deployment unless a finding makes the VPS unsafe or unsuitable.

Full benchmark mode is opt-in. It can create CPU/disk load and consume substantial bandwidth, so run it only when the user explicitly requests comprehensive tests. Never publish results unless the user explicitly asks.
