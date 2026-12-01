# Running the bundled helpers

Use the approved host, SSH alias and verification path from the Skill. Keep raw audit results on the authorized operator's device. They can identify the machine, addresses and local paths. Share only the necessary redacted findings.

## Host inventory and post-deployment checks

On a Linux host with the scripts already present, run `bash scripts/audit.sh` or `bash scripts/verify.sh`. Both dispatch to the adjacent `host_checks.py` using isolated Python 3.9+ with bytecode disabled. If the helpers are on the operator's device, the following form reads the same engine on the remote interpreter's stdin in one authorized SSH session. It requires no script installation on the server. Replace `HOST_ALIAS` with the verified alias.

```sh
ssh HOST_ALIAS 'python3 -IB - audit' < scripts/host_checks.py
ssh HOST_ALIAS 'python3 -IB - verify --profile high' < scripts/host_checks.py
```

Preserve the Skill's separate account, privilege and write confirmations. Use an already authorized inspection identity. If Python, process visibility or a probe is unavailable, gather the missing observations through authorized read-only inspection and retain their actual status.

| Result | Meaning |
| --- | --- |
| PASS | Positive evidence supports the named observation within its scope. An inventory of zero visible sockets describes only that snapshot. |
| FAIL | Observed contradiction or stop condition, such as an unrelated owner, existing installation during a new-install assessment, or rejected configuration. |
| UNKNOWN | Insufficient evidence, including inaccessible files, failed commands, ambiguous ownership, unsupported invocations or journal entries needing review. Resolve mandatory unknowns before proceeding. |
| SKIP | Optional or separately verified scope, with a reason. |

Overall exit codes are 0 for PASS, 1 if any FAIL occurred, and 2 for UNKNOWN or invalid invocation. Per-check results still matter when a FAIL takes precedence over an UNKNOWN. A broken SSH transport or interpreter is also missing evidence. The caller must receive the matching final summary and successful transport before recording a pass.

**Audit.** Inspect the package tools, systemd unit and MainPID, process table, standard install/config/state locations, both socket transports, routes, SSH sources and firewall inventories. SSH source lines carry filenames and line numbers. Conditional `Match` blocks require a connection-specific `sshd -T -C` check. If sshd runs with custom flags or a different main file, inspect that actual launch configuration before account changes. Firewall output retains rule order and masks arbitrary names, comments and log text. Resolve opaque expressions locally when a decision depends on them. Check container mappings, forwarding, address-family overlap, both selected ports and nonstandard installations before using the fast lane. Check provider rules and external reachability separately.

**Verify.** The default collects TCP 443 and UDP 443. `--profile high` collects TCP 46690 and UDP 46691. Supply `--tcp-port N`, `--udp-port N` or both to select exactly those pairs. Optional `--service NAME`, `--config /absolute/path` and `--cert /absolute/path` select the unit, configuration and local certificate. The defaults are `sing-box.service` and `/etc/sing-box/config.json`.

The verifier matches the installed executable to the unit's MainPID and reads its NUL-delimited invocation privately. It checks the selected file's membership in the running `-c` / `-C` sources and replays that source list and `-D` working directory. A symbolic link in the selected path, a source parent or a JSON directory member makes the running identity ambiguous. A source or ancestor timestamp at/after the startup bound (including unrelated directory changes), changed path metadata across probes, ambiguous timestamps or unrecognized arguments need operator inspection. Linux procfs, systemd, iproute2 and system journal visibility supply independent evidence. A journal pass covers up to 100 entries. Certificate validity dates alone say nothing about the certificate a client actually receives.

