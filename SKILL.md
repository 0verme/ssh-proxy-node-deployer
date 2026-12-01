---
name: ssh-proxy-node-deployer
description: Guide users through safe beginner or expert SSH account setup, then deploy a personal sing-box node on an authorized VPS. Beginner account handling is based on the original SSH login identity; expert mode preserves existing accounts and offers an explicitly confirmed account-initialization flow for root-only hosts. Includes read-only checks, rollback, REALITY and Hysteria2 defaults, dual-stack detection, and optional features.
license: MIT
---

# SSH Proxy Node Deployer

Use this skill when the user asks to deploy, rebuild, or maintain a personal proxy node on a VPS they own or administer. It works across hosting providers by using SSH and inspecting the actual OS/network; it does not assume access to a provider console or API. The skill is self-contained: do not rely on another chat or user-specific history.

Use the defaults below whenever the user leaves a deployment choice unspecified. Ask the mode question at onboarding unless the user already chose; otherwise ask only for missing connection details or when a concrete safety conflict needs the user's decision.

## Capability preflight: declare what this environment can do

Before collecting connection details, report the capabilities verified on the actual execution device. Mark unknown capabilities explicitly.

1. Identify shell and OpenSSH availability and the device/network where probes originate. Label results with that location.
2. Establish a direct outbound SSH path. A platform interceptor can answer on behalf of the target. If direct access is uncertain, ask for the platform permission or a probe from the user's device before interpreting success or failure.
3. Name the secure, non-recording channel for each required secret. A password-based login and account password setup/delivery need secure interactive input. Stop the affected operation before writing if its channel is unavailable.
4. Locate private output outside repositories, hosted roots, shared and synchronized locations. Verify enforceable permissions and a private handoff route before generating any client file.

Report each missing capability, the step it blocks and the available safe scope before inspection. For a text-only session, explain the workflow or assess supplied evidence. A device with authorized access and verified controls may execute it.

## How to read this skill: routing

This file is the core contract. Topic detail lives in `references/` and is loaded only when the deployment reaches that topic — do not read every reference up front:

| When | Read |
| --- | --- |
| Auditing, selecting or initializing an administrator | [references/account-initialization.md](references/account-initialization.md) |
| Before checking TCP or SSH authentication | [references/ssh-prechecks.md](references/ssh-prechecks.md) |
| Expert mode selects any optional feature ID | [references/optional-features.md](references/optional-features.md) |
| A domain endpoint or a non-default REALITY target is selected | [references/expert-domain-reality.md](references/expert-domain-reality.md) |
| A deployment step fails or a client cannot connect | [references/troubleshooting.md](references/troubleshooting.md) |
| Before deciding ports, REALITY target or HY2 certificate trust | [Port and identity contract](references/ports-and-identity.md) |
| Interpreting provider-side evidence or image-specific observations | [Provider evidence](references/provider-evidence.md) |
| Starting maintenance or saving verified history | [Deployment record](references/deployment-record-template.md) |

Load the complete revision named by the operator. Resolve every reference, helper and sibling import from that same checkout. Record the full commit in the session. A missing or altered dependency blocks the affected step. A chat with text access only can explain the workflow and classify supplied evidence; record unperformed probes as NOT RUN. The [distribution procedure](references/distribution.md) covers installation, temporary use and updates.

For any bundled helper, first read [references/helper-usage.md](references/helper-usage.md) for its inputs, runtime dependencies and evidence boundaries. Two bundled helpers cover the most repeated work: `scripts/audit.sh` (read-only host audit, run on the target over SSH) and `scripts/verify.sh` (read-only post-deployment checks, run on the target). Client files are generated with `scripts/gen_client.py`, never improvised by hand. All three are read-only or local-generation tools; installation and every other write still follow this file step by step.

## Default fast lane

Use the fast lane only for beginner mode, an audited fresh host, all defaults accepted, named clients and no optional feature. It reduces interaction rounds; **every safety check and hard gate in this file still applies**.

1. **One intake round.** Collect only missing mode, connection details and client apps.
2. Verify capabilities and SSH, then complete the read-only audit in one session. If the helper cannot run, collect equivalent evidence in order.
3. **One combined plan, one confirmation.** Present the beginner account step and deployment together and wait for explicit confirmation. Expert account creation always requires its separate confirmation.
4. Apply the confirmed plan through Workflow §§2–5, verify the server and external client separately, and record the result.

**Leave the fast lane immediately** for an existing or unclear installation, port conflict, unsupported OS/architecture, missing capability, expert option, custom target/domain, failed or unknown mandatory check, independent-login failure or failed delayed key check. Continue at the matching workflow step only after resolving the blocker.

## Intake and account choice

Ask once in the user's language for beginner or expert mode unless already selected. In beginner mode collect server address, initial SSH username, port (default 22) and client apps. In expert mode collect the existing OpenSSH Host alias or configured target, client apps and any explicitly selected feature IDs. Ask only for missing details. Multiple clients may be selected. If unsure, ask for the device/OS, check current app compatibility and confirm an output before generation.

