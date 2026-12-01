# Troubleshooting index (reference)

> Part of the ssh-proxy-node-deployer skill. This index only orders the diagnosis; the authoritative rules stay in SKILL.md and the topic references. Work the entries in the order given for each symptom — the ordering itself is field experience, and skipping ahead wastes the most time.

## Client cannot connect, server-side state looks clean

1. **Provider panel firewall / security group first.** Check the hosting provider's panel rules for the node ports (default `443/tcp` and `443/udp`) before touching the sing-box configuration. This layer cannot be inspected over SSH, and an inactive host firewall (for example ufw) says nothing about it. (Field case, 2026-11-28: host state was fully clean; the provider panel was the blocking layer.)
2. Host firewall rules and listeners (Workflow §5–§6 in SKILL.md).
3. Only then debug the sing-box configuration and protocol parameters.

## SSH keys or a new account "disappeared" right after setup

- Suspect a **provider post-provision race** on freshly provisioned instances: in one field case the first key installation was silently reverted within about 30 seconds (the new user's `.ssh` directory deleted, root's `authorized_keys` emptied) while the created account and an sshd drop-in persisted, with no agent, cron job, or timer explaining it.
- Re-install, then follow the account reference: re-verify key presence after about 60 seconds and again before any SSH hardening. Keys that survive 15+ minutes, multiple sessions, and an sshd restart are durable.

## `sing-box check` rejects the generated configuration

- Treat the check as a hard gate: do not start the service. Report the exact field the installed version rejects.
- Version-specific schema removals are the usual cause. Field example: the legacy per-outbound `domain_strategy` field is rejected fatally by sing-box 1.14.6; egress address-family policy belongs in the DNS `strategy` field (for example `ipv4_only`).

## sing-box download checksum file returns 404

- The official sing-box GitHub release publishes no `.sha256sum` asset (observed on two deployments). Verify the tarball's SHA256 against the asset digest returned by the GitHub API for that release instead.

## External client test cannot run from the operator's location

- Use server-log corroboration as defined in Workflow §6 (SKILL.md) and label it as such in the report; never present it as an external end-to-end verification.
- For single-family deployments, verify enforcement through the tunnel via an other-family-only echo endpoint, not only from the configuration.

## SSH authentication behaves unexpectedly

- Enumerate every file under `/etc/ssh/sshd_config.d/` plus non-default authentication directives in the main `sshd_config` before concluding anything: vendor images ship their own drop-ins and hard-coded values (field example: `PubkeyAuthentication no` in the main file). Record which file sets each effective value. Full audit procedure: [account-initialization.md](account-initialization.md); precheck failure classification: [ssh-prechecks.md](ssh-prechecks.md).

## REALITY or domain-endpoint problems

- Target verification, candidate discovery, and the domain contract: [expert-domain-reality.md](expert-domain-reality.md). A shared ASN or subnet is not a security guarantee, and a failed or cancelled target selection leaves the existing configuration untouched.


## The helper reports UNKNOWN or withholds a client file

Use the named check and its reason to collect missing evidence locally. For a unit/config mismatch, inspect the MainPID and its actual configuration sources before considering a restart. For an unreviewed HY2 client version or certificate mismatch, keep the eligible REALITY output, verify the target build and identity, and use a new private destination for an approved retry. [Helper interface and evidence scopes](helper-usage.md)