The installed binary's `check` constructs an instance and can open configured paths. The helper uses existing Bubblewrap (`bwrap`) with read-only host mounts and isolated networking for this hard gate. An unavailable sandbox, denied operation or rejected check blocks acceptance. Keep the Skill's pre-start configuration check and external handshake/tunnel checks. The helper installs no tools. [Upstream check implementation](https://github.com/SagerNet/sing-box/blob/v1.14.7/cmd/sing-box/cmd_check.go)

## Local client generation

Use Python 3.9+ on a private, local Linux or macOS filesystem with enforceable owner-only access and atomic no-replace rename. Create the request through an approved non-recording local credential channel. Never enter secrets in chat, terminal commands, transcripts, environment variables or logged tool payloads. This request contains node credentials only. Administrator passwords and private keys have no field here.

Choose a pre-existing owner-only parent (`0700`) and an owner-only regular input file (`0600`). Use absolute physical paths without symlinks. Verify that both locations are outside repositories, hosted/served content, shared folders and synchronization services. Check actual serving and sharing configuration before setting the location acknowledgement. A filename check cannot detect a custom web-server alias. The destination names a **new directory** under the private parent.

```sh
python3 -IB scripts/gen_client.py \
  --input /absolute/private/request.json \
  --out-dir /absolute/private/new-delivery \
  --private-location-verified
```

The JSON request represents one selected endpoint. Use a separate request and new destination for each approved, working family. Omit a protocol object to exclude it. Display names may contain Unicode and punctuation. Artifact filenames are fixed.

| Field | Required content |
| --- | --- |
| `name`, `server` | Printable node label, and an IPv4, bare IPv6 or ASCII DNS endpoint. |
| `reality` | `uuid`, unpadded base64url X25519 `public_key`, even-length hex `short_id` (0–16 characters), independently selected `sni` and optional integer `port` (default 443). |
| `hy2` | Separate `password`, `obfs_password`, certificate `sni`, optional integer `port` (default 443) and the trust evidence below. |
| `outputs` | Object selecting only the requested formats. Each value records the actual client/core version, or the selected and checked importer for `vless-uri`. Confirm REALITY import support for that app before selecting it. |

For ACME, set HY2 `trust` to `acme` and `identity_verified` to true only after independently checking the public chain and certificate name. The client keeps normal root and name verification. For a self-signed deployment, set `trust` to `self-signed`, provide the public leaf PEM in `certificate`, and supply its lowercase DER SHA-256 in `sha256` from a separate trusted channel. Set `identity_verified` only after verifying this is the deployed identity. The generator checks the digest, parses the certificate, and uses local OpenSSL with `x509 -ext subjectAltName` to check its validity interval and an exact DNS/IP SAN. Wildcard-only certificates and unavailable extension readers withhold this output. Only the authenticated public certificate enters the sing-box snippet.

| Output key | Published file and scope | Reviewed HY2 trust handling |
| --- | --- | --- |
| `sing-box` | `sing-box.json`, outbound snippet for integration into the selected client | Core 1.14.7, public roots or embedded authenticated certificate. [Tagged TLS implementation](https://github.com/SagerNet/sing-box/blob/v1.14.7/common/tls/std_client.go) |
| `mihomo` | `mihomo.yaml`, proxies snippet using JSON syntax valid in YAML 1.2 | Core 1.19.34, public roots and explicit SNI. Self-signed delivery withheld. [Tagged HY2 adapter](https://github.com/MetaCubeX/mihomo/blob/v1.19.34/adapter/outbound/hysteria2.go) |
| `vless-uri` | `vless.txt`, one REALITY link for the checked importer | REALITY only. |
| `hysteria-uri` | `hysteria2.txt`, one HY2 URI for the official Hysteria client | 2.14.0, public roots and explicit SNI. A self-signed URI is withheld. Third-party importers need separate evidence. [URI specification](https://v2.hysteria.network/docs/developers/URI-Scheme/) · [Tagged importer](https://github.com/apernet/hysteria/blob/app/v2.14.0/app/cmd/client.go) |

The version list records reviewed source semantics. It makes no claim of a successful app import or handshake. Other HY2 versions need review before adding support. With unestablished trust, keep eligible REALITY artifacts and report the withheld formats. Test the selected client externally before claiming end-to-end success.

Exit 0 means all requested artifacts were published. Exit 3 lists withheld scopes and publishes any eligible remainder, with no directory if none qualified. Exit 2 indicates invocation, input, filesystem or publication failure. Outputs are staged privately and the entire directory is published atomically without replacement. Ordinary failures clean up staging. After an abrupt process or power loss, inspect any private `.client-*` staging directories before retrying. Deliver only the completed directory. Remove the private request when the approved handoff is complete.