Capture the initial SSH identity before sudo or su. If it is unknown, stop before account changes. The user's explicit selection of Beginner mode for this deployment authorizes only the documented default account branch, subject to inspection, the plan and confirmation. Beginner mode uses `vps` only for its initial-root branch. Audit and reuse an existing `vps` safely. A non-root initial login keeps its own identity, keys, groups and authentication. Insufficient sudo stops deployment.

Expert mode preserves configured authentication and reuses an independently verified non-root administrator. On a root-only host, offer creation with a user-selected name, verification of an existing administrator, or pause. Creation requires its own reviewed plan and separate explicit confirmation before any account, sudo, key or local SSH-config write. Read the account reference for safe TTY, name validation, existing-account conflicts and independent verification.

Beginner mode always uses the default profile for a new installation. If asked for advanced options, explain the choice and ask whether to switch modes. In expert mode ask once about options. An empty selection or `none` keeps defaults. A supplied parameter grants no authority to enable a feature.

## Default profile

Install the official signed sing-box package for the detected system, for one personal client with VLESS + REALITY + Vision over TCP and Hysteria2 with Salamander over UDP. Offer only usable address families. On new installations select TCP/443 and UDP/443. Read the port and identity contract before proposing changes, including for defaults. Check both transports independently. A conflict on either or uncertainty about either stops both before any write. Existing or unclear installations retain their ports, certificates, client files, firewall rules and credentials. Migration requires a separate request, confirmation and recovery plan.

The default REALITY target is `gateway.icloud.com` subject to bounded VPS-side verification. For HY2, confirmed domain and DNS control trigger the existing ACME flow when safe. Otherwise apply the self-signed identity rules. Client verification is mandatory. Preserve eligible REALITY outputs if HY2 evidence is insufficient. Select fresh credentials for a new deployment, and keep material private to the authorized server/client.

Leave the API, Dashboard, panels, subscriptions, QR codes, additional protocols, benchmarks, WARP, system tuning and swap off by default. Read the optional-features reference only on explicit expert selection.

## SSH and credential handling

- Connect only to the target host the user identifies. Reuse the configured SSH connection in expert mode. When the current authorized login path requires a password, accept it only through a secure interactive terminal after the reachability check. Never put passwords in chat, command arguments, URLs, environment variables, scripts, shell history, logs, or saved SSH configuration.
- A password set for local account authentication or sudo does not imply SSH password login. Keep the existing sshd authentication policy unchanged; do not enable password authentication as part of account initialization.
- Do not execute an unreviewed remote one-click installer or pipe remote content directly to a shell. Use official installation instructions; inspect any script and verify its source before execution.
- Do not echo credentials. Do not disable host-key checking globally. On first connection or a changed fingerprint, verify from a trusted source when possible and stop on an unexplained mismatch.
- Preserve the current SSH port, users, login methods, root access, and keys except for an account initialization explicitly selected and confirmed by the user. SSH hardening is optional and requires an explicit user request.

## Workflow

### 0. Verify the SSH path

Run a raw TCP probe, an SSH authentication probe, then an optional SSH Agent diagnostic as specified in the prechecks reference. Label the actual test location and distinguish direct TCP from a configured jump path. Keep host-key checking enabled. Resolve a changed fingerprint through a trusted channel. A stopped Agent does not invalidate successful configured authentication. Missing direct reachability or failed authentication stops deployment. Never try alternate identities automatically.

### 1. Inspect before changes

If the SSH target or login method is missing, ask only for that detail. Validate the hostname/IP; do not connect over the public Internet to documentation, private, loopback, link-local, or reserved addresses unless the user confirms a private route/VPN. Then run read-only checks for:

- Distribution/release, architecture, package manager, systemd, available CPU/memory/disk, current sing-box installation and configuration.
- Public IPv4/IPv6 addresses, default routes, and whether each family is usable for inbound traffic. An assigned IPv6 address alone does not prove IPv6 reachability.
- TCP/UDP listeners and conflicts with the requested ports.
- Host firewall and existing rules. Keep these separate from cloud-provider firewall/security-group rules, which may not be visible over SSH.
- Services or configurations that a deployment might overwrite.

Collect these items in one SSH session with `scripts/audit.sh` where the environment allows it; the script is read-only. Treat an existing-node finding as a preservation gate. Resolve UNKNOWN mandatory evidence, container mappings, forwarding and provider-side scope separately before making a port or installation decision. Do not perform a broad OS upgrade. If the OS/architecture is unsupported by current official sing-box installation guidance, or a safe install would overwrite an unrelated service, explain the specific issue and pause before changing it.

For maintenance, look for a private record on the operator's device first. Match its alias, port and independently verified host-key fingerprint and obtain fresh evidence for every decision. A missing record requires fresh discovery. A conflicting identity stops reuse. Historical results cannot establish current reachability, port ownership, certificate trust, privilege or authorization. Preserve observed existing state even if a record calls this a new installation.

