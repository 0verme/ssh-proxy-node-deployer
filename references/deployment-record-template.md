# Deployment record — <host alias or label>

> Private file. Store it with the client files, outside any repository or public web root.
> It must contain NO secrets: no passwords, private keys, UUIDs, short IDs, Hysteria2 or
> obfuscation secrets, and no share links. Reference client files by path only.

- **Date / operator session:** <YYYY-MM-DD, agent/platform>
- **Host:** <SSH host alias> (<provider>, <region>) — server IP kept in the client files, not here
- **OS / arch:** <distribution, release, architecture>
- **sing-box version:** <version> (config check: pass)
- **Mode:** beginner / expert; **Path:** fast lane / full workflow
- **Account:** initial SSH identity <user>; deployment administrator <user> (created / reused); independent SSH + password-required sudo verified: yes/no
- **Protocols and ports:** VLESS + REALITY + Vision <port>/tcp; Hysteria2 <port>/udp
- **REALITY target:** default / custom / nearby — <target hostname only>
- **Hysteria2 certificate:** ACME (domain <domain>) / self-signed with client identity verification <method>
- **Address families delivered:** IPv4 / IPv6 (only those actually verified usable)
- **Firewall:** host firewall <state and rules added>; provider-panel rules the user set: <ports/protocols or "none needed">
- **Client apps and files:** <app> → <path to client file> (one line per app/family)
- **Verification results:** configuration check <result>; service health <result>; listeners <result>; external client test <result or "not run — server-log corroboration used">; single-family enforcement <result or n/a>
- **Backup / rollback paths:** <paths>
- **Optional features enabled:** <IDs or "none">
- **Outstanding items:** <for example an administrator password the user still has to set, with the exact action; or "none">
- **History:** <one line per later maintenance session: date, what changed, result>
