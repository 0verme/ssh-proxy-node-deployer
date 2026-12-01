# Private deployment record

This is version 2 of the deployment record. Its JSON payload keeps the deployment, account, verification, delivery and recovery facts from the earlier Markdown template. Store NO secrets. Never include passwords, private keys, UUIDs, short IDs, HY2 or obfuscation secrets, share links, certificate bodies, raw logs or client content. Reference client and backup files by path. Treat paths, labels and fingerprints as private metadata.

## Find history before changing a host

The local default store is `~/.local/state/ssh-proxy-node-deployer/records`. A designated private output directory can hold a separate records subdirectory selected with `--store`; give its absolute physical path to the operator. Create the store once with owner-only permissions, e.g. `(umask 077 && mkdir -p ~/.local/state/ssh-proxy-node-deployer/records)`. Check actual sharing, hosting and sync settings before acknowledging the location. Linux and macOS use the same checked private I/O as client delivery. Records are local to the device. Never search unrelated folders, auto-sync records or infer authority from a history file.

Authenticate the **current** SSH host key independently through the operator's trusted path. Use a stable lowercase alias, the actual port and the OpenSSH SHA-256 public host-key fingerprint. An alias, IP, DNS name or unverified key scan alone cannot identify a host. Run from the pinned checkout:

```sh
python3 -IB scripts/deployment_record.py lookup --alias "$ALIAS" --ssh-port "$PORT" \
  --host-key "$PUBLIC_FINGERPRINT" --private-location-verified
```

| Result | Operator action |
| --- | --- |
| MISSING | Start fresh read-only discovery. If the expected store is absent on this device, ask for its designated private location or continue without history. |
| HISTORICAL | Read the indicated revision's `record.json` privately as a hint. Compare every relevant value with current read-only evidence. |
| STALE | Last observation is over 30 days old (advisory). Reinspect. Changed configuration, keys, paths or contradictory evidence invalidate the affected facts immediately, regardless of age. |
| UNKNOWN / exit 2 | Stop reuse or update. Check permissions, revision chain, schema, identity mismatch, shared key across aliases or conflicting port. Resolve ambiguity with the operator. Do not select the newest of several candidates or reset the store to bypass identity checks. |

The helper prints only a status, revision and chain head. A successful lookup, a saved PASS and a verified fingerprint grant no write permission. Recheck deployment state and obtain the normal confirmations. For a legitimate rebuild/key rotation, establish the new identity independently and keep the old history intact. Use an explicitly designated separate private store when reusing the same alias for a different host.

## Fill and review the payload

The example below is synthetic. Replace it from fresh observations through a private local editor. Dates use UTC. Use simple metadata labels, absolute literal path references, and the fixed status vocabulary. Use `unknown` for unestablished text facts and the appropriate `UNKNOWN`, `SKIP` or `NOT RUN` for checks. Only list delivered families/clients and rules actually set. The detailed human handoff explains why a check was skipped, what corroboration was available and the exact outstanding actions. Never copy a client profile into a record field.

```json
{
  "schema": 2,
  "observed": "2026-12-01",
  "alias": "fixture",
  "ssh_port": 22,
  "host_key": "SHA256:AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA",
  "platform": "offline-fixture",
  "provider": "unknown",
  "region": "unknown",
  "os": "test-linux",
  "arch": "x86_64",
  "sing_box": "1.14.7",
  "mode": "beginner",
  "path": "fast",
  "initial_user": "root",
  "admin": "vps",
  "account_action": "created",
  "tcp": 443,
  "udp": 443,
  "target_mode": "default",
  "target_name": "target.example",
  "certificate": "trusted-leaf",
  "cert_name": "fixture.example",
  "families": [
    "ipv4"
  ],
  "firewall": "inactive",
  "provider_ports": [
    "443/tcp",
    "443/udp"
  ],
  "clients": [
    {
      "app": "sing-box",
      "file": "/private/example/delivery/sing-box.json"
    }
  ],
  "config_file": "/etc/sing-box/config.json",
  "backups": [
    "/private/example/rollback"
  ],
  "features": [],
  "checks": {
    "config": "PASS",
    "service": "PASS",
    "listeners": "PASS",
    "independent_login": "PASS",
    "sudo": "PASS",
    "external_client": "NOT RUN",
    "server_log_corroboration": "UNKNOWN",
    "family_enforcement": "NOT RUN",
    "provider_rules": "UNKNOWN"
  },
  "outstanding": [
    "verify_external_client",
    "verify_provider_rules"
  ]
}
```

Allowed pending actions are `verify_external_client`, `verify_family`, `verify_provider_rules`, `set_password_in_tty`, `inspect_config`, `verify_sudo`, `verify_identity`, `verify_listener` and `review_privately`. Review labels and filenames for sensitive content. Schema constraints cannot distinguish an arbitrary password disguised as a valid label. Keep free-form details in the private handoff.

## Publish and update

Prepare the JSON payload as a new owner-only local file outside repositories and served or synced paths. Reconcile any differences with current evidence and obtain authorization for the deployment work separately. After reviewing the secret-free payload, append using the head returned by lookup (also returned on MISSING):

```sh
python3 -IB scripts/deployment_record.py append --alias "$ALIAS" --ssh-port "$PORT" \
  --host-key "$PUBLIC_FINGERPRINT" --input "$PRIVATE_INPUT" --expected-head "$HEAD_DIGEST" \
  --private-location-verified --reviewed-current-facts
```

Pass the same `--store` for both commands when overriding the default. Each append creates a new numbered directory with an owner-only record, atomically without replacing its predecessor. The SHA-256 chain covers the payload and previous head. On a race, interrupted publication or stale head, re-read the latest state, reconcile and review before retry. Old revisions remain readable. A local owner can rewrite or truncate their own history; keep the last reported head privately for independent comparison if integrity matters. Inspect orphan private staging directories after a crash. Neither they nor incomplete history are deployment evidence.

**Earlier records.** If the operator identifies a v1 Markdown record beside existing client files, keep it in place. Read it privately, authenticate the host, reconstruct v2 facts from current checks and append a new reviewed record. Skip import when identity is uncertain. A device without the store or private-file protections can report the limitation and complete a read-only handoff.