### 2. Confirm and verify the account

Present the read-only findings, intended account and node changes, protected files, recovery path and plan before writing. For an assessment-only request, identify the read-only checks supporting the findings and explicitly close the task before writes. Missing or declined confirmation means no writes. Stop on conflicting account state, a missing safe credential channel or a failed independent login/sudo check. Report any partial changes and keep the original root session open.

For a newly created administrator, require a dedicated Ed25519 key and a securely generated password of at least 24 characters set and delivered through a secure non-recording TTY. Sudo must require its password. Keep SSH password-login policy unchanged. Recheck installed keys after about 60 seconds and immediately before hardening. Use a genuinely independent SSH connection to verify the exact username and `sudo -l`, `sudo -k`, password-required `sudo -v` before proceeding as the non-root administrator. The account reference governs each step.

### 3. Optional benchmark

Only on explicit selection, read the benchmark section of the optional-features reference.

### 4. Install reversibly

- Check official package or binary-release provenance for the actual distribution and architecture. Verify the downloaded binary against its official checksum/signature or release asset digest. Do not upgrade the OS or run a remote installer blindly.
- If sing-box or its configuration already exists, inspect and back it up before changes. Add or update only the requested inbound; do not replace unrelated configuration or remove an existing service. If safe coexistence is not possible, pause and explain the conflict.
- Write secrets in protected files (directory `0700`, files `0600` where suitable). Keep Hysteria2 certificate/key private. Use the service account/permissions specified by the official package when possible.
- Before every start or restart, run the installed binary's `sing-box check` on the exact configuration. A rejected field or missing validation blocks the service action. Report the rejected field safely. Keep a rollback copy and do not reboot.

### 5. Preserve firewall and SSH access

- If a host firewall is active, add only the exact TCP/UDP node-port rules while preserving its existing policy. For HTTP-based ACME validation, open TCP/80 temporarily and remove that rule after issuance. Do not flush rules or replace the firewall implementation.
- If no host firewall is active, leave it that way by default; report the cloud firewall/security-group rules the user needs to add. Enabling a host firewall is an opt-in feature.
- If the user explicitly asks to enable a firewall or harden SSH, protect the current session, preserve the real SSH port, and use a timed rollback when supported. Verify a second SSH login before removing old access or canceling rollback. If access cannot be protected, stop before the risky change.
- Never claim to have changed a provider firewall unless an authorized provider integration was actually used.

### 6. Verify and deliver

- Check configuration validity, service health, listening sockets, firewall rules, and logs without exposing secrets.
- Run `scripts/verify.sh` on the target for the server-side half of these checks where the environment allows it; select the exact TCP/UDP pairs in the plan. Report the named check and its evidence scope even when earlier observations were supplied. A FAIL or mandatory UNKNOWN blocks server acceptance; a server PASS still needs separate external testing. Generate every client file with `scripts/gen_client.py` from the credentials created in this run; use only the private local request file and a new private destination. Preserve eligible REALITY artifacts and report each withheld HY2 format. Do not hand-write client YAML, links, or JSON.
- Test REALITY and HY2 over every available address family. Prefer a real client from outside the VPS. Label server-side self-tests separately from external tests; do not claim a handshake or usable tunnel without evidence.
- When the deployment is meant to be single-family (for example IPv4-only egress), verify family enforcement through the tunnel and not only in the configuration: from the client, query an echo endpoint that exists only on the other family (for example an IPv6-only IP-echo host) and confirm it returns no result, and confirm the expected egress address on the deployed family.
- If a real external client test cannot run from the operator's location for environmental reasons (for example the operator's own network egress is gateway-mediated and full handshakes time out there even though raw connections arrive), the sing-box service log showing real inbound connections from the client's public address on both protocols is acceptable corroborating evidence. Label it as server-side corroboration, never as a completed client test, and still ask the user to confirm from their own client at first use.
- Generate configurations for the client app(s) selected during onboarding, with separate IPv4/IPv6 endpoints where supported. Generate QR codes or a private HTTPS subscription only when requested.
- Keep client files private and out of repositories, public pages, and commits. Do not print full credentials in progress updates.

Use the troubleshooting index for failed client tests. When the host checks are clean, inspect provider panel rules first. Keep the scope of every piece of evidence in the report.

## Finish with a concise report

Summarize the detected OS, sing-box version, addresses actually usable, selected ports, firewall/provider rules, backup/config paths, client files, and validation results. State which checks were external versus server-side. Call out any optional feature that was skipped and why. If the administrator password could not be set during initialization (for example because no safe TTY path was available), list it as an explicit outstanding item with the exact action the user must take; never let it silently drop out of the report. Redact passwords and private keys.

**Deployment record.** Save the dated, secret-free facts and outstanding items using the private deployment-record template and its local helper. The record contains no secrets. Give the operator its location and revision and disclose any missing permission or failed save. On a later session discover history from the same private store before requesting information again. New evidence and user authorization govern every change.
