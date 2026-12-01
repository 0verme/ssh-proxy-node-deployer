# Provider and image evidence

Use this reference when a finding crosses the boundary of the guest, provider control plane or operator network. The [troubleshooting index](troubleshooting.md) gives the diagnostic order.

| Question | Evidence to obtain |
| --- | --- |
| Which traffic does the guest allow? | Read the actual listeners, address families, firewall and forwarding state, with the limitations in [helper-usage.md](helper-usage.md). Record the observation time and location. |
| Which traffic can reach the instance? | Ask the authorized operator to inspect the rules attached to this instance/interface and each selected protocol, port, source and family. Record unseen rules as unknown. AWS, for example, documents per-resource security groups with distinct protocol, port and source fields. [AWS VPC security groups](https://docs.aws.amazon.com/vpc/latest/userguide/vpc-security-groups.html) |
| Did the external client authenticate and carry traffic? | Require a client-side handshake and tunnel test from the named network. A server log or provider rule is evidence about its own layer. |

## Observations inherited from the project

- On 2026-11-28 an operator reported clean guest checks while a provider panel rule blocked the client. The report did not identify a general provider default. [Project field note](https://github.com/0verme/ssh-proxy-node-deployer/blob/2cb540c924636bbbc4b40b82f309f4584a3712c7/references/troubleshooting.md)
- On one newly provisioned image, early SSH key changes disappeared within about 30 seconds, while the account and an sshd drop-in survived. The responsible component and exact observation date were unconfirmed. Reinstalled keys survived later sessions in this case. Follow the delayed and pre-hardening checks in [account-initialization.md](account-initialization.md). [Original account observation](https://github.com/0verme/ssh-proxy-node-deployer/blob/2cb540c924636bbbc4b40b82f309f4584a3712c7/references/account-initialization.md)
- Vendor drop-ins and directives in the main sshd file can affect authentication. Inspect the files and effective settings for the actual connection. A new host sharing a provider or region still needs its own inspection.

When adding observations, distinguish official documentation from an operator report. Include the date or mark it unknown, the scope and what remains unverified. Omit host aliases, addresses, account identifiers, raw logs and credentials.
